# Design

## Context

R01 dejó la medición armada alrededor de una referencia fija: `experimentos/r01_pliegues.py` ya acepta `--referencia`,
pero dos controles (`reproduce_cf01_cortes`, modelos publicados) y `scripts/r01_vm.sh` (carpetas del bucket, nombre del
resumen) suponen que es `cf01`. La fábrica ya combina muestreo, peso por clase y BAJA+3 en `filas_y_pesos`, y
`catalogo.derivar` ya deriva un brazo de otro catálogo. El protocolo está en `docs/PLAN_PRUEBAS.md` § 39.

Restricciones: solo 2019, 201910 bloqueado; nada se corre en este cambio; código corto y explicable (examen sin LLM);
R01 tiene que poder repetirse igual (mismas rutas, mismos archivos del bucket).

## Goals / Non-Goals

**Goals:**

- Que R02 se pueda correr con dos comandos por etapa, sin recordar variables.
- Que R01 quede igual: sin variables de entorno, `scripts/r01_vm.sh` hace lo de siempre.
- Que la medición se detenga sola si algo no es lo declarado (referencia, pool, muestras, etapa 1, brazo
  condicionado).

**Non-Goals:**

- Correr nada, adoptar nada, fabricar un catálogo completo, tocar cortes o la corrida mensual.
- Medir `cf01_p03` y `cf01_i2` encima de M25 (§ 39, punto 4).
- Estimar el ruido entre meses.

## Decisions

### 1. Rama desde `main`, no desde las ramas sin mergear

`agustina/variables-de-tendencia-y-evento` ya tiene `R01_NOMBRE` y `R01_PROTOCOLO`, pero basarse en ella arrastra V01
entero (variables nuevas, tres catálogos) a un cambio que no lo necesita, y el cambio del script tampoco queda trivial:
faltan la referencia, la carpeta del bucket y los descriptivos. Se parte de `main` y se usan **los mismos nombres**
(`R01_NOMBRE`, `R01_PROTOCOLO`, `--experimento`, `--protocolo`, `catalogo.tiene_publicados`, `modelos_publicados` con
tres estados) para que el conflicto se resuelva quedándose con una de las dos copias (decisión 8).

### 2. Tres catálogos derivados de `cf01_m25` con `catalogo.derivar`

`cf01_m25_p05`, `cf01_m25_b305` y `cf01_m25_p05_b305`: entradas de `CATALOGOS` con `deriva_de: "cf01_m25"` y los
mismos campos que P01 y P03 (`pesos_clase`, `baja3`, `objetivos: ("binary",)`), más `semillas` (decisión 11).
`derivar` copia la base, que ya trae `muestreo_continua`, agrega pesos y BAJA+3 al binario y, si la entrada declara
`semillas`, arma los modelos del binario con esas; el multiclase queda el de `cf01_m25`. `cf01_m25_s2` (fila 0b) es
una entrada más, sin pesos: solo las semillas. El combinado se
deriva y se versiona ahora (queda declarado), pero su fábrica es condicional (decisión 5).
*Alternativa descartada:* derivar de `cf01_p05` agregando el muestreo: el muestreo se aplica a todas las estrategias y
cambiaría el multiclase respecto de la referencia.

### 3. Los pesos se componen multiplicando, y se comprueba a mano

`filas_y_pesos`: primero `muestra_continua` (todas las no CONTINUA; las CONTINUA elegidas con peso 1/f) y después cada
peso se multiplica por el de su clase. Con BAJA+3, la clase del renglón lleva un 3 en esas filas **antes** de sortear,
así que se conservan todas. Resultado: CONTINUA 4, BAJA+1 0,5, BAJA+2 1, BAJA+3 0,5. Una prueba lo comprueba con doce
filas contadas a mano y otra con LightGBM (etiqueta y peso que usó). Consecuencia que se escribe en el protocolo: con
BAJA+3 la población del sorteo cambia y la muestra de una semilla no es la de `cf01_m25`.

### 4. El ruido del pool incluye el sorteo de filas: prueba y control

