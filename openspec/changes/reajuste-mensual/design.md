# Design

## Context

- La corrida (`pipeline_competencia02/etapas/`): recepcion → validacion → perfil → calidad → features →
  verificar_features → inferencia → estrategias → escritura → publicacion → agregados y reporte → respaldo. Con `cf01`
  en una `n2-highmem-8` el mes tarda 110–137 s (`docs/tiempos.md`): unos 45 s hasta tener las variables y unos 90 s
  desde la inferencia hasta el final. El límite es 900 s, sin techo propio.
- `n-estrategias` (mergeado): el catálogo admite una recomendada y N alternativas; `catalogo.validar` solo mira `id` y
  `rol`; cada estrategia trae sus modelos con sha256 y la inferencia los carga del catálogo.
- `regla-de-mejora-con-pliegues` (PR #37): cuatro pliegues, train 201903…d−2 → validación d ∈ {201906, 201907, 201908,
  201909}; métrica M_d = promedio de la curva de ganancia entre el 2,0 % y el 3,5 % de los clientes; ruido nulo con un
  pool de 60 semillas. La etapa 1 de R01 deja en `gs://<bucket>/pliegues/<d>/cf01/` el binario de `cf01` entrenado en
  cada pliegue con 80 semillas (las 20 del catálogo y las 60 del pool), y mide σ_d y σ_S.
- Costo de entrenar el binario de `cf01` en la VM (§ 35, punto 7; inferido por filas, a confirmar con la etapa 1):
  ≈ 24, 35, 47 y 59 s por semilla con 2, 3, 4 y 5 meses, o sea **≈ 12 s por semilla y por mes de train**.
- La fábrica tiene un candado (`ULTIMO_MES_PERMITIDO = 201912`). La consigna (F1) permite reentrenar dentro del
  pipeline con los meses que llegan; la decisión del 2-dic (`docs/CONSIGNA.md`) es que la receta se define solo con
  2019 y la corrida solo la aplica.

Notación: M es el mes que se procesa. F_t es el conjunto de modelos del binario de `cf01` entrenados con 201903…t
(están en `pliegues/<t+2>/cf01/`); t ∈ {201904, 201905, 201906, 201907}. Los de F_201906 con las 20 semillas del
catálogo son los modelos publicados de `cf01`.

## Goals / Non-Goals

**Goals:**
- Una alternativa que se reentrena cada mes aplicando una receta fija, sin poner en riesgo ni cambiar la salida.
- Saber con 2019, y con el ruido a la vista, si reentrenar le gana a no reentrenar, con un protocolo escrito antes de
  ver números y con el efecto detectable calculado antes de medir.
- Código corto: una función de ventana, un proceso hijo con plazo, un experimento que solo puntúa.

**Non-Goals:**
- Promover el reajuste a recomendada (otro cambio; ver decisión 9).
- Buscar hiperparámetros, ventanas o pesos por antigüedad; reajustar el multiclase; muestrear CONTINUA.
- Volver a derivar el corte para el reajuste (hereda el del binario estático; decisión 6).
- Usar 2020 para decidir algo: ni el ensayo ni una medición eventual cambian la receta ni la promoción.

## Decisions

**1. Qué se reentrena: el binario de `cf01`, tal cual.** Mismos `params`, 300 rondas, todas las filas con peso 1,
etiqueta positiva = BAJA+1 ∪ BAJA+2. Por qué: es la receta de la recomendada, cuesta un tercio del multiclase (un
árbol por ronda en vez de tres) y es exactamente lo que entrenan los pliegues, así que la medición de 2019 mide lo
mismo que corre. Descartado: receta propia (habría que buscarla y medirla aparte).

**2. Ventana: de 201903 a M−2 hasta llegar a cinco meses; después, los últimos cinco (M−6…M−2).**
`ventana(M) = los meses con clase madura entre max(201903, M−6) y M−2`.
- Termina en M−2 porque la clase de t necesita t+1 y t+2 («Clases que maduran»).
- Con M ≤ 201909 es la ventana de los pliegues (2 a 5 meses): la simulación de 2019 es la receta, no un parecido.
- Tope en cinco porque (a) es la ventana más larga que 2019 puede medir (201903–201907 → 201909; la siguiente
  validaría en 201910, bloqueado), y (b) el tiempo es ≈ 12 s por semilla y por mes: sin tope, en 202108 la ventana
  tendría 28 meses, ≈ 330 s por semilla, una o dos semillas. Que cinco sea mejor que cuatro o que ocho **no está
  medido**: el tope lo pone el tiempo y lo que se pudo medir, no la ganancia.
