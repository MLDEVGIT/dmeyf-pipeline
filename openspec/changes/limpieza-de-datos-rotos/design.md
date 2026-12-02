# Design

## Context

La motivación está en `proposal.md` (§ Why). Lo que condiciona el cómo:

- El tratamiento de variables rotas (decisión 8 de `esqueleto-del-pipeline`) está en un solo lugar:
  `features.sql_tratada(src, rotas, tratamiento)`, una vista sobre la historia cruda que se aplica antes de
  `crear_prev` y `sql_mes` (lags y deltas). La usan dos caminos: la corrida (`etapas/features.py`, con el tratamiento
  que declara el catálogo) y la fábrica (`entrenamiento/fabrica.vista_features`, que también usan
  `experimentos/cf01_cortes.datos` y `m01_muestreo` para puntuar 201908 y 201909).
- El catálogo de la clase es `cf01` (tratamiento «último valor», congelado). Los brazos se entrenan con el train
  completo (f = 1) y se comparan con `cf01` (`docs/MEJORAS.md` § Orden planeado, paso 1).
- `experimentos/m01_muestreo.py` ya evalúa un catálogo contra `cf01` (comprobaciones de `cf01`, corte por el
  procedimiento de `cf01_cortes`, ganancia, pareadas, transferencia).
- 201909 es un mes de cierre: la regla de calendario cambia variables del mes de desarrollo mismo, no solo del train.
- `peso-de-baja1` mide a la vez contra la misma referencia (decisión 7).

## Goals / Non-Goals

**Goals:**
- Comprobar con nuestros datos, con un criterio escrito antes de mirar, si los dos patrones existen.
- Que los dos tratamientos se declaren en el catálogo y se apliquen igual en la fábrica y en la corrida, sin cambiar
  nada para los catálogos que no los declaran.
- Medir cada patrón en orden (primero el cierre, después la definición sobre el resultado del primero).

**Non-Goals:**
- Los arreglos que en autoresearch perdieron (transferencias antes de 201906, mobile app antes de 201907, meses sin
  medición): no se miden salvo que una columna pase el criterio de la decisión 2.
- Cambiar el tratamiento de columnas en cero (último valor, C02): ya está en `cf01`.
- Detectar saltos automáticamente en meses nuevos: la regla es por calendario y la lista es fija.

## Decisions

### 1. Una vista más sobre la historia, después del tratamiento de rotas

`features.sql_limpieza(src, limpieza)` devuelve un `SELECT * REPLACE (...)` sobre `src`, como `sql_tratada`:
- **cierre de trimestre:** para cada columna de la lista,
  `CASE WHEN foto_mes % 100 IN (3, 6, 9, 12) THEN <valor del cliente en el mes calendario anterior> ELSE col END`,
  con el valor anterior por `lag(col) OVER (PARTITION BY numero_de_cliente ORDER BY foto_mes)` solo si el `foto_mes`
  anterior es exactamente el mes calendario anterior; si no, NULL.
- **cambio de definición:** para cada columna con su mes de cambio m,
  `CASE WHEN foto_mes < m THEN NULL ELSE col END`.

Se aplica sobre la salida de `sql_tratada` (así el cierre toma el valor anterior ya tratado si estaba roto) y antes de
`crear_prev` / `sql_mes`. Los dos caminos (corrida y fábrica) llaman a la misma función con la `limpieza` del
catálogo. Sin el campo, `sql_limpieza` devuelve `SELECT * FROM src` y nada cambia. Alternativa descartada: guardar la
historia ya tratada; rompe «historia cruda» y obliga a rehacerla si cambia la lista.

En la corrida, el mes nuevo necesita el valor del mes anterior: la vista de la etapa de features ya lee los meses
previos para los lags (`crudo_mes` incluye la ventana), así que el cierre no agrega lecturas. Esto se comprueba en la
tarea 2.2.

### 2. Criterio de existencia, escrito antes de mirar las series

`experimentos/l01_series.py` calcula, para cada mes de 201901–201912 y cada columna nombrada en la propuesta
(`Visa_mpagado`, `Visa_delinquency`, `Master_mpagado`, `Master_delinquency`, `cpagodeservicios`, `mpagodeservicios`,
`cpagomiscuentas`, `mpagomiscuentas`), la media, la proporción de ceros y la de faltantes, sin leer la clase.

- **Salto de cierre** de una columna: para un cierre M, r_M = media(M) / media(M−1) − 1 y vuelta
  v_M = media(M+1) / media(M) − 1 (para 201912 solo r, porque 202001 no se mira). Hay salto en M si |r_M| ≥ 5 % y
  |r_M| ≥ 3 × la mediana de |r| en los meses que no son cierre (201902–201911 sin 03, 06, 09), y, si hay M+1, la
  vuelta tiene el signo contrario. La columna entra en la lista si hay salto en **al menos 3 de los 4 cierres**.
- **Cambio de definición** de una columna en 201906: la mediana mensual de la media (o de la proporción de no ceros)
  en 201901–201905 y en 201906–201912 difieren en un factor ≥ 2 en alguna de las dos medidas. La columna entra si se
  cumple.
- Si una columna no cumple, sale; si ninguna de un patrón cumple, ese patrón sale del cambio y se registra sin medir.

El criterio va al protocolo L01 antes de correr `l01_series.py`; las series y la lista resultante se guardan en
`resultados/l01_series.json` y se escriben en el protocolo como su evidencia.

### 3. El catálogo declara la limpieza

