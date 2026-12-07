# Pipeline mensual con dos estrategias

Ramas `martin/integracion-estrategias`, `martin/ensayo-secuencia` (24-nov-2026) y `martin/target-consistente`
(25-nov-2026).
- **Código**: `pipeline_competencia02/mensual.py`, `preparar_ejecucion.py`, `catalogo.py`,
  `retrospectiva.py` (métricas con target a posteriori) y `correr_meses.py` (ensayo secuencial).
- **Target**: definición única en `evaluacion/target.py`, usada en entrenamiento, evaluación y
  retrospectiva.
- **Comparación de secuencias**: `scripts/comparar_secuencias.py`.
- **Verificadores**: `scripts/verificar_scores.py`, `scripts/verificar_salida.py` y
  `scripts/probar_reintentos.py`.
- **Diagnóstico de anomalías**: `scripts/analizar_columnas_en_cero.py`.

## Estrategias integradas

> **Vigente desde el 6-dic:** el catálogo predeterminado es `cf01_m25` (sección «Catálogo predeterminado `cf01_m25`»,
> abajo); la etiqueta de la clase vigente usa `cf01`. Lo que sigue en esta sección es la integración original (24-nov),
> con los catálogos de entonces.

Hay **dos catálogos** (`pipeline_competencia02/catalogo.py`, `CATALOGOS`). Cada carpeta de ejecución
copia uno (`preparar_ejecucion --catalogo`). Los dos tienen candidatos de 300 rondas, con
hiperparámetros fijos y **sin optimización**.

| Catálogo | Archivo | Modelos | Target | Corte binario · multiclase | Estado |
|---|---|---|---|---|---|
| `tc01` | `catalogo/estrategias_tc01.json` | TC01: E01 reentrenado (`PLAN_PRUEBAS.md` § 9 y § 10) | **versión 2** (`evaluacion/target.py`) | **4,475 %** · 2,8 % | **activo** |
| `e01` | `catalogo/estrategias.json` | E01 (`PLAN_PRUEBAS.md` § 5 y § 8) | versión 1 (sampling 03) | 2,9 % · 2,8 % | se conserva para comparar |

La tabla siguiente describe el catálogo `e01`, que es el del ensayo secuencial del 24-nov. En `tc01`
cambian los ids (`binario_tc01_300r`, `multiclase_p1_tc01_300r`), el target, la fracción del binario
y la fuente del corte (`resultados/tc01_target_corregido.json`). Los roles, los scores, las semillas
y la salida son los mismos.

| | Recomendación provisional | Alternativa |
|---|---|---|
| Id del catálogo | `binario_e01_300r` | `multiclase_p1_e01_300r` |
| Objetivo | binario, positivo = BAJA+1 ∪ BAJA+2 (baseline 208135) | multiclase CONTINUA / BAJA+1 / BAJA+2, BAJA+1 con peso 1 |
| **Qué es la probabilidad** | **P(BAJA+1 ∪ BAJA+2)**: probabilidad de que el cliente se vaya en uno o dos meses | **P(BAJA+2)**: columna 2 del multiclase |
| Semillas | 20261124 a 20261128, promedio de probabilidades | ídem |
| Corte | 2,9 % de los clientes del mes, ⌈0,029 · n⌉ | 2,8 %, ⌈0,028 · n⌉ |
| Fuente del corte | `resultados/e02_peso_baja1.json` → `resultados.binario.corte.fraccion` | `… .multiclase_p1.corte.fraccion` |
| Salida | **`output/churn_<yyyymm>.csv`** (oficial) | `diagnosticos/<yyyymm>/decisiones_<yyyymm>.csv` y el reporte |

Las dos probabilidades **no son comparables en escala**: miden cosas distintas. Cada una se compara
con su propio corte; entre estrategias se comparan conjuntos y rangos (coincidencia, Jaccard,
correlación de rangos).

**Catálogo.** `catalogo/estrategias.json` (versionado) registra, para cada uno de los 10 modelos:
- semilla, archivo y sha256 de la copia, y sha256 del original de E01;
- rondas y árboles;
- la fracción con su fuente;
- el significado del score;
- la definición de las features.

`catalogo/predictores.json` guarda los 760 predictores con su tipo y en orden. Las copias de los
modelos (41 MB) quedan fuera del repo, en la ruta `modelos` de `config.toml`. Llevan los nombres de las
features, que los originales de E01 no tenían; la línea `feature_names` se reemplaza en bytes y se
verifica que la copia prediga exactamente igual.

## Contrato de una ejecución

```
<carpeta>/input/<yyyymm>.csv            entrada (la copia el operador, o --copiar-desde)
<carpeta>/output/churn_<yyyymm>.csv     salida oficial: numero_de_cliente, probabilidad, enviar
<carpeta>/diagnosticos/<yyyymm>/        features, predicciones por semilla y ensamble, decisiones de las dos, reporte.json
<carpeta>/historia/                     201901 … mes anterior (inicial + meses completados)
<carpeta>/registro/reporte_acumulado.csv  una fila por mes completado (se regenera, no se edita)
<carpeta>/registro/ejecuciones.jsonl    todos los intentos, incluidos fallidos y rechazados
<carpeta>/registro/meses/<yyyymm>.json  estado del mes e intentos
```

**Etapas:**
1. Recepción.
2. Validación del esquema y de los valores (reglas de producción de `ejecutar_mes`).
3. Perfil de columnas.
4. Features del mes.
5. **Verificación de features**: nombres y orden iguales al catálogo y a los modelos; tipos iguales a
   los del entrenamiento; lags.
6. Inferencia de las 10 semillas.
7. Estrategias.
8. Escritura.
9. Publicación todo o nada: diagnóstico, historia y, al final, la salida oficial.
10. Estado `completado`.
11. Reporte acumulado regenerado.

**Lags.** Los modelos de E01 se entrenaron con **lags por fila**: la k-ésima observación previa del
cliente. El pipeline calcula exactamente esa definición, porque de lo contrario el score no sería el del
modelo. Por cada mes cuenta cuántos clientes tienen un lag por fila que no cae en el mes calendario
*t − k* (les falta un mes intermedio) y lo informa como incidente `lag_fila_distinto_calendario`. **No
cambia las features.** Pasar a lags por calendario es E05 y exige reentrenar.

**Reintentos y alineación:**
- Un mes completado se rechaza con código 4, sin tocar nada. Un mes con otro intento vivo también se
  rechaza.
- Si un intento falla antes de publicar, no queda nada publicado: el intento va a
  `diagnosticos/<mes>.fallido-<ejecución>/` y el mes se puede reintentar.
- Si el proceso muere después de publicar y antes de marcar el estado, el reintento reconcilia el mes:
  - si diagnóstico, historia y salida existen y sus sha256 coinciden con los registrados en
    `reporte.json`, lo marca completado **sin recalcular**;
  - si hay piezas sueltas o alteradas, las mueve a `diagnosticos/<mes>.cuarentena-<ejecución>/` y
    recalcula.
- El reporte acumulado se deriva de los meses completados: una fila por mes, reescrita entera. No
  puede duplicar meses ni quedar desalineado con la salida y la historia (`integridad_ok`).

**Octubre de 2019.** El pipeline mensual no lee ninguna etiqueta. `pruebas/test_mensual.py`
comprueba que los módulos nuevos no referencian archivos de target, y `evaluacion/particiones.py`
sigue bloqueando 201910 para los experimentos. Las features de octubre entran como historia, igual
que en el entrenamiento, pero nunca su clase.

## Supuestos

1. **Las dos estrategias son provisionales.** Son los candidatos de E01, sin optimizar. La
   recomendación es el binario porque E01 y E02 no cumplieron la regla para cambiar la referencia; no
   porque se haya demostrado mejor.
2. **El corte se aplica como fracción de los clientes de cada mes**, con la fracción elegida en
   201908–201909. Se asume que la prevalencia de 2020 es parecida; si no lo es, el corte no se adapta.
3. **La historia inicial es 201901–201912** (Parquet tipado de 2019, controlado contra la auditoría
   de filas). Para empezar en un mes de 2020 se agregan los meses previos desde los CSV de insumos, con
   la validación de producción.