`muestra_continua` usa `default_rng(semilla del modelo)`. Prueba: las 100 semillas del protocolo dan 100 muestras
distintas. Control en la corrida real: la fábrica anota en su informe (`fabrica_<catálogo>.json`,
`resultado[].muestra.sha256_filas`) la huella de las filas de cada modelo que entrena, y la medición exige, para una
referencia con muestreo, que **los 60 modelos del pool de cada pliegue tengan huella y que las 60 sean distintas**.
Las 20 del catálogo se copian de R01 (decisión 12) y no la necesitan. Un modelo reanudado no deja huella: una fábrica
relanzada sobre la misma carpeta hace fallar el control con un mensaje que lo dice, y el pliegue se rehace en una
carpeta vacía. No se acepta un subconjunto: el σ entero de R02 depende de que las 60 muestras sean distintas.
*Alternativa descartada:* confiar en la lectura del código: es una línea, pero el σ depende de ella.

### 5. Brazo condicionado y su lectura, declarados en el experimento

`CONDICIONADOS = {"cf01_m25_p05_b305": ("cf01_m25_p05", "cf01_m25_b305")}` en `experimentos/r01_pliegues.py`, como
`NO_ELEGIBLES`. Puntuarlo sin sus dos componentes es un error de argumentos. `aplicar_condicionados` corre después de
la compuerta de las filas 0 y 0b: agrega `contra_el_mejor_componente` (C_d, C, si agrega); el combinado es adoptable
solo si ya lo era, los dos componentes mejoran y C cumple; y `candidato` es el combinado si es adoptable, el mejor
componente si los dos mejoran y ese es adoptable, y nadie (`null`) en cualquier otro caso. El umbral es el del ruido
nulo (2·σ_S y −2·σ_d): la diferencia entre dos ensambles de 20 es lo que σ mide. **Candado de fabricación:**
`r01_vm.sh brazos` pregunta por cada catálogo (`--puede-fabricarse`), y para un condicionado exige que el resumen de
la etapa 2 que está en la rama (`resultados/r02_pliegues.json`) tenga a los dos componentes en `mejora`. `R01_FORZAR=1`
lo salta; el protocolo dice que usarlo es apartarse y que se escribe.
*Alternativa descartada:* fabricar los cuatro brazos (2 × 2) de entrada: más cómputo y una prueba más en la familia
para una pregunta que solo importa si los dos pasan.

### 6. `cf01` como descriptivo: `--descriptivos`

Un catálogo descriptivo se puntúa con sus primeras 20 semillas (las del catálogo; el manifiesto de `cf01` en los
pliegues tiene 80) contra la referencia, y sale en `descriptivos` con `entra_en_la_regla: false` y `adoptable: false`,
sin lectura pareada.
No se le pide que no use semillas del pool: son otros modelos (otro catálogo) con los mismos números de semilla.

### 7. Controles según lo que se puntúa, no según quién es la referencia

- `reproduce_cf01_cortes`: corre cuando `cf01` está entre los catálogos puntuados (referencia o descriptivo), con sus
  20 semillas en 201908. En la etapa 1 de R02 no está `cf01` y el control no aplica.
- `igual_a_la_medicion_anterior` (nuevo): para una referencia con medición anterior (`ANTERIOR = {"cf01_m25":
  resultados/r01_pliegues.json}`), la métrica por pliegue de cada catálogo puntuado que también esté en ese resumen
  tiene que coincidir (tolerancia relativa 1e-9; informa la mayor diferencia). Como los modelos se copian de R01
  (decisión 12) son los mismos archivos: el control aborta si no coincide. Que el resumen traiga a la referencia se
  comprueba **al empezar** (`metricas_anteriores`; `--comprobar-anterior` lo hace solo, y `r01_vm.sh nulo` lo llama
  antes de bajar nada): si falta, error en segundos que nombra el PR #40.
- `semillas_del_protocolo`: en **los cuatro pliegues** (antes, solo en 201908), las 20 de la referencia y las 60 del
  pool son las del protocolo y en su orden; con fila 0b, también las 20 nuevas.
- `nulo_igual_a_la_etapa_1` (nuevo en `main`; la rama de V01 tiene uno igual para `cf01`): con brazos o descriptivos,
  σ y R_d recalculados tienen que ser los de `ETAPA_1[referencia]` (`r01_pliegues_etapa1.json` para `cf01`,
  `r02_pliegues_etapa1.json` para `cf01_m25`). El archivo depende de la referencia, no del nombre del experimento: el
  ruido es del pool.
- `muestras_distintas` (decisión 4) y `modelos_publicados` con tres estados (un brazo sin modelos publicados: `null`).
- Semillas de los brazos (aborta, no es un control del resumen): con fila 0b, cada brazo tiene que usar exactamente
  sus semillas; la fila 0b no puede usar ninguna del catálogo de la referencia, y nadie una del pool.

