# Proposal

## Why

La consigna permite reentrenar dentro del pipeline si entra en el tiempo, y un modelo entrenado solo con 2019 envejece:
en la clase se procesan 202007–202009. El plan original de `esqueleto-del-pipeline` tenía una segunda estrategia que se
reentrena cada mes con las clases que van madurando. Se sacó de ese cambio porque, con los tiempos de entonces, la
inferencia ocupaba el 80 % del mes (notebook, `docs/INTEGRACION.md`). Con `cf01` en la VM el mes tarda 110–137 s de los
900 (`docs/tiempos.md`). Es además una de las pocas ideas del plan que se aleja de la receta del baseline, que es lo
que mide el criterio de exploración.

## What Changes

- Una estrategia **`reajuste`**: mismos hiperparámetros que la estática, reentrenada cada mes con una ventana que
  termina en M−2, con todas las bajas y una fracción de CONTINUA con peso compensado (en Sampling_1, conservar todas las
  bajas y la mitad de CONTINUA con peso 2 no perdió; acá es hipótesis a medir) y pocas semillas.
- **Depende de** `muestreo-de-continua`, que fija la receta de muestreo, y de `modelo-de-respaldo`, que hace el cambio
  a N estrategias. Si `peso-de-baja3` se adopta, el último mes etiquetado de la ventana es M−3, no M−2, y la receta lo
  tiene que decir.
- **Presupuesto de tiempo propio**: si el reajuste lo excede, se interrumpe limpio, la estrategia queda marcada como no
  disponible para el mes y la corrida termina con las demás.
- La fábrica fija la **receta** (hiperparámetros, ventana de meses, fracción de CONTINUA y su peso, cantidad de
  semillas) y la ensaya sobre 2019 midiendo el tiempo en la VM; en producción no se busca nada.
- En el catálogo entra como una tercera estrategia, alternativa (necesita el cambio a N estrategias, que hace
  `modelo-de-respaldo`); pasa a recomendada solo con evidencia de 2019
  (simulando la llegada de los meses dentro de 2019).
- **Registro de la mejora**: la comparación simulada en 2019 contra la estática es una fila del registro común de
  mejoras (`docs/MEJORAS.md`, definido en la tarea 7.9 de `esqueleto-del-pipeline`), con el tiempo de reentrenamiento medido en la VM y
  `sumable = no` (es una simulación, no el catálogo con un cambio más).
- Antes de implementarla hay que medir cuánto tarda entrenar una semilla con la ventana elegida en una `n2-highmem-8`:
  es la condición para que el cambio exista.

- **Evidencia del grupo Meses del lunes (video del 23-nov-2026, test 201910, 5 semillas; hipótesis, no hechos)**: los
  cuatro meses del baseline con pesos que bajan 25 % por mes de antigüedad (1; 0,75; 0,5; 0,25) dieron una ganancia
  «ligeramente menor», solapada con el baseline, con un reentrenamiento unas 8 veces más rápido (0,7 min por semilla).
  Seis meses dieron la misma mediana, con un máximo más alto (295,4 M; «unos 5 millones más de ganancia máxima»), y
  tardaron 48 min; un solo mes perdió unos 14 M. Pero el profesor (Alejandro Bolaños) la llamó «una conclusión
  equivocada» y pidió discutirla en la clase del 30-nov-2026. En `docs/` no quedó registrado qué se concluyó (ver
  «Decisiones pendientes»). La ventana corta con pesos por recencia es solo un candidato a revisar para la receta. Features Históricos midió que entrenar con una ventana creciente hasta t−2 le gana a la ventana fija
  201903–201906 por unos 5,8 M por mes. Es otro argumento para que el modelo se reajuste.

