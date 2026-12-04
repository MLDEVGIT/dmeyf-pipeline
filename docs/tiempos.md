# Tiempos de la corrida mensual

El límite es de 15 minutos por mes (900 s) y **no hay techo propio** desde el 3-dic-2026 (cambio
`sin-techo-propio`). El techo de 600 s rigió del 2 al 3-dic (cambio `techo-de-600-segundos`) y antes era la mitad del
límite, 450 s (decisión 9 de `esqueleto-del-pipeline`); las mediciones de abajo anteriores al 3-dic se compararon contra
esos números y los conservan. Todo se mide con el reloj de pared del proceso `mensual`, desde
antes de lanzarlo (arranque, imports y copia de la entrada) hasta que termina (salida publicada y reporte regenerado).

## 202001 en una `n2-highmem-8`, tres catálogos, 4 y 8 hilos (tarea 3.6)

`scripts/medir_tiempos_catalogos.py --mes 202001 --catalogos <tc01> <ce02> <ce02_b20m10> --repeticiones 2 --hilos 4 8`
el 28-nov-2026 en `dmeyf-vm-1` (8 vCPU, 4 núcleos físicos, 62,8 GB, Ubuntu 24.04), con los catálogos generados por la
fábrica. Orden alternado (A B C … C B A) para compensar la deriva de la máquina. Datos completos en
`resultados/t02_tiempos_vm_202001.json`.

| Catálogo | Modelos | 4 hilos (s) | 8 hilos (s) | ¿Entra en 450 s? |
| --- | --- | --- | --- | --- |
| `tc01` | 5 + 5 | 51,4 · 52,4 | 39,0 · 39,3 | sí |
| `ce02_b20m10` | 20 + 10 | 95,0 · 93,6 | 65,7 · 67,2 | sí |
| `ce02` | 20 + 20 | 144,0 · 144,7 | 94,6 · 93,6 | **sí, con 4,8 veces de margen** |

Tiempos por etapa (primera repetición, en segundos):

| Etapa | tc01 4h | tc01 8h | b20m10 4h | b20m10 8h | ce02 4h | ce02 8h |
| --- | --- | --- | --- | --- | --- | --- |
| recepcion | 0,2 | 0,2 | 0,2 | 0,2 | 0,2 | 0,2 |
| validacion | 4,4 | 4,4 | 4,4 | 4,4 | 4,5 | 4,4 |
| perfil | 0,9 | 0,9 | 0,9 | 0,9 | 0,9 | 0,9 |
| features | 8,7 | 8,5 | 9,4 | 9,2 | 8,7 | 8,6 |
| carga de modelos | 0,2 | 0,2 | 0,6 | 0,6 | 1,0 | 1,0 |
| inferencia binario | 5,9 | 4,0 | 23,1 | 15,8 | 23,5 | 16,0 |
| inferencia multiclase | 24,2 | 13,8 | 49,2 | 27,3 | 98,2 | 56,2 |
| lectura y conversión | 3,3 | 3,3 | 3,4 | 3,4 | 3,4 | 3,5 |
| estrategias + escritura | 1,0 | 1,0 | 1,1 | 1,1 | 1,2 | 1,2 |
| hasta publicar | 49,5 | 37,1 | 93,0 | 63,7 | 142,1 | 92,7 |

**Los scores no dependen de los hilos:** en los tres catálogos la salida de 4 y de 8 hilos tiene el mismo sha256
(`misma_salida_con_todos_los_hilos` en el resumen).

**Conclusión.** El catálogo de 20 + 20 entra con margen en la VM, así que es el de la clase (decisión 9 del diseño;
`ce02_b20m10` queda de respaldo). La corrida usa por defecto todos los hilos de la máquina (8 en la VM; se pisan con
`DMEYF_HILOS`). La inferencia del multiclase es la etapa más larga (60 % del mes con
`ce02`). La notebook de Martín tardaba 432–730 s con 20 + 20: la VM es unas 5 veces más rápida.

## El tiempo no crece con la historia (6.11)

Con el tc01 fabricado, en la secuencia 202001–202006 de la VM: el mes 1 tardó 51,5 s y el mes 6 56,1 s
(`resultados/i08_secuencia_tc01_fabricado_202001_202006.json`); con la CPU compartida con la fábrica, 87,8 y 96,1 s. La
historia que crece suma unos segundos por mes en la validación y las variables; el resto depende de los clientes del
mes. Hasta el 3-dic, una corrida que publicaba después del techo propio dejaba el aviso `tiempo_cerca_del_limite`; se
borró (política versión 8) y el reporte y el tablero muestran el total del mes contra los 900 s. La prueba de un mes
completo contra el límite es `scripts/control_de_tiempo.py --limite 900`, que informa los segundos que sobran
(`sobra_s`).

## El catálogo congelado: `cf01` (7.7)