- Descartado: ventana creciente sin tope (tiempo); ventana corta con pesos por antigüedad (un parámetro más, sin
  evidencia propia y con la conclusión del grupo Meses discutida por el profesor).
- En la clase (M = 202007–202009) y en el ensayo la ventana siempre tiene cinco meses. La clase de 201911 y 201912 se
  usa dentro de la corrida cuando llegan 202001 y 202002: es F1, no la fábrica.

**3. Semillas: s₀ = las primeras s₀ del catálogo, con s₀ fijado por el tiempo antes de medir ganancia.**

    s₀ = min(20, ⌊(0,75·(plazo − T_antes) − f) / t₅⌋)

con t₅ = segundos por semilla con cinco meses (≈ 59 s), f = lo fijo de la etapa (leer las variables de cinco meses y
armar el Dataset), T_antes ≈ 45 s y `plazo` el de la decisión 4. El 0,75 es porque pasarse del plazo cuesta la
estrategia del mes entero, y los meses de 2020–2021 pueden tener más filas que los de 2019. Con plazo ≈ 680 s y
f ≈ 60 s da **6 o 7 semillas**; son estimaciones, el número sale de la tarea 2.1. **Mínimo 5** (es el tamaño del
ensamble de `tc01`): con menos, el cambio no sigue sin otra decisión. Menos semillas que el estático (20) tienen un
costo en ganancia, y la medición lo incluye: compara el reajuste de s₀ contra el estático de 20.

**4. Plazo e interrupción: proceso hijo con `timeout`.** La etapa `reajuste` lanza
`python -m pipeline_competencia02.reajuste …` con `subprocess.run(timeout = plazo − transcurrido)`, donde `plazo` son
segundos **desde el inicio del comando** y lo trae la receta (se puede pisar con `DMEYF_REAJUSTE_PLAZO_S`; 0 = no
intentar). El hijo entrena en una carpeta temporal y, solo si terminó todas las semillas, escribe `reajuste.json`
(ventana, filas, positivos, semillas, sha256 de cada modelo, segundos) y mueve todo a `modelos_reajuste/<M>/`.
- Si vence el plazo, el hijo muere (`subprocess` lo mata), o falla por cualquier motivo (memoria, faltan variables de
  un mes, error de LightGBM): la etapa devuelve `disponible = false` con el motivo, registra el incidente
  `reajuste_no_disponible` (acción «advertir»; política versión 9) y la corrida sigue.
- **Todo o nada**: con menos de s₀ semillas la estrategia no está disponible. Un ensamble más chico es otra
  estrategia (otra ganancia esperada) y mezclaría meses que no se pueden comparar.
- Por qué un proceso y no un callback de LightGBM: el plazo cubre también la lectura y el armado del Dataset, una
  falla de memoria no mata a la corrida, y son diez líneas que se explican a mano. `subprocess.run(timeout=…)`
  funciona igual en Linux, Mac y Windows.
- `plazo = 900 − T_después − 120`: T_después es lo que tarda la corrida desde la inferencia hasta el final con una
  estrategia más (≈ 100 s, se mide) y 120 s es reserva. Valor provisorio 680 s; el definitivo sale de la tarea 8.2.
  No es un techo propio de la corrida: es lo que hace que el límite de la consigna se cumpla aunque el reajuste falle.
- La etapa guarda su resultado como las demás: un reintento del mes no vuelve a entrenar ni cambia de opinión.
- En una notebook el reajuste no va a entrar en el plazo: la corrida termina igual, con la estrategia no disponible.
  Es la degradación prevista, y mantiene «operable por cualquiera de los tres».

**5. Candado propio del reajuste, y el de la fábrica intacto.** `reajuste.py` se niega a entrenar si algún mes de la
ventana es posterior a M−2, si la ventana no es la que da `ventana(M)` con la receta, o si el sha256 del catálogo no
es el de la carpeta. No acepta hiperparámetros, semillas ni meses por línea de comandos: todo sale del catálogo y de
M. `entrenamiento/fabrica.py` no cambia su candado. El armado del Dataset y de los parámetros es una sola función que
usan la fábrica y el reajuste, para que un reajuste con M = 201909 dé los mismos modelos que el pliegue de 201909
(tarea 8.1: se compara el sha256).

