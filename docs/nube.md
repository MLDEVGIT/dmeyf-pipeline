# Nube: crédito, gasto y acceso

Proyecto `proj-uba-261012163242176`, región `northamerica-northeast2` (Toronto), bucket de datos
`gs://agustinarazanov_buckito2026/`. Lo que se crea y por qué está en el diseño del cambio `esqueleto-del-pipeline`
(decisiones 2, 5, 11 y 12).

## Crédito

| | |
| --- | --- |
| Saldo | **US$ 239** al 30-nov-2026 (US$ 256 al 23-nov: US$ 17 gastados en la primera semana, base, tablero y VMs; crédito del período de prueba, cuenta de Agustina) |
| Vencimiento | **10-ene-2027**. Con él se van la base, el tablero y los enlaces: antes de esa fecha se bajan el bucket de datos, la última exportación de la base y el reporte (tarea 2.9) |
| Regla | El gasto de cómputo dentro del crédito no se consulta; se anota en la tabla de abajo |

## Estimación (28-nov-2026)

Precios de lista aproximados de la región, sin descuentos por uso sostenido; se corrigen con la primera factura.

| Qué | Cómo se usa | Precio aproximado | Hasta el 10-ene |
| --- | --- | --- | --- |
| Cloud SQL para PostgreSQL, instancia chica (núcleo compartido, 10 GB SSD, copias automáticas) | siempre encendida desde que se crea (≈ 1,5 meses) | US$ 12–15 por mes | US$ 20–25 |
| VM `n2-highmem-8` a pedido (STANDARD) | se crea, se usa y se borra | ≈ US$ 0,55 por hora | ver abajo |
| Fábrica: catálogos de 5 + 5, 20 + 20 y 20 + 10 semillas desde cero | 20 binarios (130–200 s cada uno) y 20 multiclase (330–600 s) medidos con 8 hilos en la notebook de Martín (`PLAN_PRUEBAS.md`), más la historia y el target: ≈ 4 h de VM | | US$ 2–3 |
| Experimento de tratamiento (7.4) y reentrenamiento del catálogo congelado (7.7) | modelos reentrenados con el tratamiento en tres tamaños, más un catálogo completo: ≈ 15 h de VM | | US$ 8–10 |
| Ensayos y mediciones (secuencias de 6 meses, tiempos, plan B, recorrido de cada integrante, ensayo general) | ≈ 1 h por secuencia; unas 30 secuencias | | US$ 15–20 |
| Discos de las VMs (100 GB SSD mientras existen) y VM de la clase apagada unos días | | US$ 0,20 por día por disco | US$ 5 |
| Cloud Run (tablero) | escala a cero; una instancia siempre encendida el día de la clase | | US$ 2–5 |
| Bucket (historia, catálogos, exportaciones, reporte; unos pocos GB) | | US$ 0,02 por GB y mes | < US$ 1 |
| **Total estimado** | | | **US$ 55–70**, un cuarto del crédito |

El margen cubre repetir la fábrica entera dos o tres veces. La alerta de presupuesto (2.9) avisa al 50 % y al 80 %.

## Gasto real

Una fila por tanda: qué se corrió, cuánto duró y el gasto que muestra la facturación del proyecto al día siguiente.

