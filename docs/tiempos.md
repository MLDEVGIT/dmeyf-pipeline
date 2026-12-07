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

Escrito el 4-dic sin ninguna ganancia a la vista, **antes de medir en la VM** (lo medido está en la sección
siguiente y es lo que vale): los segundos por semilla son los de la fábrica en la etapa 1 de R01
(`docs/PLAN_PRUEBAS.md` § 36), una `n2-highmem-8` por pliegue; lo fijo y el resto del mes eran estimaciones.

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
| **s₀** | **7** | el de `catalogo/estrategias_cf01_rj.json`; confirmado por la medición (abajo) |
| Mes completo estimado | 45 + 60 + 7·57 + 100 ≈ 604 s | medido: 564 a 610 s (abajo) |

**Viabilidad (2.2): se sigue.** El mínimo es 5 semillas. Con estos números s₀ = 7, y s₀ ≥ 5 se sostiene mientras lo
fijo no pase de 191 s o, con f = 60 s, mientras la semilla no pase de 83 s. Si la medición de la VM diera menos de 5,
el cambio se detiene (sin muestreo: es otra decisión).

Lo de arriba es lo que se escribió **antes de medir** y queda como estaba. Lo medido, abajo.

## Reajuste mensual: tiempo y memoria medidos en la VM (`reajuste-mensual`, tareas 8.1 a 8.3; 4-dic)

Una `n2-highmem-8` nueva (`dmeyf-vm-rj`), rama `agustina/reajuste-mensual` en a13622f, `scripts/reajuste_vm.sh`
(`equivalencia`, `tiempo` y `ensayo`, en ese orden; corrió como estaba escrito). Respaldo:
`resultados/reajuste_equivalencia.json`, `reajuste_tiempo.json` y `reajuste_ensayo.json`. Catálogo `cf01_rj` tal cual
está versionado: 7 semillas, plazo de 680 s. **No se calculó ninguna ganancia con 2020.**

**Equivalencia con el pliegue (8.1).** El reajuste de 201909 (ventana 201903–201907, 636.724 filas, 6.558 positivos)
dio **los mismos siete modelos que el pliegue de 201909 de `cf01`: mismo sha256 en las siete semillas**, diferencia de
puntaje 0,0. Tardó 430,1 s: 15,4 s de carga y entre 57,9 y 58,7 s por semilla (407,3 s las siete); lo fijo del proceso
es entonces ≈ 23 s. Pico de memoria del proceso: 6.376 MB.

**Preparar la carpeta (fuera del tiempo del mes).** `preparar_ejecucion --catalogo cf01_rj --hasta 201912`: 65,2 s en
total, de los cuales 50,3 s son `guardar_variables` (201907–201912); pico de memoria 5.240 MB.

**Un mes en carpeta nueva (8.2, `scripts/control_de_tiempo.py --catalogo cf01_rj --limite 900`).**

| Mes | Total del mes | Sobra de 900 s | Reajuste (proceso hijo) | Filas de la ventana | Pico de memoria del hijo | ¿Disponible? |
| --- | --- | --- | --- | --- | --- | --- |
| 202001 | 564,2 s | 335,8 s | 445,5 s | 668.203 | 6.699 MB | sí, 7 semillas |
| 202006 | 608,4 s | 291,6 s | 477,7 s | 725.812 | 7.218 MB | sí, 7 semillas |

En estas dos corridas el plazo se calculó con el valor por defecto de las etapas siguientes (`despues_medido: false`,
100 s): `control_de_tiempo` prepara una carpeta nueva cada vez y `reajuste.plazo_efectivo` solo mide desde el segundo
mes de una carpeta.

**Ensayo 202001–202006 en una carpeta (8.3).** Las **seis salidas `churn_<mes>.csv` son idénticas byte a byte a las de
`cf01`** corrido en otra carpeta; el reajuste estuvo disponible los seis meses, con 7 semillas.