**6. En el catálogo: una estrategia con `tipo: "reajuste"`, sin modelos.** Catálogo nuevo `cf01_rj`: las dos
estrategias de `cf01` con los mismos archivos y huellas, y una tercera, después del multiclase (así su clave en el
reporte es su id y las series de las otras dos no cambian):

    {"id": "reajuste_cf01", "rol": "alternativa", "tipo": "reajuste", "objetivo": "binary", "modelos": [],
     "receta": {"params": {…los del binario…}, "rondas": 300, "semillas": [las primeras s₀],
                "ventana": {"primer_mes": 201903, "max_meses": 5, "ultimo": "M-2"},
                "muestreo_continua": null, "plazo_s": …, "medido_en": "PLAN_PRUEBAS § A01 y docs/tiempos.md"},
     "corte": {…el del binario estático, con "heredado_de": "binario_cf01_20s"}}

`catalogo.validar` rechaza un catálogo donde la estrategia de tipo reajuste es la recomendada, o cuya receta no trae
todos los campos. El corte se hereda (2,4 % de los clientes, dentro de la banda de la métrica) y el catálogo lo dice:
no se volvió a derivar para un ensamble de s₀ semillas con otra ventana. Alcanza para una alternativa; una promoción
tiene que derivarlo.

**7. Muestreo de CONTINUA: no, y la receta no depende de él.** `muestreo_continua` queda `null`. `cf01_m25` no pasó la
regla anterior y se está volviendo a puntuar con la del § 35. Si s₀ < 5 y `cf01_m25` pasa la regla nueva, usarlo acá
es otra decisión con su propia medición (sus pliegues tienen 20 semillas, no 80): no se hace en este cambio.

**8. Variables de la ventana: guardadas, no recalculadas.** Cada corrida ya calcula y guarda las variables del mes;
pasan a un lugar estable de la carpeta (`features/<mes>.parquet`). `preparar_ejecucion` calcula, fuera del límite de
tiempo y por el mismo camino que la fábrica, las de los seis meses anteriores al primero que se va a procesar (los que
alguna ventana puede pedir). Vale porque las variables de un mes solo miran hacia atrás («Cálculo incremental»; la
prueba de § 35 que agrega meses posteriores). Si falta el archivo de un mes de la ventana, el reajuste no está
disponible; no se recalcula dentro del plazo. La etiqueta sale de la regla única de clases, con la presencia en la
historia: positivo en t = ausente en t+2. Memoria: 5 meses × ≈ 165 mil filas × 760 variables × 8 bytes ≈ 5 GB.
Descartado: recalcular las variables de cinco meses en cada corrida (tiempo dentro del plazo, y un segundo camino).

**9. Solo alternativa; la promoción es otro cambio.** Con el reajuste como alternativa, «Misma recomendada todos los
meses» y «Resultados reproducibles» valen sin tocarlos: la salida es la del binario estático y se prueba que es
idéntica byte a byte con `cf01` y con `cf01_rj`. Como recomendada habría que decidir qué se publica el mes en que no
entra en el plazo, aceptar que la salida deje de ser idéntica entre entornos (el sha256 de un modelo entrenado depende
de la máquina) y derivar su corte. Lo que se agrega acá:
- una alternativa puede no estar disponible un mes (MODIFIED «Varias estrategias, una recomendación»);
- el reajuste es repetible **en el mismo entorno** (mismas entradas → mismos sha256); entre entornos la diferencia se
  mide (tarea 8.1) y no se exige igualdad;
- la evidencia para una promoción futura es la de A01 (2019) y **se escribe antes de correr el ensayo con
  `cf01_rj`**: lo que el ensayo muestre en 202001–202006 es seguimiento y no puede decidirla.

**10. Cuando el reajuste no está disponible.** El `reporte.json` del mes lista la estrategia con `disponible: false`
y el motivo; no hay puntajes, envíos, fila en `h_estrategia_mes` ni coincidencia para ese mes, y el reporte y el
tablero lo muestran como «no disponible», no como cero. La retrospectiva la saltea. La salida no cambia.

## Protocolo A01: reajuste contra estático en 2019 (escrito antes de calcular)

Se copia a `docs/PLAN_PRUEBAS.md` (tarea 1.1) antes que el código que mide. Las constantes de R01 no se tocan.

**Qué se compara.** Sin entrenar nada: se puntúan los modelos de los pliegues de `cf01` en meses posteriores al suyo.
Para un mes d, «reajuste» = F_{d−2} (el modelo de su pliegue) y «estático» = F_t con t < d−2 (un modelo que dejó de
reentrenarse en t). Todos cumplen t + 2 ≤ d. Hay seis pares:

