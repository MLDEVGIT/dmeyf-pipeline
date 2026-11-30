# Pruebas

Todas corren con un solo comando, sin nube y sin el dataset (las que necesitan Postgres usan el de
`docker-compose.yml` y se saltean si no está; en GitHub Actions corre como servicio):

```bash
python -m unittest discover -s pruebas -t .
```

Tres familias (diseño, decisión 14): por etapa, por falla y por problema de datos conocido. Cada fila nombra su prueba
(`archivo::clase o función`).

## Por etapa

| Caso | Se espera | Prueba |
| --- | --- | --- |
| el ejecutor corre en orden, corta en la primera falla y omite las siguientes | estados completada/fallida/omitida y orden | `test_ejecutor.py` |
| validación: archivo correcto y cada archivo mal formado | pasa / rechazo con su regla | `test_archivos_rechazados.py::TestArchivosRechazados` |
| perfil e incidentes: esquema, categorías de columnas, política | diagnóstico y acción de cada regla | `test_incidentes.py` |
| calidad: detección, PSI, `control_calidad`, degradado, régimen | rotas exactas, una fila por variable | `test_calidad.py::EtapaCalidad`, `MesDegradadoYRegimen` |
| features: tratamiento antes de lags y deltas | valores calculados a mano (abajo) | `test_tratamiento.py::TestTratamiento` |
| features: igual en la fábrica y en la corrida | mismas filas | `test_tratamiento.py::TestMismosValoresEnFabricaYCorrida` |
| verificar_features y catálogo | rechazo de variables o modelos distintos | `test_operacion.py`, `test_catalogo.py`, `test_fabrica.py` |
| estrategias: corte por fracción y coincidencia | envíos y desempate | `test_corte.py`, `test_mensual.py::TestEstrategiaYCoincidencia` |
| publicación, reconciliación y reporte acumulado | todo o nada; recupera o aparta | `test_mensual.py::TestReintentosYReporte`, `TestBaseInalcanzable` |
| registro: corrida, etapas, eventos, latido, publicación en dos pasos, estado, liberar | filas y estados esperados | `test_registro_corrida.py`, `test_registro.py`, `test_acceso.py` |
| tablero: avisos en la transacción, lista cerrada pública, direcciones | sin datos privados | `test_tablero.py` |
| meses reservados y medición eventual | rechazos y fila en `medicion_eventual` | `test_meses_reservados.py` |
| target de 2019, ganancia, particiones y comparación de secuencias (fábrica, retrospectiva) | las dos implementaciones del target iguales, octubre bloqueado, curvas y cortes | `test_target.py`, `test_evaluacion.py`, `test_comparacion.py` |

## Por falla

| Caso | Se espera | Prueba |
| --- | --- | --- |
| falla durante la publicación | código 2, nada publicado, mes reintentable | `scripts/probar_reintentos.py` (caso 1); `correr_meses --reintento-en` |
| el proceso muere después de publicar | código 3; el reintento recupera sin recalcular | `scripts/probar_reintentos.py` (casos 2 y 3) |
| mes completado | código 4 sin cambios | `scripts/probar_reintentos.py` (caso 4), `test_operacion.py::test_mes_ya_procesado` |
| con registro, la carpeta contradice a la base (mes completado sin archivo, previo completado solo en el archivo, candado de archivo sin corrida en curso, corrida en curso sin archivos) | gana la base | `test_estado_en_la_base.py` |
| falla en una etapa posterior a publicar | código 2; el reintento retoma sin volver a puntuar, salida igual | verificación de 4.5 (`PIPELINE_C02_FALLA=en_agregados`) |
| base cortada antes y después de publicar | sin publicar / reconcilia con los sha256 | `test_mensual.py::TestBaseInalcanzable` |
| dos corridas del mismo mes a la vez | la segunda rechazada y registrada | `test_registro_corrida.py::test_dos_corridas_a_la_vez` |
| proceso muerto, otra máquina sin latido, corrida colgada | interrumpida / liberada; la vieja no publica | `test_registro_corrida.py::test_proceso_muerto_queda_interrumpida_y_se_reintenta`, `test_otra_maquina_sin_latido_queda_interrumpida`, `test_corrida_colgada_se_libera_se_reintenta_y_no_publica` |
| el log dice la etapa y el error aunque la base no responda | archivo con `[etapa] fallida` | `test_mensual.py::TestLogDeLaCorrida` |