### 8. Script: variables de entorno con los nombres de la otra rama, y `scripts/r02_vm.sh`

`scripts/r01_vm.sh` lee `R01_REFERENCIA` (cf01), `R01_NOMBRE` (r01_pliegues), `R01_PROTOCOLO`, `R01_DESCRIPTIVOS`
(vacío), `R01_PLIEGUES` (pliegues: la carpeta del bucket donde se escriben los modelos; los descriptivos se leen
siempre de `pliegues/`, la de R01), `R01_NULO_BRAZOS` (vacío), `R01_REUSAR` (vacío) y `R01_FORZAR`. Sin ninguna, hace
lo de antes (más dos llamadas que para R01 no comprueban nada: `--comprobar-anterior` y `--puede-fabricarse`). **Con
otra referencia que `cf01`, el script termina con error si el nombre es `r01_pliegues` o la carpeta es `pliegues`.** `scripts/r02_vm.sh` las fija y llama al
otro: un comando por etapa. R02 escribe en `r02/pliegues/` porque fabricar `cf01_m25` con 80 modelos en
`pliegues/<mes>/cf01_m25/` reemplazaría el manifiesto de 20 que usó R01.

Conflictos esperados al mergear (los tres en zonas chicas):

- con `agustina/variables-de-tendencia-y-evento`: `scripts/r01_vm.sh` (cabecera, variables, `fabricar`, `evaluar`) y
  `experimentos/r01_pliegues.py` (`modelos_publicados`, argumentos, control de la etapa 1, `main`), más
  `catalogo.tiene_publicados` (misma función: queda una). Lo de V01 que acá no está: `humo`, los bloques de variables
  en `puntajes` y el rechazo de un brazo sin publicados con el nombre de R01 (acá no hace falta: R02 tiene su nombre).
- con `agustina/reajuste-mensual`: `puntajes` (extrae `verificar_modelos`: se conserva su extracción) y
  `fabrica.entrenar` (cambia cómo arma el `Dataset`, unas líneas arriba de la huella).
- con las dos y con el PR #40: el final de `docs/PLAN_PRUEBAS.md` (§ 36 etapa 2, § 37, § 38 y § 39, en ese orden) y
  `docs/MEJORAS.md` (las filas 1 a 9 de la Sección 2 van antes de la Sección 3).
- con V01: la lista de catálogos de `pruebas/test_target.py` (`test_registro`) y la tabla `CATALOGOS`.

Las pruebas de R02 van en un archivo propio (`pruebas/test_r02.py`) para no tocar los que cambian las otras ramas.

### 9. Cómputo (no se corre en este cambio)

Una VM nueva por acción que prepara datos (`referencia-pliegue`, `brazos`); `nulo` y `evaluar` corren en una que ya
preparó. Máximo 4 a la vez. Segundos por semilla de M25: 19 con 2 meses (medido en R01); 28, 34 y 42 presupuestados
para 3, 4 y 5 (cota alta; la baja es 13, 16 y 20).

| Etapa | VMs | Qué | Minutos por VM | Horas de VM |
| --- | --- | --- | --- | --- |
| 1 | 4 | `referencia-pliegue` 201906, 201907, 201908, 201909 (60 modelos cada una: el pool) | 35, 45, 50, 60 | 3,2 |
| 1 | (la de 201909) | `nulo` | 30 | 0,5 |
| 2 | 3 | `brazos cf01_m25_p05`, `brazos cf01_m25_b305` y `brazos cf01_m25_s2` (80 modelos cada una) | 75 | 3,75 |
| 2 | (una de las tres) | `evaluar` con los dos brazos | 50 | 0,8 |
| 3, condicional | 1 | `brazos cf01_m25_p05_b305` y `evaluar` con los tres | 75 + 50 | 2,1 |

Más ≈ 12 min de creación por VM: ≈ 10 horas (≈ 12 con la etapa 3), ≈ US$ 5,5 a 6,5. La fila 0b va en su propia VM
(tres en paralelo, dentro del máximo de 4) y no detrás de un brazo: la misma VM con dos catálogos tardaría ≈ 2 h 10
min y alargaría el reloj una hora para ahorrar 12 minutos de creación.

### 10. La fila 0 no es un control nulo limpio (enmienda de la revisión, antes de cualquier corrida)