| Mes d | Reajuste | Estático, 1 mes atrasado | 2 meses | 3 meses |
| --- | --- | --- | --- | --- |
| 201907 | F_201905 | **a:** F_201904 | | |
| 201908 | F_201906 | **c:** F_201905 | b: F_201904 | |
| 201909 | F_201907 | **f:** F_201906 (el `cf01` publicado) | e: F_201905 | d: F_201904 |

201906 no entra (no hay modelo más viejo que el de su pliegue). 201910 sigue bloqueado.

**Cuántas comparaciones independientes son: a lo sumo tres, y no del todo.** Son tres meses de validación y cuatro
conjuntos de modelos. Los seis pares comparten meses (b y c, y d, e y f, se restan del mismo reajuste) y modelos
(F_201905 es reajuste en a y estático en c). 201908 y 201909 ya se miraron muchas veces. No son seis muestras.

**Métrica.** La del § 35: M_d = promedio de la curva de ganancia entre el 2,0 % y el 3,5 % de los clientes de d.

**Tamaños.** El estático con 20 semillas (como el catálogo) y el reajuste con s₀ (decisión 3; fijado en la tarea 2.1,
antes de calcular ninguna ganancia). Se informan además s ∈ {3, 5, 7, 10, 15, 20}, declarados acá; si el tiempo medido
después obliga a otro s, la lectura principal pasa a ser esa fila y se anota (s lo decide el tiempo, nunca la ganancia).

**Estimación** (con las 60 semillas del pool, 1.000 sorteos, generador con semilla 20261204): en cada sorteo se
permutan las 60 y se arman ensambles de 20 y de s con semillas distintas. Para cada celda (t, d):
- E(t, d) = media de M_d sobre los ensambles de 20 de F_t; R_s(d) = media de M_d sobre los ensambles de s de F_{d−2};
- **D(t, d) = R_s(d) − E(t, d)**: lo que gana por mes el reajuste de s semillas contra el estático de 20;
- se descompone en D = V + C, con V(t, d) = E(d−2, d) − E(t, d) (efecto de la **ventana**, a igual tamaño 20) y
  C(d) = R_s(d) − E(d−2, d) (costo de usar s semillas; se espera ≤ 0).

**Ruido (solo el de las semillas).** σ₁²(n; t, d) = varianza de M_d de un ensamble de n de F_t, estimada como en el
§ 35: la mitad de la varianza de la diferencia entre dos ensambles disjuntos de n. La media sobre todos los ensambles
de n sacados de 60 semillas se comporta como un ensamble de 60: su varianza es ≈ σ₁²(n)·n/60 (la misma aproximación
con que el § 35 dice que la referencia tiene σ₁²/3). Entonces

    ee(D(t, d))² ≈ σ₁²(20; t, d)·20/60 + σ₁²(s; d−2, d)·s/60

y para una suma de pares, lo mismo con las varianzas de las sumas por sorteo (los mismos ensambles en todos los
meses, para que la correlación entre meses quede adentro). A mano: si la varianza cae como 1/n, las dos partes valen
σ₁²(20)/3 y **ee(D) ≈ σ_d/√3 ≈ 0,58·σ_d**, con σ_d el del pliegue en R01. No se resta la covarianza entre el estático
y el reajuste (comparten números de semilla): si es positiva, el error está sobrestimado, que es el lado prudente.

**Lectura principal, una sola: S = D(a) + D(c) + D(f)**, los tres pares de un mes de atraso. Por qué estos: cada mes y
cada conjunto de modelos entra una vez de cada lado; es la dosis más chica (en la clase el atraso es de 13 a 15
meses), así que es la lectura prudente; y el estático más flojo (F_201904, dos meses de train) pesa una sola vez. La
serie con el estático congelado en 201904 (a, b, d) ganaría casi seguro solo por tener más datos, y no se usa para
decidir. El par f es además el único con la forma de producción (estático de cuatro meses, el publicado, contra
reajuste de cinco).

**Regla (K = 2, como el § 35).** Siempre se informa cada D, V, C y S como estimación ± 2·ee.
- **Entra como alternativa** si (i) el tiempo es viable (s₀ ≥ 5 y el mes más largo medido en la VM termina antes de
  900 s) y (ii) V_S = V(a) + V(c) + V(f) > −2·ee(V_S): reentrenar con un mes más, a igual tamaño, no está demostrado
  dañino. No se le pide ganar: como alternativa no cambia la salida, y a un mes de atraso el costo de las pocas
  semillas puede tapar un efecto que en la clase sería mayor. Si (ii) falla, hay un error o la idea no sirve: no entra.