| Mes | Ventana | Filas | Reajuste, hijo (s) | Etapa `reajuste` (s) | ms por fila | Pico del hijo (MB) | Total del mes (s) | Sobra (s) | Etapas siguientes que usó el plazo (s) | ¿Disponible? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 202001 | 201907–201911 | 668.203 | 447,3 | 449,2 | 0,669 | 6.602 | 564,2 | 335,8 | 100 (sin medir) | sí |
| 202002 | 201908–201912 | 677.905 | 454,0 | 455,9 | 0,670 | 6.694 | 572,8 | 327,2 | 85,3 | sí |
| 202003 | 201909–202001 | 689.059 | 457,1 | 459,0 | 0,663 | 6.812 | 578,6 | 321,4 | 86,5 | sí |
| 202004 | 201910–202002 | 701.824 | 479,7 | 481,6 | 0,684 | 7.050 | 602,9 | 297,1 | 88,6 | sí |
| 202005 | 201911–202003 | 714.504 | 485,7 | 487,6 | 0,680 | 7.083 | 609,5 | 290,5 | 89,9 | sí |
| 202006 | 201912–202004 | 725.812 | 478,3 | 480,2 | 0,659 | 7.193 | 607,9 | 292,1 | 89,9 | sí |

- **El mes más largo: 609,5 s (202005); sobran 290,5 s.** Con `cf01` el mes tarda 110–137 s: el reajuste cuesta
  ≈ 450 a 490 s por mes.
- **Etapas siguientes («después»), medido en la carpeta:** 85,3 s en 202001 y hasta 89,9 s (el mayor que usó el plazo
  desde 202002). El valor por defecto era 100 s. Lo anterior al reajuste (total − etapa − después) da ≈ 30 a 32 s.
- **El tiempo del reajuste sigue a las filas de la ventana:** 0,66 a 0,68 ms por fila con 7 semillas. De 202001 a
  202006 la ventana creció 57.609 filas y el reajuste tardó ≈ 31 s más.

**s₀ con los términos medidos.** La fórmula era s₀ = min(20, ⌊(0,75·(plazo − T_antes) − f) / t₅⌋), o sea: el reajuste
entero tiene que entrar en el 75 % de lo que queda del plazo. Con T_antes ≈ 31 s, eso es 0,75·(680 − 31) = 486,8 s.

| Término | Estimado antes | Medido |
| --- | --- | --- |
| t₅ (segundos por semilla, cinco meses) | 57 | 57,9 a 58,7 con la ventana de 201909 (636.724 filas); crece con las filas |
| f (lo fijo del reajuste) | 60 | ≈ 23 (15,4 de carga) más ≈ 2 de arranque del proceso |
| T_antes | 45 | ≈ 30 a 32 |
| T_después | 100 | 85,3 a 89,9 |
| plazo = 900 − T_después − 120 | 680 | 690 con T_después = 90; **se deja 680**, diez segundos más prudente |
| Reajuste entero con 7 semillas (etapa) | ≈ 459 (60 + 7·57) | 449,2 a 487,6 |

**7 semillas se sostienen, en el borde de la regla del 75 %.** La etapa usó entre el 69 % y el 75 % de lo que quedaba
del plazo: 449,2 s en 202001 y 487,6 s en 202005, que ya pasa por menos de un segundo los 486,8 s de la regla. Dicho
con la fórmula: da 7 en los seis meses del ensayo y daría 6 en cuanto la ventana pase de ≈ 715 mil filas de manera
sostenida. Lo que la regla protege es la reserva del 25 %, no el plazo: en el peor mes medido el reajuste terminó
≈ 161 s antes del plazo (31 + 487,6 = 519 s contra 680). Si el equipo quiere recuperar la reserva para la clase, es
`catalogo derivar --catalogo cf01_rj --semillas 6` (otra huella de catálogo, y repetir tiempo y ensayo); A01 midió
también 5 semillas (más costo de semillas) y no midió 6.

**Tendencia del margen, sin maquillar.** El reajuste tardó ≈ 32 s más en 202006 que en 202001 porque la ventana tiene
más filas, y el total del mes pasó de 564 a ≈ 608 s. Los meses posteriores a 202006 **no están medidos**. Extrapolación
simple, que es solo eso: a ≈ 0,67 ms por fila y si la ventana siguiera creciendo como en el ensayo (≈ 11.500 filas por
mes), en los meses de la clase (202007–202009) el reajuste tardaría ≈ 490 a 510 s y el mes ≈ 615 a 635 s, y en 202108
≈ 595 s y ≈ 715 s. El plazo se alcanzaría con una ventana de ≈ 970 mil filas. La cantidad de clientes de 2021 no se
miró: si crece más rápido, llega antes. **Si el reajuste no termina dentro del plazo, esa alternativa queda «no
disponible» ese mes y la salida, que es la de la recomendada, no cambia.** La memoria también sube con las filas
(6,6 a 7,2 GB el proceso hijo; la VM tiene 64 GB).