Las 20 semillas del catálogo de `cf01_m25` son el ensamble elegido por ser el mejor de nueve en R01: su S contra el
pool está sesgado hacia arriba por la selección. Si los brazos las compartieran heredarían ese sesgo (en R01 los
cuatro brazos sin efecto repitieron el signo por pliegue de la fila 0 en 14 de 16 lecturas), el 0,7 % de falsos
positivos no valdría condicionado al S₀ ya visto, y `cf01_m25_p05` heredaría más que `cf01_m25_b305`. Entonces la fila
0 se queda, con otro significado (lectura del efecto de selección, esperado ≥ 0, y comprobación del instrumento: fuera
de ±2·σ_S nada es adoptable), y los brazos dejan de compartir sus semillas (decisión 11).

### 11. Brazos y fila 0b con 20 semillas nuevas: 20261224–20261243

`evaluacion/pliegues.SEMILLAS_NUEVAS` (y `catalogo.SEMILLAS_R02`, la misma: una prueba las compara). 20261204–20261208
quedan libres: el plan de H01 (`busqueda-de-hiperparametros`) reserva ese rango para su curva de rondas y A01 usa
20261204 como semilla de un sorteo. `cf01_m25_s2` es `cf01_m25` con esas semillas y nada más: la fila 0b, el control
nulo de las semillas de los brazos (`NULO_DE_BRAZOS = {"cf01_m25": "cf01_m25_s2"}`, `--nulo-brazos`). Con esa
referencia, puntuar brazos sin la fila 0b es un error de argumentos. La lectura pareada de cada brazo es contra la
fila 0b (`contra_vigente_mismas_semillas.contra` lo nombra) y ya no existe contra la fila 0. La compuerta de adopción
exige las dos filas dentro de ±2·σ_S. `cf01_m25_b305` sigue sorteando otras filas que la fila 0b: su pareada es más
débil; la regla, que es contra el pool, no cambia.

### 12. Las 20 semillas de `cf01_m25` se copian de R01, no se vuelven a fabricar

`catalogo.copiar_de_pliegue` (subcomando `copiar-de-pliegue`): de la carpeta del pliegue de R01 bajada a un temporal,
copia los modelos del binario y la marca `meses_de_train.json` si el manifiesto y la marca dicen los meses del
pliegue, el catálogo de la marca es el versionado de hoy y cada archivo tiene el sha256 de su manifiesto. La fábrica
encuentra la marca que iba a pedir, reanuda esos 20 y entrena las 60 del pool; su manifiesto nuevo trae los 80.
`R01_REUSAR=pliegues` lo activa para la referencia, en los cuatro pliegues (en 201908 los modelos de esa carpeta son
los publicados, y la medición los sigue comparando con el catálogo versionado). Se ahorran 60 entrenamientos y
desaparece el riesgo de que un modelo vuelto a fabricar no sea idéntico bit a bit: por eso el control contra R01 puede
seguir abortando.
*Alternativa descartada:* volver a fabricar y relajar el control a «informar la diferencia».

## Risks / Trade-offs

- [Los resultados de la etapa 2 de R01 tienen que estar en la rama] → el PR #40 ya está en `main`; actualizar la rama
  es la tarea 6.1, y `nulo` lo comprueba al empezar.
- [Una `referencia-pliegue` que se corta no se puede relanzar en la misma carpeta] → el control lo detecta; cuesta
  rehacer ese pliegue (≤ 1 h).
- [La fila 0b gasta 80 modelos en un control] → es lo que permite leer el 0,7 % sin condicionar.
- [El umbral del brazo combinado supone independencia y el mismo ruido] → escrito como supuesto en el § 39; es
  conservador si la correlación entre brazos es positiva.
- [Tercera lectura de los mismos meses] → no se arregla con código: está en las limitaciones y en lo que el resultado
  puede y no puede decir.
- [Más variables de entorno en un script que ya era largo] → `scripts/r02_vm.sh` es el único punto de entrada de R02.

## Migration Plan

Nada que migrar. Volver atrás: no usar `scripts/r02_vm.sh`; borrar `gs://…/r02/`.

## Open Questions

- ¿El equipo acepta dejar afuera `cf01_p03` y `cf01_i2`? Está declarado; si no, es otra medición.
- La compuerta con la fila 0b (si queda fuera de ±2·σ_S, nada es adoptable) la agregó quien implementó la enmienda,
  por simetría con la fila 0: revisar.
- ¿El umbral del brazo combinado (2·σ_S contra el mejor componente) es el que el equipo quiere? Se puede cambiar
  mientras no se haya corrido la etapa 1.