- **Tiene evidencia para recomendada** (se anota; no promueve nada en este cambio) si S > 2·ee(S), D(f) > 0 y ninguno
  de los seis pares tiene D < −2·ee(D).
- Descriptivo, sin regla: los seis pares ordenados por atraso (¿crece D con el atraso?), V y C por separado, y la
  réplica con las 20 semillas del catálogo (estático = las 20; reajuste = las primeras s₀, que es lo que haría la
  corrida).

**Efecto detectable (se calcula antes de calcular ningún D).** Con efecto verdadero medio δ por mes, S vale 3·δ:

    P(S > 2·ee(S)) = Φ(3·δ/ee(S) − 2)   →   δ₅₀ = 0,67·ee(S),   δ₈₀ = 0,95·ee(S),   δ₉₀ = 1,09·ee(S)

A mano, ee(S) ≈ √(Σ_d σ_d²/3) si los tres meses fueran independientes (≈ σ si los σ_d son parecidos; δ₈₀ ≈ 0,95·σ) y
hasta Σ_d σ_d/√3 si estuvieran del todo correlacionados (δ₈₀ ≈ 1,64·σ). Para el par f solo: δ₈₀ = 2,84·ee(D(f)) ≈
1,64·σ_201909. Sin efecto, la regla da positivo ≈ 2,3 % de las veces (menos, si el error está sobrestimado). El script
tiene un modo `--solo-ruido` que calcula σ₁, ee y δ₈₀ sin calcular ninguna media; ese número se escribe y se commitea
primero. **Efecto plausible: 5 M por mes** (el de referencia de R01; 5,8 M es lo que dijo medir Features Históricos).
Si δ₈₀ > 5 M, la medición no tiene potencia: se escribe antes de ver los D, se informa todo como descriptivo y no se
declara «evidencia para recomendada»; agrandar el pool es una decisión que se toma en ese momento, no después.

**Qué se espera, dicho antes:** V > 0 y creciente con el atraso; C < 0; S chico, posiblemente dentro del ruido.

**Controles.** Las celdas de la diagonal (F_{d−2} en d) tienen que reproducir la referencia R_d de
`r01_pliegues.json`; cada modelo se comprueba contra el sha256 del manifiesto de su carpeta; el candado exige que el
train del manifiesto sea 201903…t con t + 2 ≤ d y d ∈ {201907, 201908, 201909}, antes de leer la clase.

**Salvedades que acompañan a cada número.**
- El ± es solo ruido de semillas. El ruido entre meses no se mide, y son tres meses que comparten modelos.
- 201908 y 201909 ya se miraron; solo 201907 es nuevo.
- Atraso de 1 a 3 meses contra 13 a 15 en la clase: 2019 no puede medir lo que más importa. Que D crezca con el
  atraso en 2019 es un indicio, no una medición de 2020.
- «Más datos» y «datos más nuevos» van juntos (ventanas de 2 a 5 meses); en producción la ventana es siempre de
  cinco. Solo el par f tiene esa forma, y es un mes.
- La suma pesa más los meses con más BAJA+2, y +5 M son menos de cinco clientes por mes.

## Decisiones tomadas al implementar (grupos 4 a 6)

Donde el design no alcanzaba o era ambiguo, se tomó la opción más simple compatible con las specs:

**I1. La primera alternativa no puede ser de reajuste.** `catalogo.validar` rechaza, además del reajuste como
recomendada, un catálogo cuya primera alternativa es de reajuste. Por qué: la primera alternativa es el par fijo de
`coincidencia` y la clave `alternativa` del reporte; si pudiera faltar un mes, la corrida quedaría con una sola
estrategia y las series cambiarían de clave. En `cf01_rj` va tercera, como decía la decisión 6.

**I2. Semillas y plazo: provisorios, y se cambian sin tocar código.** `cf01_rj` sale de
`catalogo derivar --catalogo cf01_rj [--semillas N] [--plazo S]`. Los valores por defecto (7 semillas, 680 s) son la
fórmula de la decisión 3 con una sola lectura por ventana de la etapa 1 de R01 (t₅ ≈ 57 s, sin promediar) y con
T_antes, f y T_después estimados: ⌊(0,75·635 − 60)/57,2⌋ = 7. El catálogo los marca como provisorios (`receta.tiempo`);
los definitivos salen de las tareas 2.1 y 8.2. `validar` exige que las semillas sean las primeras de la estrategia de
la que se hereda el corte, y `derivar` rechaza menos de 5 (el mínimo de la decisión 3). Además: a lo sumo una
estrategia de reajuste por catálogo, y `plazo_s` menor que 900 (lo exige la spec; también vale para
`DMEYF_REAJUSTE_PLAZO_S`).

