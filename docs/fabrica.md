# Fábrica de modelos

Cómo se generan desde cero los modelos de los catálogos, qué meses usa cada parte, de dónde sale cada corte, cuánto
cuesta reentrenar y qué se comprobó al rehacer los modelos del equipo sin ningún archivo de la notebook de Martín
(tareas 3.4 y 3.8; diseño, decisión 10).

## El comando

```bash
bash scripts/cadena_desde_crudo.sh tc01           # en la VM: historia, targets, features, fábrica y la secuencia
python -m entrenamiento.fabrica --catalogo ce02 --hilos 8 --subir    # solo la fábrica de un catálogo
python -m pipeline_competencia02.catalogo bajar --catalogo ce02      # en otra máquina: bajar y verificar sha256
```

La fábrica lee semillas, hiperparámetros y rondas del manifiesto versionado (`catalogo/estrategias_<nombre>.json`),
entrena sin reutilizar nada, reanuda por modelo (un modelo ya guardado no se reentrena) y deja en `RUTAS.modelos` los
modelos y su manifiesto; con `--subir` los copia a `gs://agustinarazanov_buckito2026/catalogo/<nombre>/`.

## Roles de los meses

| Meses | Rol |
| --- | --- |
| 201901–201902 | solo historia (lags de los meses de entrenamiento) |
| 201903–201906 | **entrenamiento** de todos los modelos |
| 201907 | historia (lags de 201908 y 201909); su clase no se usa |
| 201908–201909 | **desarrollo**: elección y medición de los cortes |
| 201910 | **evaluación final**, una sola vez y con el protocolo congelado; bloqueada por código (`evaluacion/particiones.py`) |
| 201911–201912 | solo historia para el ensayo de 2020 |

La fábrica se niega a correr con un mes posterior a 201912 en su configuración (tarea 3.7).

**Nota del 7-dic (cambio `todos-los-meses`, `docs/PLAN_PRUEBAS.md` § 47).** La tabla de arriba es la de los catálogos
publicados hasta `cf01_m25`, y sigue valiendo para ellos. Desde la decisión de Agustina del 7-dic (usar todos los datos
posibles; `docs/CONSIGNA.md`), ningún mes de 2019 queda reservado:

| Meses | Rol desde el 7-dic |
| --- | --- |
| 201901–201902 | solo historia (lags) |
| 201903–201909 | entrenamiento de los pliegues y validación de 201906 a 201909 (como antes) |
| 201910 | **quinto pliegue** (validación, con train 201903–201908) y **mes de train** de `cf01_m25_t10`; su clase va en `RUTAS.target_2019_oct` (`python -m experimentos.tc05_target_201910`), aparte del target versión 2 |
| 201903–201910 | la ventana publicada de `cf01_m25_t10` (`meses_train`) |
| 201911–201912 | solo historia: 201911 tiene solo BAJA+1 y 201912 ninguna clase; pedir su clase sigue siendo error |

`particiones.EVALUACION_FINAL` ya no existe (los resúmenes viejos dicen `no_leido: 201910`, que es
`particiones.NO_LEIDO_ANTES_DEL_7DIC`); `leer_target` lee 201910 solo de su archivo, con las mismas comprobaciones que
201907 (sin su archivo, en dos archivos o con filas repetidas: error).

## Hiperparámetros

Iguales para el binario y el multiclase (peso 1), sin búsqueda (la búsqueda de H01 está abajo): `learning_rate`
0,05, `num_leaves` 63, `min_data_in_leaf` 200, `feature_fraction` 0,5, sin bagging, `lambda_l2` 0, `max_bin` 255,
`data_random_seed` 1, `deterministic` y `force_col_wise`, **300 rondas**. Semillas 20261124 + *i*. Target versión 2
(`evaluacion/target.py`); 760 variables (las 152 originales con lag y delta de orden 1 y 2, `features.py`).

## Cortes del catálogo y su fuente

| Catálogo | Estrategia | Corte | Cómo se eligió | Fuente |
| --- | --- | --- | --- | --- |
| **`cf01`** (20 + 20 con último valor, **el de la clase, congelado**) | binario, recomendada | 2,40 % | MVE del ensamble de 20 con los modelos de cf01 y las variables tratadas (minimax 2,625 %) | `resultados/cf01_cortes.json` → `estrategias.binario.corte_recomendado` |
| `cf01` | multiclase, alternativa | 2,575 % | ídem (minimax 2,675 %) | `resultados/cf01_cortes.json` → `estrategias.multiclase_p1.corte_recomendado` |
| `ce02` (20 + 20) | binario, recomendada | 2,35 % | mínimo volumen equivalente del ensamble de 20 (PLAN_PRUEBAS § 11, 13 y 14); el minimax daría 3,675 % | `resultados/ce02_ensambles_20.json` → `recomendacion.binario.corte_recomendado` |
| `ce02` | multiclase, alternativa | 2,725 % | ídem (minimax 2,775 %) | `resultados/ce02_ensambles_20.json` → `recomendacion.multiclase_p1.corte_recomendado` |
| `ce02_b20m10` (respaldo de tiempo) | binario | 2,35 % | el de `ce02` | ídem |
| `ce02_b20m10` | multiclase de 10 | 2,725 % | el del ensamble de 20 aplicado al de 10 (estable entre 2,7 y 3,0 %, CA02) | ídem |
| `tc01` (5 + 5, para medir y ensayar) | binario | 4,475 % | minimax del ensamble de 5 | `resultados/tc01_target_corregido.json` → `resultados.binario.corte.fraccion` |
| `tc01` | multiclase | 2,8 % | ídem | `resultados/tc01_target_corregido.json` → `resultados.multiclase_p1.corte.fraccion` |

Todos se eligieron con 201908 y 201909. El corte de 4,475 % dio ganancia negativa en 202002 y eso motivó volver a
derivarlo con 2019: la derivación usa solo 2019, pero el disparador fue 2020, y se declara al tutor.

`cf01` se fabricó el 28-nov con `python -m entrenamiento.fabrica --catalogo cf01 --hilos 8 --subir` (5.580 s
compartiendo la CPU) y sus cortes se derivaron con `python -m experimentos.cf01_cortes --actualizar`: en el corte, el
binario gana 199,0 M en 201908 y 245,2 M en 201909 (AUC de BAJA+2 0,903 y 0,904).

## Muestreo de CONTINUA (cambio `muestreo-de-continua`)

Una estrategia puede declarar en el manifiesto