| Fecha | Tanda | Recursos | Horas | Gasto (US$) | Saldo después (US$) | Quién |
| --- | --- | --- | --- | --- | --- | --- |
| 28-nov-2026 | Base del registro: API de Cloud SQL habilitada e instancia `dmeyf-registro` creada (tarea 2.2) | Cloud SQL POSTGRES_17, `db-f1-micro`, 10 GB SSD, `northamerica-northeast2-c`; base `dmeyf` | siempre encendida desde el 28-nov | se anota al día siguiente | | Agustina |
| 28/29-nov-2026 | Fábrica de tc01, ce02, ce02_b20m10 y cf01; experimento C02; tiempos; secuencias; plan B; ensayo con cf01 | VM `dmeyf-vm-1` (`n2-highmem-8`, 100 GB SSD), creada a las 16:00 y borrada a las 00:20 | ≈ 8,3 h de VM (≈ US$ 4,6) | se anota al día siguiente | | Agustina |
| 29/30-nov-2026 | VM limpia desde el repo (tarea 2.7: instala del lock con huellas, 171 pruebas OK, mismas versiones que el lock) | VM `dmeyf-vm-2` (`n2-highmem-8`), creada el 30-nov 01:19 UTC y borrada 21:07 UTC; quedó ociosa ≈ 19 h esperando una decisión (no se borró a tiempo) | ≈ 19,8 h de VM (≈ US$ 11) | se anota al día siguiente | | Agustina |
| 30-nov-2026 | `produccion` con la versión de la clase (`v2` descartada y `v3`), restauración y ensayo general pendientes | VM `dmeyf-vm-3` (`n2-highmem-8`): 21:19–21:44 UTC (se apagó sola) y 22:59–23:15 UTC; borrada | ≈ 0,7 h de VM (≈ US$ 0,4) | se anota al día siguiente | | Agustina |
| 30-nov-2026 | Restauración de `produccion` en una VM nueva (10.4) y ensayo general (10.5) | VM `dmeyf-vm-4` (`n2-highmem-8`): 23:20–23:48 UTC; borrada | ≈ 0,5 h de VM (≈ US$ 0,3) | se anota al día siguiente | | Agustina |
| 30-nov/1-dic-2026 | README tal cual en una VM limpia (9.2) y migración a 0005 de ensayo, humo y planb (8.8) | VM `dmeyf-vm-5` (`n2-highmem-8`): 23:48–00:20 UTC; borrada | ≈ 0,6 h de VM (≈ US$ 0,3) | se anota al día siguiente | | Agustina |
| 1-dic-2026 | `tablero-unico` 7.4: entorno nuevo `tablero_unico`, 202001 y 202002 seguidos en vivo por la candidata; dos candidatas de Cloud Run sin tráfico (7.2) | VM `dmeyf-vm-6` (`n2-highmem-8`): 03:52–04:08 UTC; borrada; esquema y objetos del bucket borrados | ≈ 0,3 h de VM (≈ US$ 0,2) y dos armados de Cloud Build | se anota al día siguiente | | Agustina |
| 1/2-dic-2026 | `produccion` rehecho con `clase-cf01-v4` (migración 0005) y su restauración (10.4); copia del respaldo de la `v3` en `gs://agustinarazanov_buckito2026/archivo/produccion-v3/` (1,5 GB) | VM `dmeyf-vm-6` (`n2-highmem-8`): 01:06–01:38 UTC del 2-dic; borrada | ≈ 0,5 h de VM (≈ US$ 0,3) y 1,5 GB de bucket | se anota al día siguiente | | Agustina |
| 2-dic-2026 | Ensayo de la VM de la clase (10.8): `scripts/vm_clase.sh` desde `clase-cf01-v4`, `produccion` comparado con su base, sin GitHub ni PyPI, 202001 contra el Postgres local | VM `dmeyf-clase-prueba` (`n2-highmem-8`): ≈ 02:20–02:51 UTC; borrada | ≈ 0,5 h de VM (≈ US$ 0,3) | se anota al día siguiente | | Agustina |
| 2-dic-2026 | M01 `muestreo-de-continua`: cadena desde el crudo, tiempo de f = 1, fábrica de `cf01_m50` y `cf01_m25` (dos veces: la primera sin el peso 1/f), `cf01_m10` exploratorio, evaluación y dos controles de fidelidad; modelos de los brazos en `gs://agustinarazanov_buckito2026/catalogo/` y resúmenes en `…/m01/` | VM `dmeyf-vm-m01` (`n2-highmem-8`, STANDARD): 03:56–08:29 UTC; borrada | ≈ 4,5 h de VM (≈ US$ 2,5) | se anota al día siguiente | | Agustina |
| 2-dic-2026 | M01, tarea 5.4: cadena desde el crudo, fábrica de `ce02_m25` (subida al bucket) y control de fidelidad con C02 | VM `dmeyf-vm-m01c` (`n2-highmem-8`, STANDARD): ≈ 12:05–12:55 UTC; borrada | ≈ 0,8 h de VM (≈ US$ 0,5) | se anota al día siguiente | | Agustina |
| 2-dic-2026 | P01 `peso-de-baja1`: cadena desde el crudo, `cf01` del bucket, fábrica de `cf01_p03` y `cf01_p05` (20 binarios cada uno; el multiclase es el de `cf01`), evaluación; modelos en `gs://agustinarazanov_buckito2026/catalogo/` y resumen en `…/p01/` | VM `dmeyf-vm-p01` (`n2-highmem-8`, STANDARD): ≈ 21:51–22:46 UTC; borrada | ≈ 0,9 h de VM (≈ US$ 0,5) | se anota al día siguiente | | Agustina |
| 2/3-dic-2026 | L01 `limpieza-de-datos-rotos`: cadena desde el crudo, `cf01` del bucket, fábrica de `cf01_lt` (paso 1) y de `cf01_ld` (paso 2; el cierre no mejoró), evaluación de los dos pasos; modelos en `gs://agustinarazanov_buckito2026/catalogo/` y resumen en `…/l01/` | VM `dmeyf-vm-l01` (`n2-highmem-8`, STANDARD): ≈ 22:03–00:41 UTC; borrada | ≈ 2,6 h de VM (≈ US$ 1,5) | se anota al día siguiente | | Agustina |
| 3-dic-2026 | I01 `imputacion-de-faltantes`: cadena desde el crudo, `cf01` del bucket, fábrica de `cf01_i1` y `cf01_i2` (20 + 20 cada uno), evaluación de los dos pasos y tiempo del cálculo de variables; modelos en `gs://agustinarazanov_buckito2026/catalogo/` y resumen en `…/i01/` | VM `dmeyf-vm-i01` (`n2-highmem-8`, STANDARD): ≈ 17:45–20:30 UTC; borrada | ≈ 2,8 h de VM (≈ US$ 1,6) | se anota al día siguiente | | Agustina |
| 3-dic-2026 | P03 `peso-de-baja3`: cadena desde el crudo (con la etiqueta BAJA+3 de `tc03`), `cf01` del bucket, fábrica de `cf01_b3025` y `cf01_b305` (20 binarios cada uno; el multiclase es el de `cf01`), evaluación; modelos en `gs://agustinarazanov_buckito2026/catalogo/` y resumen en `…/p03/` | VM `dmeyf-vm-p03` (`n2-highmem-8`, STANDARD): ≈ 22:05–23:45 UTC; borrada | ≈ 1,7 h de VM (≈ US$ 1,0) | se anota al día siguiente | | Agustina |
| 4-dic-2026 | R01 `regla-de-mejora-con-pliegues`, etapa 1: cadena desde el crudo y, por pliegue (201906 a 201909), las 60 semillas del pool y las 20 de `cf01` (`referencia-pliegue`); después `nulo` en la de 201909; modelos en `gs://agustinarazanov_buckito2026/pliegues/<mes>/cf01/` | 4 VMs `dmeyf-vm-r01-201906` … `dmeyf-vm-r01-201909` (`n2-highmem-8`, STANDARD): ≈ 10:50–12:30 UTC cada una; borradas | ≈ 6,7 h de VM (4 × ≈ 1,7 h; ≈ US$ 3,7) | se anota al día siguiente | | Agustina |
| 4-dic-2026 | R01, etapa 2: fábrica de los nueve brazos en los cuatro pliegues (`brazos`, un renglón de `scripts/r01_vm.sh` por VM), `evaluar` y la sensibilidad a la banda (`experimentos/r01_sensibilidad.py`) en `dmeyf-vm-r01a`; modelos en `…/pliegues/<mes>/<catálogo>/` | 4 VMs `dmeyf-vm-r01a` … `dmeyf-vm-r01d` (`n2-highmem-8`, STANDARD): creadas ≈ 12:33 UTC; `r01b`, `r01c` y `r01d` borradas ≈ 14:38 UTC y `r01a` ≈ 15:40 UTC; las cuatro borradas | ≈ 9,3 h de VM (3 × ≈ 2,1 h y ≈ 3,1 h; ≈ US$ 5,1) | se anota al día siguiente | | Agustina |
| 4-dic-2026 | V01 `variables-de-tendencia-y-evento`, humo: cadena desde el crudo y una semilla de `cf01_vt` en el pliegue de 201906 (`scripts/r01_vm.sh humo`), en carpeta descartable | VM nueva `n2-highmem-8` (STANDARD): ≈ 14:38–14:52 UTC; borrada | ≈ 0,2 h de VM (≈ US$ 0,1) | se anota al día siguiente | | Agustina |
| 4-dic-2026 | V01, brazos y evaluación: cadena desde el crudo y fábrica del binario de `cf01_vt`, `cf01_vr` y `cf01_ve` en los cuatro pliegues (20 semillas; modelos en `gs://agustinarazanov_buckito2026/pliegues/<mes>/<brazo>/`), y evaluación en la VM de `cf01_vt` (resumen en `…/v01/v01_variables.json`) | Tres VMs nuevas `n2-highmem-8` (STANDARD), una por brazo: `cf01_vt` ≈ 14:53–17:08 UTC (brazo hasta ≈ 16:17, evaluación 16:52–≈ 17:08), `cf01_vr` ≈ 14:53–16:17 UTC, `cf01_ve` ≈ 15:43–16:50 UTC; borradas | ≈ 4,8 h de VM (≈ US$ 2,6) | se anota al día siguiente | | Agustina |
| 4-dic-2026 | A01 `reajuste-mensual`: reajuste contra estático con los modelos de los pliegues de `cf01` (`scripts/a01_vm.sh ruido` y, después de commitear el ruido, `medir`); no entrena nada; resúmenes en `gs://agustinarazanov_buckito2026/a01/` | VM `dmeyf-vm-a01` (`n2-highmem-8`, STANDARD): ≈ 14:38–16:20 UTC; borrada | ≈ 1,7 h de VM (≈ US$ 0,9) | se anota al día siguiente | | Agustina |
| 4-dic-2026 | `reajuste-mensual`, grupo 8 (`scripts/reajuste_vm.sh`): equivalencia del reajuste de 201909 con su pliegue, control de tiempo de `cf01_rj` en 202001 y 202006 y ensayo 202001–202006 con `cf01_rj` y con `cf01`; resúmenes en `gs://agustinarazanov_buckito2026/reajuste/` | VM `dmeyf-vm-rj` (`n2-highmem-8`, STANDARD): ≈ 17:22–19:25 UTC; borrada | ≈ 2,1 h de VM (≈ US$ 1,1) | se anota al día siguiente | | Agustina |
| 5-dic-2026 | R02 `remedicion-sobre-m25`, etapa 1: cadena desde el crudo y, por pliegue (201906 a 201909), las 60 semillas del pool con la receta de `cf01_m25` (`scripts/r02_vm.sh referencia-pliegue`; las 20 del catálogo se copian de R01); después `nulo` en la de 201909; modelos en `gs://agustinarazanov_buckito2026/r02/pliegues/<mes>/cf01_m25/` | 4 VMs `dmeyf-vm-r02-201906` … `dmeyf-vm-r02-201909` (`n2-highmem-8`, STANDARD): 00:20–01:02 UTC las tres primeras y 00:20–01:15 UTC la de 201909; borradas | ≈ 3,0 h de VM (≈ US$ 1,6) | se anota al día siguiente | | Agustina |
| 5-dic-2026 | R02, etapa 2: cadena desde el crudo y fábrica de `cf01_m25_p05`, `cf01_m25_b305` y `cf01_m25_s2` en los cuatro pliegues (`scripts/r02_vm.sh brazos`, 20 semillas; modelos en `gs://agustinarazanov_buckito2026/r02/pliegues/<mes>/<catálogo>/`), y `evaluar` en la de `cf01_m25_s2` (resumen en `…/r02/r02_pliegues.json`) | 3 VMs `dmeyf-vm-r02-cf01-m25-p05`, `-b305` y `-s2` (`n2-highmem-8`, STANDARD): 15:47–16:27 UTC las dos primeras y 15:47–16:37 UTC la de `s2`; borradas | ≈ 2,2 h de VM (≈ US$ 1,2) | se anota al día siguiente | | Agustina |
| 5 y 6-dic-2026 | `activar-cf01-m25`, grupo 2 (`scripts/activar_vm.sh`): control de tiempo de `cf01_m25` en 202001 y 202006 y ensayo 202001–202006 con `cf01_m25`, sin comparar con `cf01`; resúmenes en `gs://agustinarazanov_buckito2026/activar/`. El primer control (5-dic, 17:10 UTC) falló sin medir (`KeyError('arboles')`, decisión 8 del cambio) y **la VM quedó prendida sin uso ≈ 22 h** mientras se decidía el arreglo: tendría que haberse borrado al parar | VM `dmeyf-vm-activar` (`n2-highmem-8`, STANDARD): 5-dic 17:01 UTC – 6-dic 15:50 UTC; borrada | ≈ 22,8 h de VM (≈ US$ 12,5; ≈ 1 h de trabajo) | se anota al día siguiente | | Agustina |
| 6/7-dic-2026 | `clase-con-cf01-m25`: `produccion` rehecho con `clase-cf01-m25-v6` y `cf01_m25` (seis meses desde la etiqueta) y su restauración contra el Postgres local; copia del respaldo de la `v5` en `gs://agustinarazanov_buckito2026/archivo/produccion-v5/` (1,5 GB) | VM `dmeyf-produccion-v6` (`n2-highmem-8`, STANDARD): 00:00–00:27 UTC del 7-dic; borrada | ≈ 0,45 h de VM (≈ US$ 0,3) y 1,5 GB de bucket | se anota al día siguiente | | Agustina |
| 7-dic-2026 | `graficos-de-calidad` y `todos-los-meses`: `produccion` rehecho con `clase-cf01-m25-v7` y `cf01_m25_t10_rj` (seis meses desde la etiqueta, el reentrenamiento en cada uno) y su restauración contra el Postgres local; copia del respaldo de la `v6` en `gs://agustinarazanov_buckito2026/archivo/produccion-v6/` (1,37 GiB); tablero desplegado desde `main` (`c354f59`, revisión `dmeyf-tablero-00034-8ph`) | VM `dmeyf-produccion-v7` (`n2-highmem-8`, STANDARD): creada ≈ 17:30–17:40 hora local, corrida 20:41–21:39 UTC, borrada ≈ 18:50 hora local; Cloud Build y Cloud Run (un armado y una revisión) | ≈ 1,3 h de VM (≈ US$ 0,7), 1,37 GiB de bucket y un armado de Cloud Build | se anota al día siguiente | | Agustina |
| 7-dic-2026 | `todos-los-meses`, TM01 etapa 1, RE01 (N = 6), evaluación de la etapa 2 y W01, y fábrica de `cf01_m25_t10` (`scripts/tm01_vm.sh referencia-201910`, `nulo`, `rodante`, `evaluar`; `entrenamiento.fabrica --catalogo cf01_m25_t10 --subir`) | `dmeyf-vm-tm01-e1` (`n2-highmem-8`, STANDARD): lanzada después del commit `76f519c` (10:52 hora local), creada ≈ 10:57, borrada 14:00 | ≈ 3,1 h de VM (≈ US$ 1,7) | se anota al día siguiente | | Agustina |
| 7-dic-2026 | `todos-los-meses`, TM01 etapa 2 y W01 (`tm01_vm.sh brazos` y `ventanas`): los brazos del pliegue de 201910 y las dos ventanas cortas | primera tanda ≈ 10:53–10:57: `-a` y `-b` borradas sin usar a las 11:01 (≈ 8 min cada una), `-c` falló la configuración de SSH al crearse y se borró a las 11:55 (≈ 1 h); segunda tanda: `-a` y `-b` creadas ≈ 11:30 (registro de creación hasta 11:37), borradas 12:22 y 12:42; `-c` recreada ≈ 11:55 (registro hasta 12:00), borrada 12:32 (hora local); todas borradas | ≈ 4,0 h de VM (≈ US$ 2,2) | se anota al día siguiente | | Agustina |
| 7-dic-2026 | `todos-los-meses`, TR01: equivalencias, tiempo, control de tiempo y ensayo 202001–202006 (`scripts/tr01_vm.sh`) | `dmeyf-vm-tr01` (`n2-highmem-8`, STANDARD): registro de creación hasta 13:20 (creada ≈ 13:13), borrada 16:28 (hora local) | ≈ 3,3 h de VM (≈ US$ 1,8) | se anota al día siguiente | | Agustina |
| 7-dic-2026 | `todos-los-meses`, RE01 con N = 8, descriptivo (`scripts/tm01_vm.sh rodante 8`; resumen en `resultados/re01_rodante_n8.json`) | `dmeyf-vm-re01` (`n2-highmem-8`, STANDARD): creada ≈ 16:43, corrida 16:56–17:15, borrada ≈ 17:18 (hora local) | ≈ 0,6 h de VM (≈ US$ 0,3) | se anota al día siguiente | | Agustina |
| 7-dic-2026 | `todos-los-meses`, total de las VMs del cambio (horarios aproximados: fin de los registros de creación y de borrado en la notebook; la creación tarda ≈ 5–10 min) | 10 VMs, a lo sumo 4 a la vez | **≈ 10,9 VM-hora de las 16 del tope** (≈ US$ 6,0; la estimación del § 47 era ≈ 10,5); con `dmeyf-produccion-v7` (≈ 1,3 h, la `v7`), ≈ 12,2 VM-hora (≈ US$ 6,7), dentro del tope | | | Agustina |
| 7-dic-2026 | EP01 `estrategias-del-podio`: cadena desde el crudo y fábrica de los segundos modelos en los cuatro pliegues (`scripts/ep01_vm.sh brazo cf01_m25_s2mc`, multiclase, y `brazo cf01_m25_z`, binario con los montos en rango de cero fijo; 20 semillas; modelos en `gs://agustinarazanov_buckito2026/ep01/pliegues/<mes>/<catálogo>/`), y `evaluar` en la de `cf01_m25_z` (resumen en `…/ep01/ep01_podio.json`) | 2 VMs `n2-highmem-8`, STANDARD: ≈ 1 h 15 min la del multiclase y ≈ 1 h 20 min la de `cf01_m25_z` con la evaluación; borradas | ≈ 2,6 h de VM (≈ US$ 1,4) | se anota al día siguiente | | Agustina |
| 7-dic-2026 | S01 `modelo-de-respaldo` (`scripts/s01_vm.sh`): cadena desde el crudo y fábrica de `cf01_m25_sh` y `cf01_m25_shr` en los cuatro pliegues (modelos en `gs://agustinarazanov_buckito2026/r02/pliegues/<mes>/<brazo>/`), y en la de `shr` las mediciones de meses sanos (`evaluar`) y rotos (`inyectar`; resúmenes en `…/s01/`) | 2 VMs `dmeyf-vm-s01-sh` y `dmeyf-vm-s01-shr` (`n2-highmem-8`, STANDARD): ≈ 20 min la de `sh` y ≈ 2 h la de `shr`; borradas | ≈ 2,5 h de VM (≈ US$ 1,4) | se anota al día siguiente | | Agustina |
| 7-dic-2026 | H01 `busqueda-de-hiperparametros`, etapas 1 a 3 (`scripts/h01_vm.sh`): cadena desde el crudo y, en paralelo, curva del pool y σ_fuera (`rondas-existentes`, `sigma-fuera`), curva larga (`rondas-largas`) y estudio de Optuna de 60 pruebas con las rondas de la elegida (`buscar`, `rondas-elegida`); estudio en `gs://agustinarazanov_buckito2026/h01/h01_estudio.db` | 3 VMs `dmeyf-vm-h01-e1`, `-e2` y `-e3` (`n2-highmem-8`, STANDARD): ≈ 20 min, ≈ 30 min y ≈ 2,5 h, más la creación; borradas | ≈ 3,5 h de VM (≈ US$ 1,9) | se anota al día siguiente | | Agustina |
| 7-dic-2026 | H01, confirmación: cadena desde el crudo y fábrica de `cf01_m25_hr` y `cf01_m25_hb` en los cuatro pliegues (20 semillas; modelos en `gs://agustinarazanov_buckito2026/h01/pliegues/<mes>/<catálogo>/`), y `evaluar cf01_m25_hr cf01_m25_hb` en la de `hr` (resumen en `…/h01/h01_busqueda.json`). Con las etapas, ≈ 5,5 de las 30 VM-hora del tope (§ 41, punto 12) | 2 VMs `dmeyf-vm-h01-hr` (≈ 10:20–11:25 UTC: fábrica ≈ 45 min y evaluación ≈ 10 min) y `dmeyf-vm-h01-hb` (≈ 10:20–11:15 UTC; la fábrica terminó 11:01) (`n2-highmem-8`, STANDARD); borradas | ≈ 2,0 h de VM (≈ US$ 1,1) | se anota al día siguiente | | Agustina |
| 8-dic-2026 | MB01 `modelos-mas-baratos`, paso 1: reloj de `cf01_m25` y de `cf01_m25_c10` en la ventana sintética de 17 meses (`scripts/mb01_vm.sh tiempo`; § 50) | 1 VM `dmeyf-vm-mb01-tiempo` (`n2-highmem-8`, STANDARD; 01:01–01:40 UTC); borrada | ≈ 0,65 h de VM (≈ US$ 0,36); acumulado del cambio ≈ 0,65 de los topes de 6 (medir) y 12 VM-hora | se anota al día siguiente | | Agustina |
| 8-dic-2026 | MB01, paso 2: ruido nulo con los pools de `cf01_m25` (`scripts/mb01_vm.sh nulo`; § 50) | 1 VM `dmeyf-vm-mb01-nulo` (`n2-highmem-8`, STANDARD; 01:45–02:14 UTC); borrada | ≈ 0,5 h de VM (≈ US$ 0,28); acumulado del cambio ≈ 1,15 de los topes de 6 y 12 VM-hora | se anota al día siguiente | | Agustina |
| 8-dic-2026 | MB01, paso 2: pools de `cf01_m25_c10` en los cinco pliegues (`scripts/mb01_vm.sh pool`, 60 semillas; `gs://agustinarazanov_buckito2026/mb01/pliegues/`) y la regla (`scripts/mb01_vm.sh evaluar`; § 50: no se adopta) | 2 VMs `dmeyf-vm-mb01-a` (02:19–03:29 UTC: pool de 201906–201908 y evaluar) y `dmeyf-vm-mb01-b` (02:19–03:07 UTC: pool de 201909–201910) (`n2-highmem-8`, STANDARD); borradas | ≈ 2,0 h de VM (≈ US$ 1,1) | se anota al día siguiente | | Agustina |
| 8-dic-2026 | `modelos-mas-baratos`, total de las VMs del cambio | 4 VMs, a lo sumo 2 a la vez | **≈ 3,15 VM-hora** (≈ US$ 1,7) de los topes de 6 (medir) y 12; no se adoptó, así que no hubo VMs de adopción | | | Agustina |
| 28-nov-2026 | Tablero en Cloud Run (`dmeyf-tablero`, escala a cero), bucket público del reporte | Cloud Run, Cloud Build, Artifact Registry, `gs://dmeyf-reporte-…` | por uso | se anota al día siguiente | | Agustina |