**I3. La no disponible va en una lista aparte del `reporte.json`.** La decisión 10 decía «lista la estrategia con
`disponible: false`». Se guarda en `estrategias_no_disponibles` (id, rol, tipo, score, fracción, `disponible: false`,
motivo), no dentro de `estrategias`. Por qué: todo lo que recorre `estrategias` (fila del reporte acumulado,
agregados, retrospectiva, reporte guardado, `correr_meses`) espera puntajes y envíos; con la lista aparte ninguno
cambia y un catálogo sin reajuste da el mismo `reporte.json` que antes. `reajuste` (en la raíz del reporte del mes)
dice qué pasó: disponible, origen (entrenado o guardado), ventana, semillas, filas, positivos y segundos, o el motivo.

**I4. Las variables se guardan solo si el catálogo trae reajuste.** La etapa `features` copia las del mes a
`features/<mes>.parquet` cuando `entorno.json` dice que el catálogo tiene una estrategia de reajuste (lo anota
`preparar_ejecucion`), y la etapa `reajuste` no lee nada sin esa marca. Por qué: una carpeta con `cf01` (la de la
clase) queda byte a byte como antes (comprobado con datos sintéticos contra el código de `main`: mismas salidas,
decisiones, variables y `reporte.json`, salvo la versión de la política). El delta de `historia-y-features` se ajustó
para decirlo. Es una copia del archivo del diagnóstico (≈ el mismo tamaño otra vez en disco); un reintento la pisa.

**I5. `features/` no va al respaldo.** `respaldo.EXCLUIR` la saltea: subirla costaría tiempo dentro del mes (la
primera vez, seis meses de variables) y se rehace con la historia:
`python -m pipeline_competencia02.reajuste variables --ejecucion <carpeta>`. `modelos_reajuste/` sí se respalda.

**I6. Las funciones compartidas con la fábrica.** `entrenamiento.fabrica.matriz` (la matriz por lotes de columnas) y
`dataset_binado` (el Dataset binado por objetivo) se extrajeron de `cargar_entrenamiento` y `entrenar` sin cambiar
sus sentencias; `features.crear_src` es el tramo «rotas → limpieza → relleno → prev» de `vista_features`. La etapa
`features` de la corrida no se tocó (ejecuta las mismas sentencias con sus mediciones en el medio): la igualdad entre
lo que guarda la preparación, lo que guarda la etapa y lo que calcula la fábrica está probada con datos sintéticos.
El reajuste importa `entrenamiento.fabrica` desde el pipeline (como ya se importa `evaluacion`).

**I7. Resultado guardado: de quién es.** `reajuste.json` guarda la huella del catálogo y el sha256 del archivo de
entrada del mes. Un reintento usa lo guardado solo si coinciden; si no (se corrigió el archivo, cambió el catálogo),
la estrategia queda no disponible en ese intento y no se vuelve a entrenar. Por qué: la clase de M−2 sale de la lista
de clientes de M; un modelo entrenado con otra lista no es el del mes.

**I8. El motivo que se publica es corto y lo arma el código.** El reporte guardado es público: el motivo es uno de
los textos de `etapas/reajuste.py` o de `reajuste.NoDisponible` (meses, cantidades, código de salida; sin rutas ni
texto de excepciones). El final de la salida del hijo queda en `reajuste.json` (`detalle`) y en
`registro/log_<ejecución>_reajuste.txt`, que no se publican.

**I9. La etapa nunca corta la corrida.** Además del plazo y de la falla del hijo, cualquier excepción de la propia
etapa (un plazo mal escrito en la variable de entorno, un `reajuste.json` ilegible) deja la estrategia no disponible
con «la etapa de reajuste falló (<tipo>)» y la corrida sigue. Solo la falla inyectada para pruebas
(`PIPELINE_C02_FALLA=error_en_reajuste`, en el oyente) corta, como en cualquier etapa.

