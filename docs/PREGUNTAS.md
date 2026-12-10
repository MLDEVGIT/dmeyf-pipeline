# Preguntas probables y respuestas (examen del 10-dic, en grupo y presencial)

Borradores para estudiar, no para leer en voz alta. Cada respuesta cita dónde está escrita la decisión, por si el
profesor pide el detalle. Las cifras son las de los documentos citados; si una no se recuerda, mejor decir dónde está
que inventarla.

## Arquitectura y nube

**¿Por qué usaron la nube y no la notebook?**
- La consigna lo recomienda («usar la nube con entornos estándar», `docs/CONSIGNA.md`) y tiene que poder operarlo
  cualquiera de los tres, solo: nada puede depender de la notebook de una persona.
- La memoria: el reentrenamiento mensual llega a ≈ 17,5 GB en 202006 y a más después. La VM es una `n2-highmem-8`
  de 64 GB. En una máquina de 16 GB el reentrenamiento falla y sale la sustituta (`docs/OPERACION.md`, «Rehecho de
  `produccion` con la `v7`»).
- Los tiempos se midieron en esa VM: el límite de 900 s se controla en la máquina donde corre.
- El estado vive en Cloud SQL (Postgres) y los archivos en un bucket. La VM es descartable: se borra y se rehace desde
  el bucket (`respaldo restaurar`). El tablero (Cloud Run) muestra en vivo lo que pasa sin entrar a la VM.

**¿Qué pasa si se cae la nube el día de la clase?**
Plan B (`docs/OPERACION.md`): Postgres local en la VM con `docker compose`, `DMEYF_PG_URL` apuntando a él, y la
corrida sigue igual. La vuelta a Cloud SQL está ensayada (`scripts/ensayo_plan_b.sh`) y las salidas son idénticas.
Si se cae la VM, se crea otra y se restaura la carpeta desde el bucket.

**¿Qué es un «entorno»?**
Una carpeta de ejecución, un esquema de Postgres y un prefijo en el bucket, los tres con el mismo nombre
(`produccion`, `ensayo`, `medicion_<n>`…). Mismo código, otro nombre: ensayar es idéntico a producir y un ensayo no
puede contaminar producción (diseño de `esqueleto-del-pipeline`, decisión 3).

**¿Por qué Postgres y no archivos para el registro?**
Para que haya una sola fuente de verdad del estado compartida por las VMs y las notebooks: quién corrió qué mes, con
qué código y qué catálogo, si terminó. Evita procesar dos veces el mismo mes (candado por mes con latido) y alimenta el
tablero (decisión 5).

**¿Cómo se aseguran de que entrenamiento y producción calculen las mismas variables?**
Las variables (lags y deltas de orden 1 y 2) se definen una sola vez en SQL (`features.py`) y las usan la fábrica y
la corrida. Antes de puntuar, la corrida verifica nombre, orden y tipo contra el catálogo; la igualdad se comprobó bit a
bit en 201908 (decisión 7).

**¿Qué pasa si el archivo viene mal?**
La etapa `validacion` lo rechaza sin publicar nada, con la regla y las columnas o filas: columnas faltantes o de más,
orden distinto, claves duplicadas o nulas, mes distinto del pedido, valores no tipables. Un mes ya completado no se
reprocesa (código 4). Tabla completa en `docs/OPERACION.md`.

**¿Y si llegan variables rotas (todas en cero), como en 201905, 201910 o 202006?**
La etapa `calidad` compara cada variable con su propia historia (más de 99,9 % de ceros cuando lo normal es menos de
95 %, o un salto de más de 30 puntos). Las rotas toman el último valor sano del cliente (hasta 3 meses) antes de lags y
deltas; la historia guarda el dato crudo. Se eligió con 2019 (C02, `docs/PLAN_PRUEBAS.md` § 23–24). Si son muchas, el
mes se marca degradado pero sigue con la misma estrategia.

## Modelo y estrategias

**¿Qué estrategia usan y por qué?**
- La recomendada es un LightGBM binario (positivo = BAJA+1 ∪ BAJA+2), ensamble de semillas, cortado en una fracción
  fija de los clientes del mes.
- Receta `cf01_m25`: todas las bajas y el 25 % de CONTINUA con peso 4. Le ganó a `cf01` por +36,34 M en la suma de
  cuatro meses de validación (201906–201909), con los cuatro a favor (`docs/PLAN_PRUEBAS.md` § 36 y § 40).
- En la clase (`cf01_m25_t10_rj`): esa receta **reentrenada en cada corrida** con todos los meses con clase madura
  (201903…M−2) y 8 semillas. Si el reentrenamiento no termina en su plazo, la salida es la del modelo estático
  entrenado con 201903–201910 (la «sustituta»).
- La alternativa es un multiclase (P(BAJA+2)), que se puntúa y se muestra para comparar.

**¿Por qué binario con BAJA+1 ∪ BAJA+2 y no solo BAJA+2?**
Hay muy pocos BAJA+2. Sumar BAJA+1 como positivo le da al modelo más ejemplos del mismo fenómeno (clientes que se van)
y ordena mejor. La ganancia se cobra solo por BAJA+2, y por eso el corte se elige con la ganancia de BAJA+2.

**¿Por qué reentrenar todos los meses si no está medido que mejore?**
Es una decisión, no una mejora medida: lo decimos así (`README.md`, `docs/CONSIGNA.md`). Agustina decidió el 7-dic
usar todos los datos posibles. Con cinco pliegues ningún cambio de receta le ganó a `cf01_m25` (§ 47–48), y el
reentrenamiento incorpora los meses de 2020 a medida que tienen clase, que el estático no ve. Tiene red: si no termina
en el plazo, sale el estático, con el motivo en el reporte.

