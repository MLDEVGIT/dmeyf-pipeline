# Tasks

Todo contra el Postgres local (`docker compose up -d`, `DMEYF_PG_URL=postgresql://dmeyf:dmeyf@localhost:5433/dmeyf`).
Nada escribe en Cloud SQL, Cloud Run ni los buckets. Las pruebas pasan antes de cada commit
(`python -m unittest discover -s pruebas -t .`).

## 1. Red de seguridad y medición del antes (con el código de hoy)

- [x] 1.1 Datos sintéticos para las pruebas del registro: tres meses publicados (con `reporte.json`, decisiones,
  historia en Parquet y filas de `corrida`, `publicacion`, `control_calidad` y `etapa`), 152 variables, incidentes,
  calidad de historia con algún `None`, y el tercer mes madurando la clase del primero. Antes de armarlos, ver si sirve
  la muestra (`DMEYF_MUESTRA_CONFIG`) que usan `test_importancia.py` y `test_punta_a_punta.py`; la muestra se omite
  sin la variable, así que lo sintético va igual para que la prueba corra siempre. Con eso, la prueba de la
  reconstrucción igual a la incremental: `actualizar` mes a mes, volcado de las tablas de `TABLAS` más
  `h_importancia` (sin `actualizado`), `reconstruir`, nuevo volcado, iguales. Hoy la tarea 8.3 de
  `esqueleto-del-pipeline` se verificó a mano con la muestra y no tiene prueba en `pruebas/`. Verificar: la prueba
  pasa con el código de `main`, y con el código de `main` queda guardado (fuera del repo) el volcado de los tres meses
  sintéticos, como referencia para 2.2.
- [x] 1.2 Prueba que cuenta idas y vueltas (`mock.patch` de `pg8000.core._flush` envolviendo la original) de
  `agregados.actualizar` sobre el mismo mes sintético con 2 y con 12 meses de historia (152 variables en los dos), con
  corrida y con M−2 madurando. Afirma lo del criterio (misma cuenta en los dos casos, ≤ 100) y se marca
  `expectedFailure` hasta el grupo 2. Verificar: con el código de `main` falla por la razón esperada, y la cuenta crece
  con la historia.
- [x] 1.3 `scripts/medir_idas_y_vueltas.py --carpeta <entorno> --meses … [--latencia-ms 170] [--volcado DIR]`: esquema
  `medicion_<n>` nuevo en el Postgres local (se niega a correr sin `DMEYF_PG_URL`), `actualizar` mes a mes con
  `corrida_id = None`, una línea por mes con sentencias, idas y vueltas, tiempo local y estimado, y el volcado de las
  tablas en CSV ordenado. Borra el esquema al terminar. El encabezado dice lo que no cuenta (el bloque de la corrida y,
  si no madura ningún mes, la curva). Verificar: sobre `vivo_agus` (202001, 202002) da 5.628 y 5.971 idas y vueltas
  (≈ 957 s y 1.015 s), lo de la tabla de design.md; el volcado de `main` queda guardado fuera del repo para 4.2.

## 2. Escritura por lote en `agregados.actualizar`

- [x] 2.1 `registro.insertar_lote(cur, tabla, columnas, filas, claves=(), pisar=True, tanda=None)`, con las reglas de
  design.md, decisión 2: filas como tuplas; sin `claves`, sin `ON CONFLICT`; con `claves`, `DO UPDATE SET … EXCLUDED …`
  o `DO NOTHING` (sin columnas fuera de la clave, o `pisar=False`); tanda por omisión `65535 // len(columnas)`; nada
  si la lista está vacía; error si hay una clave repetida en toda la lista. Pruebas unitarias contra el Postgres
  local: SQL generado para 2 filas, `None` como NULL en la primera fila, lista vacía, clave repetida en tandas
  distintas, `tanda=2` con 5 filas (3 sentencias), `DO NOTHING` que conserva la fila que ya estaba y `DO UPDATE` que
  la pisa. Verificar: las pruebas pasan.
- [x] 2.2 `agregados._upsert` recibe la lista de diccionarios de una tabla y llama a `insertar_lote`. En `actualizar`
  pasan a lote `dim_mes`, `dim_estrategia`, `h_coincidencia`, `h_importancia`, `h_incidente`, `h_curva_ganancia` y la
  historia de `h_calidad` (`pisar=False`). Quedan por estrategia el alta de `h_estrategia_mes` y el `UPDATE` de lo
  que madura (design.md, decisión 3). Se corrige el comentario «la primera corrida carga 2019». Prueba nueva: los tres
  meses sintéticos de 1.1 en dos esquemas, por lote y con `tanda=1`, con los volcados iguales entre sí e iguales al de
  referencia de `main` guardado en 1.1. Verificar: esa prueba, 1.1 y `pruebas/test_importancia.py` pasan sin tocarlas;
  1.2 pasa (sacarle el `expectedFailure`).