**I11. El hijo no queda huérfano ni pasado de hora (revisión).** Antes, si mataban a `mensual`, el hijo seguía
entrenando. Ahora el hijo comprueba **entre semillas** (`reajuste.seguir`) que su padre sigue siendo el mismo
(`os.getppid()`) y que no pasó la hora límite absoluta que le pasa la etapa (`--limite`); si no, borra su carpeta a
medias y sale con un código propio (4 plazo, 5 sin padre). La etapa espera 10 s más antes de matarlo. La etapa no
lanza otro hijo mientras exista `.tmp-<M>-<pid>` de un proceso de reajuste vivo: queda no disponible con ese motivo
(y guardado: no cambia de opinión). La huella del archivo de entrada se la pasa la etapa (`--entrada-sha256`): es
procedencia, no receta, y el candado «sin hiperparámetros, semillas ni meses por argumento» sigue. La demora de
prueba (`PIPELINE_C02_FALLA=demora_en_reajuste`) quedó acotada a 30 s y corta con las mismas comprobaciones. Límite
que queda: dentro de una semilla (≈ 1 min) el hijo no mira nada; un huérfano vive como mucho eso.

**I12. Una falla después de entrenar no corta ni queda pegada (revisión).** Los puntajes del reajuste se validan
aparte de los estáticos (largo, finitos, en [0, 1]) y una excepción al predecir con sus modelos se ataja: en los dos
casos la estrategia sale de `estrategias`, `semillas` y `ensamble` antes de escribir ningún archivo, queda no
disponible con el aviso y `reajuste.json` se reescribe como fallido (`fallo_despues_de_entrenar`), igual que cuando
los modelos no verifican al cargar. Sin eso, un reintento volvía a usar los mismos modelos y volvía a fallar. Un
modelo **estático** que no carga o no puntúa sigue cortando la corrida. `correlacion_de_rangos` es `null` si algún
puntaje es constante (antes, los rangos por `argsort` daban un número arbitrario).

**I13. Plazo efectivo (revisión).** `plazo efectivo = min(plazo_s, 900 − T_después − 120)`, con T_después medido en
la carpeta: el mayor, entre los meses completados, de «total del mes − etapas hasta el reajuste». Sin meses, 100 s
(el valor de la decisión 4). Por qué así: es una resta que se explica a mano, usa lo que la carpeta ya guarda y hace
que una máquina más lenta acorte el plazo sola desde el segundo mes. No cubre el primer mes en una máquina lenta ni
las etapas anteriores: para garantizar el límite fuera de la VM, `DMEYF_REAJUSTE_PLAZO_S=0` (README y OPERACION). No
se lanza si lo que queda es menos que `fijo_s + s_por_semilla_5_meses` de `receta.tiempo` (provisorios; sin el
campo, 0). No se pide que alcance para todas las semillas: esos tiempos son estimaciones y el plazo ya corta.

**I14. Validación más estricta de la receta (revisión).** `params` y `rondas` tienen que ser los de la estrategia
de la que se hereda el corte (el reajuste es ese modelo, sin búsqueda); `primer_mes` es un entero yyyymm ≥ 201903;
`max_meses` entre 1 y 12. `cargar` rechaza un `--actual` que no traiga solo el mes que se procesa. `origen` distingue
`entrenado`, `guardado`, `fallido` y `no_intentado`.

**I15. A01 en código (tareas 3.1 a 3.3).** `pliegues.comprobar_par` acepta, para d ∈ {201907, 201908, 201909}, el
train de un pliegue que valide en un mes ≤ d (o sea 201903…t con t + 2 ≤ d); `comprobar_ventana` de R01 no cambia.
`experimentos/a01_reajuste.py` reusa de R01 la lectura del manifiesto y la comprobación de sha256
(`r01_pliegues.verificar_modelos`, extraída sin cambiarla) y `cf01_cortes.datos` para las variables y la clase de
cada mes (la de 201907, de su archivo aparte). Los candados de las nueve celdas corren antes de leer ninguna clase.
Lo que el protocolo no detallaba quedó escrito en el § 37 antes del código: posiciones de cada ensamble en la
permutación, la suma de pares sorteo por sorteo y el control de la diagonal con el sorteo de R01. Dos archivos de
salida (`a01_reajuste_ruido.json` y `a01_reajuste.json`) y `--puntajes` para que la medición reuse lo que puntuó
`--solo-ruido` (se invalida si cambia el sha256 de algún modelo). La condición de tiempo del veredicto «alternativa»
no la puede cerrar el script: queda anotada como pendiente de la tarea 8.2.

**I16. Resultado de A01 y qué cambia (4-dic).** S = −2,01 M ± 6,54 M con 7 semillas: 2019 no da evidencia de
ganancia para el reajuste como está especificado; entra como alternativa (falta el tiempo) y no tiene evidencia para
recomendada (`PLAN_PRUEBAS.md` § 37). El alcance del cambio no cambia. El costo de las pocas semillas (C) es lo que
más pesa; un reajuste con una receta más rápida (muestreo) sería otra medición y otro cambio.