```json
"muestreo_continua": {"fraccion": 0.5, "peso": 2.0, "muestra": "semilla del modelo: numpy.random.default_rng(semilla) …"}
```

y entonces cada modelo entrena con **todas las BAJA+1 y BAJA+2** del entrenamiento y una fracción f de las CONTINUA,
con peso 1/f en las CONTINUA conservadas (las bajas pesan 1). Sin el campo, o con f = 1, la fábrica sigue el camino
de siempre, sin subconjunto ni pesos, y los modelos son los mismos byte a byte (`pruebas/test_fabrica.py`,
`test_sin_muestreo_la_huella_es_la_de_main`).

- **La regla de la muestra** (`entrenamiento.fabrica.muestra_continua`): para el modelo de semilla `s`,
  `numpy.random.default_rng(s)` elige sin reposición `round(f · n_continua)` índices entre las filas CONTINUA, en el
  orden del entrenamiento (mes, cliente, como las deja `cargar_entrenamiento`); las filas del modelo son esas más todas
  las bajas, en orden creciente. Depende solo de la semilla, la fracción y el orden de las filas: otra máquina o una
  fábrica reanudada eligen las mismas, y cada semilla del ensamble ve otra muestra. La suma de pesos de las CONTINUA
  difiere de `n_continua` en menos de 1/f, así que la proporción ponderada de clases es la del entrenamiento completo.
- **Por qué `Dataset.subset`**: el `Dataset` completo se arma una vez por objetivo, como siempre, y cada modelo con
  muestreo entrena sobre `Dataset.subset(filas)` con `set_weight(pesos)`. El subconjunto hereda los cortes de los bins
  del completo, así que el binado es el mismo que sin muestreo y lo único que cambia son las filas y los pesos.
  **El orden importa**: `subset(filas).construct()` y recién después `set_weight`. Con LightGBM 4.7, el peso que se
  pone antes de construir un subset queda en el atributo de Python (`get_weight()`) pero no llega al `Dataset` de
  C++ (`get_field("weight")` da `None`), y el modelo se entrena sin pesos. Así pasó en la primera corrida de M01
  (PLAN_PRUEBAS § 26); las pruebas miran ahora el peso del handle después de entrenar y que el peso cambie el modelo.
  Construir un `Dataset` por muestra cambiaría los bins con cada semilla y agregaría el costo de binar. El tiempo de
  cada modelo (`entrenar_s` en `fabrica_<nombre>.json`) incluye armar el subconjunto; cada modelo con muestreo deja
  además `muestra` (filas, CONTINUA y suma de pesos) en ese informe.
- **Limitación**: `min_data_in_leaf` (200) cuenta filas, no pesos. Con f < 1 una hoja de 200 filas pesa más (cada
  CONTINUA vale 1/f) pero representa menos clientes distintos; con hiperparámetros fijos no se corrige. El
  hiperparámetro que mira pesos es `min_sum_hessian_in_leaf`, de `busqueda-de-hiperparametros`.
- **Solo al entrenar**: la corrida mensual no lee el campo; un mes con un catálogo con muestreo da la misma salida
  (`pruebas/test_muestreo_corrida.py`).
- **Catálogos**: los brazos de M01, `cf01_m50` (f = 0,5) y `cf01_m25` (f = 0,25), salen de `cf01` con
  `python -m pipeline_competencia02.catalogo derivar --catalogo <nombre>`: mismas estrategias, semillas,
  hiperparámetros y tratamiento, el campo declarado y su propia carpeta de modelos (`binario_cf01_m50_20s/…`), porque
  la fábrica reanuda por existencia de archivo. Sus sha256 quedan vacíos hasta fabricarlos. El manifiesto fabricado
  resume la fracción de cada estrategia en `fabrica.muestreo_continua`.
- **`cf01_m25` es el catálogo predeterminado de la corrida desde el 6-dic** (`activar-cf01-m25`; `README.md`). Su
  manifiesto **no se regeneró** al activarlo y conserva el texto de estado «BRAZO DE M01, no activo»: los cuatro
  catálogos de R02 (`cf01_m25_s2`, `_p05`, `_b305`, `_p05_b305`) fijan su sha256 en `deriva_de`, y los pliegues lo
  registran en `meses_de_train.json`. El estado vigente está en `CATALOGOS["cf01_m25"]["estado"]` de `catalogo.py`.
- **Árboles por modelo**: la fábrica no escribe `rondas` ni `arboles` en cada modelo del manifiesto (los catálogos de
  `construir`, como `cf01`, sí). Como entrena un número fijo de rondas, sin parada temprana, la corrida espera
  `rondas × (num_class o 1)` de la estrategia (`catalogo.arboles_esperados`), y `catalogo.validar` rechaza al preparar
  la carpeta un modelo que no dice ninguno de los dos. Lo encontró el primer control de tiempo de `cf01_m25` (5-dic):
  ningún catálogo de la fábrica había corrido antes un mes.
- **Medir tiempo**: `python -m entrenamiento.fabrica --catalogo cf01 --primeros 3 --modelos <carpeta vacía>` entrena
  solo los 3 primeros modelos de cada estrategia y deja `fabrica_cf01_primeros3.json`, sin manifiesto ni subida
  (protocolo M01, `docs/PLAN_PRUEBAS.md` § 25).

## Peso por clase (cambio `peso-de-baja1`)

Una estrategia puede declarar en el manifiesto

```json
"pesos_clase": {"CONTINUA": 1, "BAJA+1": 0.3, "BAJA+2": 1}
```

y entonces cada modelo entrena con las filas BAJA+1 a ese peso. Sin el campo, o con todos los pesos en 1, la fábrica
sigue el camino de siempre y los modelos son los mismos byte a byte (`pruebas/test_fabrica.py`,
`test_pesos_en_1_o_sin_campo_no_llaman_a_subset_y_dan_la_huella_de_siempre`).

- **Filas y pesos** (`entrenamiento.fabrica.filas_y_pesos`): sin muestreo, todas las filas con peso 1; con muestreo,
  la muestra de `muestra_continua` (CONTINUA a 1/f). Después, cada peso se multiplica por el de la clase de la fila
  (1 para la clase que no se nombra). Con los dos campos, una CONTINUA conservada pesa `pesos_clase["CONTINUA"]` × 1/f.
