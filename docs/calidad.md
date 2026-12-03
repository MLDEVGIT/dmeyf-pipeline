# Calidad de datos: variables rotas

El problema conocido son variables que llegan rotas: están en el archivo pero vienen todas en cero en un mes (las de
rentabilidad, comisiones y márgenes en 201905 y 201910; unas 30 en 202006; `internet` desde 202010). Una variable rota
en M no solo arruina M: entra como lag en M+1 y M+2, que en la clase son dos de los tres meses (202006 alimenta 202007
y 202008). Diseño, decisión 8. Código: `pipeline_competencia02/calidad.py`, `etapas/calidad.py` y
`features.sql_tratada`; umbrales en `pipeline_competencia02/politica_incidentes.json` § `calidad`.

## Qué se detecta

Para cada variable de cada mes, la etapa `calidad` mide la proporción de **ceros sobre los valores observados** y la de
**faltantes sobre todas las filas**, y las compara con la **mediana de sus meses anteriores** (la historia de la
carpeta más el mes). Una variable está **rota** en el mes cuando, para ceros o para faltantes:

- casi todo el mes es eso — más de `casi_todo` = **99,9 %** — y en su historia no lo era — mediana menor que
  `mediana_max` = **95 %** —, o
- la proporción sube más de `salto` = **30 puntos** respecto de esa mediana.

Solo cuenta la suba. Una variable que siempre fue casi toda cero no se marca, y una que pasa de valer NULL a tener
valores (`cmobile_app_trx` desde 201907) tampoco, porque los ceros se miden sobre lo observado.

Los umbrales se calibraron solo con 201901–201912 (`scripts/calibrar_calidad.py` → `resultados/c01_calidad_2019.json`):
la regla marca 7 variables en 201905 y 10 en 201910 (rentabilidad, comisiones, márgenes; en 201910 además
`chomebanking_transacciones` y los descuentos de Visa), los débitos automáticos de Visa en 201904, los `fultimo_cierre`
en 201907 y `Visa_Finiciomora` en 201903, 201906 y 201909 (una fecha en 0 para un 4 % de los clientes cada trimestre);
ninguna de las 33 que fueron casi todas cero todo el año. Entre 30 y 50 puntos de salto el resultado no cambia.

Además, para cada variable se guarda el **PSI** contra 201903–201906 (los meses de entrenamiento), en 10 intervalos por
cuantiles de la referencia con los faltantes aparte. El PSI se muestra, no decide nada.

Todo queda en `control_calidad` (una fila por variable y mes: proporciones, PSI y decisión) y en el tablero (vista
Modelo y datos). El PSI también queda en `reporte.json` (`calidad.psi`), así el reporte guardado muestra el mayor de
cada mes sin base (`docs/reporte.md`).

## Qué tratamiento se aplica y por qué

**Último valor**: en el mes en que una variable está rota, cada cliente recibe su último valor de un mes en que la
variable no estaba rota, entre sus dos observaciones previas; si no hay, faltante. Se aplica **antes de calcular lags y
deltas**, igual en la fábrica (al armar el entrenamiento desde la historia cruda) y en la corrida mensual (etapa
`features`, con la máscara de la etapa `calidad`). La historia en disco guarda siempre el valor crudo.

Se eligió con el experimento C02 (`docs/PLAN_PRUEBAS.md` § 23, protocolo escrito antes de correr, y § 24; § 19–20 en
la rama antes de la integración; resumen en
`resultados/c02_tratamiento.json`): se inyectaron en 201908 y 201909 el patrón real de 201905 y 9, 20 y 40 variables al
azar, y se compararon no tratar, faltante y último valor, con modelos reentrenados con cada tratamiento y 5 semillas
pareadas. Sobre los casos inyectados, contra lo de hoy: faltante +348,7 M y último valor +444,4 M (los dos a favor en
las 5 semillas); en los meses limpios los dos +15,4 M; entre ellos, último valor gana en las 5 semillas. Con pocas
variables rotas los dos se parecen; con muchas (el caso de 202006), último valor pierde mucho menos. El umbral de
la regla (4 de 5 semillas) no es un control al 90 % como decía el protocolo: con 5 semillas sólo 5 de 5 queda por
debajo de 10 % por azar; las tres comparaciones dieron 5 de 5 (nota del § 23).