Tareas del plan original que vienen acá, con la numeración de esa versión (hoy esos números son otras tareas): 6.4
(receta y ensayo sobre 2019 con el tiempo) y 7.2 (reajuste con presupuesto e interrupción limpia; prueba con
presupuesto mínimo).

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `fabrica-de-modelos`: se agrega la receta de la estrategia de reajuste.
- `corrida-mensual`: se agrega el reentrenamiento con presupuesto de tiempo.
- `historia-y-features`: la corrida guarda las features de los meses de la ventana, no solo las del mes.

Las capacidades están en `openspec/specs/<nombre>/`; los requisitos que `esqueleto-del-pipeline` tenía sobre el
reajuste están en `specs/` de este cambio, tal como estaban. El delta de `historia-y-features` se escribe al encarar
el cambio.

## Impact

- **Código**: una etapa nueva en la corrida mensual, entre las features y las estrategias; la receta en el catálogo.
- **Tiempo**: es el riesgo principal; el límite de 15 minutos no se negocia.
- **Datos**: la corrida necesita guardar las features de los meses de la ventana, no solo las del mes.

## Decisiones pendientes

- **Reentrenar con meses de 2020 contra la regla de meses** (resuelto en lo de fondo el 2-dic; ver la última
  viñeta). El reajuste entrena en producción con clases de 2020
  (hasta M−2). Eso choca con CLAUDE.md § «Meses» («las estrategias y los modelos se definen solo con 201901–201912»),
  con el candado de `entrenamiento/fabrica.py` (`ULTIMO_MES_PERMITIDO = 201912`; requisito «Meses permitidos para
  definir modelos» de `openspec/specs/fabrica-de-modelos/spec.md`, escenario «Intento de usar 2020») y, leído
  estricto, con «El ensayo no define nada» (`openspec/specs/ensayo-y-meses-reservados/spec.md`). Opciones: una
  excepción explícita para el reentrenamiento de la corrida (aplica una receta fija, no elige nada); que la decisión
  sobre F6 cambie la regla; o descartar el cambio.
- **Si el reajuste pasa a recomendada.** Choca con tres requisitos de `openspec/specs/corrida-mensual/spec.md`:
  «Misma recomendada todos los meses» (qué publica la salida si el reajuste no entra en su presupuesto, cuando el
  escenario ADDED dice que la corrida termina con las demás); «Resultados reproducibles» (salida idéntica byte a byte
  en dos entornos, cuando el sha256 de un modelo reentrenado depende de la máquina: `scripts/comparar_fabrica.py`); y
  «Límite de tiempo», escenario «Catálogo elegido con margen» (lo reemplaza «Catálogo elegido contra el límite» de
  `sin-techo-propio`: el límite es 900 s, sin techo propio), que no cuenta el reentrenamiento.
  Opciones: dejar el reajuste solo como alternativa, o declarar esos requisitos como MODIFIED.
- **Ventana de la receta.** En `docs/` no quedó registrado qué se concluyó en la clase del 30-nov sobre entrenar con
  ventanas cortas o largas. 201911 y 201912 no se etiquetan con 2020 (decisión del 2-dic).
- **Regla de meses: decidido (2-dic, `docs/CONSIGNA.md` § Observación de clase).** Se mantiene la consigna escrita:
  este cambio se define y se mide solo con 2019 (desarrollo 201908 y 201909; 201910 bloqueado). 2020 sirve solo
  para ensayar y testear el resultado (el ensayo 202001–202006 y, desde 202007, mediciones eventuales con tope de
  3), sin elegir ni ajustar nada con eso.
  Para este cambio en particular: reentrenar **dentro del pipeline** con los meses que llegan está permitido por F1
  («Se puede reentrenar dentro del pipeline mes a mes»). La receta (hiperparámetros, ventana, muestreo, semillas) se
  define con 2019 y la corrida solo la aplica. Lo que falta es escribirlo en la spec: el candado de la fábrica
  (`ULTIMO_MES_PERMITIDO`, «Meses permitidos para definir modelos») es para definir el catálogo, y el reajuste
  necesita una excepción explícita para entrenar en la corrida.