- **Por qué `subset` también sin muestreo**: el `Dataset` completo de cada objetivo se comparte entre semillas y entre
  las estrategias del mismo objetivo que se fabrican en la misma corrida. Ponerle el peso a él cambiaría los demás
  modelos. El modelo entrena sobre `subset(todas las filas).construct()` con `set_weight` después (el orden de la
  sección anterior), con los mismos bins del completo. Las pruebas leen `get_field("weight")` después de entrenar y
  comprueban que el peso cambia el modelo.
- **Qué dice el puntaje**: con BAJA+1 a un peso distinto de 1, el binario deja de ser P(BAJA+1 ∪ BAJA+2). `derivar`
  reescribe el `score` de la estrategia (`catalogo.score_con_pesos`): «puntaje del objetivo binario con BAJA+1 a peso
  w, CONTINUA y BAJA+2 a peso 1; ordena clientes, no es P(BAJA+1 ∪ BAJA+2)». El corte por fracción de clientes no
  depende de la escala; la corrida y el reporte toman el texto del catálogo.
- **Limitación**: `min_data_in_leaf` cuenta filas, no pesos; con BAJA+1 a 0,3 una hoja de 200 filas puede pesar menos.
  Con hiperparámetros fijos no se corrige (`min_sum_hessian_in_leaf`, de `busqueda-de-hiperparametros`).
- **Catálogos**: los brazos de P01, `cf01_p03` y `cf01_p05`, salen de `cf01` con `catalogo derivar`, que declara el
  peso solo en las estrategias de `objetivos` (el binario) con su propia carpeta (`binario_cf01_p03_20s/…`); el
  multiclase queda igual que en `cf01`, con los mismos archivos y sha256, y la fábrica lo reanuda sin reentrenar. El
  manifiesto fabricado resume los pesos de cada estrategia en `fabrica.pesos_clase`.

### BAJA+3 como positiva (cambio `peso-de-baja3`)

Un binario puede además entrenar con los clientes que se van al tercer mes (BAJA+3: presentes en t+1 y t+2,
ausentes en t+3; regla en `docs/INTEGRACION.md` § BAJA+3) como positivos a un peso propio. El catálogo lo declara en
la estrategia, con los dos campos juntos:

```json
"pesos_clase": {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": 0.25},
"baja3": {"meses": [201903, 201904, 201905], "sha256": "<de resultados/tc03_target_b3.json>",
          "filas": {"201903": 573, "201904": 656, "201905": 585}}
```

- **Validación en `plan`, antes de leer datos** (`validar_baja3`): `baja3` solo en el binario; sus meses tienen que
  estar en `evaluacion/particiones.MESES_BAJA3` (`comprobar_meses_baja3`: la etiqueta de M necesita M+3, que no puede
  pasar de último mes de train + 2; 201906 da error porque necesitaría 201909); y `baja3` sin "BAJA+3" en
  `pesos_clase`, o al revés, es error. Cada error nombra la estrategia.
- **La etiqueta se lee solo si hace falta**: `necesita_baja3` devuelve el `baja3` del catálogo o None. Sin el campo,
  `RUTAS.target_2019_b3` no se lee y los modelos son los de siempre. Con el campo, `cargar_baja3` lee el archivo,
  comprueba su sha256 contra el catálogo (salvo `--muestra`), que cubre todas las filas de sus meses, que su orden es
  el de `cargar_entrenamiento` (la clase leída es la misma) y que toda BAJA+3 es CONTINUA; devuelve un vector booleano
  alineado con las filas, falso en 201906. `main` compara además las filas BAJA+3 por mes con las del catálogo.
- **La clase de un renglón lleva un 3**: `entrenar` arma `clase_r = where(b3, 3, clase)` (`CLASES["BAJA+3"] = 3`) y
  `filas_y_pesos(r, clase_r)` da filas y pesos. El peso de cada fila sale de `pesos_clase`. Con muestreo,
  `muestra_continua` conserva todas las BAJA+3 porque no son CONTINUA (clase ≠ 0), igual que las bajas, y la
  fracción f se aplica solo a las demás CONTINUA.
- **`set_label` después de `construct`**: el `Dataset` compartido sigue con la etiqueta `clase > 0`. El renglón
  entrena sobre `subset(filas).construct()` y recién después `set_label(clase_r[filas] > 0)` y `set_weight(pesos)`,
  por la misma razón que el peso (sección anterior). Las pruebas (`TestFabricaConBaja3`) leen `get_field("label")` y
  `get_field("weight")` del `Dataset` con que entrenó LightGBM, comprueban que el compartido no cambió y que el modelo
  es distinto del de sin BAJA+3. Un renglón con `baja3` siempre va por `subset`, aunque w3 sea 1.
- **Qué dice el puntaje**: `catalogo.score_con_pesos` con `baja3` escribe «puntaje del objetivo binario con BAJA+1 y
  BAJA+2 a peso 1 y BAJA+3 (se va al tercer mes; solo 201903–201905) a peso 0.25; ordena clientes, no es P(BAJA+1 ∪
  BAJA+2)», y `catalogo.score_corto`, «puntaje (BAJA+3 a peso 0.25: incluye bajas al tercer mes, 201903–201905)».
  La corrida y el reporte toman ese texto del catálogo y no calculan ni leen ninguna etiqueta BAJA+3.
- **Meses**: solo 201903–201905; las filas de 201906 quedan con su clase. El train sigue siendo 201903–201906 con las
  mismas filas.
- **Manifiesto**: `fabrica.baja3` por estrategia (peso, meses, filas por mes leídas, sha256 del catálogo y leído) y,
  en el informe `fabrica_<nombre>.json`, `entradas.target_2019_b3`; cada modelo dice en `muestra.baja3` cuántas filas
  BAJA+3 tuvo.
- **Catálogos**: los brazos de P03, `cf01_b3025` y `cf01_b305`, salen de `cf01` con `catalogo derivar`
  (`catalogo.baja3_de_tc03` copia meses, sha256 y filas de `resultados/tc03_target_b3.json`); el multiclase queda el
  de `cf01`.

## Relleno de faltantes (cambio `imputacion-de-faltantes`)

Un catálogo puede declarar en su raíz (no por estrategia: cambia las variables, que son las mismas para las dos)

```json
"relleno": {"metodo": "ultimo_valor_mediana", "meses_train": [201903, 201904, 201905, 201906],
            "umbral_excluir": 0.95, "variables": ["active_quarter", "…"],
            "excluidas": {"tmobile_app": 1.0, "cmobile_app_trx": 1.0, "Master_Finiciomora": 0.994794,
                          "Visa_Finiciomora": 0.989897},
            "reemplazo": {"Visa_msaldototal": 10600.56, "ctrx_quarter": 98, "…": "…"}}
```

