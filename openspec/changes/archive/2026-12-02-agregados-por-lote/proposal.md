# Proposal

## Why

La etapa `agregados_y_reporte` tarda 4–8 s por mes en las VMs (misma región que Cloud SQL) y **966 s (202001) y
1010 s (202002)** desde la Mac de Agustina, en Argentina (`pruebas_agustina`, 1-dic). Mientras tanto la etapa
`respaldo` espera, el mes no pasa a `completado` y el mes siguiente se rechaza. Un mes corrido desde una notebook pasa
de los 15 minutos, y eso choca con la regla «operable por cualquiera de los tres, solo» y deja sin margen un plan sin VM.

La causa está medida, sin red, contra el Postgres local (design.md, «Medición del antes»):

- `pg8000` hace **3 idas y vueltas por cada sentencia con parámetros** (PARSE, DESCRIBE, BIND/EXECUTE, cada una con
  su SYNC), y `executemany` es un `for` de `execute`.
- `agregados.actualizar` escribe **fila por fila**. Casi todo el costo viene de `h_calidad`: **todos los meses** (no
  solo el primero) reenvía las proporciones de toda la historia que trae `calidad_historia` en `reporte.json`, con un
  `INSERT … ON CONFLICT DO NOTHING` por fila: 1.824 filas en 202001 y 1.976 en 202002.
- Contadas: 5.628 y 5.971 idas y vueltas. Por 170 ms dan **957 s y 1.015 s**, contra 966 s y 1.010 s medidos. Con cada
  mes de historia se suman ≈ 150 filas (≈ 75 s), y cuando madura M−2 se suman 160 filas de la curva de ganancia
  (≈ 80 s). En 202108 la etapa pasaría de los 40 min.
- La etapa `calidad`, **antes de publicar**, tiene el mismo problema: `control_calidad` escribe sus 152 filas con
  `executemany`, que da ≈ 78 s de los 91,6 s que tardó la etapa en 202002 desde la Mac.

## What Changes

- `agregados.actualizar` escribe **por lote**: un solo `INSERT … VALUES (…), (…), … ON CONFLICT …` por tabla, en la
  misma transacción, con las mismas claves y las mismas reglas de conflicto que hoy. Las filas de `h_calidad`,
  `h_curva_ganancia`, `h_importancia`, `h_incidente`, `dim_estrategia` y `h_coincidencia` van de una vez. Las dos
  sentencias que dependen de la cantidad de estrategias, y no de variables, meses ni envíos (el alta de
  `h_estrategia_mes` y el `UPDATE` de lo que madura), quedan como están.
- `RegistroCorrida.control_calidad` inserta sus filas en una sola sentencia, en lugar de usar `executemany`.
- Una función chica y compartida arma el `VALUES` de muchas filas, parte en tandas grandes si hiciera falta y rechaza
  claves repetidas dentro del lote.
- Una prueba nueva compara las tablas reconstruidas con las incrementales (lo que pide la tarea 8.3 de
  `esqueleto-del-pipeline`, que hoy no tiene prueba automática). Va **antes** del cambio, como red de seguridad.
- Una prueba cuenta las idas y vueltas de la etapa contra el Postgres local. La cuenta queda acotada y **no crece con
  la historia**. Un script (`scripts/medir_idas_y_vueltas.py`) mide el antes y el después sobre una carpeta real.
- Sin migraciones: las tablas, las claves y su contenido no cambian.

Fuera de alcance, con su porqué en design.md: sacar la etapa del camino de `completado`, mover la carga de 2019 a
`preparar_ejecucion`, los eventos y las etapas del registro (pocas filas, en otro hilo) y el COPY de `respaldo`.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `reporte-de-seguimiento`: se agrega un requisito. La actualización de las tablas agregadas de un mes tiene que
  terminar en segundos desde cualquier máquina, sin crecer con la historia, y dejar exactamente las mismas tablas.
- `registro-de-corridas`: se agrega un requisito. El control de calidad del mes se escribe en el registro con una
  cantidad de idas y vueltas que no depende de la cantidad de variables.

Las dos capacidades están definidas en el cambio `esqueleto-del-pipeline`, que todavía no se archivó. Estos deltas
agregan requisitos (ADDED) y se archivan después de él.

## Impact

- Código: `pipeline_competencia02/agregados.py` (`_upsert` y `actualizar`), `pipeline_competencia02/registro_corrida.py`
  (`control_calidad`), una función de lote en `pipeline_competencia02/registro.py`, `scripts/medir_idas_y_vueltas.py`, y
  pruebas nuevas en `pruebas/`.
- Docs: `docs/reporte.md` y `docs/registro.md` (cómo se escribe y por qué), y el comentario «la primera corrida carga
  2019» de `agregados.py`, que hoy es inexacto: la historia se reenvía todos los meses.
- Base: ninguna migración. Los esquemas en 0005 (`main`) y los de la etiqueta `clase-cf01-v3` (0004: `produccion` y
  `ensayo_general`) no se tocan. La clase del 10-dic corre la etiqueta, no `main`.
- Operación: desde una notebook, la etapa pasa de ≈ 1.000 s a menos de 30 s (criterio de aceptación en design.md), y la
  etapa `calidad` baja ≈ 75 s antes de publicar.