4. **Reloj.** Con `--copiar-desde`, el tiempo arranca antes de copiar la entrada a `input/` y termina
   con el reporte acumulado regenerado. No incluye el arranque del intérprete y los imports (~10 s,
   la diferencia entre "pared" y "desde la entrada" en el ensayo). Sin `--copiar-desde`, arranca con
   el proceso y la entrada ya en `input/`. En el ensayo secuencial (`correr_meses`) el tiempo
   del mes es la **pared del proceso**, que sí incluye el arranque (5,5–15,7 s por mes).
5. **Probabilidad de la salida oficial = P(BAJA+1 ∪ BAJA+2), pendiente de confirmar su
   interpretación con la cátedra.** Si la consigna exige P(BAJA+2) en la
   columna `probabilidad`, la recomendación tendría que pasar al multiclase o cambiar la columna
   (pendiente de la transcripción de la consigna, F1).
6. **Métricas con target retrospectivas.** La etiqueta de un mes necesita la lista de clientes de los
   dos meses siguientes. Al publicar un mes, sus métricas son `pendiente`; cuando llegan esos meses, el
   reporte acumulado las completa (`retrospectiva.py`, regla abajo). Son **monitoreo**: no cambian
   modelos, features, cortes ni salidas, que se eligen sólo con 2019 (R1). La etiqueta se reconstruye
   con la presencia de cada cliente en los meses recibidos; no se lee ningún archivo de clase.

**Regla de target** (versión 2, `retrospectiva.py`), para un cliente presente en el mes *t*:

| Presencia en *t+1* | Presencia en *t+2* | Clase |
|---|---|---|
| sí o no | **sí** | CONTINUA (también si faltó en *t+1*: el cliente "vuelve") |
| sí | no | BAJA+2 |
| no | no | BAJA+1 |

- **Fuente.** Es la regla que reproduce **sin diferencias** las etiquetas oficiales de competencia 01:
  0 discrepancias en 983.061 filas en `experimento_sampling/03b_validar_target_competencia01.py`.
- **Caso del cliente que vuelve.** Presente en *t*, ausente en *t+1* y presente en *t+2*: el archivo
  oficial lo etiqueta CONTINUA en los 15 casos.
- **Patrón sin verificar.** Ausente en *t+1*, presente en *t+2* y ausente en *t+3* no aparece en esa
  verificación; se le aplica la misma regla.

**Corrección del 24-nov (versión 1 → 2).**
- **Error.** La versión 1 copiaba `experimento_sampling/03_construir_target.py`, que es idéntico a
  `entrenamiento/legado/03_construir_target.py` y al código docente en R (`shift` lead). Esa versión
  etiqueta BAJA+1 al cliente que vuelve.
- **Recálculo.** Se recalculó con las decisiones ya guardadas, sin volver a predecir. Lo publicado no
  cambió (sha256 verificados).
- **Clientes.** Cambian de clase **3 clientes**, de BAJA+1 a CONTINUA: 2 en 202001 y 1 en 202004.
  Ninguno había recibido envío.
- **Métricas.** Cambian **4 valores**: BAJA+1 y CONTINUA de 202001 (608 → 606 y 141.800 → 141.802) y
  de 202004 (399 → 398 y 147.908 → 147.909). Ganancias, aciertos, precisión, recall y AUC de BAJA+2,
  máximos ex post, BAJA+1 enviados y diferencias entre estrategias **no cambian**, porque BAJA+2 no
  cambia.
- **202005.** Deja de presentar 527 BAJA+1 y 315 / 290 enviados como definitivos (abajo).
- **Detalle.** `resultados/i03_correccion_target_retrospectivo.json`.

**La clase siempre depende de *t+2*.** También BAJA+1, porque un ausente en *t+1* puede volver.

| Estado | Meses recibidos | Qué se informa |
|---|---|---|
| `completa` | *t+1* y *t+2* | Clases **definitivas**; ganancia, aciertos y AUC de BAJA+2 por estrategia |
| `parcial` | sólo *t+1* | **Ninguna clase definitiva.** En columnas aparte (`provisional_ausentes_t1`, `*_provisional_ausentes_t1_enviados`): cuántos faltan en *t+1* y cuántos de ellos se enviaron. Son BAJA+1 *provisionales*, que pasan a CONTINUA si vuelven. Las columnas de clase y de métricas quedan `pendiente` |
| `pendiente` | ninguno | Nada |

- **Convención del archivo oficial.** El archivo oficial de competencia 01 etiquetó BAJA+1 en su
  anteúltimo mes sin esperar *t+2*. Acá no se adopta esa convención, para no presentar como
  definitiva una etiqueta que todavía puede cambiar.
- **Tamaño del efecto.** Los que vuelven son pocos: 3 de 1.744 ausentes en *t+1* en 202001–202004 y
  15 de unos 4.000 en competencia 01.
- **Importes.** La ganancia usa los de C01 (`GANANCIA.md`), porque los de C02 siguen sin fuente.

**Efecto en 2019, sin corregir.**
- **El target de 2019 usa la versión 1.** E01 y E02 se entrenaron y evaluaron con el target de 2019
  construido por `03`. Esa regla etiqueta BAJA+1 a clientes que, por la regla oficial, son CONTINUA.
- **Cuántas filas.** Contadas sólo con la presencia de clientes, sin leer etiquetas: **5 filas de
  entrenamiento** (201903: 1, 201905: 1, 201906: 3) y **12 de desarrollo** (201908). 201910 no se
  informa.
- **Qué cambia.** BAJA+2 no cambia, así que la ganancia y los cortes de desarrollo son los mismos. El
  target de entrenamiento cambia levemente: positivos del binario y clase BAJA+1 del multiclase.
- **Decisión.** No se reentrenó: queda pendiente (abajo).

## Ensayo de 202001

Resumen versionado: `resultados/i01_ensayo_202001.json`. Dos ensayos completos, cada uno en una
carpeta nueva: preparación con historia 201901–201912, y después
`mensual --mes 202001 --copiar-desde <insumo>`. Máquina de Martín: 8 hilos, 15,7 GB, Windows 11.

**Tiempo de punta a punta**, desde antes de copiar la entrada hasta la salida oficial y el reporte
acumulado regenerado:

| | Ensayo 1 (máquina con otra carga) | Ensayo 2 |
|---|---|---|
| **Total desde la entrada** | 267,7 s | **104,1 s** |
| Pared del proceso, incluye arranque e imports | 278 s | 107 s |
| Validación · perfil | 24,1 · 5,0 s | 6,7 · 1,4 s |
| Features · verificación | 42,2 · 0,1 s | 13,1 · 0,0 s |
| Carga de modelos | 1,2 s | 0,4 s |
| Inferencia binario (5 semillas) | 40,5 s | 16,8 s |
| Inferencia multiclase (5 semillas) | 132,1 s | 58,4 s |
| Lectura y conversión de features | 15,3 s | 5,3 s |
| Estrategias · escritura · publicación y reporte | 0,3 · 3,3 · 0,2 s | 0,1 · 0,9 · ~0,2 s |
| Pico de working set | 3,2 GB | 3,3 GB |
| Preparación de la carpeta (fuera del tiempo mensual) | 67 s | 22 s |

En el ensayo 1 todas las etapas fueron entre 2,5 y 3,7 veces más lentas: la máquina tenía otra carga.
El multiclase es el 56 % del tiempo del ensayo 2. Las dos mediciones quedan por debajo del límite
de 15 minutos (900 s). En la máquina del vivo falta medir (T12).

**Resultados del mes** (142.929 clientes, idénticos en los dos ensayos):

| | Recomendación (binario) | Alternativa (multiclase) |
|---|---|---|
| Score | P(BAJA+1 ∪ BAJA+2) | P(BAJA+2) |
| Envíos | 4.145 (2,9 %) | 4.003 (2,8 %) |
| Probabilidad mínima enviada | 0,0530 | 0,0254 |
| Mediana · p99 · máximo del score | 0,00061 · 0,154 · 0,984 | 0,00025 · 0,069 · 0,839 |
| Probabilidades exactamente 0 o 1 | 0 | 0 |

Coincidencia: 3.474 clientes en las dos, 671 solo en la recomendación y 529 solo en la alternativa.
Jaccard 0,743; correlación de rangos de los scores 0,957.