y entonces la fábrica entrena, y la corrida puntúa, con los faltantes de `variables` rellenados por
`features.sql_rellena`, después del tratamiento de rotas y la limpieza y antes de lags y deltas. Sin el campo, las
variables son las de siempre (`pruebas/test_fabrica.py`, `TestRellenoConLaMuestraChica`).

- **Métodos**: `ultimo_valor` (el último valor observado del cliente en un mes anterior, sin límite de antigüedad; si
  no hay, faltante) y `ultimo_valor_mediana` (además, lo que quede toma `reemplazo[v]`). Otro método falla antes de
  leer datos (`features.metodo_relleno`).
- **De dónde sale lo aprendido**: `catalogo derivar` llama a `catalogo.relleno_de_train`, que lee la historia de 2019
  solo hasta 201906, aplica la máscara de rotas, `sql_tratada` y `sql_limpieza` como la fábrica, y con
  `features.aprender_relleno` sobre 201903–201906 deja: `variables` (las de a lo sumo 95 % de faltantes), `excluidas`
  (con su proporción) y, con mediana, `reemplazo[v]` = `quantile_disc(v, 0,5)`, un valor que la variable tomó, del
  mismo tipo (int para BIGINT, float para DOUBLE), así la corrida no cambia tipos. Queda escrito en el catálogo
  versionado: la corrida no recalcula nada.
- **Por qué quedan afuera las de faltante casi total**: ahí el faltante dice «no aplica» (`tmobile_app` y
  `cmobile_app_trx` están siempre vacías; las fechas de inicio de mora, casi siempre). `Visa_Finiciomora` sube de
  97,3 % de faltantes crudos a 99,0 % porque en 201903 y 201906 llega con ≈ 5.000 ceros, la calidad la marca rota y
  el tratamiento «último valor» los reemplaza.
- **Manifiesto**: `fabrica.relleno` resume método, cantidad de variables, excluidas y cuántas tienen reemplazo
  (`entrenamiento.fabrica.resumen_relleno`); el catálogo completo va en `relleno`.
- **Catálogos**: los brazos de I01, `cf01_i1` (último valor) y `cf01_i2` (+ mediana), salen de `cf01` con `catalogo
  derivar` y reentrenan las dos estrategias en su propia carpeta. Protocolo en `docs/PLAN_PRUEBAS.md` § 31.

## Otra ventana de meses: los pliegues (cambio `regla-de-mejora-con-pliegues`)

Para medir con la regla de `docs/PLAN_PRUEBAS.md` § 35 hacen falta los modelos de un catálogo entrenados con otra
ventana (train 201903 … d − 2 para validar en d). La fábrica es la misma, con tres opciones, y cada catálogo tiene su
carpeta por pliegue:

```
python -m entrenamiento.fabrica --catalogo cf01 --meses 201903 201904 --objetivo binary --semillas-extra 60 \
       --modelos <datos>/pliegues/201906/cf01
```

- `--meses`: la ventana. La clase de 201907 se lee de `RUTAS.target_2019_jul` (`python -m
  experimentos.tc04_target_201907`; `particiones.rutas_target` decide qué archivos leer, y `leer_target` rechaza
  pedir 201907 sin su archivo, un mes que salga de dos archivos o filas repetidas). Ningún mes posterior al último de
  la ventana interviene: la historia se corta ahí (`vista_features`).
- `--objetivo binary`: solo las estrategias de ese objetivo (`solo_objetivo`). La regla usa el binario.
- `--semillas-extra N`: N modelos más por estrategia, con las semillas siguientes a la última y en la misma carpeta
  (`con_semillas_extra`); los que ya están se reanudan. Con `cf01` y 60: 20261144–20261203, el «pool» del ruido nulo,
  que ningún brazo usa (los brazos y `cf01` usan 20261124–20261143). El manifiesto guarda el sha256 de todos.
- `adaptar_a_meses`: con una ventana distinta de 201903–201906, lo que el catálogo declara en función del train se
  rehace para que el pliegue no use nada que su train no ve: los meses con BAJA+3 se recortan a los que caben
  (`particiones.meses_baja3_de`: con 201903–201904, solo 201903) y el relleno de faltantes se aprende otra vez con esos
  meses (`catalogo.relleno_de_train`).
- El manifiesto dice los meses en `fabrica.meses`; `experimentos/r01_pliegues.py` los compara con los del pliegue
  antes de leer la clase (`pliegues.comprobar_ventana`), no puntúa un modelo sin ese campo y comprueba el sha256 de
  cada archivo de modelo contra el del manifiesto.
- **Una carpeta por catálogo y ventana** (`comprobar_carpeta`): la fábrica reanuda los modelos que encuentra sin saber
  con qué se entrenaron. Toda variante deja en la carpeta `meses_de_train.json` (meses, catálogo y sha256 del catálogo
  versionado) y se rechaza una carpeta marcada con otra cosa, o una sin marca que ya tenga esos modelos cuando la
  ventana no es 201903–201906.
- **Modelos publicados en el pliegue de 201908:** `python -m pipeline_competencia02.catalogo copiar-publicados
  --catalogo <c> --origen <bajada del bucket> --destino <carpeta del pliegue>` (`copiar_publicados`) copia solo los
  modelos de ese catálogo y objetivo, cada uno comprobado contra el sha256 del catálogo versionado; nunca un
  manifiesto. Si uno falta o no coincide, error y no copia nada. Después la fábrica los reanuda y escribe su manifiesto.
- **Una variante no se sube con `--subir`**: pisaría `catalogo/<nombre>/` del bucket. Los modelos de los pliegues van
  a `gs://<bucket>/pliegues/<mes>/<catálogo>/` desde `scripts/r01_vm.sh`.

Sin ninguna de las tres opciones, la fábrica hace lo de siempre y los modelos tienen la misma huella.

## Bloques de variables (cambio `variables-de-tendencia-y-evento`)

Protocolo y resultados: `docs/PLAN_PRUEBAS.md` § 38 (V01). **Ningún bloque mejoró con la regla de pliegues (4-dic):
ningún catálogo en uso los declara y `cf01` no cambió.** Quedan en el código como opción. Un catálogo puede declarar en su raíz `"variables": {"bloques": [...]}`;
sin el campo, las variables son las 760 de siempre y los modelos no cambian. Los bloques están en
`pipeline_competencia02/features.py` y los usan igual la fábrica (`vista_features`), la medición
(`experimentos/cf01_cortes.datos`, `experimentos/r01_pliegues.py`) y la corrida mensual (`etapas/features.py`).