## Por problema de datos conocido

| Caso | Se espera | Prueba |
| --- | --- | --- |
| una variable toda en cero en el mes | marcada rota | `test_calidad.py::Sinteticos::test_variable_toda_en_cero` |
| 9 y 40 variables a la vez; una que nunca se había roto | exactamente las inyectadas; 40 degrada el mes | `test_calidad.py::MesDegradadoYRegimen::test_marca_exactamente_las_inyectadas` |
| una que siempre fue casi toda cero | no se marca | `test_calidad.py::Sinteticos::test_siempre_casi_toda_cero_no_se_marca`, `MesDegradadoYRegimen::test_casi_toda_cero_siempre_no_se_marca` |
| las de 201905 y 201910 en la historia real | marcadas | `test_calidad.py::Historia2019` |
| rota en M (M+1 y M+2 sanos) | M y las derivadas de M+1 con el valor tratado | `test_tratamiento.py::test_faltante_en_m_y_en_las_derivadas_de_m1_y_m2`, `test_ultimo_valor_rota_en_m` |
| rota en M−1 y en M | nunca toma un mes roto | `test_tratamiento.py::test_ultimo_valor_rota_en_m_menos_1_y_en_m` |
| rota tres meses seguidos | cambio de régimen: faltante | `test_tratamiento.py::test_tres_meses_seguidos_cambio_de_regimen`, `test_calidad.py::MesDegradadoYRegimen::test_tres_meses_seguidos_cambio_de_regimen` |
| toda la historia de un cliente con la variable rota | faltante | `test_tratamiento.py::test_toda_la_historia_del_cliente_rota` |
| cliente nuevo, que saltea un mes, que falta en M+1 y vuelve, que desaparece | variables para todos; clase esperada | `test_clientes.py` |
| mes sin bajas, con muy pocas | métricas definidas o vacías, sin romper | `test_clientes.py::test_mes_sin_bajas`, `test_mes_con_muy_pocas_bajas` |
| archivo que falta, vacío, de otro mes, repetidos, columnas de más/menos/en otro orden, no numérica | rechazo con mensaje; nada publicado; después pasa | `test_archivos_rechazados.py` |
| mes fuera de orden, disco sin la historia del mes anterior | rechazo | `test_operacion.py` |

## Valores calculados a mano (tratamiento de variables rotas)

Variable `x` sana: cliente 1 vale 10, 20, 30, 40, 50 y cliente 2 vale 11, 21, 31, 41, 51 en 201901–201905. Una variable rota
en un mes vale 0 para todos los clientes (la máscara es por mes). Lags por fila (k-ésima observación previa) y
delta = x − lag. Ventana de «último valor»: las dos observaciones previas, sin meses rotos.

**Rota en 201903, tratamiento faltante** (M = 201903, M+1 = 201904, M+2 = 201905):

| Cliente | x en M | x, lag1, delta1, lag2, delta2 en M+1 | x, lag1, delta1, lag2, delta2 en M+2 |
| --- | --- | --- | --- |
| 1 | NULL | 40, NULL, NULL, 20, 20 | 50, 40, 10, NULL, NULL |

**Rota en 201903, tratamiento último valor:**

| Cliente | x, lag1, delta1, lag2, delta2 en M | x, lag1, delta1, lag2, delta2 en M+1 | x, lag1, delta1, lag2, delta2 en M+2 |
| --- | --- | --- | --- |
| 1 | 20 (el de 201902), 20, 0, 10, 10 | 40, 20, 20, 20, 20 | 50, 40, 10, 20, 30 |
| 2 | 21, 21, 0, 11, 10 | — | — |

**Rota en 201903 y 201904 (M−1 y M), último valor:** cliente 2 = 11, 21, 21, 21, 51 (en 201904 toma 201902, no el mes
roto). **Rota en 201902, 201903 y 201904 (tres seguidos):** cliente 1 = 10, 10, 10, NULL, 50 (al tercero deja de
arrastrar). **Cliente 3 que aparece recién en 201903 con la variable rota en 201903 y 201904:** NULL, NULL.
Las pruebas de `test_tratamiento.py` comprueban exactamente estos valores.

## Pendientes

Matriz completa de fallas por etapa (6.2), prueba de punta a punta contra la línea de base (6.8), reemplazo de una
etapa por otra de mentira dentro de la corrida (6.10), control de tiempo (6.11) y prueba de humo del camino real (6.12).