**No se rehízo** `resultados/p01_matriz_de_fallas_muestra.json` (la lista de etapas tiene una más, `reajuste`): queda
anotado en las tareas del cambio.

## `cf01_m25` como catálogo de la corrida (`activar-cf01-m25`, tareas 2.1 y 2.2; 6-dic)

`bash scripts/activar_vm.sh tiempo` en `dmeyf-vm-activar` (n2-highmem-8, 8 hilos, CPU libre), que corre
`scripts/control_de_tiempo.py --catalogo cf01_m25 --limite 900` en una carpeta nueva por mes
(`resultados/activar_tiempo.json`):

| Mes | Pared (s) | Hasta publicar (s) | Sobra de 900 s | `cf01` (7.7) |
| --- | --- | --- | --- | --- |
| 202001 | 117,5 | 114,7 | 782,5 | 110,1 |
| 202006 | **129,3** | 126,5 | **770,7** | 122,6 |

**Pasa: el mes más largo, 202006, deja 770,7 s de los 900.** Tarda unos 7 s más que `cf01`, lo esperable: misma
cantidad de modelos (20 + 20) y de rondas (300), y el muestreo solo existe al entrenar. Las dos mediciones son de
máquinas distintas, un día aparte, así que esos 7 s no son una diferencia medida con cuidado.

El primer intento (5-dic) no llegó a medir: la inferencia pedía `arboles` en cada modelo y los catálogos de la
fábrica no lo escriben (`KeyError('arboles')` en los dos meses, nada publicado). Se arregló antes de repetir
(`activar-cf01-m25`, decisión 8 del diseño: los árboles salen de rondas × clases y `catalogo.validar` lo comprueba al
preparar la carpeta).

`bash scripts/activar_vm.sh ensayo`: la secuencia 202001–202006 con `cf01_m25` en una carpeta nueva, sin base de
registro (`resultados/activar_ensayo.json`; el resumen no trae ganancias: el ensayo comprueba que corre, no compara con
`cf01` ni elige nada).

| Mes | Pared (s) | Clientes | Envíos recomendada (2,325 %) | Envíos alternativa (3,525 %) | Verificaciones |
| --- | --- | --- | --- | --- | --- |
| 202001 | 116,2 | 142.929 | 3.324 | 5.039 | 14 de 14 |
| 202002 | 119,3 | 146.184 | 3.399 | 5.153 | 14 de 14 |
| 202003 | 121,2 | 148.313 | 3.449 | 5.229 | 14 de 14 |
| 202004 | 122,6 | 148.831 | 3.461 | 5.247 | 14 de 14 |
| 202005 | 123,9 | 150.267 | 3.494 | 5.297 | 14 de 14 |
| 202006 | **129,2** | 152.712 | 3.551 | 5.384 | 14 de 14 |

**Pasa: los seis meses en `ok`, todas las verificaciones de la salida en verdadero, y el mes más largo deja 770,8 s de
los 900.** La preparación de la carpeta tardó 14,6 s (fuera del tiempo del mes). Como con `cf01`, el tiempo sube unos
2,6 s por mes con los clientes y la historia (de 116,2 a 129,2 s); a ese ritmo, el mes de 202108 rondaría los 166 s (14 meses después de 202006):
extrapolación, no medición.

## `cf01_m25_t10_rj`: el reentrenamiento como recomendación (`todos-los-meses`, TR01; 7-dic)

Medido en `dmeyf-vm-tr01` (n2-highmem-8, 8 hilos, CPU libre; `docs/PLAN_PRUEBAS.md` § 48).

**N = 8 semillas** (TR01 (a), `resultados/tr01_tiempo.json`): con la ventana sintética del tamaño de la de 202009
(17 meses, 2.357.514 filas), lo fijo f₁₇ = 69,6 s, t₁₇ = 60,1 s por semilla y un pico de 25,0 GB; con T_antes = 29,9 s,
T_después = 79,8 s y plazo 900 − 79,8 − 120 = 700,2 s, N = min(30, ⌊(0,90·(700,2 − 29,9) − 69,6) / 60,1⌋) = 8.

