# Design

## Context

- **Activo y clase:** `cf01_m25_t10_rj` (`clase-cf01-m25-v7`). La recomendación es el binario reentrenado en cada
  corrida con 201903…M−2 y las primeras **8** semillas (20261124–20261131) de la sustituta `cf01_m25_t10` (201903–201910);
  receta de `cf01_m25`: todas las bajas y el 25 % de CONTINUA con peso 4, 300 rondas, corte heredado 2,325 %
  (`docs/PLAN_PRUEBAS.md` § 47–48). N = 8 salió de TR01 (a): f₁₇ = 69,6 s, t₁₇ = 60,1 s, T_antes = 29,9 s, plazo 700,2 s,
  N = ⌊(0,90·(700,2 − 29,9) − 69,6) / 60,1⌋. El mes más largo en `produccion` tarda 596,0 s de 900.
- **Lo que cuesta pocas semillas:** RE01 con N = 8 (§ 48, descriptivo): R_d(20) − R_d(8) = +0,97, +1,83 y +1,25 M en
  201908–201910, ≈ 1,4 M por mes.
- **f = 0,10 ya se fabricó una vez** (`cf01_m10`, exploratorio de M01, § 26, receta de `cf01` con 201903–201906): 38,1 s
  por semilla contra 63,9 s de f = 0,25 (binario 9,7 contra 16,1 s), y la transferencia del corte del binario dio
  0,0485 contra el tope de 0,0286: con la regla de M01 no habría cumplido.
- **Pools de M25 en los pliegues** (80 modelos por pliegue: 20 del catálogo y 60 del pool 20261144–20261203, sha256 en
  el manifiesto de cada carpeta): `gs://…/r02/pliegues/<d>/cf01_m25/` (201906–201909) y
  `gs://…/tm01/pliegues/201910/cf01_m25/`. RE01 (`experimentos/re01_rodante.py`) ya hace sorteos de N semillas de
  esos pools con la métrica de la banda.
- **El reentrenamiento entrena solo el binario** y aplica el muestreo de la receta de su sustituta
  (`reajuste.datos_de_la_semilla`, `fabrica.filas_y_pesos`): con una sustituta de f = 0,10 entrena con f = 0,10 sin
  cambiar `reajuste.py`. `catalogo.validar_sustituta` exige que el reajuste use las primeras semillas de la sustituta.

## Goals / Non-Goals

**Goals:**

- Decidir con una regla escrita antes si la receta con f = 0,10 reemplaza a la de M25 en el estático y el
  reentrenamiento, comparándolas **a igual tiempo** de la corrida.
- Que cada número que decide salga de un archivo de `resultados/` que un script vuelve a calcular y verifica.
- Si se adopta, llegar a una `v8` con la misma evidencia que la `v7` (equivalencias, tiempo, ensayo) y sin tocar
  `produccion` antes de archivarla.

**Non-Goals:**

- Medir una mejora: la regla es de no pierde.
- Otros ahorros de tiempo (`max_bin`, lectura de variables), otros f, otros hiperparámetros o el multiclase.
- Cambiar la ventana, el corte del reentrenamiento, el plazo o la opción `rodante`.
- Usar 2020 para elegir: el ensayo es descriptivo y 202007 en adelante no se toca.

## Decisions

**1. Una sola palanca: f = 0,10 con peso 10.** Todo lo demás es la receta de `cf01_m25`.
- Por qué: es lo único que el paso 12 decidió medir, y con una sola diferencia el resultado se puede atribuir.
- Descartado: (a) **bajar `max_bin` o acelerar la lectura** en la misma medición: mezclaría dos efectos; si se
  proponen, van después, cada uno declarado y medido; (b) **f = 0,05**: Sampling_1 (H4O-0.05) ya perdió −6,14 M, y el
  muestreo más agresivo agranda el problema de `min_data_in_leaf` (§ 25); (c) **elegir f con el tiempo** (el f más
  chico que deje 20 semillas): sería elegir f mirando un número que depende del tamaño de la cartera, y probar varios f
  con los mismos pliegues es una familia de comparaciones.

**2. Regla de no pierde, escrita antes** (§ 49, punto 11): S̄5 ≥ 0, ningún Δ̄_d < −2·σ_d y el control del corte.
- Por qué: el techo (≈ +0,9–1 M por mes) es invisible para la regla de mejora (≈ 7–8 % de potencia, § 47 punto 7). El
  argumento a favor es mecánico (más modelos en el mismo plazo); lo que se tiene que descartar es una pérdida. Es el
  precedente de M01 (§ 25).