| Bloque | Qué agrega | Variables | Brazo |
| --- | --- | --- | --- |
| `tendencia` | `<v>_tend4` de cada una de las 152 originales | 912 | `cf01_vt` |
| `razones` | las 14 de `RAZONES` (`SUMAS` y `COCIENTES`) y sus `lag1`, `delta1`, `lag2`, `delta2` | 830 | `cf01_vr` |
| `evento` | `<v>_ceros4` y `<v>_desde4` de las 8 de `EVENTO`, y `meses_presentes4` | 777 | `cf01_ve` |

**Orden del cálculo.** Tratamiento de rotas → limpieza → relleno → `sql_razones` (las razones se agregan a la fuente
como columnas del mes) → `crear_prev` y `sql_mes(src, cols, mes, bloques)`. La lista ordenada de nombres es
`nombres(cols, bloques)`: columnas del mes (con las razones), sus lags y deltas, tendencias, eventos.

**Ventana.** Tendencia y evento usan los meses de calendario t−3, t−2, t−1 y t (`meses_ventana`, con aritmética de
meses: de 202001 a 201912). `sql_mes` une la fuente de esos tres meses por cliente y mes exacto: si el cliente no
estuvo, el punto es faltante (no se reemplaza por una observación más vieja, a diferencia de `lag1` y `lag2`, que
siguen por fila). Lee 4 meses: el costo no crece con la historia.

**Tendencia** (`pendiente`). Con x_k = valor en t−k, posición p_k = −k, los n puntos no faltantes y a = el primer
valor presente: `Σ_k (n·p_k − Σp)·(x_k − a) / (n·Σpp − Σp²)`, faltante si n < 3. Es la pendiente de mínimos cuadrados
de siempre, `(n·Σpx − Σp·Σx) / (n·Σpp − Σp²)`, con los pesos enteros calculados primero y los valores medidos desde a
(restar una constante no cambia la pendiente). Con los cuatro puntos: n = 4, Σp = −6, Σpp = 14, pesos 6, 2, −2, −6 y
divisor 20, o sea `(3·x0 + x1 − x2 − 3·x3) / 10`; sin x3 es `(x0 − x2) / 2`. Ejemplo: 10, 20, 30, 40 (x3 … x0), a = 40:
diferencias 0, −10, −20, −30 → (6·0 + 2·(−10) − 2·(−20) − 6·(−30)) / 20 = 200 / 20 = 10 por mes. Una serie plana tiene
todas las diferencias en 0 y da exactamente 0, falte o no un mes. La suma va término a término en orden fijo, así que
el resultado es el mismo en cualquier máquina y no se redondea. Por qué 4
meses: con 3 la pendiente es `delta2 / 2`, que ya está; con 6, los primeros meses de train (201903–201905) tendrían la
ventana truncada. Con 4, solo 201903 (historia desde 201901) queda con 3 puntos.

**Razones.** Una suma toma como 0 un sumando faltante y es faltante si faltan todos; un cociente es faltante si falta
el numerador o el denominador o si el denominador es ≤ 0. Todas DOUBLE.

**Evento.** `_ceros4`: meses de la ventana con la variable en 0 (un faltante no cuenta). `_desde4`: meses desde el
último valor > 0 (0 = este mes; 4 = ninguno en la ventana). `meses_presentes4`: 1 a 4. Acotados a la ventana para que
el train de 2019 y producción vean los mismos valores posibles. INTEGER.

**Catálogo y fábrica.** `catalogo.derivar` escribe `variables.bloques` y, en `features`, la cantidad y la huella de la
lista (`catalogo.predictores(cat)`, que también da los tipos). La fábrica entrena con esa lista, exige la historia
cruda (con `tratamiento` «ninguno» y bloques, error) y deja `fabrica.variables` en el manifiesto.
`preparar_ejecucion` escribe en `modelos/predictores.json` la lista del catálogo, que es la que comprueban
`verificar_features` e `inferencia`.

**Pruebas** (`pruebas/test_bloques.py`, con historias sintéticas): cada variable contra una cuenta hecha en Python,
la pendiente con ejemplos a mano, la ventana 201911–202002, 201903 truncado, sin fuga (agregar meses posteriores no
cambia nada), una variable rota dentro de la ventana, e igualdad bit a bit entre la fábrica y la corrida.

## Variables por estrategia y respaldo (cambio `modelo-de-respaldo`)

Una **estrategia** (no el catálogo) puede declarar `"variables": {"solo_mes": true, "excluidas": [...], "n": …,
"sha256_nombres": …}`: entrena y puntúa con esa parte de la lista del catálogo, en su orden
(`catalogo.predictores_de`). `solo_mes` saca los lags y deltas (las que terminan en `_lag1`, `_delta1`, `_lag2` y
`_delta2`); `excluidas`, esas variables del mes y sus derivadas. `n` y `sha256_nombres` los escribe `derivar`, y quien
arma la lista comprueba que la huella sea esa. Sin el campo, la lista entera: los catálogos de antes no cambian.

- **Fábrica:** un `Dataset` binado propio con `X[:, columnas]`; el modelo queda con esos nombres y el manifiesto dice
  `fabrica.variables_por_estrategia`.
- **Corrida:** la etapa `features` calcula las 760 de siempre; `inferencia` verifica cada modelo contra la lista de su
  estrategia y predice con sus columnas.
- **Respaldo:** una estrategia con `respaldo: true` es una alternativa más (a lo sumo una, nunca la recomendada,
  `catalogo.validar`), con el corte de la recomendada. La salida es siempre la recomendada; el reporte del mes guarda
  `respaldo` (envíos y coincidencia) y, en un mes degradado, el tablero lo dice en la nota de calidad.
- **Brazos de S01** (`docs/PLAN_PRUEBAS.md` § 43): `cf01_m25_sh` (152 variables del mes) y `cf01_m25_shr` (sin las 10
  rotas en 201901–201905: 142), derivados de `cf01_m25_s2`. El catálogo con el respaldo, `cf01_m25_rs`
  (`con_respaldo` y `derivar_respaldo`), se registra y se deriva solo si S01 dice que entra.

## Receta de reajuste (cambio `reajuste-mensual`)

