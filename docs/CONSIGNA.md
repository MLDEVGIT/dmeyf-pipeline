# Consigna de la competencia 02 (comisión lunes)

Actualizado el 1-dic-2026. Une la consigna del equipo (24-nov) con el resumen de `dmeyf-competencia-2`
(`docs/consigna.md`, 27-nov). Ante la duda manda el mensaje de Zulip de F1.

## Fuentes

| Id | Fuente | Fecha | Cómo se accedió |
|---|---|---|---|
| **F1** | Consigna de Alejandro Bolaños, `Pipeline > Consigna` (Zulip 208498) | 30-oct-2026 | Resumida por Agustina desde el mensaje; el resumen está en § Qué se entrega y § Evaluación. |
| **F2** | Presentación `pipeline-competencia-2.html` «El pipeline de la Competencia 2» (clase del 2-nov, Zulip 210002), compartida por Joaquín Aramendía | 4-nov-2026 | Archivo local `Downloads/pipeline-competencia-2.html` (sha256 `559a307b2854ed3a…`, 13 diapositivas). No se copia al repo porque es material de la cátedra; las citas de abajo son textuales. |
| F3 | Aclaraciones del baseline del experimento grupal (Zulip 208135, 211210, 211718, 212043, 212249) | 28-oct a 12-nov | `dmeyf-experimento-sampling` (bitácora). Son del experimento de sampling, no de esta competencia. |
| F4 | Libro de la Asignatura | — | Fechas del cierre de la Última Competencia. |
| F5 | Respuestas de la cátedra transmitidas por Agustina | 27-nov-2026 | Esquema de los archivos de clase; corrida y examen el mismo día. |
| F6 | Respuestas y decisiones transmitidas por Agustina | 1-dic-2026 | Fecha límite del repo, datos externos, dónde se corre en la clase, ganancia, y la observación del profesor sobre meses posteriores (dicha en vivo, no está en Zulip): se puede probar el modelo con esos meses y ajustar a partir de eso. |

## Qué se entrega

Un pipeline que procesa los datos mes a mes y produce los scores para marketing y un reporte de seguimiento (F1).

| | |
| --- | --- |
| Entrada | `input/<yyyymm>.csv`, separador `,`, con encabezado, sin clase. Cada archivo se procesa una sola vez; la corrida se puede iniciar a mano |
| Salida | `output/churn_<yyyymm>.csv`, separador `,`, con encabezado: `numero_de_cliente`, `probabilidad`, `enviar` (1 o 0); columnas opcionales con valor comercial |
| Estrategias | al menos dos modelos o estrategias por corrida; una sola recomendación por cliente; las demás se comparan en el reporte |
| Tiempo | 15 minutos por mes, desde que se copia el archivo hasta que están la salida y el reporte actualizado |
| Reporte | acumulativo, se actualiza con cada mes y muestra la evolución del modelo en «producción» |
| Datos de diseño | estrategias y modelos se definen solo con 201901–201912 (201912 no tiene clase; 201911 solo BAJA+1). Se puede reentrenar dentro del pipeline mes a mes si entra en el tiempo |
| Stack | libre; «un script, o una secuencia de scripts, es una excelente elección» |

**Antes de la clase:** entorno probado, la secuencia completa 202001–202006 corrida, y el repo de GitHub compartido
con un README claro. **En la clase:** la cátedra entrega archivos equivalentes a 202007, 202008 y 202009; se copian de a
uno y se procesan mientras el tutor revisa el código, mira los reportes y pregunta por las decisiones de arquitectura.

## Evaluación

40 % de la nota de la segunda competencia, en cuatro criterios; uno puede compensar a otro (F1).

1. **Calidad de los scores**: qué tan buenos y estables; curvas de ganancia y recomendaciones.
2. **Exploración**: originalidad de las estrategias y su justificación, lejos de la receta del baseline.
3. **Medición**: qué informa el reporte y cómo. Lo estético no importa.
4. **Industrialización**: claridad del proceso, facilidad para reemplazar una parte o escalar; todo el equipo lo
   entiende y lo opera.

Además, evaluación de autoría **en grupo y presencial** (los tres en el aula), con preguntas sobre el código y las
decisiones. Es el mismo encuentro que la corrida en clase, el jueves 10-dic (F5). Hasta el 10-dic este documento decía
«individual, oral o escrita, sin conexión y sin LLM»; Agustina lo corrigió ese día.