**¿Por qué solo 2019 para elegir?**
La consigna escrita dice «únicamente» 201901–201912 (Zulip 208498). En vivo el profesor dijo que se podía ajustar con
2020; el equipo se quedó con lo escrito (decisión del 2-dic en `docs/CONSIGNA.md`). 2020 sirve para ensayar
(202001–202006), nunca para elegir. Desde 202007 hay un candado en el código (`meses_reservados.py`): solo se mira con
una «medición eventual» declarada, con motivo y tope de 3.

**¿Cómo validaron?**
Cinco pliegues con ventana creciente: train 201903…d−2 y validación d = 201906, 201907, 201908, 201909 y 201910
(`evaluacion/pliegues.py`). Un cambio se adopta solo si gana en la suma y no pierde fuerte en ningún pliegue, comparado
contra el ruido de las semillas (regla del § 35; antes, cuatro pliegues). Cada protocolo se escribió **antes** de
calcular.

**¿Por qué un corte por fracción de clientes y no por probabilidad?**
La probabilidad del modelo se corre de mes a mes (cambia la proporción de bajas y el ensamble); la fracción es más
estable. Se eligió con las curvas de ganancia de 2019 y se verificó que no dependiera de qué semillas había (con 5
semillas dependía; con 20, no).

**¿Por qué no Optuna / más hiperparámetros?**
Se probó (H01, § 41–42): más rondas y la mejor prueba de Optuna no superan el umbral de ruido. Lo que la búsqueda
ganaba en sus pliegues es consistente con sesgo de selección, así que no se adoptó.

**¿Qué más probaron que no funcionó?**
Peso de BAJA+1 (P01), limpieza de datos rotos (L01), relleno de faltantes (I01), BAJA+3 como positiva (P03),
variables de tendencia y evento (V01), modelo de respaldo sin historia (S01), dos modelos combinados por rangos (EP01),
modelos más baratos con más semillas (MB01). Ninguno cumplió la regla. Resumen en `docs/MEJORAS.md`; detalle en
`docs/PLAN_PRUEBAS.md`.

## Tiempo

**¿Por qué no usan los ~5 minutos que sobran?**
- El mes más largo medido tardó 596 s de 900. Pero el margen **se achica solo**: la ventana del reentrenamiento crece
  un mes por corrida, ≈ 33 s más por mes. La extrapolación da ≈ 689 s en 202009 (§ 48), sin medir.
- El reentrenamiento tiene su plazo calculado (900 − etapas siguientes − 120 s). Si lo pasa, sale la sustituta: el
  margen es lo que protege que la salida sea la del modelo reentrenado.
- Sí se intentó usarlo mejor: MB01 (§ 49–50) probó a igual tiempo 18 semillas de un modelo más barato contra 8, y no
  pasó la regla (falló la condición del arrepentimiento en el corte). Así que no había una forma medida de convertir
  ese tiempo en ganancia.
- Más semillas = más tiempo y menos margen para los meses siguientes; 8 sale de la fórmula del plazo.

**¿Cómo midieron el tiempo?**
`scripts/control_de_tiempo.py` en la misma VM, una carpeta nueva por mes. Cada cambio que gasta tiempo escribe su
mes más largo y cuánto sobra (`docs/tiempos.md`).

## Medición y reporte

**¿Qué muestra el tablero?**
Corridas en vivo (como GitHub Actions), Negocio (ganancia realizada cuando madura la clase, AUC de BAJA+2,
aciertos), Modelo y datos (variables rotas, PSI contra el entrenamiento, deriva de las más importantes), Operación y
Avisos. La copia sin conexión es `registro/reporte_seguimiento.html` (`docs/reporte.md`).

**¿Cuándo saben la ganancia real de un mes?**
Cuando llega M se conoce BAJA+1 de M−1 y BAJA+2 de M−2. En la clase se procesan 202007–202009, así que maduran
202005, 202006 y 202007.

## Proceso y equipo

**¿Cómo trabajaron los tres?**
Un repo público, OpenSpec para planear cada cambio, una rama por cambio con PR a `main`, pruebas en GitHub Actions
(≈ 900) que tienen que pasar antes de cada commit. Una etiqueta congela la versión de la clase (`clase-cf01-m25-v7`):
`produccion` solo corre desde una etiqueta y sin cambios sin commitear.

**¿Qué harían con más tiempo?**
- Medir de verdad el tiempo y la ganancia con meses posteriores (con mediciones declaradas), en vez de extrapolar.
- Probar combinar los candidatos que ganaron de a uno (`cf01_p05`, `cf01_b305`) con un brazo declarado antes de
  fabricarlo.
- Lags por mes calendario en vez de por fila (hoy 14 a 24 clientes por mes tienen la diferencia).
- Un modelo de respaldo que sí sirva cuando se rompen muchas variables (S01 no lo encontró).
- Reentrenar más barato (muestreo de CONTINUA, Sampling_1) para tener margen y más semillas.

**¿Qué fue lo más difícil / qué aprendieron?**
Para pensar cada uno con sus palabras. Ideas: que una mejora de unos millones está dentro del ruido de las semillas (de
ahí la regla con pliegues); que muchos experimentos no mejoraron, y está bien decirlo; que la operación (candados,
reintentos, respaldo) lleva más trabajo que el modelo.