## Recursos y acceso

Lo que existe en el proyecto `proj-uba-261012163242176` (región `northamerica-northeast2`) y quién puede qué.

| Recurso | Qué es | Lo crea |
| --- | --- | --- |
| `dmeyf-registro` | Cloud SQL POSTGRES_17, `db-f1-micro`, base `dmeyf`; solo por el conector, con identidad de Google | `bash scripts/nube_crear.sh` (una vez, la administradora) |
| `dmeyf-vm@…` | cuenta de servicio de las VMs: bucket de datos, conexión a la base y logs; nada más (no crea ni borra recursos) | `scripts/nube_crear.sh` |
| VMs `n2-highmem-8` | se crean, se usan y se borran; corren con `dmeyf-vm` | `bash scripts/vm.sh crear <nombre>` |
| `gs://agustinarazanov_buckito2026/` | catálogos (`catalogo/<nombre>/`), historia, salidas y exportaciones | ya existía |
| `dmeyf-despliegue@…` y el pool `github` | despliegue del tablero desde GitHub Actions, solo desde `main` (§ Despliegue automático del tablero) | `bash scripts/tablero_ci_crear.sh` |

**Base: tres roles y un esquema por entorno** (`pipeline_competencia02/acceso.py`, decisión 12 del diseño):

| Rol | Quién | Puede |
| --- | --- | --- |
| `operador` | la cuenta `dmeyf-vm` | escribir los entornos compartidos (`produccion`, `ensayo`, `medicion_<n>`): son esquemas suyos |
| `lector` | cada integrante | leer los entornos compartidos; escribe solo en su `pruebas_<usuario>` |
| `tablero` | la cuenta del tablero (Cloud Run) | leer todo (`pg_read_all_data`); no escribe |

