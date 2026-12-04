# Design

## Context

Dónde vive hoy el supuesto de dos estrategias (relevado en `main`, d8d1d9f):

| Dónde | Qué supone |
| --- | --- |
| `catalogo.py` `construir` | exige roles `["alternativa", "recomendacion_provisional"]` exactos |
| `etapas/inferencia.py` `cargar_estrategias` | lo mismo al cargar los modelos; ordena la recomendada primero |
| `etapas/estrategias.py` | `estrategias[0]` y `[1]`: una sola coincidencia, recomendada contra alternativa |
| `etapas/escritura.py` | ya recorre la lista; la salida oficial es `estrategias[0]` (la recomendada) |
| `estado_mes.py` `fila_reporte` | columnas `rec_*` y `alt_*` por rol; la retrospectiva también por rol |
| `agregados.py` `filas_del_mes` | una fila de `h_coincidencia` con `par = "recomendacion|alternativa"` |
| `correr_meses.py` `comprobar` | diccionario por rol: dos alternativas se pisan |
| `retrospectiva.py` | ya recorre la lista; la diferencia de ganancia solo con dos |
| `reporte_html.py` | `estr` por rol; `ESTRATEGIAS` con textos fijos de binario y multiclase; etapas `inf_rec` e `inf_alt`; deriva de la mediana para `(REC, ALT)` |
| `tablero/logica.js` | `ROLES = [REC, ALT]`, filtro `ambas / binario / multiclase` |
| `tablero/interfaz.js` | colores de dos roles, «binario − multiclase», «mediana binario / multiclase», ayuda «Binario: … Multiclase: …» |

La base del registro no supone dos: `envios`, `dim_estrategia`, `h_estrategia_mes` y `h_importancia` tienen como clave
el id de la estrategia (el rol es una columna más) y `h_coincidencia` tiene `(mes, par)`. El tablero en vivo lee de la
base solo corridas, etapas, eventos, respaldos e importancia; los meses los lee del reporte publicado (el mismo JSON que
el reporte guardado).

## Goals / Non-Goals

**Goals:**
- Un catálogo con N ≥ 2 estrategias corre, se reporta y se dibuja sin tocar ninguna etapa.
- Con dos estrategias, salidas idénticas byte a byte y datos del reporte iguales a los de antes.
- Un catálogo mal formado se rechaza antes de puntuar, con un mensaje que dice qué está mal.

**Non-Goals:**
- Agregar una estrategia al catálogo, cambiar puntajes, cortes o la recomendada: lo hacen `modelo-de-respaldo`,
  `reajuste-mensual` y `estrategias-del-podio`.
- Que la salida cambie de estrategia en un mes degradado (decisión pendiente de `modelo-de-respaldo`).
- Coincidencia entre dos alternativas: el reporte compara cada alternativa con la recomendada, que es lo que se publica.

## Decisions

**1. Dos roles, no uno por alternativa.** El rol dice qué es la estrategia: `recomendacion_provisional` (exactamente
una) o `alternativa` (todas las demás). Alternativa descartada: roles únicos (`alternativa_2`, `respaldo`…), que
obligan a inventar un rol por estrategia y mezclan «qué es» con «cuál es»; el nombre ya está en el id.

**2. Una sola validación del catálogo, `catalogo.validar`.** La llaman `construir` (al escribir un catálogo),
`preparar_ejecucion.copiar_catalogo` (al armar la carpeta: el error aparece antes de copiar la historia) y
`inferencia.cargar_estrategias` (al correr, por si la carpeta es anterior). Rechaza, en este orden y con mensajes
distintos: menos de dos estrategias; un rol que no es ninguno de los dos; cero o más de una recomendada; ids repetidos;
un id igual a un rol (chocaría con las claves de la decisión 3). Solo lee `id` y `rol`, así que los catálogos
versionados cargan sin cambios (lo prueba `test_catalogos_versionados_validan`).

**3. Clave de cada estrategia en el reporte (`comun.por_clave`).** La recomendada es `recomendacion_provisional`; la
primera alternativa en el orden del catálogo, `alternativa`; las siguientes, su id. Por qué:
- con dos estrategias las claves son las de hoy, así que los datos del reporte no cambian y los reportes guardados
  (que traen `estr` por rol) abren igual;
- la coincidencia ya era «la recomendada contra `estrategias[1]`», o sea contra la primera alternativa;
- las series del tablero siguen continuas cuando cambia el catálogo entre meses (los ids cambian con el catálogo,
  p. ej. `binario_e01_300r` → `binario_tc01_300r`, los roles no).
Alternativa descartada: clave = id siempre. Cambia los datos con dos estrategias y corta las series en cada cambio de
catálogo. Costo aceptado: si un catálogo de tres cambia el orden de sus alternativas, la serie «alternativa» pasa a
ser otra estrategia; el reporte ya marca el mes en que cambia el catálogo.
La función recibe una lista de `{id, rol}` (del catálogo, de `reporte.json` o de la retrospectiva) y devuelve un
diccionario clave → estrategia con la recomendada primero; la usan `estado_mes`, `correr_meses` y `reporte_html`.
La retrospectiva se empareja con el reporte por esa misma clave (sus estrategias vienen en el mismo orden).