C02 es posterior a E06 (`docs/PLAN_PRUEBAS.md` § 19–20), que con `ce02_b20m10` fijo, sin reentrenar, y un criterio que no admitía perder más de 2 BAJA+2 en ninguna combinación había conservado advertir; la comparación de los dos diseños está al comienzo del § 23.

El tratamiento lo declara cada catálogo (`tratamiento` en `catalogo/estrategias_<nombre>.json`, con el que se
entrenaron sus modelos): el de la clase, `cf01`, usa último valor; `ce02` y `tc01`, entrenados sin tratar, siguen
sin tratar.

## Qué pasa en M+1 y M+2

- La variable rota en M se trata en M. En M+1 su lag1 y su delta1, y en M+2 su lag2 y su delta2, se calculan con el
  valor tratado, no con el cero que llegó (`pruebas/test_tratamiento.py`, valores a mano en `docs/pruebas.md`).
- Si también estaba rota en M−1, «último valor» no toma el valor de un mes roto: toma M−2.
- **Cambio de régimen:** si la variable lleva tres meses seguidos rota, deja de arrastrarse un valor viejo (pasa a
  faltante: la ventana es de dos observaciones) y la regla `cambio_de_regimen` la lista aparte.

## Muchas variables rotas

La corrida no se detiene ni cambia de estrategia. Si llegan rotas más variables que `limite_degradado` = **10** (el
máximo de un mes de 2019), la regla `mes_degradado` marca el mes con la lista de variables, en el registro y en el
tablero. Un respaldo de verdad para esos meses es el cambio `modelo-de-respaldo`.

## 202006 en el ensayo con el catálogo congelado (10.2)

Ensayo completo 202001–202006 con `cf01` en el entorno `ensayo` (28/29-nov, `resultados/i09_ensayo_cf01_202001_202006.json`,
tablero público y la copia guardada del reporte de `ensayo`, que entonces era `reporte/index.html`; desde la
integración con `main` el reporte guardado es `registro/reporte_seguimiento.html`):

- **202006 llegó con 36 variables rotas** según la etapa `calidad` (casi todos los contadores de transacciones), por
  encima del límite de 10: el registro lo marca **degradado** (regla `mes_degradado`, con la lista) y la corrida siguió
  con la **misma estrategia recomendada** (binario de `cf01`, corte 2,40 %), como dice la decisión 8.
- Se aplicó el **tratamiento último valor** del catálogo antes de lags y deltas, así que 202007 y 202008, que toman a
  202006 como lag, van a recibir los valores tratados y no los ceros.
- El efecto se ve en la coincidencia entre las dos estrategias: con `cf01` y el tratamiento, el jaccard de 202006 es
  0,73 (como los demás meses, 0,71–0,75); con `tc01` sin tratar había caído a 0,42 (`resultados/i08_…`).
- La ganancia de 202006 madura con 202008, en clase. La realizada de 202001–202004 suma 629,4 M (263,1 · 35,5 · 159,5 ·
  171,3); con `tc01` sin tratar sumaba 530,3 M. Es 2020: se informa, no se decide nada con eso.

## Limpieza: cierres de trimestre y cambios de definición (cambio `limpieza-de-datos-rotos`)

Además de las variables rotas, el catálogo puede declarar dos patrones de dato roto que el detector no ve, porque no
llegan en cero sino con otro valor. Los encontró el autoresearch de la comisión y se comprobaron con nuestras series de
2019 (`experimentos/l01_series.py`, criterio escrito antes de mirar, `docs/PLAN_PRUEBAS.md` § 29):

```json
"limpieza": {"cierre_trimestre": ["Visa_mpagado", "Visa_delinquency", "Master_mpagado"],
             "cambio_definicion": {"cpagodeservicios": 201906, "mpagodeservicios": 201906}}
```