Un catálogo puede traer una estrategia con `tipo: "reajuste"`: una alternativa **sin modelos**, con una `receta` que la
corrida aplica cada mes (`pipeline_competencia02/reajuste.py`). La fábrica no la entrena ni la mira (su lista de
modelos está vacía), y su candado de meses (201912) no cambia: reentrenar con los meses que llegan es de la corrida
(consigna F1), que solo aplica la receta. Elegir algo de la receta sigue siendo cosa de 2019.

`cf01_rj` se arma con `python -m pipeline_competencia02.catalogo derivar --catalogo cf01_rj [--semillas N] [--plazo S]`:
las dos estrategias de `cf01` tal cual (mismos archivos, huellas y cortes; `catalogo bajar --catalogo cf01_rj` baja los
modelos de `cf01`) y, al final, `reajuste_cf01`. Cada campo y su fuente (también escrita en `receta.fuentes`):

| Campo | Valor en `cf01_rj` | De dónde sale |
| --- | --- | --- |
| `params`, `rondas` | los de `binario_cf01_20s`, 300 rondas | el binario de `cf01`, sin búsqueda (design, decisión 1) |
| `semillas` | las primeras 7 de `binario_cf01_20s` | la cantidad la fija el tiempo, nunca la ganancia: `min(20, ⌊(0,75·(plazo − T_antes) − f) / t₅⌋)` (decisión 3). Medido en la VM el 4-dic: 7 se sostienen, en el borde de la regla del 75 % (`docs/tiempos.md`) |
| `ventana` | `primer_mes` 201903, `max_meses` 5, `ultimo` «M-2» | de 201903 a M−2 mientras son cinco meses o menos; después los últimos cinco. Cinco es la ventana más larga que 2019 permite medir (decisión 2) |
| `muestreo_continua` | `null` | todas las filas con peso 1: los brazos de muestreo no pasaron la regla y la receta no depende de ellos (decisión 7) |
| `plazo_s` | 680 | segundos desde el inicio del comando: `900 − T_después − 120` (decisión 4). Con T_después medido (≈ 90 s) daría 690; se deja 680 |
| `medido_en` | `PLAN_PRUEBAS.md` § A01 y `docs/tiempos.md` | la medición de 2019 (ganancia) y la de tiempo en la VM |
| `tiempo` | segundos por semilla con cinco meses y lo fijo | las lecturas previas a la medición (etapa 1 de R01; el catálogo las llama «PROVISORIO»). **No se regeneró el catálogo** después de medir: cambiar ese texto cambia su huella, y el catálogo versionado es exactamente el que se midió en la VM. Los valores medidos están en `docs/tiempos.md`; con `fijo_s` = 60 el mínimo para lanzar es más exigente que con lo medido (≈ 25 s), que es el lado prudente |
| `corte` | 2,4 % de los clientes, `heredado_de: binario_cf01_20s` | el del binario estático; **no se volvió a derivar** para un ensamble de 7 semillas con otra ventana. Alcanza para una alternativa; una promoción tiene que derivarlo |

Por qué no hay muestreo: cuando se decidió, `cf01_m25` no había pasado la regla anterior y se estaba volviendo a
puntuar con la del § 35 (después la pasó, § 36 y § 40, y es el predeterminado desde el 6-dic). Un reajuste con su
receta sería otra decisión con su propia medición: `cf01_rj` sigue derivando de `cf01`. Cambiar `semillas` o `plazo_s` no necesita tocar código: se vuelve a
derivar con `--semillas` y `--plazo` (cambia la huella del catálogo, como corresponde).

`catalogo.validar` rechaza, antes de copiar modelos o de puntuar, un catálogo cuya estrategia de reajuste es la
recomendada o la primera alternativa (es el par fijo de la coincidencia y tiene que estar todos los meses), trae
modelos, no es binaria, tiene una receta a la que le falta un campo (el mensaje lo nombra), declara muestreo, o cuyo
corte no es el de una estrategia estática del catálogo o cuyas semillas no son las primeras de esa estrategia.

## Toda la clase de 2019 y el reentrenamiento como recomendación (cambio `todos-los-meses`)

**`cf01_m25_t10`: la receta de `cf01_m25` entrenada con 201903–201910** (`docs/PLAN_PRUEBAS.md` § 47; design,
decisión 5). Si un brazo pasa TM01, la receta es la suya, con otro nombre, escrita en el § 48 antes de fabricar. Se
deriva con `python -m pipeline_competencia02.catalogo derivar --catalogo cf01_m25_t10` y se fabrica y sube con
`python -m entrenamiento.fabrica --catalogo cf01_m25_t10 --hilos 8 --subir`: sin `--meses`, la fábrica usa la ventana
que declara el catálogo (`catalogo.meses_train`), y para este catálogo cualquier otra ventana es una variante (no se
sube). Cada campo y su fuente:

| Campo | Valor | De dónde sale |
| --- | --- | --- |
| `meses_train` | 201903–201910 | la decisión del 7-dic: toda la clase de 2019 (`catalogo.MESES_T10`) |
| `params`, `rondas`, `muestreo_continua`, semillas | los de `cf01_m25` (300 rondas, f = 0,25 con peso 4, 20261124–20261143) | la receta que ganó la regla de pliegues (§ 36 y § 40) y se volvió a juzgar en TM01 (§ 47–48) |
| `corte` | 2,325 % el binario y 3,525 % el multiclase, con `heredado_de` | los de `cf01_m25` (MVE con 201908 y 201909, § 25), **sin volver a derivarlos**: no queda ningún mes con clase después de 201910 |
| `validacion` | `propia: null`, motivo, receta de la que sale, evidencia descriptiva (W01), decisión, cortes heredados | `catalogo.derivar`: el catálogo dice que no tiene validación propia en 2019 |
| `estado` | «CANDIDATO DE TODOS-LOS-MESES, no activo …» | pasa a ser el activo solo con la tarea 9.1 |

`adaptar_a_meses` no cambia: `cf01_m25` no declara relleno ni BAJA+3, así que no hay nada que rehacer con la ventana
nueva (con la receta de `cf01_m25_b305`, sus tres meses de BAJA+3 caben en el horizonte de 201910 + 2).

**`cf01_m25_t10_rj`: el reentrenamiento como recomendación** (design, decisiones 7 a 10). Los mismos modelos y huellas
de `cf01_m25_t10` (`modelos_de`), con este orden de estrategias: el reajuste (recomendada), el binario estático (la
**sustituta**, primera alternativa) y el multiclase. Se deriva con
`python -m pipeline_competencia02.catalogo derivar --catalogo cf01_m25_t10_rj [--semillas N] [--plazo S]`; sin
`--semillas`, N sale de `resultados/tr01_tiempo.json` (TR01 (a)), y si no está, la derivación termina con error: N
la fija el tiempo, nunca una ganancia.