`produccion` se escribe solo desde una VM. `registro.py` escribe con el rol dueño del esquema (`SET ROLE operador`),
así las tablas quedan de `operador` y `lector` las lee, incluidas las de migraciones futuras.

**El tablero lee todo.** El rol `tablero` es miembro de `pg_read_all_data`, el rol predefinido de Postgres que lee
todas las tablas de todos los esquemas, también las que se creen después (`acceso roles` y `acceso tablero`; `acceso.dar_lectura_al_tablero`). Así el tablero
muestra cada esquema con registro (los compartidos y los `pruebas_<usuario>`) sin dar permisos por esquema ni por
tabla: no hay ningún paso al crear un entorno ni al agregar una tabla. La cuenta del tablero se hace miembro del rol
una sola vez (`acceso tablero <usuario>`, desde `scripts/tablero_desplegar.sh`). Solo lee: no puede escribir nada.

*Lo que se resigna* (decidido con Agustina el 1-dic): la base ya no le impide al tablero leer `control_calidad` y
`envios`, que tienen números de cliente. Que el público no los vea lo asegura el servidor: consulta tablas y columnas
fijas, y el modo público devuelve una lista cerrada de campos (`pruebas/test_tablero.py`,
`test_publico_en_todas_las_direcciones`). Se prefirió por simplicidad sobre la alternativa de dar permisos tabla por
tabla al migrar.

