# Lectura del código: una corrida mensual, etapa por etapa

Para seguir una corrida de 202001 con el código abierto. El comando es

```bash
python -m pipeline_competencia02.mensual --ejecucion <carpeta> --mes 202001 --copiar-desde <202001.csv>
```

y la carpeta la creó antes `python -m pipeline_competencia02.preparar_ejecucion --nombre … --hasta 201912
[--catalogo <ruta>] [--registro <esquema>] [--respaldo gs://…] [--reporte-publico gs://…]`, que copia el catálogo verificado, arma la historia
inicial y escribe `entorno.json`.

## 1. Antes de las etapas: `mensual.main` (`pipeline_competencia02/mensual.py`)

1. Lee `entorno.json` (`comun.Entorno`). Si tiene `registro.esquema`, se conecta a la base (`registro.conectar`; si no
   responde, código 5), comprueba la versión del esquema (`registro.comprobar_version`) y que carpeta y base sean del
   mismo entorno (`registro_corrida.comprobar_carpeta_y_base`).
2. **Admisión**: rechaza (código 4) un mes de la historia inicial, un mes ya completado o con un mes previo sin
   completar (`estado_mes.previos_sin_completar`). Con registro, el estado de los meses sale de la base
   (`registro_corrida.meses_completados` y `meses_con_intentos`); sin base, de `registro/meses/`.
3. Con registro, abre la corrida en la base (`RegistroCorrida.abrir`: marca interrumpidas las corridas muertas; si
   otra está viva, rechaza: la base es el candado), arranca el latido y manda los logs a `evento` por una cola
   (`cola_de_eventos`). Después escribe el estado del mes en `registro/meses/` (`estado_mes.adquirir`, que sin base es
   además el candado y el que rechaza un mes completado).
4. **Reconciliación** (`estado_mes.reconciliar`): si un intento anterior murió después de publicar y los archivos
   coinciden con los sha256 registrados, el mes se recupera y solo corren las etapas posteriores a publicar.
5. Corre las etapas con el ejecutor (`ejecutor.ejecutar`): en orden, mide cada una, corta en la primera falla y deja
   las siguientes omitidas; los oyentes (`mensual.Cronometro` y `RegistroCorrida`) anotan tiempos y filas.

## 2. Las etapas (`pipeline_competencia02/etapas/`, una función `correr(ctx)` por módulo)

| # | Etapa | Archivo y función | Qué hace |
| --- | --- | --- | --- |
| 1 | recepcion | `etapas/recepcion.py::correr` | copia la entrada a `input/<mes>.csv` y anota tamaño, sha256 y fechas |
| 2 | validacion | `etapas/validacion.py::validar_entrada` | esquema igual al crudo, valores tipables, claves únicas, mes pedido, historia hasta el mes anterior; deja el mes tipado en Parquet |
| 3 | perfil | `etapas/perfil.py::perfil_mes` | faltantes y columnas todas nulas, en cero o constantes |
| 4 | calidad | `etapas/calidad.py::correr` (`calidad.py`) | variables rotas contra su historia, PSI, cambio de régimen, mes degradado; la máscara para tratar |
| 5 | features | `etapas/features.py::correr` (`features.py`) | trata las rotas (`sql_tratada`) y calcula lags y deltas por fila (`crear_prev`, `sql_mes`) |
| 6 | verificar_features | `etapas/verificar_features.py::verificar_features` | nombres, orden y tipos iguales a los del catálogo; lags por fila contra calendario |
| 7 | inferencia | `etapas/inferencia.py::cargar_estrategias`, `inferir` | verifica cada modelo (sha256, nombres, árboles) y predice por bloques con todas las semillas |
| 8 | estrategias | `etapas/estrategias.py::correr` | ensamble por estrategia, corte por fracción (`estrategias.FraccionClientes`), coincidencia |
| 9 | escritura | `etapas/escritura.py::correr` | predicciones, decisiones y la salida oficial en el área de trabajo |
| 10 | publicacion | `etapas/publicacion.py::correr` | sha256 a la base (`publicando`), renombra todo o nada (`publicar`), `publicado` |
| 11 | respaldo_datos | `etapas/respaldo_datos.py::correr` (`respaldo.py`) | la salida, la historia y el diagnóstico del mes al bucket |
| 12 | agregados_y_reporte | `etapas/agregados_y_reporte.py::correr` (`agregados.py`) | tablas de lectura de M y de M−2 (con base, `agregados.actualizar`), la importancia del catálogo una vez por catálogo (`agregados.importancia_del_catalogo`), la retrospectiva de los meses completados (`retrospectiva.actualizar`) y `registro/reporte_seguimiento.html` (`reporte_html.py`, siempre) |
| 13 | respaldo | `etapas/respaldo.py::correr` (`respaldo.py`) | exportación del esquema y la carpeta al bucket |

Después, `mensual.main` pasa el mes a `completado`, cierra la corrida en la base con su código y regenera el reporte
acumulado.

## 3. Contrato de cada etapa

| Etapa | Lee | Escribe | ¿Se puede repetir? |
| --- | --- | --- | --- |
| recepcion | el CSV de origen | `input/<mes>.csv` | sí (no copia si ya está igual) |
| validacion | `input/<mes>.csv`, `historia/`, `entorno.json` | `tmp/<ejecución>/foto_mes=<mes>.parquet` | sí |
| perfil | la tabla del mes en DuckDB | el reporte del mes | sí |
| calidad | historia + mes, la política | máscara, `control_calidad` | sí (agrega filas de esta corrida) |
| features | historia + mes, la máscara | `features_<mes>.parquet` en el área de trabajo | sí |
| verificar_features | features, `modelos/predictores.json` | el reporte | sí |
| inferencia | features, `modelos/` | arreglos en memoria | sí (determinista) |
| estrategias | predicciones, cortes del catálogo | decisiones en memoria | sí |
| escritura | lo anterior | predicciones, decisiones y salida en el área de trabajo | sí |
| publicacion | el área de trabajo | `diagnosticos/<mes>/`, `historia/foto_mes=<mes>.parquet`, `output/churn_<mes>.csv`, `publicacion` | no: una vez publicado, el reintento reconcilia |
| respaldo_datos | lo publicado | el bucket | sí |
| agregados_y_reporte | lo publicado, el registro, `modelos/` | tablas de lectura, `diagnosticos/importancia_<huella>.json`, la retrospectiva, `registro/reporte_seguimiento.html` | sí (upserts; la importancia no se recalcula si existe; el HTML se reescribe entero) |
| respaldo | la carpeta, el esquema | `exportaciones/ultima/`, el bucket | sí |

Que una etapa se reemplaza sin tocar el resto lo prueba `pruebas/test_ejecutor.py` (etapas de mentira) y la
corrida misma: la lista `ETAPAS` es lo único que las conecta.

## 4. Fuera de la corrida

- `entrenamiento/fabrica.py`: los modelos del catálogo desde el crudo (`docs/fabrica.md`).
- `pipeline_competencia02/registro.py`, `registro_corrida.py`: la base del registro (`docs/registro.md`).
- `pipeline_competencia02/tablero/`: el tablero en vivo (`servidor.py` lee la base y empuja los eventos; `pagina.py`,
  `logica.js`, `interfaz.js`, `vivo.js` y `tablero.css` son la página; `docs/reporte.md`).
- `pipeline_competencia02/correr_meses.py`: el ensayo de varios meses, un proceso por mes.