| Campo de la receta | Valor | De dónde sale |
| --- | --- | --- |
| `params`, `rondas`, `muestreo_continua` | los de la sustituta | el reajuste es el mismo modelo con otra ventana (decisión 4); `catalogo.validar_sustituta` rechaza cualquier diferencia y nombra el campo |
| `semillas` | las primeras N de la sustituta, N ≥ 5 | `min(20, ⌊(0,75·(plazo − T_antes) − f₁₇) / t₁₇⌋)` con f₁₇ y t₁₇ medidos con la ventana sintética de 17 meses (`experimentos/tr01_tiempo.py`) |
| `ventana` | `primer_mes` 201903, `max_meses` null, `ultimo` «M-2» | todos los meses con clase madura: 201903…M−2 entera (decisión 8); para 202009, 17 meses |
| `plazo_s` | 680 | `900 − T_después − 120`; con `DMEYF_REAJUSTE_PLAZO_S=0` no se intenta y la salida es la de la sustituta en cualquier máquina |
| `tiempo` | `fijo_s`, `s_por_semilla`, `antes_s`, `despues_s` | los de TR01 (a) o, antes de medir, la estimación del § 47 marcada «PROVISORIO» |
| `corte` | el de la sustituta, `heredado_de` | misma receta y mismo objetivo; cambian la ventana y la cantidad de semillas |

El reajuste entrena como la fábrica (`reajuste.datos_de_la_semilla` y `un_modelo`): el `Dataset` binado con **todas**
las filas de la ventana, y para cada semilla `filas_y_pesos` (todas las bajas y round(0,25 · n_CONTINUA) CONTINUA
sorteadas con la semilla, peso 4) y `Dataset.subset`. Con la misma ventana, las mismas filas y la misma receta da el
mismo modelo que la fábrica (`pruebas/test_todos_los_meses.py`; en la VM, TR01 (c) con `scripts/equivalencia_reajuste.py`).

## Búsqueda de hiperparámetros (cambio `busqueda-de-hiperparametros`, H01)

La fábrica no busca: entrena lo que dice el catálogo. La búsqueda está aparte, en `experimentos/` (protocolo:
`docs/PLAN_PRUEBAS.md` § 41), y lo que elige entra al catálogo como un brazo, con su origen escrito.

- **Meses.** Solo el binario y solo los pliegues de búsqueda, validación 201906 y 201907 (`pliegues.BUSQUEDA`).
  `pliegues.comprobar_busqueda` corta con `PermissionError` antes de leer datos si se pide 201908 o 201909 (los de
  confirmación, `pliegues.CONFIRMACION`), 201910 o 2020.
- **Curva de rondas** (`experimentos/h01_rondas.py`). `curva(modelos, X, es_baja2, clientes, grilla)` da la métrica de
  banda del ensamble con los primeros k árboles para cada k, sumando los puntajes crudos entre puntos de la grilla: no
  entrena un modelo por k. `elegir_k` toma el k de mayor M_201906 + M_201907 (empate: el menor). Tres modos:
  `existentes` (el pool de 60 de `cf01_m25`, k = 50…300), `largas` (la receta de `cf01_m25` con 3.000 rondas y 5
  semillas, grilla 300…3.000: el k\* del brazo `cf01_m25_hr`) y `elegida` (las rondas de la prueba elegida). Los
  modelos se entrenan con `entrenar`, que usa `dataset_binado`, `filas_y_pesos` y `parametros` de la fábrica: con la
  receta M25 (todas las bajas y el 25 % de CONTINUA con peso 4) dan el mismo modelo que la fábrica.
- **Espacio y estudio** (`experimentos/h01_busqueda.py`, el único módulo que importa Optuna). `learning_rate`
  0,02–0,10 (log), `num_leaves` 16–255 (log), `min_data_in_leaf` 50–2.000 (log, en filas del entrenamiento de un
  modelo del brazo) y `feature_fraction` 0,2–0,8; el resto, como `cf01_m25`. Las rondas las fija `rondas_de`:
  min(3.000, 60 / lr) redondeado a 100. Cada prueba entrena 3 semillas por pliegue con la **muestra**: el 10 % de las
  filas del train, uniforme, sorteada una vez (`muestra`, semilla 20261204), con peso 1 y `feature_pre_filter`
  apagado; en ella `min_data_in_leaf` se escala por n_muestra / n_receta (`filas_de_la_receta`). El valor de la prueba
  es el máximo de la curva (cada 100 rondas) de M_201906 + M_201907.
- **Presupuesto y cómo se retoma.** `buscar` corre hasta 60 pruebas terminadas o 4 horas (la suma de los segundos de
  las terminadas), lo que ocurra primero. El estudio vive en un archivo SQLite; relanzado con el mismo archivo
  (`scripts/h01_vm.sh buscar` lo baja del bucket si existe) sigue sin repetir las terminadas, y una prueba que quedó a
  mitad se marca fallida y se vuelve a encolar. Al relanzar, el muestreador usa la semilla 20261204 + las pruebas que ya
  hay: con la misma volvería a sortear las mismas configuraciones que al empezar (pasó en la muestra chica). Un estudio nuevo encola primero la prueba de `cf01_m25` y después la
  de Abregú. `--copiar-a` sube el archivo después de cada prueba.
- **Elección.** `elegir`: la prueba terminada de mayor valor (empate: número menor); si es la de `cf01_m25`, no hay
  brazo. Sus rondas con el train completo las da `h01_rondas elegida`. Todo queda en
  `resultados/h01_busqueda_estudio.json` (todas las pruebas, el motivo del final y el sha256 del estudio).
- **`hiperparametros_de`.** Campo de una estrategia del catálogo: `origen` («sin búsqueda», «curva de rondas» o
  «búsqueda»), `meses_de_busqueda`, `prueba` (búsqueda), `resultados` (archivo y sha256) y `resumen`. Lo escribe
  `catalogo.derivar` para `cf01_m25_hr` y `cf01_m25_hb` (`hiperparametros_h01`, desde los resultados versionados;
  error si la etapa dijo «no hay brazo»); su multiclase dice «sin búsqueda» y conserva modelos y sha256. La fábrica lo
  copia al manifiesto como cualquier campo de la estrategia; una estrategia sin el campo se entrena igual que siempre.
  `experimentos/r01_pliegues.py` se niega a puntuar un binario con origen «curva de rondas» o «búsqueda» que no esté
  en `DE_BUSQUEDA` con esos meses, y a los declarados les agrega la condición 3 (`pliegues.regla(…, de_busqueda=True)`).