**Dar acceso a un integrante** (la administradora, una vez por persona):

```bash
bash scripts/acceso.sh <email> <usuario>     # proyecto: VMs, IAP, bucket, Cloud SQL; base: lector y pruebas_<usuario>
```

Y el integrante, en su notebook: `gcloud auth login` y `gcloud auth application-default login` (el conector de
Cloud SQL usa estas últimas). Comprobación: `python -m pipeline_competencia02.registro ping`.

Preparar los entornos compartidos y la cuenta de las VMs (hecho el 28-nov):

```bash
python -m pipeline_competencia02.acceso entorno produccion ensayo
python -m pipeline_competencia02.acceso vm dmeyf-vm@proj-uba-261012163242176.iam
```

## Despliegue automático del tablero

En cada push a `main` que cambie algo de lo que entra en la imagen (la carpeta `pipeline_competencia02/tablero/`
entera, `registro.py`, `config.py`, `Dockerfile`, `requirements-tablero.txt` o el propio workflow;
`pruebas/test_imagen_tablero.py` comprueba que la lista cubra todo lo que importa el servidor), el workflow
`.github/workflows/tablero.yml` despliega una revisión nueva de `dmeyf-tablero` con `gcloud run deploy --source .`
(tarea 8.12), en tres pasos (`tablero-unico`, decisión 8):