- Lo que acepta, dicho en el § 49 punto 15: sin efecto, adopta ≈ la mitad de las veces; con −1 M por mes, ≈ 5 %.
- Descartado: (a) **la regla de mejora** de cinco pliegues (saldría «no mejora» casi seguro aunque el efecto exista);
  (b) **un margen δ como el de M01** (aceptar pérdidas de hasta τ·ganancia ≈ 2 M por mes): M01 cambiaba la receta para
  ahorrar tiempo y podía pagar algo de ganancia; acá el tiempo no se ahorra, se gasta en más modelos, y no tiene
  sentido aceptar una pérdida esperada a cambio de nada; (c) **pools más grandes** (120 semillas) para achicar el
  desvío de S̄5: el doble de VM para mover una regla que ya protege contra la pérdida que importa.

**3. A igual tiempo: N′ con la fórmula de TR01, medido en la misma sesión que M25.**
- Por qué: «a igual tiempo» es la pregunta; la fórmula de TR01 es la que fijó N = 8, y aplicada a la receta nueva da
  el N′ que la corrida usaría. Medir las dos recetas en la misma VM (como los tres f de M01) separa la receta de la
  máquina; el N de M25 de la sesión tiene que dar 8 (control), y si no, se para y se informa.
- Descartado: **N′ por cociente** (8 × 60,1 / 36,2, con el 0,6025 de M01): ese cociente es de 201903–201906, no de la
  ventana de 17 meses, y f₁₇ puede no ser el mismo.
- Si **N′ ≤ 8**, la receta no deja entrar más modelos y no hay nada que medir: el cambio termina («no se adopta»).

**4. Semillas nuevas para el pool de la receta nueva: 20261244–20261303.**
- Por qué: con la misma semilla, la muestra de CONTINUA de f = 0,10 es un **subconjunto** de la de f = 0,25
  (`Generator.choice` sin reposición; comprobado con numpy 2.5.2, § 49 punto 3). Con las semillas del pool de M25, cada
  modelo nuevo estaría correlacionado con su par de M25 y el ruido nulo de M25 contra M25 dejaría de ser la escala de
  la diferencia. Las nuevas no las usó nada (lo usado: 20261124–20261208 y 20261224–20261243) y no están en el pool
  de la referencia (requisito «Ruido medido con una comparación nula»).
- Descartado: **semillas pareadas** a propósito (achica la varianza de la diferencia, pero mide otra cosa: la
  diferencia entre submuestras anidadas, no entre dos ensambles como los que produce la corrida).
- Consecuencia: el catálogo `cf01_m25_c10` declara esas 60 semillas como su lista (`semillas` de `CATALOGOS`), sin
  `--semillas-extra`.

**5. Sorteos: 1.000, semilla 20261207, las mismas posiciones en los cinco pliegues.** nuevo(N′) toma `orden[:N′]` de su
pool; M25(8), `orden[:8]`; la nula, `orden[8:16]`.
- Por qué: es el procedimiento de RE01 tal cual; con su semilla, el lado de M25 reproduce `re01_rodante_n8.json` en
  201908–201910 (control `m25_igual_a_re01_n8`), lo que ancla a un resultado versionado unos pools cuyos manifiestos
  viven en el bucket. Las mismas posiciones en todos los pliegues: la corrida usa las mismas semillas todos los meses.
- Descartado: la semilla 20261203 de R02/TM01 (no reproduce RE01 con N = 8, que es la comparación de tamaño que esta
  medición necesita).

**6. Ruido: el nulo de 8 contra 8 de M25.** σ_d y σ_S5 de M25(8) − nula(8), calculados solo con los pools de M25 y
commiteados antes de puntuar la receta nueva (como la etapa 1 de TM01).
- Por qué: es la escala de cuánto difieren dos ensambles de la corrida vigente, la que produce la salida; es el ruido
  que usó RE01 (N contra N con el N de la corrida); y se puede escribir sin mirar la receta nueva.
- Descartado: (a) **N′ contra N′** (un veto más estricto, pero con el tamaño de la receta que se juzga; además N′ y la
  receta nueva serían la escala de sí mismos); (b) **el desvío de la diferencia misma** (nuevo(N′) − M25(8) sobre los
  sorteos): depende de la receta nueva y no se puede escribir antes.

