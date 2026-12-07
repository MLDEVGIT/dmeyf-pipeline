# Design

## Context

- **Catálogo activo y de la clase:** `cf01_m25` (`catalogo.ACTIVO` desde el 6-dic; etiqueta `clase-cf01-m25-v6`). Un
  binario (recomendada, corte 2,325 %) y un multiclase (alternativa, 3,525 %), 20 semillas cada uno
  (20261124–20261143), todas las bajas y el 25 % de CONTINUA con peso 4, 300 rondas, entrenados con **201903–201906**
  (`docs/fabrica.md`). Su mes más largo en la VM tarda 129 s (`docs/tiempos.md`).
- **Medición:** cuatro pliegues (validación 201906–201909, train 201903…d−2; `evaluacion/pliegues.py`, § 35), la
  referencia `cf01_m25` con su pool de 60 semillas (σ_S = 4,93 M, § 40). Desde R02 ningún brazo pasó: `cf01_m25_p05`,
  `cf01_m25_b305` (§ 40), `cf01_m25_hr` y `cf01_m25_hb` (§ 42, PR #50), `rango_bm` y `rango_bz` (§ 46), los respaldos
  de S01 (§ 44).
- **201910:** reservado desde el 24-nov para una evaluación final con el protocolo congelado (§ 1 y § 2), bloqueado por
  código (`particiones.EVALUACION_FINAL`, `pliegues.comprobar_ventana`). El experimento grupal de sampling ya lo usó
  como test (§ 2).
- **Reajuste:** `pipeline_competencia02/reajuste.py` y la etapa `reajuste` (cambio `reajuste-mensual`): una
  alternativa, nunca la salida; ventana de 201903 a M−2 con tope de cinco meses; receta del binario de `cf01` (todas
  las filas, peso 1); 7 semillas; plazo 680 s desde el inicio del comando; proceso hijo, todo o nada, reintento que usa
  lo guardado. A01 (§ 37): con 7 semillas, S = −2,01 M ± 6,54 M (sin evidencia de ganancia; el costo de pocas semillas
  pesa ≈ −2 M por mes). En la VM: 7 semillas en 450–490 s, mes más largo 609,5 s, equivalencia sha256 con el pliegue
  de 201909.
- **Consigna** (`docs/CONSIGNA.md` R1 y R6): estrategias y modelos se definen con 201901–201912; se puede reentrenar
  dentro del pipeline mes a mes si entra en los 900 s. En la clase se procesan 202007, 202008 y 202009.
- **Decisión de Agustina del 7-dic:** usar todos los datos posibles (`docs/CONSIGNA.md`; `docs/PLAN_PRUEBAS.md` § 47).

## Goals / Non-Goals

**Goals:**
- Que ningún mes con clase de 2019 quede sin usar: 201910 mide (quinto pliegue) y entrena.
- Volver a juzgar, con una regla escrita antes, solo los brazos cuyo veredicto podría cambiar con más meses de train.
- Un catálogo estático entrenado con toda la clase de 2019, y una corrida que reentrena con toda la clase disponible
  cuando llega cada mes, sin poner nunca en riesgo la salida ni los 900 s.
- Dejar escrito, antes de calcular, qué se elige con qué y qué no se elige con nada.

**Non-Goals:**
- Agregar meses de 2020 al catálogo estático (contra R1; decisión 11).
- Volver a medir todos los experimentos en 201910 (decisión 2).
- Validar en 2019 el catálogo de 201903–201910 o el reentrenamiento como recomendación: no hay mes para eso.
- Elegir nada con el ensayo 202001–202006 ni con meses de 202007 en adelante.
- Cambiar el multiclase, la banda, la regla o los cortes con la medición de ventanas.

## Decisions

**1. 201910 deja de estar reservado y es el quinto pliegue.** Validación 201910, train 201903–201908. La clase de
201910 va en un archivo aparte (`experimentos/tc05_target_201910.py`, como `tc04` para 201907) para no cambiar el
target versión 2 ni su sha256, que está en los catálogos. `particiones.py` deja de tener `EVALUACION_FINAL`;
`pliegues.VALIDACION` suma 201910; nada después de 201910 se valida (201911 solo tiene BAJA+1, 201912 ninguna clase).
- Por qué: la evaluación final daría un número que ya no decide nada (el catálogo se elige con pliegues); como mes de
  train y de validación aporta un mes más de clase al catálogo (de siete a ocho, contando 201907) y un quinto pliegue
  a la medición, el único con seis meses de train.
- Consecuencia, escrita en `CONSIGNA.md`, `CLAUDE.md` y § 1: **no queda ningún mes de 2019 sin mirar.** La única
  prueba fuera de muestra es el ensayo 202001–202006, que compara y nunca elige.
- Descartado: mantenerlo reservado y correr la evaluación final (§ 2) con el catálogo que quede. Daría un número de
  un mes, de un ensamble, con las limitaciones del § 2 (ya lo usó el experimento de sampling), y no cambiaría nada.

**2. Qué se vuelve a juzgar: cuatro brazos, y no todo.** `cf01_m25_hr`, `cf01_m25_hb`, `cf01_m25_b305` y `rango_bz`:
los que no pasaron con cuatro pliegues y cuyo mecanismo puede depender del largo del train (rondas e hiperparámetros
que escalan con las filas; BAJA+3; deriva en pesos). No el respaldo de S01, ni `rango_bm`, ni el promedio de rangos por
semilla: pierden con claridad (§ 44 y § 46) por mecanismos que no dependen de la ventana.
- Descartado: **rehacer todos los experimentos en 201910.** Es un mes con σ ≈ 3 M: con unos 20 brazos (R01, R02, V01,
  H01, S01, EP01), la familia llegaría a ≈ 14 % de falsos positivos por la cota de la unión, y casi todos ya perdieron
  por mucho o por mecanismos que un mes más de train no cambia. Más comparaciones con el mismo mes débil es la forma
  más rápida de encontrar un ganador por azar.

**3. Regla con cinco pliegues, y lo que significa con cuatro ya vistos.** La de siempre sobre cinco: S5 > 2·σ_S5 y
ningún Δ_d < −2·σ_d (§ 47, punto 5); para los de H01, S_fuera3 sobre 201908–201910 > 2·σ_fuera3; para `rango_bz`,
S40_5 > 0 para recomendarlo. σ_201910, σ_S5 y σ_fuera3 salen del pool de 201910 con los mismos 1.000 sorteos y se
escriben antes de puntuar. Como S4 ya se conoce, la condición 1 es un umbral sobre un mes, U = 2·σ_S5 − S4; se escribe
con el σ_S5 medido antes de puntuar, junto con el error de la familia condicional (§ 47, puntos 6 y 7). Por qué así y
no otra regla: la regla es la que valió para todos los brazos; cambiarla para estos cuatro sería elegir la regla
después de ver sus S4. El precio es la potencia: se espera que no pase ninguno.

**4. Receta del catálogo estático y del reentrenamiento: `cf01_m25`, salvo que un brazo pase TM01.** Si pasa más de
uno, el de mayor S5. Se escribe en el § 48 y se commitea **antes** de fabricar el catálogo estático. Por qué una sola
receta para los dos: el reentrenamiento es el mismo modelo con otra ventana, y así lo comprueban las equivalencias
(decisión 13); si la recomendación y la sustituta tuvieran recetas distintas, `probabilidad` cambiaría de significado
con el plazo.

**5. Catálogo estático `cf01_m25_t10`: la receta con 201903–201910.** 20 binarios y 20 multiclase, las mismas semillas
(20261124–20261143), los mismos parámetros y rondas; solo cambia la ventana. La fábrica ya entrena con `--meses`; lo
que cambia es que la ventana de 201903–201910 es la publicada de este catálogo (se sube con `--subir`), y su
manifiesto lo dice.
- **Lo que depende del train se rehace como en la fábrica** (`adaptar_a_meses`): `cf01_m25` no declara relleno ni
  BAJA+3, así que no hay nada que rehacer; si la receta fuera `cf01_m25_b305`, sus meses declarados (201903–201905)
  caben en el horizonte (201910 + 2) y quedan esos tres: `adaptar_a_meses` recorta, no agrega meses que el catálogo no
  declara (agregarlos sería otra decisión).
- **Cortes heredados:** 2,325 % el binario y 3,525 % el multiclase (MVE de `cf01_m25` con 201908 y 201909, § 25). No
  se pueden volver a derivar con el catálogo nuevo: no hay mes con clase después de su train. El catálogo lo dice
  (`corte.heredado_de`). Como descripción (no cambia el corte), el § 48 informa el corte MVE de cada pliegue con su
  ensamble de 20, para ver si 2,325 % queda dentro de lo que dan las ventanas de 2 a 6 meses. Si el brazo adoptado
  fuera otro, su corte se deriva con el mismo procedimiento MVE (§ 13–14) sobre los cinco pliegues con sus modelos, y
  se escribe antes de fabricar.
- **Justificación sin validación:** la decisión del 7-dic, que la receta pasó la regla de pliegues (§ 36 y § 40) y la
  evidencia descriptiva de W01 (decisión 6). Lo dice el catálogo (`estado`) y `docs/fabrica.md`.
- Descartado: entrenar con 201905–201910 u otra ventana reciente elegida con pliegues (sería elegir la ventana con los
  mismos meses; la decisión es usar todo).

**6. W01: evidencia descriptiva sobre el largo de la ventana.** En el pliegue de 201910, la receta con las 20 semillas
de la fila 0b y tres ventanas que terminan en 201908 (2, 4 y 6 meses), más la diagonal de los cinco pliegues. No decide
nada; si la ventana corta rinde más que la larga por más de 2·σ_201910, se escribe como riesgo (§ 47).

**7. El reentrenamiento es la recomendación, con el estático de sustituta.** Catálogo `cf01_m25_t10_rj`:

    [ {"id": "reajuste_cf01_m25", "rol": "recomendacion_provisional", "tipo": "reajuste", "objetivo": "binary", "modelos": [],
       "sustituta": "binario_cf01_m25_t10_20s",
       "receta": {params y rondas del binario estático, "muestreo_continua": el del binario estático,
                  "semillas": [las primeras N del binario estático],
                  "ventana": {"primer_mes": 201903, "max_meses": null, "ultimo": "M-2"}, "plazo_s": …, "tiempo": …},
       "corte": {…el del binario estático, "heredado_de": "binario_cf01_m25_t10_20s"}},
      {"id": "binario_cf01_m25_t10_20s", "rol": "alternativa", …},     ← la sustituta, puntuada todos los meses
      {"id": "multiclase_p1_cf01_m25_t10_20s", "rol": "alternativa", …} ]

- La salida del mes es la del reajuste si está disponible y la de la sustituta si no; `reporte.json` dice cuál fue
  (`salida_de`) y por qué. La sustituta es la primera alternativa: está todos los meses y es el par fijo de la
  coincidencia, así que la coincidencia mide cuánto cambia el reentrenamiento respecto del estático.
- `probabilidad` es la misma cantidad los dos meses (P(BAJA+1 ∪ BAJA+2) del binario de la misma receta): cambia la
  ventana y la cantidad de semillas, no el objetivo ni el corte. Es la razón de la decisión 4.
- `catalogo.validar`: el reajuste puede ser la recomendación solo con una `sustituta` estática del mismo objetivo y la
  misma receta (params, rondas, muestreo), y semillas que son las primeras de la sustituta; la sustituta no puede ser
  otro reajuste. Un catálogo con el reajuste como alternativa (`cf01_rj`) sigue valiendo como antes.
- Por qué recomendación y no alternativa: es la decisión del 7-dic. 2019 no lo puede respaldar (A01: sin evidencia
  de ganancia con 1 a 3 meses de atraso; en la clase son 13 a 15) y se dice así: es una decisión a priori, por la
  consigna (F1 permite reentrenar dentro del pipeline) y el principio de usar los datos, no una mejora medida.
- Descartado: (a) el reajuste como alternativa, como `cf01_rj` (no usa los datos para la salida); (b) mezclar en un
  ensamble el reajuste y el estático (otra estrategia, sin medir).

**8. Ventana: 201903…M−2, sin tope** (`max_meses: null`). Para 202001: 201903–201911 (9 meses); para 202009:
201903–202007 (17). La clase de 201911 en adelante sale en la corrida de la presencia en los meses que llegan
(«Etiqueta del reajuste con la regla única»), como ya hace `reajuste.py`.
- Por qué sin tope: la decisión es usar todos los meses con clase madura. El tiempo lo cuida el plazo (decisión 10): si
  un mes futuro no entra, sale la sustituta y el reporte lo dice; no se acorta la ventana en silencio.
- Descartado: el tope de cinco meses de `cf01_rj` (lo puso el tiempo de la receta de `cf01` y lo que 2019 podía medir;
  M25 entrena ≈ 3 veces más rápido por semilla) y pesos por antigüedad (un parámetro más sin medir).

**9. Receta: la del binario estático, con su muestreo.** Mismos `params`, rondas, muestreo de CONTINUA (f = 0,25,
peso 4, muestra derivada de la semilla del modelo) y el `Dataset` binado con todas las filas de la ventana y después
`subset`, como la fábrica (`dataset_binado`, `filas_y_pesos`). Cambia el requisito de `reajuste-mensual` «sin muestreo
sin otra decisión medida»: la decisión medida es la de M25 (R01 y R02), que ya es la del estático.
- Por qué: es la única forma de que el reentrenamiento sea el estático con otra ventana (equivalencias) y es lo que
  permite más semillas (M25 entrena ≈ 0,26 de las filas por semilla).

**10. Semillas, plazo y lo que pasa si no entra.** N = min(20, ⌊(0,75·(plazo − T_antes) − f₁₇) / t₁₇⌋), con f₁₇ y t₁₇
medidos en la VM con una ventana del tamaño de la de 202009 (TR01 (a), § 47), las primeras N semillas de la sustituta,
**mínimo 5**. El plazo, la interrupción del hijo, el «todo o nada» y el reintento que usa lo guardado son los de
`reajuste-mensual` (decisión 4, I11–I13): `plazo efectivo = min(plazo_s, 900 − T_después − reajuste.RESERVA_S)`.
- Si N < 5, el reentrenamiento no entra como recomendación: el activo es `cf01_m25_t10` (estático) y se escribe por
  qué. No se cambia la ventana ni la receta para que entre.
- N lo fija el tiempo, nunca una ganancia, y se commitea antes del ensayo.
- Costo conocido: menos semillas que el estático. A01 midió ≈ −1,6 a −2,7 M por mes con 7 contra 20 (receta de
  `cf01`). Es parte del precio de la decisión, y se dice.

**11. Nada de 2020 en el catálogo estático.** El estático se define con 201903–201910; los meses de 2020 entran solo
por el reentrenamiento dentro de la corrida (F1).
- Descartado: **hornear 2020 en el catálogo estático** (por ejemplo, fabricarlo con 201903–202004 antes de la clase).
  R1 dice «únicamente» 201901–201912 (decisión del 2-dic): sería definir un modelo con 2020 fuera del pipeline. El
  reentrenamiento de la corrida llega al mismo lugar (en 202009 entrena con 201903–202007) por la vía que la consigna
  permite, aplicando una receta fijada con 2019.

**12. Reproducibilidad: misma máquina, no cualquier máquina.** Con el reentrenamiento como recomendación, la salida
depende del entorno: en una notebook de 16 GB el hijo se queda sin memoria o sin plazo y sale la sustituta; en la VM
sale el reentrenamiento. Se pide: mismo entorno, mismas entradas → mismos sha256 y misma salida; con
`DMEYF_REAJUSTE_PLAZO_S=0`, la salida es la de la sustituta en cualquier máquina (byte a byte entre entornos, como
hoy). La clase corre en la VM (`vm_clase.sh`). Cambia «Resultados reproducibles» de `corrida-mensual`.

**13. Equivalencias (TR01 (c)).** El reentrenamiento de M = 201910 y de M = 201909 reproduce los modelos de los
pliegues con las mismas semillas (sha256); el de M = 201912 reproduce las primeras N semillas de `cf01_m25_t10`; dos
corridas iguales dan los mismos sha256; los primeros modelos no dependen de N. Es lo que permite decir «el
reentrenamiento es el estático con otra ventana» en el examen, con un número.

**14. Variables desde 201903 en la preparación.** `preparar_ejecucion` calcula las variables de 201903 hasta el mes
anterior al primero que se procesa (para 202001: 201903–201912), fuera del límite de tiempo y por el camino de la
fábrica; la corrida guarda las de cada mes (`features/<mes>.parquet`), como ya hace con `cf01_rj`. Memoria del hijo:
`cf01_rj` usó 7,2 GB con 726 mil filas; 17 meses son ≈ 2,5 millones (≈ 25 GB estimados con el `Dataset` completo):
entra en la VM (64 GB), no en una notebook (sale la sustituta). Se mide en TR01 (a).

**15. El reporte dice de dónde salió la salida.** Cada mes: `salida_de` (reajuste o sustituta), el motivo si fue la
sustituta, la ventana, las semillas y el tiempo del reentrenamiento, y la coincidencia entre el reentrenamiento y la
sustituta. El tablero lo muestra en la vista del mes y en la serie (los meses con sustituta, marcados).

**16. Versión de la clase `v7`, una sola.** `graficos-de-calidad` prevé `clase-cf01-m25-v7` (su tarea 4.1) y rehacer
`produccion` (4.4). La `v7` lleva los dos cambios: se crea después de que los dos estén en `main`, `vm_clase.sh` pasa a
`cf01_m25_t10_rj` y `produccion` se rehace una vez con él. Si uno de los dos no llega, la `v7` sale con el otro y el
que falte va en una `v8` (pregunta abierta para el equipo).

**17. Costo declarado.** ≈ 10,5 VM-hora estimadas, **tope 16 VM-hora**, a lo sumo 4 VMs a la vez (`n2-highmem-8`,
STANDARD, borradas al terminar, anotadas en `docs/nube.md`; § 47, Costo y etapas).

**Ensamble rodante (agregado el 7-dic, RE01 del § 47).** La corrida entrena ≈ 6 modelos por mes y usa ≈ 2 de sus 15
minutos sin reentrenar; los modelos de los meses anteriores ya están en la carpeta. Si RE01 entra, la recomendación
promedia los de este mes y los de los dos anteriores (≈ 18 modelos, ventanas a M−2, M−3 y M−4); se mide sobre los pools
de los pliegues sin fabricar nada. Otras ideas de la Primera (especialista por segmento y segunda etapa del 1.º, un
modelo por profundidad de historia del 2.º) quedan para un cambio siguiente: necesitan modelos y selección propios.

### Decisiones de implementación (código revisado, PR #54)

**18. Claves del reporte en un mes con la sustituta.** Ese mes la sustituta es la recomendada del mes (`rol`
recomendada y `sustituye_a`); `comun.por_clave` le da la clave de la recomendada y deja vacía la de la primera
alternativa (es la sustituta); el multiclase conserva su id. `churn` y `decisiones` quedan byte a byte como los de
`cf01_m25_t10`, la serie de la recomendada sigue y marca esos meses, y ninguna serie mezcla dos estrategias. La
coincidencia recomendada–primera alternativa no se mide (null; sin columnas `coinc_*`, sin fila en `h_coincidencia`,
hueco en el tablero), tampoco la diferencia de ganancia de la retrospectiva; `dim_estrategia` guarda el rol del
catálogo. En Negocio, la alternativa de esos meses cuenta como no disponible: «es la salida del mes: sustituye al
reentrenamiento». Descartado: dejar la sustituta como alternativa (rompe lo que espera una recomendada) o promover el
multiclase a la clave de la alternativa (mezcla series).

**19. Pliegues viejos reproducibles.** `pliegues.VALIDACION` tiene cinco; `CUATRO_PLIEGUES`, los de antes del 7-dic.
R01, EP01, S01, A01, r01_sensibilidad y sus verificadores siguen con cuatro (sus resúmenes se reproducen igual);
`potencia` sigue con 4 por omisión y TM01 le pasa 5. TM01 es un script aparte (`tm01_pliegues.py`) que reusa los de
R01 y EP01.

**20. TR01 (a) sin N previo.** La carpeta de medir usa `cf01_m25_t10_rj` derivado en la VM con `--semillas 10` (no se
commitea). T_antes y T_después salen de un 202001 con `DMEYF_REAJUSTE_PLAZO_S=0` (`--medido-en`). f₁₇ = lectura de los
14 meses reales × n₁₇/n₁₄ + armar el `Dataset` de los 17. `catalogo.derivar` lee N, f₁₇ y t₁₇ de
`resultados/tr01_tiempo.json`.

**21. TR01 (c) con el script de reajuste-mensual.** `scripts/equivalencia_reajuste.py` con `--catalogo
cf01_m25_t10_rj`, `--catalogo-pliegue` y `--determinismo` (N semillas otra vez y las 3 primeras con un `Dataset`
nuevo, con `reajuste.un_modelo`, el código del hijo).

**22. Lo que la receta del reentrenamiento no admite.** La sustituta solo entrena con la clase binaria y todas las
variables (`validar_sustituta` rechaza `pesos_clase`, `baja3` y `variables`), tiene que haber otra alternativa
estática además de ella (un mes con la sustituta tiene que puntuar al menos dos), y un catálogo con `meses_train` no
puede declarar relleno ni BAJA+3 (`adaptar_a_meses` los rehace con 201903–201906 como base). Consecuencia para 4.3: si
ganara `cf01_m25_b305`, su catálogo `_t10` y su reentrenamiento necesitan otro cambio. Una variable guardada que falta
deja sin reentrenamiento todos los meses siguientes (sin tope, está en todas las ventanas) hasta correr
`python -m pipeline_competencia02.reajuste variables --ejecucion <carpeta>`; el motivo lo dice y la corrida no las
rehace (tiempo).

**23. Ensamble rodante: mismas semillas, opción del catálogo.** RE01 mide rodante con las **mismas** N semillas en los
pools de d, d−1 y d−2 (decisión (a) del 7-dic): es lo que hace la corrida, que reentrena cada mes con las primeras N de
la sustituta. La opción `rodante` (1 o 2, apagada si falta) promedia, solo si el reentrenamiento del mes está, sus
modelos con los de los reentrenamientos completos de los meses anteriores que estén en la carpeta (mismo catálogo,
mismas semillas, sha256 verificado; un mes que no cumple se saltea, nunca se usan los viejos solos). Como la misma
semilla viene de varios meses, en `predicciones_<mes>.parquet` cada columna del reajuste se llama
`<id>__<mes>_semilla_<s>`; sin la opción, el nombre de siempre. `correr_meses.comprobar` acepta leer
`modelos_reajuste/<mes anterior>/`.

## Protocolo

Escrito en `docs/PLAN_PRUEBAS.md` § 47 antes del código que mide: TM01 (nueva juzgada en cinco pliegues), W01 (largo
de la ventana, descriptiva) y TR01 (tiempo, ensayo y equivalencias del reentrenamiento). Los resultados van al § 48,
en el orden: etapa 1 de TM01 (ruido y umbrales) → brazos → receta elegida → catálogo estático → N y catálogo con
reajuste → equivalencias → ensayo. Cada paso se commitea antes del siguiente.

## Tiempo

    T_mes ≈ T_antes + f₁₇ + N·t₁₇ + T_después ≈ 31 + 90 + 6·62 + 90 ≈ 585 s      (estimado para 202009)

Con `cf01_m25` el mes tarda 129 s; con `cf01_rj`, 564–610 s. Todo es estimación hasta TR01 (a): la medición con la
ventana sintética de 17 meses fija N, y `scripts/control_de_tiempo.py --catalogo cf01_m25_t10_rj --limite 900` en
202001 y 202006 escribe cuánto sobra. Si el reentrenamiento no entra, el mes tarda a lo sumo `plazo + T_después`
(≈ 770 s) y la salida es la de la sustituta.

## Risks / Trade-offs

- [La recomendación no está validada en 2019] → decisión a priori escrita como tal; sustituta medida con la receta
  que pasó la regla; W01 y A01 a la vista; el ensayo se informa sin elegir.
- [Pocas semillas cuestan ganancia (A01)] → N lo más grande que entra; costo dicho en el reporte y en el examen.
- [Un mes de la clase no entra en el plazo (más filas, VM más lenta)] → regla del 75 %, reserva de 120 s, sustituta;
  la salida nunca falta.
- [Memoria de la ventana de 17 meses] → medida en TR01 (a); en la VM hay 64 GB; si falla, sustituta.
- [TM01 encuentra un ganador por azar en un mes] → umbral condicional y error de familia escritos antes; filas 0 y 0b
  como compuerta.
- [La salida cambia entre entornos] → `DMEYF_REAJUSTE_PLAZO_S=0` da la sustituta en cualquier máquina; la clase corre
  en la VM.
- [Se pierde la última evaluación independiente de 2019] → aceptado y escrito: la decisión es usar los datos.

## Migration Plan

1. `cf01_m25` sigue siendo el activo hasta el paso de adopción; las carpetas preparadas con él no cambian
   («Cambio de predeterminado sin efecto hacia atrás»).
2. Con TR01 pasado, `catalogo.ACTIVO = "cf01_m25_t10_rj"` (o `cf01_m25_t10` si N < 5); `vm_clase.sh`, la `v7` y
   `produccion` rehecha (con `graficos-de-calidad`).
3. Volver atrás: preparar la carpeta con `cf01_m25` (sigue disponible por nombre) o correr con
   `DMEYF_REAJUSTE_PLAZO_S=0` (sale la sustituta).

## Open Questions

- **Decidido el 7-dic (tarea 1.4), antes de la etapa 2 de TM01: solo un brazo que el reentrenamiento puede entrenar tal cual cambia la receta.** `cf01_m25_hr` y `cf01_m25_hb` cambian rondas e hiperparámetros del binario: si uno es adoptable, su receta pasa al estático y al reentrenamiento. `cf01_m25_b305` (pesos por clase y BAJA+3) y `rango_bz` (pares B y Z, con la escala de cero fijo) no los puede entrenar el reentrenamiento como está (`validar_sustituta` exige la misma receta binaria en la recomendación y en su sustituta, y entrenar pares duplica el tiempo por semilla): si alguno es adoptable, queda registrado como adoptable y su adopción va a un cambio siguiente, medido encima del catálogo de este cambio; acá la receta es la del mejor adoptable entre `hr` y `hb`, o la de `cf01_m25` si ninguno lo es. Por qué: la recomendación y su sustituta tienen que ser la misma receta para que el mes que cae a la sustituta no cambie de modelo además de datos, y un camino de pares sin probar no entra en una etapa con límite de tiempo a días de la clase.
- **Corte: heredado** (2,325 % y 3,525 %), con la descripción por pliegue; derivarlo de nuevo sería elegir otra cosa con los mismos cinco pliegues sin regla propia.
- **Gastar una de las tres mediciones eventuales** para medir el tiempo real de 202009: no se propone (la ventana
  sintética mide lo mismo sin mirar un mes reservado).
- **`v7`:** si uno de los dos cambios no llega a tiempo para la etiqueta, cuál sale primero.