- **Brazos.** Se fabrican como los de R02 (20 semillas 20261224–20261243, la receta M25, los cuatro pliegues) con
  `scripts/h01_vm.sh brazos`, que llama a `scripts/r01_vm.sh` con la referencia `cf01_m25` y la fila 0b `cf01_m25_s2`
  de `gs://…/r02/pliegues/` (`R01_REF_EN`).

## Costo de reentrenar

En una `n2-highmem-8` con 8 hilos: binario ≈ 47 s y multiclase ≈ 140 s por modelo. La cadena desde el crudo
(historia, targets, features) ≈ 7 min. `tc01` ≈ 16 min de fábrica; `ce02` ≈ 62 min si la máquina está libre (4.450 s
medidos compartiendo la CPU con una secuencia); `ce02_b20m10` reusa los binarios y suma 10 multiclase (≈ 23 min).
A ≈ US$ 0,55 por hora de VM, rehacer el catálogo de la clase cuesta menos de un dólar.

## Comparación con los modelos del equipo (tarea 3.4)

Ningún modelo fabricado tiene el mismo sha256 que el de la notebook de Martín (Windows): 0 de 10 en `tc01`, 0 de 40
en `ce02`, 0 de 30 en `ce02_b20m10`. Pero:

- **La fábrica es determinista.** La misma semilla da el mismo archivo en la Mac (M1, macOS) y en la VM (Linux), y el
  mismo modelo en cualquier catálogo: los 5 de `tc01` son los 5 primeros de `ce02`, y los 10 multiclase de
  `ce02_b20m10` son los 10 primeros de `ce02`.
- **Los modelos predicen lo mismo que los del equipo.** Con `tc01`, el AUC de BAJA+2, la ganancia máxima suavizada
  en 201908 y 201909 y el corte minimax son idénticos a `resultados/tc01_target_corregido.json` (diferencia 0,0 en
  todo); con `ce02` y `ce02_b20m10`, el corte minimax es idéntico al de `resultados/ce02_ensambles_20.json`
  (`resultados/f01_comparar_fabrica_<nombre>.json`). La secuencia 202001–202006 con el `tc01` fabricado da contra
  `resultados/i04_secuencia_tc01_202001_202006.json` los mismos envíos, la misma probabilidad mínima enviada (16
  dígitos), la misma coincidencia y las mismas ganancias; la única diferencia es un cuantil de 202002 en el último bit
  (1,1e-16) (`resultados/i08_secuencia_tc01_fabricado_202001_202006.json`).
- **Causa.** La diferencia está en el texto del archivo del modelo, no en los árboles. No la explican los hilos
  (`[num_threads]`) ni los fines de línea de Windows (probado reescribiendo esas líneas); sin el archivo del equipo no
  se puede ver qué línea cambia. Como es otro sistema (Windows contra macOS y Linux) con la misma versión de LightGBM,
  lo más probable es el formato de algún número en el texto.

Por eso, desde el 28-nov los manifiestos versionados son los de la fábrica (`sha256` = el modelo fabricado, que está
en el bucket), y cada modelo conserva en `sha256_equipo` el de la notebook de Martín como referencia.

Modelo por modelo (`ce02`; los de `tc01` y `ce02_b20m10` son los mismos archivos por semilla):

| Semilla | Binario, fábrica | Binario, equipo | ¿Igual? | Multiclase, fábrica | Multiclase, equipo | ¿Igual? |
| --- | --- | --- | --- | --- | --- | --- |
| 20261124 | `60ebcd658ba6` | `6777957fd7d1` | no | `f6f6805e651d` | `e45e0a5f32b2` | no |
| 20261125 | `623c7c04f0df` | `5031c5d9794f` | no | `40e7d5d50e07` | `6059362ca4eb` | no |
| 20261126 | `44dc844468c2` | `ffd06f4af53d` | no | `9bdd1f00c197` | `234c5d4b6daf` | no |
| 20261127 | `f8fe6e908973` | `b3cc4e6b4f66` | no | `676efbc4f43d` | `651353c359ae` | no |
| 20261128 | `b9e9b7552ee6` | `9f7a17ec4b8f` | no | `de02b2e3766b` | `515f0a31931b` | no |
| 20261129 | `a57c8903d28d` | `01f9cbce690a` | no | `0a57629a107b` | `226271ac8462` | no |
| 20261130 | `bac93340e50f` | `1b2e56748c42` | no | `51439315ab92` | `83834e0f01b5` | no |
| 20261131 | `b04f2f88ce74` | `b37455a55536` | no | `647eb4a2345f` | `cb7bb9fe2635` | no |
| 20261132 | `c85122bef5dd` | `5ada41f782b4` | no | `f5c7d610eb14` | `6431b88ec496` | no |
| 20261133 | `5eff08d5d97d` | `262245e90e41` | no | `da2ff631c183` | `c31bd5b63dee` | no |
| 20261134 | `303de5706438` | `b61c1989c328` | no | `9194f762d177` | `514db8d1cdf0` | no |
| 20261135 | `e98e829f10e0` | `acc727e53f99` | no | `6cd30a83fc6a` | `4e177bc9b233` | no |
| 20261136 | `4d8fbe8014e8` | `bb2a71cdc6d1` | no | `70430136023c` | `e79404b06e49` | no |
| 20261137 | `3c54d700ea1f` | `99815ff21d95` | no | `f04211c6832a` | `6ddf342bb707` | no |
| 20261138 | `c3cbfe9ae62d` | `c88c005a0a46` | no | `08cdcb944c31` | `166e98f8f708` | no |
| 20261139 | `bc3028133d39` | `e4c136005c64` | no | `afcefaffe74e` | `85688610d3cc` | no |
| 20261140 | `2c65e145fa23` | `10af3822cb12` | no | `10972c98edd6` | `99c4f469a10c` | no |
| 20261141 | `fb017775c28b` | `12d7d52581d9` | no | `bcf4c39977b6` | `ba5cbdac9c1f` | no |
| 20261142 | `1dd77061503a` | `8305836e95c3` | no | `98584a92957c` | `d54224532cb6` | no |
| 20261143 | `118c8fe4e3d9` | `48b3998d00dd` | no | `511891fe4e8d` | `0ed8d22ec8b6` | no |