1. **Candidata sin tráfico:** `--no-traffic --tag=candidata`. La revisión nueva queda con su propia dirección
   (`https://candidata---dmeyf-tablero-….run.app`) y el enlace público sigue en la anterior.
2. **Prueba de humo** contra esa dirección: `bash scripts/tablero_humo.sh <dirección>` (`/`, `/api/entornos`,
   `/api/estado` y `/api/reporte` del entorno más reciente, con 200 y JSON, y `/api/estado` en modo público: sin quién
   corrió, la máquina, trazas ni errores).
3. **Recién entonces, el tráfico:** `gcloud run services update-traffic dmeyf-tablero --to-latest`. Si la prueba de
   humo falla, el workflow se corta en rojo y el enlace sigue sirviendo la revisión anterior.

El mismo despliegue fija `DMEYF_REPORTES` (de dónde lee el reporte publicado) y quita `DMEYF_TABLERO_ENTORNOS`, que ya
no existe; las dos opciones son idempotentes. Por qué así:

- **Sin claves en el repo** (es público): Workload Identity Federation. GitHub firma un token por corrida y Google lo
  cambia por la identidad de la cuenta `dmeyf-despliegue` solo si viene de `MLDEVGIT/dmeyf-pipeline` y de
  `refs/heads/main` (condición del proveedor `github` del pool `github`). Un PR o un fork no obtiene credenciales,
  aunque alguien cambie el workflow.