Incidentes (todos `advertir`, estado de calidad `sin_alertas`):
- `clientes_sin_historia`: 4.165;
- `lag_fila_distinto_calendario`: **14 clientes** con un lag por fila que no es el mes calendario (7 en
  lag1, 13 en lag2);
- `estrategia_provisional`: las dos.

Métricas con target: **pendientes** en ese ensayo; la etiqueta de 202001 necesita las listas de
202002 y 202003. Se completaron en el ensayo secuencial (abajo).

**Verificaciones:**

| Verificación | Resultado |
|---|---|
| Cobertura de la historia inicial (201901–201912, consecutiva, filas = auditoría, mismo esquema) | OK |
| Features: nombres y orden iguales al catálogo y a los 10 modelos; tipos iguales a los del entrenamiento | OK |
| `scripts/verificar_scores.py`: los **modelos originales de E01** (sha256 verificado), aplicados a las features del pipeline | 10 de 10 semillas **idénticas bit a bit**; ensambles, probabilidades de `decisiones` y de `churn`, y decisiones de las dos estrategias idénticos |
| `scripts/verificar_salida.py` (independiente) sobre `output/churn_202001.csv`, en los dos ensayos | OK: cabecera exacta, 142.929 clientes sin duplicados = entrada, probabilidades en [0,1], 4.145 envíos de mayor probabilidad |
| Reproducibilidad entre ensayos | `churn_202001.csv` y `decisiones_202001.csv` idénticos byte a byte |
| `scripts/probar_reintentos.py`, en una carpeta nueva | OK en los 4 pasos (abajo) |

**Prueba de reintentos** (`ejecuciones/entornos/reintentos_202001_20261124T181502/prueba_reintentos.json`):

| Paso | Código | Tiempo | Qué se comprobó |
|---|---|---|---|
| 1. Falla inyectada durante la publicación | 2 | 104 s | Nada publicado (salida, historia, diagnóstico), estado `fallido`, sin candado, reporte acumulado vacío, intento conservado en `diagnosticos/202001.fallido-…`, `tmp/` vacío |
| 2. El proceso muere después de publicar | 3 | 109 s | Todo publicado, estado `en_curso` y candado huérfano: el caso que hay que reconciliar |
| 3. Reintento | 0 | 3,5 s | Reconcilia: hashes íntegros, `completado` **sin recalcular** (mismos archivos), una fila en el reporte con `integridad_ok`, intentos `fallido, fallido, completado` |
| 4. Reintento del mes completado | 4 | 2,9 s | Rechazado; ningún archivo publicado ni el reporte cambian; el intento queda en `ejecuciones.jsonl` |

**Cuestiones detectadas y corregidas durante el ensayo:**
- `verificar_scores.py` leía los CSV con el parser por defecto de pandas, que puede diferir en 1 ulp
  (1,1e-16) del valor escrito. El CSV es exacto: con `float_precision="round_trip"` coinciden los
  142.929 valores.
- `ejecutar_mes.adquirir`, ante un candado huérfano, marcaba el mes como fallido, pero dejaba el
  último intento como `en_curso`. Ahora el intento también queda `fallido`.

## Ensayo secuencial 202001–202006

Resúmenes versionados: `resultados/i02_secuencia_202001_202006.json` (secuencia, reintento y
retrospectiva) y `resultados/i02_columnas_en_cero_202006.json` (anomalía de 202006). Carpeta:
`ejecuciones/entornos/secuencia_202001_202006_20261124T200817` (no versionada).

```powershell
python -m pipeline_competencia02.correr_meses --nueva <nombre> --desde 202001 --hasta 202006 `
    --reintento-en 202003 --resumen resultados/i02_secuencia_202001_202006.json