Cada catálogo puede llevar
`"limpieza": {"cierre_trimestre": [columnas], "cambio_definicion": {"columna": 201906, ...}}`, a nivel del catálogo
(como `tratamiento`, porque cambia las variables de todas las estrategias). Los brazos son catálogos derivados de
`cf01` con `catalogo derivar`, generalizado para declarar `limpieza`, con su propia carpeta para los 40 modelos:
`cf01_lt` (cierre), y según el resultado del primero, `cf01_ltd` (cierre + definición) o `cf01_ld` (solo definición).
El manifiesto de la fábrica y el registro de la corrida guardan la limpieza usada.

### 4. Protocolo L01, escrito antes de entrenar

Va a `docs/PLAN_PRUEBAS.md` § 29 (L01; el § 27–28 es P01). Idéntico al vigente: 760 variables, tratamiento «último
valor», target versión 2, train 201903–201906 completo, hiperparámetros, 300 rondas, binado, las 20 + 20 semillas.
Desarrollo en 201908 y 201909; 201910 bloqueado; nada de 2020.

- **Paso 1:** `cf01_lt` contra `cf01`. **Paso 2:** el brazo con la definición contra la referencia que dejó el paso 1
  (`cf01_ltd` contra `cf01_lt` si el cierre se adoptó; `cf01_ld` contra `cf01` si no). Cada patrón se adopta o no por
  su cuenta; un patrón que no pasó el criterio de la decisión 2 no se mide.
- **Corte de cada brazo:** el procedimiento de `cf01` (`cf01_cortes.cortar`) sobre sus 20 semillas, por estrategia.
- **Regla de mejora** (la de P01, sobre el **binario**, la estrategia recomendada; `docs/MEJORAS.md` § Protocolo):
  1. ganancia del ensamble de 20 en su corte mayor que la de la referencia en su corte, en 201908 **y** 201909;
  2. diferencia pareada por semilla (cada brazo en su corte) positiva en al menos 15 de 20 semillas en cada mes;
  3. peor caso de transferencia del corte ≤ el de la referencia + τ del binario (0,00858).
  El multiclase se reentrena (las variables cambian para las dos estrategias) y se informa con las mismas medidas, sin
  entrar en la regla.
- **Se informa además:** AUC de BAJA+2, ganancias máximas suavizadas, ganancia en el corte de la referencia, y por
  cierre el tamaño del salto crudo y tratado en 201909 (el único cierre de desarrollo).

### 5. Evaluación con el código de M01

`experimentos/l01_limpieza.py` reutiliza `experimentos/m01_muestreo.py` (`predecir`, `evaluar`,
`comprobar_referencia`, `pareadas`). La regla de mejora está en `evaluacion/regla_mejora.py`, común con P01: el
mismo archivo, idéntico, en las dos ramas (el merge de un archivo agregado igual en las dos no tiene conflicto); si
uno de los dos cambios necesita modificarlo, lo hace en las dos ramas a la vez. Las variables de 201908 y 201909 de cada brazo se calculan con su `limpieza`
(`cf01_cortes.datos` recibe la limpieza del catálogo).

### 6. Encadenado en la VM

`scripts/l01_vm.sh` corre en una sola VM: cadena desde el crudo, `cf01` del bucket, `l01_series` (solo si la lista no
está ya versionada), fábrica y evaluación de `cf01_lt`, y según la decisión del paso 1 (que el script lee de
`resultados/l01_limpieza.json`), fábrica y evaluación del brazo del paso 2. La regla es mecánica, así que el
encadenado no decide nada que no esté escrito.

### 7. Orden con `peso-de-baja1` y nueva medición

Los dos experimentos corren a la vez contra `cf01`. Si **los dos** mejoran, se adopta primero `peso-de-baja1`
(decisión 6 de su design) y la limpieza adoptada (los patrones que pasaron, juntos) se vuelve a medir **encima** con la
misma regla: `cf01_p0x` con la limpieza declarada (`cf01_p0x_l`) contra `cf01_p0x`. Necesita el código de
`peso-de-baja1` en `main`, así que se hace después de su merge, con `but pull` en esta rama. Si pasa, la limpieza se
adopta y su fila de `docs/MEJORAS.md` es sumable; si no, no se adopta. Si mejora uno solo, no hay nada que volver a
medir.

### 8. Adopción y versión de la clase

Como en P01 y M01: adoptar cambia la referencia de los experimentos siguientes; entrar a la versión de la clase lo
decide el equipo, y entonces se repiten cortes, tiempo y ensayo 202001–202006 y se vuelve a congelar.

## Risks / Trade-offs

- [Una regla de calendario aprendida con cuatro cierres de 2019 puede no valer en 2020] → la evidencia del salto se
  guarda en cada cierre procesado (spec, «Evidencia del salto en cada cierre») y el reporte la muestra.
- [En autoresearch 4 de 8 arreglos que se mantuvieron bajaron la validación 201908] → la regla pide mejorar en los dos
  meses y 15 de 20 semillas en cada uno.
- [201909 es cierre: el brazo cambia variables del propio mes de desarrollo] → se informa el tamaño del salto en
  201909, crudo y tratado, junto a la ganancia.
- [El criterio de la decisión 2 está escrito sin ver las series y puede dejar afuera un patrón real] → se informan
  las series completas; un patrón que queda afuera por poco puede proponerse aparte, sin reusar estos meses para
  ajustarlo.
- [El cálculo de la corrida necesita el mes anterior y el incremental se rompe] → prueba de igualdad entre la fábrica
  y la corrida (spec) en un mes de cierre.

## Migration Plan

Los catálogos existentes no cambian (sin el campo, las variables son las de hoy). Los brazos se fabrican en una VM y se
suben al bucket. Si no se adopta, quedan como evidencia.