- **Permisos mínimos:** `dmeyf-despliegue` tiene `run.sourceDeveloper` (subir el código, armar la imagen, desplegar) y
  `serviceusage.serviceUsageConsumer` en el proyecto, y `iam.serviceAccountUser` solo sobre `dmeyf-tablero` (la cuenta
  con la que corre el servicio) y sobre la cuenta de Compute (con la que Cloud Build arma la imagen). No toca la base
  ni los buckets de datos.
- **Solo el código y el origen del reporte:** la cuenta del servicio, el modo público y las instancias mínimas los
  fija `scripts/tablero_desplegar.sh`, y `gcloud run deploy` los conserva al no pasarlos; así un merge el día de la
  clase no apaga la instancia siempre encendida.
- **Pruebas antes de desplegar:** el workflow corre primero las mismas pruebas que cada PR (`pruebas.yml`, como
  workflow reutilizable) y despliega solo si pasan.
- **Candidata antes del tráfico:** `main` despliega solo y el día de la clase el tutor mira este enlace; probar la
  revisión con su propia dirección cuesta un paso y evita que un merge deje el enlace roto. Vuelta atrás a mano:
  `docs/OPERACION.md` § Síntoma → causa → comando.
- **Sin pasos a mano por entorno:** el rol `tablero` lee todo (§ Recursos y acceso); los entornos no se listan en el
  servicio.