```

- **Un archivo por vez.** Cada mes es un proceso `mensual --copiar-desde`. La historia empieza en
  201901–201912 y sólo crece con los meses recibidos y completados.
- **Modelos, features y cortes fijos** durante todo el ensayo: el catálogo de E01, con el mismo
  sha256 en los seis meses.
- **Reloj del mes.** Es la pared del proceso: desde antes de lanzarlo hasta que termina. Incluye el
  arranque del intérprete y los imports, la copia a `input/`, la salida oficial y el reporte
  acumulado regenerado. La verificación del sha256 del insumo queda fuera del reloj.
- **Preparación previa del entorno**, medida aparte: **42,4 s** de pared (38,0 s internos). Incluye
  la copia y verificación de los 10 modelos y del catálogo, y la historia 201901–201912 desde el
  Parquet de 2019, contrastada con la auditoría de filas y con la cobertura validada.

### Resultados por mes

| Mes | Tiempo total | Clientes | Envíos recomendación | Envíos alternativa | Jaccard entre estrategias | Anomalías | Métricas con target |
|---|---|---|---|---|---|---|---|
| 202001 | 183,6 s | 142.929 | 4.145 | 4.003 | 0,743 | 4.165 sin historia · 14 con lag ≠ calendario | **completa**: G 267,7 M / 259,5 M · AUC 0,938 / 0,936 |
| 202002 | 173,7 s | 146.184 | 4.240 | 4.094 | 0,721 | **6 columnas en cero** (descuentos de tarjetas y cajeros) · 3.849 · 21 | **completa**: G 26,4 M / 26,0 M · AUC 0,950 / 0,948 |
| 202003 | 171,7 s (167,3 + 4,4; reintento) | 148.313 | 4.302 | 4.153 | 0,727 | 2.643 · 24 | **completa**: G 163,3 M / 156,4 M · AUC 0,942 / 0,941 |
| 202004 | 190,9 s | 148.831 | 4.317 | 4.168 | 0,739 | 727 · 14 | **completa**: G 184,9 M / 173,6 M · AUC 0,929 / 0,928 |
| 202005 | 193,9 s | 150.267 | 4.358 | 4.208 | 0,724 | 1.826 · 13 | **parcial, sin clases definitivas**: 527 ausentes en 202006 (BAJA+1 provisional), enviados 315 / 290. Falta 202007 |
| 202006 | 174,3 s | 152.712 | 4.429 | 4.276 | **0,460** | **47 columnas en cero** · 2.957 · 24 | **pendiente**: faltan 202007 y 202008 |

- G = ganancia recomendación / alternativa, en pesos, con los importes de C01.
- **Anomalías**: clientes sin historia · clientes con lag por fila distinto del calendario.
- **Advertencias**: todas las de la tabla son `advertir`; ningún mes se rechazó. El estado de calidad
  es `con_alertas` en 202002 y 202006 (columnas en cero) y `sin_alertas` en el resto. No hubo
  columnas 100 % nulas, constantes ni con cambios de tasa de nulos.

**Tiempos.** Todos los meses tardaron entre 172 y 194 s, menos de 900 s. El arranque y cierre del
proceso, fuera del reloj interno, sumó entre 5,5 y 15,7 s. La etapa más larga es la inferencia
multiclase, con 85–96 s. 202001 tardó 178 s en este ensayo y 104 s en el ensayo limpio de la
integración, con la misma salida byte a byte. La diferencia de tiempo viene de la carga de la
máquina y no del pipeline. El pico de working set fue de 3,1–3,4 GB. Con la historia, el tiempo
crece poco: de 12 a 17 meses de historia, el cálculo de features pasó de 19 a 24–29 s.

**Métricas retrospectivas** (sólo monitoreo, R1; regla versión 2):

| Mes | BAJA+2 | BAJA+1 | Recomendación: aciertos / ganancia / máximo ex post (envíos) | Alternativa: aciertos / ganancia / máximo ex post (envíos) |
|---|---|---|---|---|
| 202001 | 521 | 606 | 347 / 267,7 M / 274,0 M (3.278) | 336 / 259,5 M / 260,2 M (3.699) |
| 202002 | 213 | 524 | 130 / 26,4 M / 55,1 M (996) | 126 / 26,0 M / 52,3 M (1.060) |
| 202003 | 398 | 213 | 256 / 163,3 M / 169,9 M (3.743) | 246 / 156,4 M / 162,5 M (3.570) |
| 202004 | 524 | 398 | 276 / 184,9 M / 188,3 M (4.553) | 262 / 173,6 M / 184,4 M (4.575) |

- **Las dos estrategias.** La recomendación supera a la alternativa en los cuatro meses completos:
  por +8,2, +0,4, +6,9 y +11,3 M. Es un registro, no un criterio para cambiar la recomendación
  (R1).
- **202002 tuvo muy pocas BAJA+2** (213). El corte por fracción (2,9 %) envió unas cuatro veces más
  que el máximo ex post y la ganancia quedó en menos de la mitad de ese máximo. Es el riesgo del
  supuesto 2: el corte no se adapta a la prevalencia del mes. El máximo ex post usa la etiqueta y sólo
  sirve de referencia.
- **Clientes que vuelven.** Los ausentes en *t+1* que vuelven en *t+2* son 2 en 202001, 0 en 202002 y
  202003, y 1 en 202004. Son CONTINUA (regla versión 2).

### Verificaciones

| Verificación | Resultado |
|---|---|
| Chequeos de `correr_meses` en cada mes: estado, integridad sha256, salida oficial (cabecera, clientes = entrada, probabilidades en [0,1], igual a la recomendación), decisiones de las dos estrategias (envíos = techo(f·n), prefijo del orden con desempate), historia = inicial + completados sin huecos, lecturas sólo de la entrada, la historia anterior completa y los modelos, reporte con una fila por mes completado, retrospectiva según los meses recibidos | **OK los 6 meses** |
| `scripts/verificar_scores.py` (modelos **originales** de E01) en los 6 meses | OK: 10/10 semillas, ensambles, decisiones y salida oficial idénticos bit a bit |
| `scripts/verificar_salida.py` (independiente) en los 6 meses | OK |
| Reproducibilidad: `churn_202001.csv` contra el ensayo de la integración | Idéntico byte a byte |
| Reporte acumulado final | 6 filas (202001–202006), `integridad_ok` en todas; 202003 marcada `recuperado`; `tmp/` vacío |

**Reintento provocado en 202003** (`--reintento-en 202003`):

| Paso | Código | Tiempo | Qué se comprobó |
|---|---|---|---|
| a. El proceso muere después de publicar (`tras_publicacion`) | 3 | 167,3 s | Salida, historia y diagnóstico publicados; estado `en_curso`; candado huérfano; el reporte sigue con 202001–202002 |
| b. Se intenta 202004 | 4 | 3,2 s | Rechazado: "meses previos procesados sin estado completado: [202003]". Ningún archivo publicado ni del registro cambia |
| c. Reintento de 202003 | 0 | 4,4 s | Reconciliado con hashes íntegros, `completado` **sin recalcular** (features y publicados intactos); intentos `fallido, completado`. La retrospectiva de 202001 pasa a `completa` |
| d. Se repite 202003 | 4 | 2,8 s | Rechazado sin cambios |

El paso b es una regla nueva de `mensual.py`. Sin ella, 202004 se habría aceptado: la historia de
202003 ya estaba publicada aunque el mes no figuraba completado, y el reporte habría quedado sin
la fila de 202003. El intento que muere no llega a escribir en `ejecuciones.jsonl`, por eso el
archivo tiene 8 líneas y no 9. Ese intento queda como `fallido` en `registro/meses/202003.json`.

### 202006: 47 columnas con todos los observados en 0

Diagnóstico fuera del pipeline: `scripts/analizar_columnas_en_cero.py`. No cambia lo publicado y no
usa etiquetas.

- **Precedente en la historia**:
  - 33 de las 47 columnas **nunca** habían llegado todas en cero en 201901–202005;
  - de las 14 restantes, 7 lo hicieron en 201905 y 201910 (márgenes, comisiones y rentabilidad), 1
    sólo en 201910 (`chomebanking_transacciones`) y 6 en 201910 y 202002. Esas 6 son las de descuentos,
    las mismas columnas en cero de 202002.

  En 202005, la mediana de la fracción de observados distintos de 0 en las 47 columnas era 0,33.
  Algunas, como `mrentabilidad` o `mcomisiones`, tenían más del 96 % de los observados distintos
  de 0.
- **Peso en los modelos.** Las variables crudas y sus deltas, que son las que afecta el 0 del mes,
  explican el 16 % de la importancia por ganancia del binario y el 17 % del multiclase. Los lags de
  esas columnas vienen de meses sanos: 6–7 %.
- **Efecto en lo publicado (A).**
  - **Scores**: los de las dos estrategias se corren hacia arriba. La mediana del binario pasa de
    0,00078 en 202005 a 0,0076, unas 10 veces más, y la del multiclase de 0,00030 a 0,0021.
  - **Envíos**: la cantidad no cambia, porque el corte es una fracción de los clientes. Sí cambia la
    probabilidad mínima enviada, que sube de 0,065 a **0,174** en el binario y de 0,032 a 0,054 en el
    multiclase. A esos clientes los separa menos el riesgo y más el "cero" del mes.
  - **Coincidencia entre estrategias**: baja de 0,72–0,74 a **0,46**.
  - **Coincidencia entre semillas**: la de cada semilla sola con el ensamble baja de 0,75–0,80 en los
    meses normales a 0,56–0,59.
- **Contrafácticos** sobre las features publicadas, con los mismos modelos y cortes. Ninguno es un
  tratamiento adoptado:

| Variante | Binario: mediana · mínima enviada · Jaccard con A | Multiclase: mediana · mínima enviada · Jaccard con A | Jaccard entre estrategias |
|---|---|---|---|
| A publicado (ceros) | 0,0076 · 0,174 · — | 0,0021 · 0,054 · — | 0,460 |
| N como faltantes | 0,0153 · 0,199 · 0,64 | 0,0058 · 0,080 · 0,56 | 0,424 |
| L último valor | 0,0011 · 0,067 · 0,32 | 0,0004 · 0,027 · 0,48 | **0,699** |

**Lectura.**
- **Con el último valor (L)**, la distribución de scores, la probabilidad mínima enviada y la
  coincidencia entre estrategias vuelven a niveles de 202001–202005.
- **Pasarlas a faltantes (N) no corrige el corrimiento.** Los modelos no vieron esas columnas
  vacías en entrenamiento.
- **El tratamiento cambia mucho la selección.** Con L, el binario enviaría a otros 2.266 de sus
  4.429 clientes.
- **Ganancia sin medir.** No se sabe cuál variante gana más: en 202006 hace falta 202007 y 202008.
- **Decisión.** E06 (`PLAN_PRUEBAS.md` § 19–20) inyectó el patrón en 2019 con `ce02_b20m10` fijo.
  Ni N ni L cumplieron el criterio fijado de antemano, así que el pipeline sigue advirtiendo y no trata.
  - L recupera 30–40 M en el mes corrupto.
  - Pierde 3,3 M y 6,6 M en la propagación y con tres meses seguidos.
  - La ganancia de 202006 sigue pendiente.
  - **Posterior (rama `esqueleto-del-pipeline`, integrada el 30-nov):** C02 (`PLAN_PRUEBAS.md` § 23–24), con
    modelos reentrenados con cada tratamiento y otro criterio, eligió último valor; el catálogo `cf01`, entrenado con
    él, es el predeterminado para las carpetas nuevas y trata las variables rotas antes de lags y deltas.

## Target consistente (TC01) y secuencia con el catálogo `tc01`

Rama `martin/target-consistente`, 24/25-nov. Protocolo y resultados de 2019 en `PLAN_PRUEBAS.md` § 9
y § 10.

**1. Definición única del target.**
- **Dónde vive.** `evaluacion/target.py` tiene la regla versión 2 con dos implementaciones, SQL y
  numpy, contrastadas entre sí. La usan:
  - `experimentos/tc01_target_2019.py`, que regenera el target de 2019;
  - `experimentos/tc01_target_corregido.py`, que entrena y evalúa;
  - `pipeline_competencia02/retrospectiva.py`, que calcula las métricas retrospectivas.
- **Versiones anteriores.** El target versión 1 (`competencia_02_2019_target.parquet`) y E01/E02 se
  conservan sin cambios. `experimentos/e01_binario_vs_multiclase.cargar` recibe la ruta del target y
  sigue usando la versión 1 por defecto, para que E01 y E02 se puedan reproducir.
- **Repo de sampling.** El repo grupal no se modificó; su actualización se coordina aparte.

**2. Target de 2019 regenerado por presencia.** Archivo `RUTAS.target_2019_v2`, con procedencia en
`.json` al lado y en `resultados/tc01_target_2019_v2.json`. Sólo se generaron 201903–201906 y
201908–201909; octubre no se etiquetó.

| Mes | BAJA+1 → CONTINUA | BAJA+2 | Otros cambios |
|---|---|---|---|
| 201903 | 1 | igual | 0 |
| 201904 | 0 | igual | 0 |
| 201905 | 1 | igual | 0 |
| 201906 | 3 | igual | 0 |
| 201908 | 12 | igual | 0 |
| 201909 | 0 | igual | 0 |

Las comprobaciones dieron verdadero:
- SQL igual a numpy;
- mismas claves que las features y ninguna clase nula;
- BAJA+2 idéntico fila a fila;
- el único cambio es BAJA+1 → CONTINUA;
- los cambios coinciden con los clientes que vuelven, contados aparte.

**3. Modelos corregidos y comparación en 2019** (detalle en `PLAN_PRUEBAS.md` § 10):
- **Reproducción de E01.** Los modelos de E01 se reprodujeron bit a bit y sus cifras no dependen de la
  versión del target.
- **Scores.** Los del ensamble corregido correlacionan 0,995–0,997 con los anteriores (rangos
  0,983–0,988). Con la misma cantidad de envíos coinciden el 88–89 % de los clientes. Cambiar el
  target mueve el ranking menos que cambiar de semilla: 0,75–0,79 contra 0,67–0,71.
- **Ganancia del ensamble en el corte de cada uno**, corregido − anterior:
  - binario: −2,1 M en agosto y +3,8 M en septiembre;
  - multiclase: 0,0 y +3,3 M.

  Ninguna alerta del protocolo. La regla de E02 no adopta el multiclase, así que **el binario sigue
  como recomendación**.
- **El corte del binario cambia de 2,9 % a 4,475 %**, con el mismo procedimiento minimax. CE01
  (`PLAN_PRUEBAS.md` § 12) precisó que:
  - el reentrenamiento corrió los máximos de la curva del ensamble a 4,27 % y 4,42 %;
  - hay dos zonas casi equivalentes, cerca de 2,2 % y de 3,7 % a 4,65 %;
  - el 2,9 % cae en el valle entre ambas.

  El multiclase queda en 2,8 %. Según el protocolo, el catálogo `tc01` usa 4,475 %.

**4. Secuencia 202001–202006 con `tc01`**
- **Carpeta:** `ejecuciones/entornos/secuencia_tc01_202001_202006_20261125T082349`.
- **Resultados versionados:** `resultados/i04_secuencia_tc01_202001_202006.json`; comparación con
  la secuencia anterior en `resultados/i05_comparacion_secuencias_e01_tc01.json`.
- **Corridas anteriores:** se conservan sin cambios.
- **Preparación:** 68,9 s, fuera del tiempo mensual.

| Mes | Tiempo total | Clientes | Envíos recomendación / alternativa | Jaccard entre estrategias | Anomalías | Métricas con target (regla v2) |
|---|---|---|---|---|---|---|
| 202001 | 161,1 s | 142.929 | 6.397 / 4.003 | 0,609 | 4.165 sin historia · 14 lag ≠ calendario | completa: G 233,3 M / 256,2 M · AUC 0,937 / 0,936 |
| 202002 | 135,3 s | 146.184 | 6.542 / 4.094 | 0,609 | 6 columnas en cero · 3.849 · 21 | completa: G **−11,6 M** / 29,3 M · AUC 0,950 / 0,947 |
| 202003 | 261,7 s (258,0 + 3,7; reintento) | 148.313 | 6.638 / 4.153 | 0,609 | 2.643 · 24 | completa: G 131,0 M / 153,1 M · AUC 0,943 / 0,940 |
| 202004 | 170,5 s | 148.831 | 6.661 / 4.168 | 0,602 | 727 · 14 | completa: G 177,6 M / 180,2 M · AUC 0,928 / 0,928 |
| 202005 | 181,8 s | 150.267 | 6.725 / 4.208 | 0,602 | 1.826 · 13 | parcial, sin clases definitivas: 527 ausentes en 202006; enviados 365 / 296 |
| 202006 | 143,2 s | 152.712 | 6.834 / 4.276 | **0,420** | **47 columnas en cero** · 2.957 · 24 | pendiente: faltan 202007 y 202008 |

- **Tiempos.** Entre 135 y 182 s por mes, y 262 s en 202003, que suma el intento que muere tras
  publicar y la recuperación. Incluyen el arranque del proceso (4,5–8,5 s). El pico de working set fue
  de 3,3–3,4 GB.
- **Chequeos de `correr_meses`.** Todos OK en los seis meses: salida oficial, las dos estrategias,
  historia inicial más los meses completados, lecturas, reporte acumulado y retrospectiva.
- **Reintento en 202003.**
  1. El proceso muere tras publicar (código 3).
  2. 202004 se rechaza sin cambios (código 4).
  3. El reintento recupera el mes sin recalcularlo (código 0, 3,7 s).
  4. Repetir 202003 se rechaza sin cambios (código 4).
- **Verificadores independientes:** OK en los seis meses.
  - `verificar_scores.py`: las 10 semillas de los modelos **originales** de TC01, con sha256
    verificado, el ensamble, las decisiones y la salida oficial coinciden bit a bit.
  - `verificar_salida.py`: OK.

**Comparación con la secuencia anterior** (`e01`). La retrospectiva de las dos usa la regla versión 2.

| Mes | Recomendación: envíos e01 → tc01 · Jaccard · correlación de rangos | Alternativa: Jaccard · correlación de rangos | Ganancia recomendación e01 → tc01 | Ganancia alternativa e01 → tc01 |
|---|---|---|---|---|
| 202001 | 4.145 → 6.397 · 0,646 · 0,982 | 0,892 · 0,986 | 267,7 → 233,3 M | 259,5 → 256,2 M |
| 202002 | 4.240 → 6.542 · 0,646 · 0,982 | 0,882 · 0,986 | 26,4 → −11,6 M | 26,0 → 29,3 M |
| 202003 | 4.302 → 6.638 · 0,646 · 0,983 | 0,890 · 0,987 | 163,3 → 131,0 M | 156,4 → 153,1 M |
| 202004 | 4.317 → 6.661 · 0,647 · 0,981 | 0,885 · 0,986 | 184,9 → 177,6 M | 173,6 → 180,2 M |
| 202005 | 4.358 → 6.725 · 0,646 · 0,983 | 0,880 · 0,988 | parcial | parcial |
| 202006 | 4.429 → 6.834 · 0,610 · 0,974 | 0,746 · 0,982 | pendiente | pendiente |

**Corte contra target.** Es un diagnóstico retrospectivo que no se usa para decidir (R1). Mide la
ganancia del score corregido con la misma cantidad de envíos que el anterior, con las decisiones
guardadas:

| Mes | Binario e01, k anterior | Binario tc01, mismo k | Binario tc01, k propio (4,475 %) |
|---|---|---|---|
| 202001 | 267,7 M | 262,2 M | 233,3 M |
| 202002 | 26,4 M | 25,3 M | −11,6 M |
| 202003 | 163,3 M | 165,5 M | 131,0 M |
| 202004 | 184,9 M | 180,5 M | 177,6 M |

- **Efecto del target.** Con la misma *k* es chico y de signo mixto: entre −5,5 y +2,2 M en el binario
  y entre −3,3 y +6,6 M en el multiclase.
- **Efecto del corte.** Casi toda la caída del binario viene de pasar a 4,475 %. Con el mismo score
  corregido, el corte nuevo pierde entre 2,9 y 36,9 M por mes contra la *k* anterior. Contra `e01`
  completo, la pérdida es de 7,3 a 38,0 M. En 202002, con pocas BAJA+2, la ganancia queda negativa.
- **Ex post.** El máximo ex post de 2020 está entre 1.023 y 5.282 envíos, según el mes y la
  estrategia, y 4,475 % manda entre 6.397 y 6.834.
- **Qué se hace con esto.** Por R1 no cambia el corte, que se elige con 2019. Sí motivó revisar la
  estabilidad del corte con 2019 (CE01, abajo).

### BAJA+3: una etiqueta aparte, solo para entrenar (`peso-de-baja3`)

- **Regla.** Un cliente del mes t es BAJA+3 si está en t+1 y en t+2 y falta en t+3. En el target versión 2 es
  CONTINUA (está en t+2), y es BAJA+2 de t+1. El que falta en t+1, vuelve en t+2 y falta en t+3 no es BAJA+3: sigue
  siendo CONTINUA, como en la definición del grupo «targets». Necesita t+1, t+2 y t+3.
- **Solo para entrenar.** No es una cuarta clase ni una versión 3 del target: `VERSION`, `REGLA`, `etiquetar` y
  `sql_etiquetas` no cambian. La evaluación, la ganancia, los cortes, la corrida mensual y la retrospectiva siguen
  viendo a esos clientes como CONTINUA. Solo la fábrica la usa, y solo si el catálogo declara `baja3`
  (`docs/fabrica.md` § Peso por clase).
- **Código.** `evaluacion/target.py`: `etiquetar_b3` (numpy) y `sql_etiquetas_b3` (DuckDB), dos implementaciones que se
  contrastan, y `REGLA_B3`.
- **Meses: solo 201903–201905** (`evaluacion/particiones.MESES_BAJA3`; `comprobar_meses_baja3` rechaza cualquier otro
  y nombra el mes que necesitaría). La etiqueta de M necesita M+3, que no puede pasar del horizonte que ya alcanza la
  clase del último mes de train (201906 + 2 = 201908). La de 201906 necesitaría 201909, y esos clientes son los
  BAJA+1 de 201908, el mes de validación: el modelo aprendería mirando su futuro.
- **Cómo se rehace.** `python -m experimentos.tc03_target_b3` desde la historia de 2019 (`RUTAS.historico_2019`) y el
  target versión 2 (`RUTAS.target_2019_v2`). Escribe `RUTAS.target_2019_b3` (variable `DMEYF_TARGET_2019_B3`;
  `numero_de_cliente`, `foto_mes`, `baja3` para todas las filas de 201903–201905) solo si pasan cuatro comprobaciones:
  SQL igual a numpy; mismas claves que el target versión 2; toda BAJA+3 es CONTINUA; y cada BAJA+3 de t es BAJA+2 de
  t+1, y al revés. Con `--actualizar-resumen` reescribe `resultados/tc03_target_b3.json` (sha256 y conteos), que es
  la huella que copia el catálogo.
- **Clase de 201907 (pliegues, `docs/PLAN_PRUEBAS.md` § 35).** `python -m experimentos.tc04_target_201907` escribe
  `RUTAS.target_2019_jul` (variable `DMEYF_TARGET_2019_JUL`) con la regla versión 2, desde la presencia en 201908 y
  201909, si SQL y numpy coinciden y las claves son las de la historia. Va aparte para no cambiar el target versión 2,
  cuyo sha256 está en los catálogos; `particiones.rutas_target` suma ese archivo solo cuando se pide 201907.

| Mes | Filas | BAJA+3 | BAJA+1 y BAJA+2 | BAJA+3 por cada positiva |
|---|---|---|---|---|
| 201903 | 125.622 | 573 | 1.473 | 0,39 |
| 201904 | 126.116 | 656 | 1.351 | 0,49 |
| 201905 | 126.763 | 585 | 1.233 | 0,47 |

## Reajuste mensual (catálogo `cf01_rj`, cambio `reajuste-mensual`)

Una alternativa que se reentrena dentro de la corrida (consigna F1): el binario de `cf01` con la receta fija del
catálogo (`docs/fabrica.md` § Receta de reajuste). **No cambia la salida**: la recomendada sigue siendo el binario
estático. Que pase a recomendada es otro cambio; la evidencia de 2019 es la medición A01 (`PLAN_PRUEBAS.md`).

**La etapa.** `reajuste` va entre `verificar_features` e `inferencia` (`etapas/reajuste.py`). Con un catálogo sin
reajuste no lee ni escribe nada. Con `cf01_rj`:

1. Si `modelos_reajuste/<M>/reajuste.json` ya existe (un intento anterior del mes), usa ese resultado, disponible o
   no, y no entrena. Solo vale si es del mismo catálogo y del mismo archivo de entrada; si no, la estrategia queda no
   disponible (tampoco se rehace).
2. Si no, lanza `python -m pipeline_competencia02.reajuste entrenar --ejecucion <carpeta> --mes M --actual <mes
   tipado> --limite <hora> --entrada-sha256 <huella>` como proceso hijo. El plazo son segundos **desde el inicio del
   comando** (`plazo_s` de la receta, o `DMEYF_REAJUSTE_PLAZO_S`; 0 = no intentar; siempre menor que 900), acotado:
   `plazo efectivo = min(plazo, 900 − T_después − 120)`, con T_después = lo que tardó la corrida desde el fin del
   reajuste hasta el final en los meses ya completados de la carpeta (el mayor; 100 s si todavía no hay ninguno;
   `reajuste.plazo_efectivo`). No se lanza si lo que queda es menos que lo fijo más una semilla (`receta.tiempo`), ni
   si sigue vivo el hijo de un intento anterior (una carpeta `.tmp-<M>-<pid>` de un proceso de reajuste vivo).
   El hijo recibe la hora límite y, **entre semilla y semilla**, comprueba que no pasó y que su padre sigue vivo; si
   no, borra lo suyo y sale (códigos 4 y 5). Si no cortó solo, la etapa lo mata 10 s después de la hora
   (`subprocess.run(timeout=…)`). `--limite` y `--entrada-sha256` son control y procedencia, no receta.
3. El hijo (`reajuste.py`) comprueba su candado, arma la matriz y entrena una semilla tras otra en
   `modelos_reajuste/.tmp-<M>-<pid>/`. Solo cuando terminaron todas escribe `reajuste.json` y renombra la carpeta a
   `modelos_reajuste/<M>/`: **todo o nada**.
4. Si venció el plazo (el hijo muere), falló o salió con un motivo, la etapa borra lo que quedó a medias, deja
   `reajuste.json` con `disponible: false` y el motivo, registra el incidente `reajuste_no_disponible` (acción
   «advertir», tipo informativo: no cambia el estado de calidad; política versión 9) y **la corrida sigue**. La etapa
   nunca corta la corrida por el reajuste: hasta un error propio queda como «no disponible».

**El candado del hijo.** No acepta hiperparámetros, rondas, semillas, meses ni corte por línea de comandos: todo sale
del catálogo de la carpeta y de M. Se niega a entrenar si el sha256 del catálogo no es el de `entorno.json`, si la
ventana tiene un mes posterior a M−2 o no es la que da `ventana(M, receta)`, si falta `features/<mes>.parquet` de un
mes de la ventana (no las recalcula: el motivo nombra el mes), si a un mes le falta t+1 o t+2, o si las variables
guardadas no tienen las filas de la historia. El candado de la fábrica (201912) no cambia.

**Ventana.** `ventana(M)` = de 201903 a M−2 mientras son cinco meses o menos; después, M−6…M−2. Para 201908 es
201903–201906 (la del pliegue que valida 201908); para 202003, 201909–202001.

**Variables.** No se recalculan dentro del plazo. `preparar_ejecucion` guarda `features/<mes>.parquet` de los seis
meses anteriores al primero a procesar (`reajuste.guardar_variables`, por el camino de la fábrica:
`features.crear_src` y `sql_mes`), y la etapa `features` de cada corrida deja ahí una copia de las del mes. Las de un
mes solo miran hacia atrás, así que guardadas y recalculadas con historia posterior son iguales (probado con datos
sintéticos, incluida una variable rota tratada con `ultimo_valor`). Solo se guardan si el catálogo trae reajuste.

**Etiqueta.** La regla única (`evaluacion/target.sql_etiquetas`) con la presencia en `historia/` y en el archivo del
mes que se procesa: positivo = BAJA+1 o BAJA+2 = el cliente de t no está en t+2. La clase de M−2 madura con el archivo
de M, por eso la ventana termina ahí. No se lee ningún archivo de clase.

**Modelos.** Las mismas funciones que la fábrica (`entrenamiento.fabrica.matriz`, `dataset_binado`, `parametros`):
con las mismas filas, la misma etiqueta y la misma receta dan el mismo modelo. Probado con datos sintéticos y, en la
VM (4-dic, tarea 8.1, `resultados/reajuste_equivalencia.json`), contra el pliegue de 201909 de `cf01`: **las siete
semillas con el mismo sha256**, diferencia de puntaje 0,0 (636.724 filas, 430,1 s, pico de 6.376 MB). Entre máquinas
no se exige la misma huella.

**En el diagnóstico del mes** (`reporte.json`):

- `reajuste`: `{estrategia, disponible, origen (entrenado | guardado), ventana, semillas, filas, positivos, segundos}`
  o `{…, disponible: false, motivo}`; `tiempos.reajuste_s` es lo que tardó la etapa.
- disponible: la estrategia figura en `estrategias` como cualquier otra, con `tipo: "reajuste"` y su bloque `reajuste`;
  tiene columnas en `decisiones_<mes>.csv` y en `predicciones_<mes>.parquet`, coincidencia con la recomendada
  (`coincidencias_extra`), fila en `h_estrategia_mes` y retrospectiva.
- no disponible: no está en `estrategias`; figura en `estrategias_no_disponibles` con `disponible: false` y el
  motivo, sin puntajes, envíos, coincidencia, fila en `h_estrategia_mes` ni retrospectiva. El reporte acumulado deja
  sus columnas vacías ese mes (no cero) y agrega `no_disponibles`.
- `reajuste.origen`: `entrenado`, `guardado` (un reintento), `fallido` (se lanzó y no terminó bien) o
  `no_intentado` (plazo en 0 o vencido, no alcanzaba, otro entrenamiento vivo). `reajuste.plazo`: el declarado, lo
  medido de las etapas siguientes y el plazo que se aplicó.
- Si los modelos del mes cargan pero después no verifican o no puntúan bien (error al predecir, puntajes no finitos o
  fuera de [0, 1]), la inferencia saca esa estrategia antes de escribir nada, la deja no disponible con el aviso y
  marca `reajuste.json` como fallido (`fallo_despues_de_entrenar`): un reintento no vuelve a usar esos modelos.
- El motivo que se publica es un texto corto armado por el código (sin rutas ni datos); el final de la salida del hijo
  queda en `modelos_reajuste/<M>/reajuste.json` (`detalle`) y en `registro/log_<ejecución>_reajuste.txt`.

**Tiempo y memoria (medidos el 4-dic en una `n2-highmem-8`; `docs/tiempos.md` § Reajuste mensual: tiempo y memoria
medidos).** Con 7 semillas y plazo de 680 s el mes tarda 564 a 610 s en el ensayo 202001–202006 (sobran 290 s o
más); el reajuste, 449 a 488 s, con un pico de 6,6 a 7,2 GB en el proceso hijo, y estuvo disponible los seis meses.
Las seis salidas son idénticas byte a byte a las de `cf01`. El tiempo crece con las filas de la ventana (≈ 0,67 ms por
fila): los meses posteriores a 202006 no están medidos. Si el reajuste no entra, el mes tarda a lo sumo
`plazo + T_después` y la alternativa queda no disponible; la salida no cambia.

## Catálogo predeterminado `cf01_m25` (cambio `activar-cf01-m25`, 6-dic)

`catalogo.ACTIVO = "cf01_m25"`: una carpeta nueva preparada sin `--catalogo` copia `catalogo/estrategias_cf01_m25.json`.
Es la receta de `cf01` (mismas semillas, hiperparámetros, 300 rondas y tratamiento «último valor») entrenada con todas
las bajas y el 25 % de CONTINUA con peso 4 (`muestreo-de-continua`).

| | Recomendada | Alternativa |
|---|---|---|
| Id | `binario_cf01_m25_20s` | `multiclase_p1_cf01_m25_20s` |
| Probabilidad | P(BAJA+1 ∪ BAJA+2) | P(BAJA+2) |
| Semillas | 20 | 20 |
| Corte | 2,325 % de los clientes del mes | 3,525 % |

- **Por qué.** La regla de mejora con pliegues (cuatro meses de validación de 2019, 201906 a 201909) midió el binario
  contra el de `cf01`: +36,34 M en la suma, pool de 60 semillas contra pool de 60, con los cuatro pliegues a favor y
  σ_S = 4,93 M (`PLAN_PRUEBAS.md` § 36 y § 40). Los otros brazos que pasaron R01 no suman encima (R02). El multiclase
  **no se midió con la regla**: es la alternativa y no decide la salida.
- **Tiempo y ensayo** (`docs/tiempos.md`): 202006, el mes más largo, en 129,3 s de 900; ensayo 202001–202006 con los
  seis meses en `ok` y las 14 verificaciones de la salida en verdadero. El ensayo comprobó que corre: no se compararon
  ganancias de 2020 con las de `cf01`.
- **Árboles por modelo.** El manifiesto de la fábrica no dice `arboles`; la inferencia espera rondas × clases (300 en
  el binario, 900 en el multiclase) y `catalogo.validar` lo comprueba al preparar la carpeta (decisión 8 del cambio).
- **Sin efecto hacia atrás.** Las carpetas ya preparadas (`produccion` incluida) siguen con su catálogo; `cf01` se
  pide con `--catalogo cf01`, y `cf01_rj` sigue derivando de `cf01`.

## Reentrenamiento como recomendación (catálogo `cf01_m25_t10_rj`, cambio `todos-los-meses`)

Decisión de Agustina del 7-dic (`docs/CONSIGNA.md`; protocolo en `docs/PLAN_PRUEBAS.md` § 47). **No es el
predeterminado** hasta que pase TR01 (tarea 9.1); el activo sigue siendo `cf01_m25`.

| | Recomendada | Primera alternativa (sustituta) | Alternativa |
|---|---|---|---|
| Id | `reajuste_cf01_m25_t10` | `binario_cf01_m25_t10_20s` | `multiclase_p1_cf01_m25_t10_20s` |
| Modelos | reentrenados en la corrida con 201903…M−2, N semillas | 20, con 201903–201910 | 20, con 201903–201910 |
| Probabilidad | P(BAJA+1 ∪ BAJA+2) | P(BAJA+1 ∪ BAJA+2) | P(BAJA+2) |
| Corte | 2,325 %, heredado de la sustituta | 2,325 %, heredado de `cf01_m25` | 3,525 %, heredado de `cf01_m25` |

- **La salida del mes** es la del reentrenamiento si terminó todas sus semillas dentro del plazo; si no (plazo,
  falla del hijo, faltan variables de un mes, modelos que no verifican o no puntúan), la de la sustituta. En ese caso
  la sustituta es la recomendada del mes (`reporte.json` → `estrategias[0].sustituye_a`), `churn_<mes>.csv` y
  `decisiones_<mes>.csv` son idénticos byte a byte a los de una carpeta con `cf01_m25_t10`, y la coincidencia de la
  recomendada con la primera alternativa **no se mide** (null: sería la sustituta consigo misma), sin columnas en
  `reporte_acumulado.csv`, sin fila en `h_coincidencia` y con un hueco en la serie del tablero; el multiclase va en
  `coincidencias_extra` con su id, como los otros meses. En `dim_estrategia` la sustituta conserva su rol del
  catálogo (alternativa); el rol del mes queda en el reporte del mes. En la pestaña Negocio, la alternativa de esos
  meses cuenta como «no disponible» con el motivo «es la salida del mes: sustituye al reentrenamiento» (`etapas/inferencia.con_sustituta`, `etapas/estrategias.py`).
- **`salida_de`** en `reporte.json`: `origen` (reajuste o sustituta), `estrategia`, `reajuste`, `sustituta`, `motivo`
  (null si salió del reajuste) y, si salió del reajuste, `ventana`, `semillas`, `segundos` y la coincidencia con la
  sustituta. Lo repiten `reporte_acumulado.csv` (`salida_de`, `salida_motivo`), el resumen de `correr_meses` y el
  tablero.
- **Claves del reporte** (`comun.por_clave`): un mes con la sustituta, ella ocupa la clave de la recomendada y la de
  la primera alternativa queda vacía; el multiclase conserva su id. Así la serie de la recomendada no tiene huecos y
  marca esos meses.
- **Receta**: la de la sustituta (mismos parámetros, 300 rondas, todas las bajas y el 25 % de CONTINUA con peso 4,
  sorteado con la semilla de cada modelo) sobre el `Dataset` de todas las filas de la ventana, como la fábrica. Ventana
  sin tope. Las variables de 201903 en adelante se calculan al preparar la carpeta.
- **Tiempo**: N y el mes más largo los fija TR01 en la VM (`scripts/tr01_vm.sh tiempo` y `control`), escritos en
  `docs/tiempos.md` antes del ensayo. Si un mes de la clase no entra, la corrida sale con la sustituta y lo dice.
- **Ensamble rodante (RE01, § 47; apagado por defecto).** Con `"rodante": 1` o `2` en la estrategia de reajuste, el
  mes en que el reentrenamiento está disponible promedia sus N modelos con los de los reentrenamientos completos de
  los 1 o 2 meses anteriores que estén en `modelos_reajuste/` (mismo catálogo, mismas semillas, cada sha256
  verificado; un mes que no cumple se saltea). `salida_de.rodante` y `reajuste.rodante` dicen de qué meses son; en
  `predicciones_<mes>.parquet` cada columna lleva el mes. Si el del mes no está, la salida es la de la sustituta, como
  siempre. Se prende solo si RE01 entra (tarea 4.5).
- **Equivalencias** (TR01 (c), `scripts/equivalencia_reajuste.py`): con la ventana de un pliegue, el reentrenamiento
  da los modelos del pliegue (sha256); con la de 201912, los del catálogo estático; dos veces el mismo mes, los mismos.

## Pendientes

0. **Corte del binario corregido (antes del vivo).** CE01 ya se corrió; protocolo y resultados en
   `PLAN_PRUEBAS.md` § 11–12, con figuras en `docs/figuras/ce01_*.png`. Usó sólo 2019, con octubre
   bloqueado; lo motivó el ensayo exploratorio de 2020.
   - **Minimax.** Es estable para el ensamble, con traslado de 0,55 %. Pero las semillas solas eligen
     entre 2,5 % y 4,1 %, y el 4,475 % queda fuera de ese rango.
   - **Mínimo volumen equivalente.** Con τ = 0,82 % (error estándar entre semillas) elige 3,85 %, un
     14 % menos de envíos. No cumple el criterio fijado: es menos estable entre semillas y traslada
     peor (2,29 %).
   - **Decisión de CE01.** No se activó otro corte.
   - **CE02**, ya corrido (`PLAN_PRUEBAS.md` § 13–14): 20 semillas por objetivo, sólo 2019, con
     octubre bloqueado.
     - **Tamaño:** con 5 o 10 semillas el corte del binario depende de la composición. Sólo el 41,5 %
       y el 73 % de los ensambles aleatorios eligen un corte equivalente al de 20, así que la regla
       fijada recomienda **20 semillas** para los dos objetivos.
     - **Cortes:** binario **2,35 %** (MVE del ensamble de 20) y multiclase **2,725 %**. Ante una
       caída de BAJA+2 como la observada en 2019 (ρ = 0,33), el binario en 2,35 % pierde 0,7 / 3,8 %;
       el minimax de 20 (3,675 %) pierde 15 % y el 4,475 % de `tc01`, 24–26 %.
     - **Tiempo:** la inferencia estimada de las dos estrategias con 20 semillas es de 305–333 s, y
       el mes completo, de 368–396 s.
   - **CA01**, ya corrido (`PLAN_PRUEBAS.md` § 15–16): catálogo candidato `ce02` con los 40 modelos,
     secuencia 202001–202006 con reintento en 202003.
     - **Verificaciones:** todas pasan. Las 5 primeras semillas reproducen bit a bit lo publicado por
       `tc01`.
     - **Tiempo:** 432–730 s por mes en esta laptop, con 4,0–4,2 GB de pico. No cumple el margen de
       450 s fijado.
     - **Respaldo `ce02_b20m10`:** binario de 20 semillas y multiclase de 10. Tardó 295–347 s en la
       medición alternada.
     - **Separación exploratoria (2020):** la diferencia de ganancia con `tc01` es casi toda efecto del
       corte: +111,6 M en 202001–202004. El ensamble aporta +2,2 M.
   - **CA02**, ya corrido (`PLAN_PRUEBAS.md` § 17–18): `ce02_b20m10` en 202001–202006.
     - **Corte del multiclase de 10:** el 2,725 % cae dentro del conjunto equivalente de las semillas
       0–9 en 2019 (2,675–3,075 %).
     - **Verificaciones:** todas pasan; el binario es idéntico al de `ce02` y el multiclase es el
       promedio exacto de las semillas 0–9 de `ce02`.
     - **Tiempo:** 347–476 s por mes, con 4,0–4,2 GB de pico. Cumple los 900 s de la consigna en los
       6 meses; el margen de 450 s, en 5 de 6 (202002 con la laptop cargada).
     - **Multiclase 10 contra 20 (2020, exploratorio):** Jaccard 0,93 (0,85 en 202006) y 627,6 M
       contra 622,1 M en 202001–202004.
   - **Recomendación:** seguir las pruebas locales con `ce02_b20m10` (pasándolo con `--catalogo`) y
     medir en GCP cuando esté configurado, con `scripts/medir_tiempos_catalogos.py` y la secuencia
     completa. Lo decide el grupo; `ACTIVO` sigue en `tc01`.
   - **Mientras tanto,** `tc01` (4,475 %) es el catálogo activo, según el protocolo, y `e01` (2,9 %)
     sigue disponible con `--catalogo e01`. Qué usar en vivo lo decide el grupo.
1. **E06, tratamiento de columnas en cero: ejecutada** (`PLAN_PRUEBAS.md` § 19–20).
   - **Detector `cero_anomalo`** (columna en 0 cuando la historia hacía esperar ≥ 30 valores distintos
     de 0): en 2019 marca sólo 201904 y 201905, y en 2020 marca 202002 y 202006.
     - La tasa de falsas alarmas no está estimada: 2019 no tiene columnas legítimamente en 0
       (`PLAN_PRUEBAS.md` § 20).
     - Está conectado al circuito mensual como alerta (`cero_anomalo`) y conserva el dato recibido.
   - **Ningún tratamiento cumple:** se conserva advertir. Un tratamiento distinto, como una variante
     de L, sería un experimento nuevo, registrado antes de calcular. Lo decide el grupo.
   - **Así fue:** C02 (§ 23–24) es ese experimento nuevo (último valor sano entre dos observaciones, modelos
     reentrenados); eligió último valor y `cf01` lo aplica. El detector del circuito pasó a ser la etapa `calidad`
     (`calidad.py`) y `cero_anomalo` quedó como antecedente.
2. **Corte y prevalencia.** 202002 mostró que la fracción fija puede enviar cuatro veces más que el
   máximo ex post. Cualquier alternativa, como un umbral de probabilidad calibrada, se evalúa con 2019.
3. **Tiempo en la máquina del vivo (T12).** En la máquina de Martín, 172–194 s por mes con `tc01` y
   432–730 s con `ce02` y 347–476 s con `ce02_b20m10`, con carga variable. La inferencia es el 80 % del
   mes. La máquina del vivo será GCP, todavía sin configurar. Para medir:
   `python scripts/medir_tiempos_catalogos.py --mes 202001 --catalogos tc01 ce02 ce02_b20m10`.
4. **Consigna**:
   - confirmar las columnas de la salida y **la interpretación de la probabilidad**: hoy es
     P(BAJA+1 ∪ BAJA+2), supuesto 5;
   - el formato del reporte (R2, R3; T1);
   - si las métricas retrospectivas con la presencia de 2020 se aceptan en el reporte (R1).
5. **Importes de ganancia de C02**: siguen siendo los de C01.
6. **Target de 2019 con la regla oficial: resuelto en este repo** (TC01, arriba). Falta coordinar
   la actualización del repo grupal de sampling (`03_construir_target.py`) y confirmar la regla con el
   tutor, como ya estaba registrado allí. Contra lo esperado, el corte del binario sí cambió (punto 0).