**I17. Grupo 8 preparado.** `scripts/reajuste_vm.sh` (equivalencia, tiempo, ensayo). La equivalencia no corre el
pipeline de 201909: prepara una carpeta con historia hasta 201908, toma 201909 de la historia de 2019 como «mes que
llega» y llama a `reajuste.entrenar`, que es el mismo código del hijo; compara sha256 con el pliegue y, si difieren,
puntajes. El hijo anota su pico de memoria en `reajuste.json` (`pico_memoria_mb`).

**I18. Después de medir (4-dic): 7 semillas y 680 s quedan; el catálogo no se regenera.** Con los términos medidos
(T_antes ≈ 31 s, lo fijo ≈ 25 s, T_después ≈ 90 s, 58 s por semilla con la ventana de 201909 y más con ventanas más
grandes) la fórmula de la decisión 3 da 7 en los seis meses del ensayo, justo en el borde (la etapa usó hasta el
75 % de lo que quedaba del plazo), y `900 − T_después − 120` da 690: se deja 680. `catalogo/estrategias_cf01_rj.json`
no se tocó: su `receta.tiempo` sigue con las lecturas previas y la palabra «PROVISORIO», porque cualquier cambio de
texto cambia la huella y el catálogo versionado es exactamente el que corrió en la VM (equivalencia, tiempo y
ensayo). Lo medido está en `docs/tiempos.md`. El tiempo crece con las filas de la ventana; más allá de 202006 no hay
medición, y si no entra en el plazo la alternativa queda no disponible.

**I10. Pruebas con datos sintéticos.** No hay dataset ni muestra chica en la máquina donde se implementó:
`pruebas/sinteticos_reajuste.py` arma una historia chica (clientes que entran, se van y vuelven; una variable rota) y
la carpeta se prepara y se corre con los comandos reales. La prueba con la muestra chica
(`TestMuestraConReajuste`) está escrita y **no corrió**.

## Tiempo

    T_mes ≈ T_antes + f + s₀·t₅ + T_después        (≈ 45 + 60 + 6·59 + 100 ≈ 560 s, estimado)

Todo es estimación hasta medir: t₅ sale de los modelos de los pliegues (tarea 2.1) y el mes completo de
`scripts/control_de_tiempo.py --catalogo cf01_rj --limite 900` en 202001 y 202006 (tarea 8.2), que escribe cuánto
sobra. La inferencia de la estrategia nueva suma ≈ 0,8 s por semilla. Si el reajuste no entra, el mes tarda a lo sumo
`plazo + T_después` ≈ 780 s.

## Risks / Trade-offs

- [El reajuste no entra en el plazo en la clase (más filas, VM más lenta)] → s₀ dimensionado al 75 %; plazo con 120 s
  de reserva; la corrida termina con las demás y la salida no depende de él.
- [La medición de 2019 no tiene potencia] → δ₈₀ se calcula y se escribe antes de ver los D; sin potencia no hay
  veredicto de «evidencia».
- [Un mes con muchas variables rotas queda cinco meses dentro de la ventana] → las variables entran tratadas como
  declara el catálogo; el reporte muestra la ventana de cada mes. No se mitiga más en este cambio.
- [El ensayo muestra al reajuste ganando o perdiendo en 2020 y tienta a decidir con eso] → el veredicto de 2019 se
  commitea antes del ensayo con `cf01_rj`; la spec dice que el ensayo no cambia la receta.
- [Los modelos reajustados no son idénticos entre máquinas] → solo se exige repetibilidad en el mismo entorno; la
  diferencia entre la VM y el pliegue se mide.
- [El corte heredado no es el óptimo del reajuste] → aceptado para una alternativa y dicho en el catálogo.
- [Memoria en una notebook de 16 GB] → el hijo muere o vence el plazo: no disponible, la corrida sigue.

## Migration Plan

`cf01` no cambia y sigue siendo el catálogo de la clase hasta que el equipo decida. `cf01_rj` se publica aparte; una
carpeta preparada con `cf01` no necesita nada. Sin migraciones de base (la política pasa a la versión 9). Volver atrás
es usar `cf01`.

## Open Questions

- Si `cf01_rj` reemplaza a `cf01` como catálogo de la clase: lo decide el equipo después del ensayo (tarea 8.4); no
  cambia nada de lo que se construye.