## Fechas

| Fecha | Qué |
| --- | --- |
| 24-nov | Presentación de experimentos en clase |
| 30-nov | Clase de dudas |
| 8-dic | Fecha límite del repo (F6) |
| 9-dic 23:59 | Cierre de la Última Competencia (F4) |
| 10-dic | Corrida en clase y examen en grupo, presencial: son el mismo encuentro (F5) |

**Tiempo (decisión del 3-dic):** el límite es 900 s por mes, el de la consigna, sin techo propio (el techo de 600 s rigió del 2 al 3-dic; antes, la mitad: 450 s); "aprovechar los 15 minutos" lo pidieron los profesores en vivo.
| 13-dic | Video a Michelina Porto |

## Cuándo se conoce cada cosa

Cuando llega el mes M: se puntúa M (sin clase), se conoce BAJA+1 de M−1 y BAJA+2 de M−2. En la clase se procesan
202007, 202008 y 202009, así que la ganancia real se ve para 202005, 202006 y 202007.

## Requisitos confirmados

| # | Requisito | Fuente | Notas |
|---|---|---|---|
| R1 | Entrenamiento y definición de estrategias **sólo con datos de 201901–201912** | F1 | Período autorizado para elegir modelos, hiperparámetros y cortes. F6 (1-dic, oral) lo ampliaba a ajustar con meses posteriores; el equipo mantiene F1 y usa 2020 solo para ensayar y testear (2-dic, § Observación de clase). Desde el 7-dic se usa todo 201903–201910 con clase, 201910 incluido (decisión de Agustina, § Observación de clase). |
| R2 | Entrada `input/<yyyymm>.csv`; salida `output/churn_<yyyymm>.csv` con `numero_de_cliente,probabilidad,enviar` | F1 | Separador `,`, con encabezado, `enviar` en 1 o 0. F2 habla de `(numero_de_cliente, score)` "para afuera". |
| R3 | **Máximo 15 minutos** desde la copia del archivo de entrada hasta la salida y el reporte actualizados | F1 | F2: "≤ 15 minutos en una laptop". El reloj incluye la actualización del reporte. |
| R4 | Al menos **dos modelos o estrategias** y **una recomendación por cliente** | F1 | F2: "Aplicar N estrategias", "¿Cómo comparo varias estrategias a la vez?". |
| R5 | Entrenamiento y optimización **offline** permitidos | F1, F2 | F2: "Pipeline de entrenamiento · offline · horas o días: no importa"; "Todo lo pesado se hace en entrenamiento". |
| R6 | **Reentrenamiento mensual** permitido si entra en el tiempo | F1 | F2 lo plantea como pregunta: "¿Puedo reentrenar con el mes que acaba de tener clase?". En producción F2 dice: "no optimiza: carga modelos ya hechos (a lo sumo los recalibra)". |
| R7 | Ensayos con **202001–202006**; prueba en vivo con archivos **equivalentes a 202007–202009** | F1 | En vivo el jueves 10-dic-2026, junto con el examen (F5). |
| R8 | Los **cuatro criterios de evaluación** integran el **40 %** de la nota de la segunda competencia | F1 | Los criterios están en § Evaluación. |
| R9 | Los archivos de clase traen **las mismas columnas**: ni de más ni de menos | F5 | Sí puede haber variables rotas (todas en cero), como en 201905, 201910 y 202006. Un archivo con otro esquema se rechaza. |

## Contradicción: el target de 201912

**F1** limita el entrenamiento y la definición de estrategias a datos de 201901–201912.

**F2** propone ("Qué mes se usa para qué"), textual:

> Entrena (201901–201910) · Valida la BO (201911) · Test: rankea estrategias (201912) · Sin BAJA+2 todavía · Solo historia para FE · Mes a predecir
>
> Entrenamiento elige hiperparámetros con validación en 201911, compara estrategias en 201912 (un mes que la BO nunca vio) y recién ahí reentrena con 201901–201912.
>
> Producción recibe 202002 en crudo.

**Por qué choca.** BAJA+2 en el mes *t* se define por la presencia del cliente en *t+1* y su ausencia en *t+2* (`entrenamiento/legado/03_construir_target.py`). Con datos sólo hasta 201912:

| Mes | Etiqueta calculable con 201901–201912 |
|---|---|
| 201901–201910 | completa (BAJA+1, BAJA+2, CONTINUA) |
| 201911 | sólo BAJA+1 (ausentes en 201912); BAJA+2 y CONTINUA necesitan 202001 |
| 201912 | ninguna; necesita 202001 y 202002 |

Validar la BO en 201911, rankear estrategias en 201912 y reentrenar con 201901–201912, como propone F2, requiere etiquetas que dependen de 202001–202002. Bajo F1 esos meses quedan fuera del período autorizado. F2 parece ubicarse en el momento en que llega 202002: 202001 figura como "sin BAJA+2 todavía", así que 201912 ya tendría clase. F1, en cambio, fija el corte en 201912.

**Resuelta (F6, 1-dic), y después restringida por el equipo (2-dic, § Observación de clase):** el profesor permite
probar el modelo con meses posteriores a 201912 y ajustar a partir de eso, pero el equipo se queda con la consigna
escrita: 201911 y 201912 **no** se etiquetan con 2020, y lo que sigue sobre reentrenar no aplica. Se hace en un
cambio que reentrene el catálogo (ventanas más recientes), no en `esqueleto-del-pipeline`: un catálogo nuevo obliga a
repetir cortes, tiempo y ensayo y a volver a congelar. Lo que sigue es la decisión anterior, como historia.

**Decisión hasta que la cátedra aclare (28-nov):** **queda pendiente de aclaración** cualquier esquema de entrenamiento, validación o test que dependa de etiquetas de 201911 o 201912. Mientras tanto, el código deja las ventanas configurables y sólo se trabaja con meses de etiqueta completa dentro de 2019 (201901–201910).

**Qué haría falta exactamente.** Solo la **lista de clientes** (`numero_de_cliente`) de 202001 para noviembre y de 202001–202002 para diciembre, sin ninguna feature de 2020. Detalle por mes en `PLAN_PRUEBAS.md` § 1.

**Pregunta para Zulip:** "Para etiquetar 201911 y 201912, ¿se puede usar solo la presencia de cada cliente en 202001 y 202002, o el período autorizado excluye cualquier información posterior a 201912, incluida esa presencia?"

## Observación de clase sobre meses posteriores (alcance a aclarar)

Se registra aparte porque no está claro cómo se combina con R1. En clase se comentó que se pueden **explorar comportamientos en meses posteriores** a 201912.

| Punto | Estado |
|---|---|
| Autor, fecha y texto literal | El profesor, en vivo en clase (F6); no quedó por escrito ni en Zulip. Fecha y texto literal sin registrar |
| ¿Exploración descriptiva (drift, distribución de variables, nulos) de 2020 en adelante? | Sí (F6) |
| ¿Puede influir en features, imputaciones o reglas de incidentes? | Sí: se puede probar el modelo con esos meses y ajustar a partir de eso (F6) |
| ¿Puede influir en la selección de modelos, hiperparámetros o cortes? | Sí (F6). Los archivos de la clase van a estar modificados de cualquier forma |
| ¿Incluye los meses de ensayo 202001–202006? | Sí (F6) |

**Decisión del equipo (2-dic, Agustina):** se mantiene la consigna escrita. F1 dice «únicamente con datos del período
201901–201912» y lo del profesor fue oral, así que estrategias, modelos, hiperparámetros y cortes se definen solo con
2019. 2020 sirve para **ensayar y testear el final**: 202001–202006 es el ensayo de la consigna y de 202007 en adelante
hay mediciones eventuales (declaradas, contadas, tope de 3), sin elegir ni ajustar nada con ellas. Como los archivos de
la clase van a ser otros (F6), testear con los meses del dataset no es mirar la evaluación, pero cada test mirado
empuja a decidir: por eso el tope. El reentrenamiento dentro del pipeline con los meses que llegan sí está permitido
(F1: «Se puede reentrenar dentro del pipeline mes a mes»). Esto deja sin efecto, para el equipo, los «Sí» de la tabla
de arriba en lo que toca a elegir o ajustar.

**Decisión de Agustina del 7-dic: usar todos los datos posibles** (cambio `todos-los-meses`; protocolo en
`PLAN_PRUEBAS.md` § 47). Dentro de R1 y R6, el equipo deja de guardar meses que no va a usar:

1. **201910 deja de estar reservado.** Es la validación de un quinto pliegue (train 201903–201908) para medir mejoras,
   y un mes de train. Ya no hay evaluación final en 2019 (`PLAN_PRUEBAS.md` § 2 queda sin efecto) y **no queda ningún
   mes de 2019 sin mirar**: la única prueba fuera de muestra es el ensayo 202001–202006, que compara y nunca elige.