Control de tiempo (8.3, `resultados/tr01_control_<mes>.json`) y ensayo (8.4, `resultados/tr01_ensayo.json`):

| Mes | Ventana | Control: pared (s) | Sobra de 900 s | Ensayo: total (s) | Reentrenamiento (s) | Pico del hijo |
| --- | --- | --- | --- | --- | --- | --- |
| 202001 | 9 meses | 426,7 | 473,3 | 432,8 | 304,6 / 311,1 | 11,3 GB |
| 202002 | 10 | | | 450,4 | 328,0 | 12,3 GB |
| 202003 | 11 | | | 480,3 | 355,1 | 13,4 GB |
| 202004 | 12 | | | 521,3 | 394,9 | 14,8 GB |
| 202005 | 13 | | | 540,2 | 413,2 | 16,1 GB |
| 202006 | 14 meses | **590,5** | **309,5** | **591,7** | 455,7 / 459,0 | 17,5 GB |

**Pasa: en el ensayo, el mes más largo es el 202006, 591,7 s, y deja 308,3 s de los 900** (en el control de
tiempo, 590,5 s y 309,5 s), con el reentrenamiento disponible los seis meses del ensayo. **Después, `produccion` con
la `v7` (7-dic, `docs/OPERACION.md`): 202006 en 596,0 s, sobran 304,0 s; es el mes más largo medido.** Sus seis meses
tardaron 433,3 a 596,0 s, con el reentrenamiento en todos.
El mes crece ≈ 32 s por mes de ventana. **202007–202009 no se miden** (reservados): extrapolado, 202009 (17 meses)
tardaría ≈ 689 s (sobran ≈ 210 s), con el reentrenamiento en ≈ 546 s (plazo 680 s) y ≈ 21 GB; si no entra, la salida es
la de la sustituta. La corrida con `cf01_m25` tardaba 116 a 131 s por mes (registro de la VM, no versionado): el reentrenamiento usa ≈ 300 a 460 s más.

## El tiempo del tablero: `agregados_y_reporte` en `produccion` `v6` y `v7` (`cierres-de-la-v7`, tarea 1.3; 7-dic)

Cierra la tarea 3.3 de `graficos-de-calidad` sin VM y sin medir nada nuevo: la duración de la etapa
`agregados_y_reporte` (la que arma los agregados, el reporte y los gráficos de calidad) sale de la línea
`[agregados_y_reporte] completada en <s> s` del registro principal de cada mes de `produccion`, con la `v6`
(`cf01_m25`, sin los gráficos; `gs://…/archivo/produccion-v6/registro/`) y con la `v7` (`cf01_m25_t10_rj`, con los
gráficos; `gs://…/entornos/produccion/registro/`), las dos en una `n2-highmem-8` con Cloud SQL.
`scripts/leer_cierres_v7.py` los lee (solo lectura) y los deja en `resultados/cierres_v7.json` con la ruta y el sha256
de cada registro. Lo que sobra de 900 s es con la pared de `correr_meses` de la `v7` (`docs/OPERACION.md`); la de
202002 no se anotó y se usa la duración de su corrida según el registro.

| Mes | `v6` (s) | `v7` (s) | Diferencia (s) | Pared de la `v7` (s) | Sobra de 900 s |
| --- | --- | --- | --- | --- | --- |
| 202001 | 1,260 | 1,367 | +0,107 | 433,3 | 466,7 |
| 202002 | 0,900 | 0,985 | +0,085 | ≈ 450 (450,3 según el registro) | 449,7 |
| 202003 | 1,681 | 2,051 | +0,370 | 486,7 | 413,3 |
| 202004 | 1,680 | 1,962 | +0,282 | 526,8 | 373,2 |
| 202005 | 1,697 | 1,976 | +0,279 | 548,7 | 351,3 |
| 202006 | 1,748 | 2,076 | +0,328 | 596,0 | 304,0 |

**El tablero cuesta a lo sumo ≈ 0,4 s por mes**: la etapa pasa de 0,9–1,7 s a 1,0–2,1 s, y el mes más largo (202006)
sigue dejando 304,0 s de los 900. **Salvedad:** no es un antes y después limpio. Entre la `v6` y la `v7` cambió
también el catálogo (más estrategias en el reporte, y la salida del reentrenamiento), así que la diferencia es una cota
del costo de los gráficos de calidad, no su costo aislado.