**4. Coincidencia.** `reporte.json` conserva `coincidencia` (recomendada contra la primera alternativa) y, solo si hay
más alternativas, agrega `coincidencias_extra`: `{id: coincidencia}` de la recomendada contra cada una. Que la clave
nueva aparezca solo con N > 2 mantiene idéntico el reporte de dos. En la base, `h_coincidencia` suma una fila por
alternativa extra con `par = "recomendacion|<id>"`: la clave `(mes, par)` ya lo admite, sin migración. En
`reporte_acumulado.csv`, las columnas de cada alternativa extra usan su id como prefijo (`<id>_envios`,
`coinc_<id>_jaccard`…), después de las de hoy.

**5. Datos del reporte.** `datos()["catalogo"]["estrategias"]` lista las claves `recomendacion_provisional`,
`alternativa` y después las extra en el orden en que aparecen en los meses. Las dos primeras conservan sus textos de
`ESTRATEGIAS`; una extra lleva `rol: "alternativa"`, `clave: <id>`, `corto: <id>`, `nombre: "Alternativa (<id>)"` y
como objetivo y score los que declara el catálogo (`score` y `score_corto`). Las etapas de tiempo suman
`inf_<id>` («Inferencia <id>») por cada extra; la deriva de la mediana recorre todas las claves. Todo lo nuevo aparece
solo cuando hay extras.

**6. Tablero.** La clave de una estrategia es `clave || rol` (un reporte guardado antes no tiene `clave`). Colores
`s1`, `s2`, … en el orden del catálogo (con dos, los de hoy). El filtro es `ambas` (dice «todas» con más de dos) más un
botón por estrategia con su `corto`; el fragmento de la URL sigue siendo `e=ambas|binario|multiclase` con dos, así que
los enlaces guardados valen. Sin datos todavía (tablero en vivo cargando), `e` se acepta si tiene forma de nombre y se
valida al llegar el reporte. Columnas y series fijas pasan a recorrer las estrategias: tarjetas, evolución, curva,
distribución, puntajes, deriva («mediana <corto>»), coincidencia (una serie por alternativa) y la ayuda de Modelo. La
columna de diferencia queda solo cuando la vista tiene dos estrategias, con el título «<corto 1> − <corto 2>». Los
nombres de la coincidencia pasan de «Sólo binario / multiclase» a «Sólo la recomendada / la alternativa».

**7. `correr_meses.comprobar`.** Indexa por id; el control `decisiones_dos_estrategias` pasa a llamarse
`decisiones_de_cada_estrategia`, y el del reporte acumulado compara los envíos de todas las estrategias.

## Tiempo

Sin cambios con `cf01`: la corrida hace las mismas operaciones. Con N estrategias, el mes tarda

    T(N) ≈ T_fijo + Σ_i semillas_i · c(objetivo_i)

con `T_fijo` lo que no depende del catálogo (recepción, validación, calidad, features, lectura por bloques: unos
50–60 s en la VM con `cf01`) y `c` el costo de predecir una semilla sobre el mes. En la `n2-highmem-8` con 8 hilos
(`docs/tiempos.md`, ce02, 20 + 20 semillas, 202001): binario 16,0 s / 20 ≈ **0,8 s por semilla**, multiclase
56,2 s / 20 ≈ **2,8 s por semilla** (tres clases, tres veces los árboles). `cf01` tarda 110–137 s por mes; contra
900 s quedan ≈ 760 s: una tercera estrategia binaria de 20 semillas suma ≈ 17 s y una multiclase de 20 ≈ 58 s. La
lectura de las features por bloques se hace una vez para todas; estrategias y escritura crecen con N pero son ≈ 1 s.
La memoria de las predicciones es de ≈ 1,3 MB por semilla (165 mil clientes × 8 bytes). Son estimaciones lineales de
mediciones existentes, no mediciones nuevas: cada cambio que agregue una estrategia mide su mes más largo con
`scripts/control_de_tiempo.py` en la VM.

## Risks / Trade-offs

- [El orden de las alternativas en el catálogo define cuál es «la alternativa» del reporte] → escrito en el docstring
  de `por_clave` y en esta decisión; las propuestas que agreguen estrategias ponen la nueva después de la multiclase.
- [Las rutas del tablero en vivo que leen la base no se prueban en local] → este cambio no toca `servidor.py` ni
  `vivo.js`; lo que cambia de `interfaz.js` se dibuja igual desde el reporte guardado, que sí se prueba en Chrome.
- [El reporte acumulado CSV gana columnas con N > 2] → se agregan al final de cada grupo; con dos, el CSV es el mismo.

## Migration Plan

Sin migraciones de base ni de datos y sin tocar los catálogos versionados. Mergear el PR redespliega el tablero en vivo
con el JavaScript nuevo, que con dos estrategias dibuja lo mismo. Volver atrás es revertir el PR.