- [x] 2.3 `docs/reporte.md`: cómo escribe la etapa (una sentencia por tabla, por qué, qué queda por estrategia y por qué
  la historia se reenvía todos los meses), con la tabla del antes y el después. Verificar: el texto coincide con el
  código, y la tabla, con la salida de 1.3 y 4.2.

## 3. Control de calidad de una vez

- [x] 3.1 `RegistroCorrida.control_calidad` usa `insertar_lote` (sin `claves`, así que sin `ON CONFLICT`: la tabla es
  de solo agregar) en lugar de `executemany`. Pasa a ser atómico: todas las filas o ninguna (design.md, decisión 2).
  Verificar: prueba que registra 10 y 152 variables y cuenta las mismas idas y vueltas, con las
  filas iguales a las que se pasaron; `pruebas/test_calidad.py` y `pruebas/test_registro_corrida.py` pasan.
- [x] 3.2 `docs/registro.md`: por qué una sentencia con parámetros son 3 idas y vueltas en `pg8000`, por qué
  `executemany` no ahorra nada, y qué escrituras quedan fila por fila (etapas, eventos en su hilo, latido) con su costo
  estimado desde la Mac. Verificar: las cifras coinciden con design.md.

## 4. Verificación de punta a punta

- [x] 4.1 `pruebas/test_punta_a_punta.py` y toda la suite pasan contra el Postgres local. Verificar: la salida de
  `python -m unittest discover -s pruebas -t .`, a un archivo.
  Resultado (1-dic): con `DMEYF_MUESTRA_CONFIG` (la muestra chica, para que no se omitan `test_punta_a_punta.py` ni
  `test_importancia.py`), 243 pruebas en 87 s, OK y ninguna omitida; salida en el scratchpad de la sesión.
- [x] 4.2 `scripts/medir_idas_y_vueltas.py` sobre `vivo_agus` (202001, 202002) con el código nuevo: ≤ 100 idas y
  vueltas por mes, sin contar el bloque de la corrida (≤ 17 s estimados a 170 ms), y el volcado igual, archivo por archivo, al de `main` guardado en 1.3.
  Verificar: la salida y el `diff` vacío, anotados en este archivo.
  Resultado (1-dic, Postgres local): con `main`, 202001: 1.875 sentencias, 5.629 idas y vueltas (957 s a 170 ms);
  202002: 1.989 sentencias, 5.971 (1.015 s). Una más que en design.md en 202001: el script confirma la transacción de
  `usar_esquema` antes de medir, así que cuenta el `BEGIN`. Con el lote, 202001: 10 sentencias, 34 idas y vueltas
  (6 s); 202002: 9 sentencias, 31 (5 s). `diff -r` entre los volcados de `main` y del lote: vacío (11 tablas, 2.045
  líneas). La prueba sintética (202003 con corrida y madurando 202001) da 55 con 2 y con 12 meses de historia; con
  `main` daba 2.362 y 6.922.
- [x] 4.3 Proponerle a Agustina, sin lanzarla, la medición real: un mes de `pruebas_agustina` desde la Mac contra Cloud
  SQL, con `agregados_y_reporte` en menos de 30 s según la tabla `etapa`. Anotar también la duración de `calidad`,
  como dato y no como criterio, porque depende de la máquina.
  Verificar: queda anotado si se corrió, cuándo y qué dio, o que no se corrió.
  **Se corrió el 1-dic a las 10:18 (hora argentina)**, a pedido de Agustina y con `main` en `324f344`:
  `python -m pipeline_competencia02.correr_meses --ejecucion <RUTAS.entornos>/vivo_agus --desde 202003 --hasta 202003`,
  desde la Mac contra Cloud SQL (`pruebas_agustina`). La corrida 4 de 202003, que había quedado `en_curso` en `calidad`
  desde las 23:54 del 30-nov sin proceso vivo, pasó a `interrumpida` al empezar la nueva. La corrida 5 quedó
  `completada` con código 0, y el proceso entero tardó 1 min 57 s. Según la tabla `etapa`:
  - `agregados_y_reporte`: **15,1 s** (en 202002, con el código de antes, 1.010,5 s). Cumple el criterio (< 30 s).
  - `calidad`: 12,6 s (en 202002, 93,1 s). Es un dato, no un criterio.
  - El resto, parecido a 202002: inferencia 22,4 s, features 6,1 s, validación 4,0 s, publicación 3,7 s, respaldo 1,6 s.

## Workflow follow-up

- PR de `agustina/agregados-por-lote` a `main`. No toca la etiqueta `clase-cf01-v3` ni los esquemas en 0004
  (`produccion`, `ensayo_general`).
- Archivar después de `esqueleto-del-pipeline`: los dos deltas agregan requisitos a capacidades que define ese cambio.