`scripts/control_de_tiempo.py --catalogo cf01` en `dmeyf-vm-1` (con la CPU libre, 8 hilos): **202001 en 110,1 s**
(108,0 hasta publicar) y **202006 en 122,6 s** (120,5). Entra con margen (450 s, el techo de entonces; también en
600 s). Son unos 15 s más que `ce02` por la etapa `calidad` (proporciones de la historia y PSI) y el tratamiento antes
de lags y deltas. Es el tiempo de referencia del catálogo de la clase.

## Ensayo general de la clase (10.5, 30-nov)

`scripts/ensayo_general.sh` en `dmeyf-vm-4` (`n2-highmem-8`, 8 hilos), desde `clase-cf01-v3` y con `cf01`, contra
Cloud SQL (esquema `ensayo_general`): carpeta hasta 202003 con `correr_meses`, y después 202004, 202005 y 202006
copiados a mano en `input/` y procesados de a uno con `mensual`, seguidos desde otra máquina por el tablero público.

| Mes | Pared del proceso (s) | Desde la entrada (s) | Hasta publicar (s) | Corrida en el registro (s) |
| --- | --- | --- | --- | --- |
| 202001 | | | | 122,8 |
| 202002 | | | | 126,1 |
| 202003 | | | | 128,4 |
| 202004 | 133 | 131,7 | 116,2 | 130,2 |
| 202005 | 135 | 132,7 | 117,4 | 131,3 |
| 202006 | 140 | 138,1 | 122,3 | 136,6 |

La inferencia del multiclase es la etapa más larga (58–59 s), después el binario (17 s), `calidad` (14 s) y `features`
(13–17 s). El mes más largo usa el 31 % de los 450 s de margen de entonces (el 23 % de los 600 s del techo del 2 al 3-dic;
contra los 900 s de hoy, el 15 %). Las seis salidas tienen el mismo sha256 que las de `produccion` (mismo código y catálogo), y
`produccion` no cambió: las mismas filas en la base y los mismos objetos en el bucket antes y después. La etapa `respaldo` subió el reporte (`gs://dmeyf-reporte-…/ensayo_general/index.html`) al
terminar cada mes.

## Reajuste mensual: tiempo por semilla y cantidad de semillas (`reajuste-mensual`, tareas 2.1 y 2.2)

Escrito el 4-dic sin ninguna ganancia a la vista. **Provisorio**: los segundos por semilla son los de la fábrica en la
etapa 1 de R01 (`docs/PLAN_PRUEBAS.md` § 36), una `n2-highmem-8` por pliegue; lo fijo y el resto del mes son
estimaciones hasta `scripts/control_de_tiempo.py --catalogo cf01_rj --limite 900` (tarea 8.2).

| Meses de train | Pliegue (validación) | Segundos por semilla del binario | De dónde sale |
| --- | --- | --- | --- |
| 2 (201903–201904) | 201906 | ≈ 26 | § 36; `entrenar_s` de `gs://<bucket>/pliegues/201906/cf01/fabrica_cf01.json` |
| 3 (201903–201905) | 201907 | ≈ 38 | ídem, `pliegues/201907/cf01/` |
| 4 (201903–201906) | 201908 | ≈ 47 | ídem, `pliegues/201908/cf01/` (los 60 del pool; los 20 del catálogo se copiaron) |
| 5 (201903–201907) | 201909 | ≈ 57 (**t₅**) | ídem, `pliegues/201909/cf01/` |

Son ≈ 10 a 12 s por semilla y por mes de train. Lo fijo de la fábrica (leer los meses y armar la matriz) está en
`carga_s` de esos mismos archivos; todavía no se copió acá: `scripts/a01_vm.sh` lo imprime al bajar los pliegues
(«tiempos de la fábrica»). En la corrida lo fijo es otro (lee `features/<mes>.parquet` ya calculadas): **f ≈ 60 s es
una estimación**.

    s₀ = min(20, ⌊(0,75·(plazo − T_antes) − f) / t₅⌋) = ⌊(0,75·(680 − 45) − 60) / 57⌋ = ⌊7,30⌋ = 7

| Cantidad | Valor | Estado |
| --- | --- | --- |
| t₅ | 57 s | medido en la fábrica (§ 36); en la corrida, por medir |
| T_antes (hasta tener las variables) | 45 s | estimado de `cf01` (arriba) |
| f (lo fijo del reajuste) | 60 s | estimado |
| plazo | 680 s = 900 − 100 − 120 | estimado (T_después ≈ 100 s por medir) |
| **s₀** | **7** | provisorio; es el de `catalogo/estrategias_cf01_rj.json` |
| Mes completo estimado | 45 + 60 + 7·57 + 100 ≈ 604 s | por medir (8.2) |

**Viabilidad (2.2): se sigue.** El mínimo es 5 semillas. Con estos números s₀ = 7, y s₀ ≥ 5 se sostiene mientras lo
fijo no pase de 191 s o, con f = 60 s, mientras la semilla no pase de 83 s. Si la medición de la VM diera menos de 5,
el cambio se detiene (sin muestreo: es otra decisión).