- **Cierre de trimestre**: en 201903, 201906 y 201909 esas columnas saltan (+27 % a +458 % de la media) y vuelven al
  mes siguiente. En los meses 03, 06, 09 y 12 cada columna de la lista toma el valor del cliente en el mes calendario
  anterior; si el cliente no estaba, faltante. Es **por calendario**: en producción no hace falta ver el mes siguiente.
  `Master_delinquency` no salta y queda afuera.
- **Cambio de definición**: pago de servicios cae de ≈ 19 % a ≈ 2 % de clientes con valor distinto de cero en 201906
  y se queda ahí. La columna pasa a faltante en los meses anteriores a 201906. Solo toca el entrenamiento: en
  producción todos los meses son posteriores. `pagomiscuentas` tiene un escalón más chico (1,3×) y quedó afuera por el
  criterio.
- **Orden**: `features.sql_tratada` (variables rotas) → `features.sql_limpieza` → lags y deltas (`crear_prev`,
  `sql_mes`). Así el cierre toma el valor del mes anterior ya tratado si estaba roto, y el lag1 del mes siguiente es el
  valor del cierre tratado. La historia en disco sigue cruda.
- **Igual en la fábrica y en la corrida**: `entrenamiento.fabrica.vista_features` y la etapa `features` llaman a la
  misma función con la `limpieza` del catálogo (`pruebas/test_limpieza.py` compara los dos caminos en 201906 y 201907).
  Sin el campo, `sql_limpieza` devuelve la fuente tal cual y nada cambia.
- **Evidencia**: en cada mes de cierre, la etapa `features` guarda en la calidad del mes, por columna de la lista, la
  media que llegó, la tratada y la del mes anterior (`features.salto_cierre`), y el reporte la muestra en Modelo y
  datos («Saltos de cierre de trimestre»). La regla salió de cuatro cierres de 2019: si en 2020 el salto deja de
  llegar, se ve ahí.
- **Si se adopta**: el resultado de cada patrón está en `docs/PLAN_PRUEBAS.md` § 30 y en `docs/MEJORAS.md`.

## Faltantes comunes (cambio `imputacion-de-faltantes`)

Una variable rota y un faltante común son cosas distintas: la rota llega en cero (o con otro valor) en un mes en que
no debería; el faltante común es el NaN de todos los meses (casi todo de tarjeta: `Master_mconsumospesos` 57,8 %,
`Visa_msaldototal` 3,8 % en el train). Por defecto el faltante llega tal cual a LightGBM. Un catálogo puede declarar
un `relleno` (`docs/fabrica.md` § Relleno de faltantes).

- **Orden**: `features.sql_tratada` (variables rotas) → `features.sql_limpieza` → `features.sql_rellena` (faltantes
  comunes) → lags y deltas. La historia en disco sigue cruda.
- **Lo que decide otro tratamiento no se toca** (`features.celda_tocada`): una variable en un mes en que está rota, o
  en un mes en que la limpieza la reemplaza (cierre de trimestre; meses anteriores a un cambio de definición). Si ese
  tratamiento la dejó faltante (sin valor anterior válido, cambio de régimen, «todavía no se medía así»), el relleno no
  la completa con un valor más viejo. Esas celdas tampoco sirven como valor conocido para un faltante posterior.
- **Qué queda afuera**: las variables de más de 95 % de faltantes en train (`tmobile_app`, `cmobile_app_trx`,
  `Master_Finiciomora`, `Visa_Finiciomora`), y los lags y deltas: un cliente sin observación previa sigue con lags
  faltantes.
- **Igual en la fábrica y en la corrida**: las dos llaman a `sql_rellena` con el `relleno` del catálogo
  (`pruebas/test_relleno.py` compara los dos caminos). En la corrida, `preparar_ejecucion` lo copia a `entorno.json` y
  la etapa `features` deja en la calidad del mes el método y las celdas del mes: faltantes, rellenadas con el último
  valor, con el reemplazo y las que quedan (`features.conteo_relleno`).