2. Los brazos cuyo veredicto con cuatro pliegues podría depender del largo del train se vuelven a juzgar con cinco.
3. **El catálogo estático entrena con toda la clase de 2019, 201903–201910** (`cf01_m25_t10`), y pasa a ser el activo y
   el de la clase. Se define solo con 2019, como pide R1; no se le agrega ningún mes de 2020.
4. **La corrida reentrena el binario con todos los meses que ya tienen clase, 201903…M−2**, con la receta del catálogo,
   y ese reentrenamiento es la **recomendación** del mes cuando termina dentro del plazo; si no, la recomendación es el
   binario estático y el reporte dice por qué. Es lo que F1 permite («reentrenar dentro del pipeline mes a mes» si
   entra en los 15 minutos): la receta se fija con 2019 y la corrida solo la aplica a los meses que llegan.

La decisión es a priori (el espíritu de la consigna y el principio de no dejar datos sin usar): no se tomó mirando 2020
y no cambia por lo que muestre el ensayo. Lo de 202007 en adelante sigue igual (mediciones eventuales, tope de 3).

## Dudas abiertas con el tutor

1. ~~Fecha límite del repo y quiénes necesitan acceso.~~ Respondida (F6, 1-dic): el 8-dic; los accesos no hace falta
   gestionarlos.
2. ~~Las láminas usan 201911 como validación y 201912 como test; la consigna dice que esos meses no tienen clase
   utilizable.~~ Resuelta: F1 dice que 201912 no tiene target, y el equipo no etiqueta 201911 ni 201912 con 2020
   (decisión del 2-dic, § Observación de clase).
3. Si ajustar algo mirando el ensayo 202001–202006 cuenta como definir la estrategia con datos de 2020. Con la
   decisión del 2-dic (2020 solo para ensayar y testear) vuelve a estar abierta para un caso: el corte del binario se
   volvió a derivar solo con 2019 (2,35 %), pero lo disparó la ganancia negativa del 4,475 % en 202002. Queda declarado
   en `docs/fabrica.md`; es lo que hay que explicar si el tutor pregunta. En Zulip no se habló del tema.
4. ~~Si los «archivos equivalentes» pueden traer columnas cambiadas.~~ Respondida (F5, 27-nov): no van a traer
   columnas de más ni de menos (R9).
5. ~~Dónde corre en clase: VM o notebook personal.~~ Decidido (F6, 1-dic): en la nube, con todo preparado de antemano
   (la VM de la clase, `scripts/vm_clase.sh`). F1 lo recomienda: «Recomendamos usar la nube con entornos estándar».
6. ~~Si `probabilidad` puede ser P(BAJA+1 ∪ BAJA+2) o tiene que ser P(BAJA+2).~~ Resuelta: F1 pide la columna sin
   definirla, así que la elige el equipo. Es la del modelo recomendado, el binario: P(BAJA+1 ∪ BAJA+2) (README).
7. ~~Si la salida lleva a todos los clientes del mes o sólo a los enviados.~~ Respondida por F1: el campo obligatorio
   `enviar` vale 1 o 0, así que la salida lista a todos los clientes del mes (con solo los enviados valdría siempre 1).
   El pipeline escribe a todos.

## Otros puntos sin confirmar

- ~~Datos externos (IPC): si son obligatorios.~~ Respondida (F6, 1-dic): no son obligatorios; se usa lo que más sirva. F2 los menciona en el mapa ("+ datos externos (IPC)") y pregunta qué hacer con el drift en pesos; el cambio `correccion-por-inflacion` los evalúa.
- ~~**Ganancia de C02 sin fuente propia.**~~ Respondida (F6, 1-dic): los mismos importes que C01: premio bruto 1.100.000, costo por envío 27.500, ganancia neta por acierto 1.072.500 (`GANANCIA.md`).
- Los enlaces a los repos de alumnos de la competencia 01 (en Zulip); la matriz de 66 fichas está en
  `docs/antecedentes/competencia-1/postmortem_vercel/`.

## Preguntas de diseño de F2

Las cinco preguntas de la presentación sirven para ordenar el diseño: historia, features, entrenamiento, producción y reporte. Las respuestas se van registrando en `docs/TAREAS.md` § Brechas.