Se crea una vez, como administradora: `bash scripts/tablero_ci_crear.sh` (idempotente).

## Caché del bucket público del reporte

Comprobado el 30-nov-2026 con un objeto de prueba (`gs://dmeyf-reporte-…/prueba_cache/index.html`, ya borrado), para
la decisión 3 de `tablero-unico`:

| Lectura (después de reemplazar el objeto: generación 1796091263374802 → 1796091271308950) | `cache-control` | Generación servida |
| --- | --- | --- |
| Dirección pública `storage.googleapis.com/<bucket>/<objeto>`, anónima | `public, max-age=3600` (`age: 7`) | la vieja |
| API JSON `…/o/<objeto>?alt=media`, anónima | `public, max-age=3600, must-revalidate` | la vieja |
| API JSON `?alt=media` **con** `Authorization: Bearer` | `public, max-age=3600, must-revalidate` (`age: 6`) | la vieja |
| API JSON `?fields=generation` (metadatos), anónima o con credenciales | `private, max-age=0, must-revalidate` | la nueva |
| API JSON `?alt=media&generation=<n>`, anónima o con credenciales | `public, max-age=3600, must-revalidate` | la pedida (la nueva) |

Conclusiones:

- **Las credenciales no saltean la caché.** Lo que la saltea es pedir la generación exacta, que se toma de los
  metadatos (nunca se cachean). El tablero lee así, sin credenciales: el bucket ya es público, y la cuenta
  `dmeyf-tablero` no necesita ningún permiso sobre él.
- **`Cache-Control: no-store` al subir** hace que la dirección pública muestre el reemplazo enseguida (probado con
  `prueba_cache2`: subidas 1 y 2 con `--cache-control=no-store`; la lectura anónima devolvió la 2 al instante). Pero
  un objeto que ya quedó en la caché con `max-age=3600` se sigue sirviendo viejo hasta que vence, aunque se lo resuba
  con `no-store` (probado: dos resubidas en 30 s, siempre la versión 1). La primera subida con `no-store` puede tardar
  hasta una hora en verse; desde ahí, ninguna.
- `ensayo_general` lo sube la `v3`, sin `no-store`: su dirección pública puede ir hasta una hora atrás (`produccion`,
  rehecho con la `v4` el 1-dic, ya sube con `no-store`). El tablero no, porque pide la generación.

## Alerta de presupuesto y cierre antes del vencimiento

**Alerta (creada el 28-nov-2026):** presupuesto «dmeyf-pipeline credito» de US$ 256 sobre el proyecto, con avisos por
mail a la administradora de la cuenta de facturación al 50 %, 80 % y 100 % (`gcloud billing budgets list
--billing-account=018E4A-1B7B95-E7B80C`).

**Cierre (el crédito vence el 10-ene-2027; con él se van la base, el tablero y los enlaces).** Fechas y comandos:

| Fecha | Qué | Comando |
| --- | --- | --- |
| 20-dic-2026 (después del video) | bajar el bucket de datos (historia, salidas, exportaciones, catálogos) | `gcloud storage rsync --recursive gs://agustinarazanov_buckito2026 ~/datos/archivo/dmeyf-bucket-2026-12-20` |
| 20-dic-2026 | última exportación de cada esquema y el reporte | `for e in produccion ensayo; do python -m pipeline_competencia02.registro exportar --entorno $e --destino ~/datos/archivo/dmeyf-base-2026-12-20/$e; done` |
| 20-dic-2026 | copia del reporte público | `gcloud storage cp -r gs://<bucket del reporte> ~/datos/archivo/dmeyf-reporte-2026-12-20` |
| 5-ene-2027 | borrar el tablero y la base | `gcloud run services delete dmeyf-tablero --region=northamerica-northeast2` y `gcloud sql instances patch dmeyf-registro --no-deletion-protection && gcloud sql instances delete dmeyf-registro` |
| 5-ene-2027 | borrar las VMs que hayan quedado | `bash scripts/vm.sh lista` y `bash scripts/vm.sh borrar <nombre>` |