**7. Control del corte: el corte se hereda (2,325 %) y se comprueba.** C1, la transferencia de M01 llevada a los cinco
pliegues (peor de los 20 pares, tope = la de M25 + τ); C2, el arrepentimiento medio en 2,325 % (tope = el de M25 + τ);
τ = 0,858 %, ensambles de 60 semillas (§ 49, punto 13).
- Por qué heredado: derivar otro corte con los mismos cinco pliegues sería elegir otra cosa sin regla propia (como
  decidió `todos-los-meses`), y el reentrenamiento hereda el de su sustituta. Por qué el control: f = 0,10 falló en M01
  justo por la transferencia del corte. Por qué con 60 semillas: la posición del máximo es una propiedad de la receta;
  con 8 o N′ semillas la curva es más ruidosa y el control mediría el sorteo. Por qué C2 con la media: un
  arrepentimiento en una fracción de un pliegue es ruidoso, y C1 ya toma un peor caso.
- Descartado: (a) **derivar el corte MVE de la receta nueva** (§ 13–14) sobre los pliegues: otro número elegido con
  los mismos meses; se informa como descripción; (b) **solo C1**: no dice nada del 2,325 % que se va a usar.

**8. Solo el binario; el multiclase del estático es el de `cf01_m25_t10`.**
- Por qué: el reentrenamiento entrena solo el binario (decisión del protocolo, § 49 punto 8); el multiclase es una
  alternativa estática cuya inferencia tarda lo mismo con cualquier f, así que cambiarlo no ahorra tiempo, y esta
  medición no lo mide. Con los mismos archivos y sha256 no hay que fabricarlo ni volver a justificar su corte.
- Descartado: **fabricar el multiclase con f = 0,10** (20 multiclase más, sin medir, sin beneficio de tiempo).
  `validar_sustituta` pide otra alternativa estática además de la sustituta: es este multiclase.

**9. Las deltas de specs.** `medicion-de-mejoras` gana el requisito de la medición (se aplica pase lo que pase:
describe cómo se juzga una receta más barata). `corrida-mensual` modifica «Catálogo predeterminado respaldado» para
admitir un predeterminado cuya receta solo cambió el muestreo y cumplió esa regla: hoy el requisito pide la regla de
mejora o un cambio de ventana o de reentrenamiento, y una receta adoptada por no pierde no entra en ninguno. Esa delta
**solo se conserva si se adopta**; si no, se quita del cambio antes de archivarlo (tarea 9.2), porque no habría ningún
catálogo que la use. `fabrica-de-modelos` no cambia: ya admite cualquier f y una receta de reajuste con el muestreo de
su sustituta.

**10. Código: lo mínimo, reusando lo que ya midió TR01 y RE01.**

| Archivo | Nuevo o cambiado | Qué |
| --- | --- | --- |
| `pipeline_competencia02/catalogo.py` | cambiado | `CATALOGOS["cf01_m25_c10"]` (deriva de `cf01_m25`, `fraccion` 0,1, `objetivos` binario, `semillas` (20261244, 20261303), evaluador MB01); si se adopta, `cf01_m25_c10_t10` (deriva de `cf01_m25_t10`, `fraccion` 0,1, binario; `validacion` que nombra MB01) y `cf01_m25_c10_t10_rj` (reajuste recomendado), el archivo de tiempo de cada catálogo con reajuste (hoy `tiempo_de_tr01` lee solo `resultados/tr01_tiempo.json`) y `ACTIVO` |
| `catalogo/estrategias_cf01_m25_c10.json` | nuevo | derivado con `catalogo derivar`, versionado antes de fabricar |
| `experimentos/tr01_tiempo.py` | cambiado | `--fraccion F`: pisa el muestreo de la receta (f y peso 1/f) solo para el reloj, y lo escribe en el resumen |
| `experimentos/mb01_baratos.py` | nuevo | modos `nulo` (solo M25: σ_d, σ_S5, R_d(8), controles; `resultados/mb01_nulo.json`) y `evaluar` (los dos pools: Δ̄_d, S̄5, veto, C1, C2, descriptivos, controles; `resultados/mb01_baratos.json`); reusa `r01_pliegues.puntajes` y `verificar_modelos`, `pliegues.ganancia_banda`, `comparacion`/`ganancia.corte_minimax` y la estructura de `re01_rodante.medir` |
| `scripts/mb01_vm.sh` | nuevo | acciones `tiempo`, `pool <meses…>`, `nulo`, `evaluar` y, si se adopta, `estatico`, `equivalencia`, `control`, `ensayo` (llaman a `tr01_tiempo`, `fabrica`, `mb01_baratos`, `equivalencia_reajuste.py`, `control_de_tiempo.py` y `correr_meses`, como `tm01_vm.sh` y `tr01_vm.sh`); encabezado «no correr antes de la revisión» |
| `scripts/verificar_mb01.py` | nuevo | las constantes del § 49 contra el código (semillas, sorteo, N′, τ, corte, nombres, pliegues) y, con los resultados, las cifras del § 50 contra los JSON; entra en las pruebas |
| `pruebas/test_mb01.py` | nuevo | puntajes sintéticos: efecto conocido recuperado, veto, S̄5 ≥ 0, C1 y C2, controles que fallan, el modo `nulo` sin métricas de la receta nueva, `evaluar` sin N′ o sin el nulo escrito; `tr01_tiempo --fraccion` |
| `experimentos/tr01_ensayo.py` | cambiado, solo si se adopta | comparar el ensayo contra las ganancias guardadas en `resultados/tr01_ensayo.json` en vez de una carpeta de la `v6` |
| `scripts/vm_clase.sh` | cambiado, solo si se adopta | el catálogo de la `v8` (hoy fija `cf01_m25_t10_rj`); crear la VM de la clase solo si Agustina lo pide |

