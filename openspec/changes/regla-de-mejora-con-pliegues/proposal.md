# Proposal

## Why

Las filas 1 a 7 de `docs/MEJORAS.md` (M01, P01, L01, I01 y P03: nueve brazos) se juzgaron con
`evaluacion/regla_mejora.py` y no se adoptó ninguno por mejora. Releídos los resultados (`resultados/m01_muestreo.json`,
`p01_peso_baja1.json`, `l01_limpieza.json`, `i01_relleno.json`, `p03_peso_baja3.json`, `cf01_cortes.json`), la regla no
puede distinguir efectos del tamaño que se está probando:

- **Los efectos son un puñado de clientes.** En su corte, el binario de `cf01` acierta 260 BAJA+2 en 201908 y 303 en
  201909, a 1,1 M cada una: +5 M son menos de 5 clientes.
- **Un cambio pensado para ser neutro dio la diferencia más grande.** M01 con el 25 % de CONTINUA: +11,52 M y +6,08 M.
  Todos los brazos posteriores quedaron entre −11,55 M y +9,24 M.
- **Todos los brazos se comparan con los mismos dos números crudos.** En 201909 `cf01` en su corte (245,22 M) está
  1,60 M **arriba** de su propio máximo suavizado (243,62 M); en 201908, 1,61 M abajo. En 201909 solo `cf01` y
  `cf01_m25` (+1,34 M) quedan claramente arriba de su curva suavizada; los otros ocho brazos quedan entre +0,06 M y
  −4,85 M (la referencia tuvo suerte en ese punto, y la suerte se le resta a todos). Y todos los brazos salvo M25
  repiten el signo: ganan en 201908 y pierden en 201909.
- **El criterio 2 (15 de 20 semillas en cada mes) mide semillas sueltas**, que en el corte del ensamble ganan en
  promedio 16,8 M y 20,1 M menos que el ensamble de 20 (la peor, 31,9 M y 39,6 M menos). La diferencia pareada por
  semilla tiene un desvío de entre 8 M y 14 M.
- **Cada brazo elige su corte** (entre 2,325 % y 3,30 %) y la ganancia se lee en un solo punto de una curva dentada.
- **Con lecturas menos ruidosas el orden cambia.** BAJA+3 a 0,5 es positivo en todo: diferencia de máximos suavizados
  +7,30 M y +3,26 M, media pareada por semilla con t = 4,7 y 3,2, AUC arriba y la misma transferencia que `cf01`.
  BAJA+1 a 0,3 es negativo en casi todo.

Hace falta una medición con más meses, sin corte por brazo y con el ruido medido, antes de seguir con los pasos 5 a 10
de `docs/MEJORAS.md` § Orden planeado.

## What Changes

- **Cuatro pliegues de origen móvil dentro de 2019**, con la regla del § 1 de `docs/PLAN_PRUEBAS.md` (un mes de train
  t sirve para evaluar d solo si t + 2 ≤ d): train 201903–201904 → 201906; 201903–201905 → 201907; 201903–201906 →
  201908 (los modelos de `cf01` que ya existen); 201903–201907 → 201909. 201907 pasa a ser mes de train (pliegue de
  201909) y de desarrollo; 201906, también de desarrollo. 201910 y lo posterior siguen bloqueados en código.
- **Clase de 201907**, que hoy no existe: un archivo aparte con la misma regla (versión 2), sin tocar el target
  versionado (su sha256 está en los catálogos).
- **Métrica sin corte por brazo**: ganancia del ensamble promediada sobre todos los envíos entre el 2,0 % y el 3,5 %
  de los clientes del mes, por pliegue, y sumada en los cuatro pliegues.
- **Ruido medido con una comparación nula**: 40 semillas más del binario de referencia por pliegue (60 en total) y la
  distribución de la diferencia de la métrica entre dos ensambles de 20 disjuntos sacados al azar: σ por pliegue y σ
  de la suma. La referencia de cada pliegue es la media de esos ensambles de 20, no un único ensamble.
- **Una sola regla, escrita antes de calcular**: se informan siempre la diferencia sumada y su intervalo; el brazo
  mejora si la suma supera 2·σ(suma) y ningún pliegue pierde más de 2·σ(pliegue).
- **Los nueve brazos terminados se vuelven a puntuar con la regla nueva**, declarado de antemano: todos, no solo el
  prometedor; ninguno se adopta por la lectura de 201908 y 201909 sola.
- **La fábrica entrena un catálogo en otra ventana de meses**, solo un objetivo y con semillas adicionales, sin poder
  pisar el catálogo publicado.
- **Protocolo y registro**: sección nueva en `docs/PLAN_PRUEBAS.md` (§ 35), sección nueva de la tabla de
  `docs/MEJORAS.md` (protocolo distinto: las diferencias no se suman con las viejas) y nota en § Orden planeado.
  `evaluacion/regla_mejora.py` y sus resultados quedan como historia.
- **Fuera de este cambio (tareas sin tildar):** crear VMs, entrenar, calcular cualquier ganancia con la métrica nueva y
  escribir resultados. El código se revisa antes de correr.

## Capabilities

### New Capabilities
- `medicion-de-mejoras`: cómo se decide si un cambio mejora al catálogo: pliegues temporales sin fuga, métrica de
  banda, ruido medido, regla de decisión y registro.

### Modified Capabilities
- `fabrica-de-modelos`: la fábrica puede entrenar un catálogo en una ventana de meses distinta de la publicada, un
  solo objetivo y semillas adicionales, sin reemplazar el catálogo publicado.

## Impact

- Código nuevo: `evaluacion/pliegues.py`, `experimentos/tc04_target_201907.py`, `experimentos/r01_pliegues.py`,
  `scripts/r01_vm.sh`, `scripts/verificar_r01.py`, `pruebas/test_pliegues.py`, `pruebas/test_tc04.py`.
- Código tocado: `evaluacion/particiones.py` (201907 permitido; rutas de la clase), `entrenamiento/fabrica.py`
  (`--objetivo`, `--semillas-extra`, adaptación a la ventana, meses en el manifiesto), `experimentos/cf01_cortes.py`
  (`datos` con meses), `experimentos/tc01_target_2019.py` (meses fijos, para que su archivo no cambie),
  `pipeline_competencia02/config.py` y `config.ejemplo.toml` (`target_2019_jul`).
- Docs: `docs/PLAN_PRUEBAS.md` § 1 y § 35, `docs/MEJORAS.md`, `docs/fabrica.md`, `CLAUDE.md` (regla «Meses»).
- La corrida mensual, el catálogo de la clase (`cf01`) y los modelos publicados no cambian.
- Cómputo posterior (no en este cambio): ≈ 12 horas de `n2-highmem-8` (design, decisión 9).