`reajuste.py`, `entrenamiento/fabrica.py`, `evaluacion/pliegues.py` y `scripts/control_de_tiempo.py` no cambian.

**11. Si se adopta, el camino de la `v7`.** Sustituta en una VM nueva con carpeta vacía (el multiclase de
`cf01_m25_t10` bajado antes, la fábrica lo reanuda); `cf01_m25_c10_t10_rj` con N′; equivalencias de 201912 y
determinismo; control de tiempo de 202001 y 202006; ensayo descriptivo; `ACTIVO`; `v8` y `produccion` con los pasos 1 a
4 de `docs/OPERACION.md` § Versión de la clase (exportar y archivar antes de vaciar; comprobar la restauración).
- Por qué igual que la `v7`: el requisito «Catálogo predeterminado respaldado» pide control de tiempo y ensayo con el
  mismo catálogo, y las equivalencias son lo que deja decir en el examen que el reentrenamiento es el estático con
  otra ventana.

**12. Costo: tope de 6 VM-hora para medir y 12 en total** (estimado ≈ 4 y ≈ 8; § 49 punto 5). A lo sumo 4 VMs
`n2-highmem-8` STANDARD; si un paso fuera a pasar el tope, se para y se informa. Cada VM, anotada en `docs/nube.md`.

## Risks / Trade-offs

- [La receta nueva pierde por modelo más de lo que gana por cantidad] → es exactamente lo que mide la regla; el
  descriptivo nuevo(8) − M25(8) separa las dos cosas.
- [El corte heredado no le sirve a f = 0,10, como en M01] → C1 y C2; si fallan, no se adopta.
- [La sesión del paso 1 no reproduce N = 8 para M25] → se para y se informa antes de fabricar.
- [Una fábrica de pools se corta] → VM nueva y carpeta vacía; cuenta para el tope.
- [Pools de M25 cambiados en el bucket] → sha256 contra el manifiesto de cada carpeta y la métrica contra RE01 y TM01.
- [Las ventanas de los pliegues (2 a 6 meses) no son las de la clase (15 a 17)] → limitación escrita; el tiempo real
  de 202001 y 202006 se mide si se adopta.
- [Adoptar algo neutro] → aceptado y dicho antes (§ 49 punto 15): la regla es de no pierde.

## Migration Plan

1. Hasta la adopción, `cf01_m25_t10_rj` sigue activo y la `v7` sigue siendo la etiqueta; las carpetas preparadas no
   cambian («Cambio de predeterminado sin efecto hacia atrás»).
2. Si se adopta: `catalogo.ACTIVO = "cf01_m25_c10_t10_rj"`, `v8`, `produccion` rehecha.
3. Volver atrás: etiquetar otra vez el commit de la `v7` y devolver `produccion` desde `gs://…/archivo/produccion-v7/`
   (como la vuelta a la `v6` de `docs/OPERACION.md`), o preparar una carpeta con `cf01_m25_t10_rj` por nombre.

## Open Questions

- **Nombre de la etiqueta:** `clase-cf01-m25-v8` sigue la serie (la `v7` conservó el nombre con `cf01_m25_t10_rj`);
  `clase-cf01-m25-c10-v8` diría la receta. Lo decide Agustina antes de la tarea 8.4; no cambia nada más.
