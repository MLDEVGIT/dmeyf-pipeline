# Design

## Context

La motivación está en `proposal.md` (§ Why). Lo que condiciona el cómo:

- Las variables se calculan en un solo lugar: `pipeline_competencia02/features.py` (`sql_tratada` para las rotas,
  `sql_limpieza` para la limpieza de L01, `crear_prev` y `sql_mes` para lags y deltas). La fábrica
  (`entrenamiento/fabrica.vista_features`) y la corrida (`pipeline_competencia02/etapas/features.py`) arman
  `src = sql_limpieza(sql_tratada(crudo))` y calculan lags sobre `src`. El relleno es una capa más, después de la
  limpieza y antes de `crear_prev`, declarada en la raíz del catálogo y pasada por `entorno.json` como `limpieza`.
- La corrida lee la historia completa (todos los meses desde 201901) para calcular el mes: el último valor sin límite no
  necesita leer nada más. Medido en la Mac (3-dic): el relleno por ventana de las 152 variables sobre todo 2019
  (1,56 M de filas) tarda 3,4 s; con la historia hasta 202108 (≈ 3× filas) se estima ≈ 12 s, lejos del techo de 600 s.
- En el train 201903–201906, 48 de las 152 variables tienen faltantes, y 4 superan el 95 % (`tmobile_app`,
  `cmobile_app_trx` 100 %, `Master_Finiciomora` 99,5 %, `Visa_Finiciomora` 97,3 %), como dice la propuesta.
- El tratamiento de rotas del catálogo se elige por catálogo (`"tratamiento"` en la raíz del JSON); la corrida lo recibe
  por `entorno.json` (`preparar_ejecucion`). El relleno sigue el mismo camino.
- L01 dejó resuelta la evaluación de un catálogo que reentrena las dos estrategias, en dos pasos encadenados:
  `experimentos/l01_limpieza` (`evaluar_catalogo`, `--paso 1`, `--paso 2`, `--siguiente`), sobre
  `experimentos/m01_muestreo`, `experimentos/cf01_cortes.datos` y `evaluacion/regla_mejora.py`. `docs/PLAN_PRUEBAS.md`
  llega al § 30 (resultados de L01); este experimento usa § 31 (protocolo) y § 32 (resultados), y las filas 5 y 6 de
  `docs/MEJORAS.md`.
- `limpieza-de-datos-rotos` terminó el 3-dic sin adoptar nada (§ 30): `cf01` sigue sin `limpieza` y es la referencia
  (decisión 7).

## Goals / Non-Goals

**Goals:**
- Que el catálogo declare un relleno de faltantes y que la fábrica y la corrida lo apliquen igual, sin cambiar nada
  para los catálogos que no lo declaran (los sha256 de `cf01` siguen iguales).
- Medir I1 (último valor sin límite) e I2 (I1 + mediana) contra `cf01`, con un protocolo escrito antes de entrenar.

**Non-Goals:**
- I3 (Ridge) en esta etapa: es condicional (decisión 6) y, si corresponde, entra con su propio delta de spec.
- Indicadores de faltante, media, moda, ceros y miceforest (la propuesta dice por qué).
- Cambiar el tratamiento de rotas (sigue con dos observaciones, decisión 4) o los hiperparámetros (decisión 5).
- Rehacer la versión de la clase: si se adopta, lo decide el equipo (decisión 8).

## Decisions

### 1. El relleno es una capa SQL después de la limpieza, declarada en la raíz del catálogo

`features.sql_rellena(src, rotas, relleno, limpieza)` devuelve un `SELECT * REPLACE (...)` de `src` (la salida de
`sql_limpieza`) en que cada variable rellenable `v` pasa a:

```
CASE WHEN <celda tocada> THEN v                                -- la decidió el tratamiento de rotas o la limpieza
     ELSE COALESCE(v, last_value(CASE WHEN <celda tocada> THEN NULL ELSE v END IGNORE NULLS)
                        OVER (PARTITION BY numero_de_cliente ORDER BY foto_mes
                              ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
                     [, <reemplazo de v>])                               -- solo I2
END
```

con un `CAST` al tipo de la columna. «Celda tocada» es `v` en un mes en que está rota, o en un mes en que la limpieza
del catálogo la reemplaza (cierre de trimestre: meses 03, 06, 09 y 12; cambio de definición: meses anteriores al
cambio). Con `cf01` no hay limpieza y solo cuentan las rotas. El catálogo lleva, en la raíz, `"relleno": {"metodo": "ultimo_valor" |
"ultimo_valor_mediana", "variables": [...], "excluidas": {...}, "reemplazo": {...}}`; sin el campo (o con
`metodo: "ninguno"`) `sql_rellena` devuelve `SELECT * FROM src` y todo queda como hoy. Va en la raíz y no por
estrategia porque cambia las variables, que son las mismas para las dos estrategias de un catálogo.

Alternativas descartadas: rellenar en pandas después de calcular las features (dos definiciones, y los lags ya
calculados con el NaN); un relleno por estrategia (dos juegos de variables por catálogo; la corrida calcula uno solo).

### 2. Mediana = `quantile_disc(0.5)` de train, guardada en el catálogo

El reemplazo de I2 es `quantile_disc(v, 0.5)` sobre los valores observados de 201903–201906, sin las celdas de meses en
que `v` está rota: un valor que la variable tomó, del mismo tipo, así las columnas enteras no cambian de tipo (la
corrida falla si los tipos no son los del catálogo). Lo calcula `catalogo derivar` desde la historia de 2019 con la
máscara de calidad, igual que `vista_features`, y queda escrito en el catálogo versionado; la corrida lo lee de ahí y
no recalcula nada. Una variable rellenable sin ningún valor observado en train no tiene reemplazo (queda faltante).

### 3. Qué se rellena

Las 152 variables originales menos las que tienen más del 95 % de faltantes en 201903–201906 (calculado al derivar el
catálogo, con la máscara de rotas, y escrito con su proporción en `excluidas`). Con el train actual quedan 148; las que
no tienen faltantes en train también se rellenan si llegan faltantes más adelante. Los lags y deltas no se rellenan:
un cliente sin observación previa sigue con lags faltantes.

### 4. Interacción con rotas y limpieza (default propuesto, confirmar)

Las celdas tocadas (decisión 1) no se rellenan: el tratamiento de rotas o la limpieza decide (con `cf01`, último
valor entre dos observaciones; si no hay, faltante; tres meses seguidos, cambio de régimen y faltante). Tampoco sirven
como valor conocido para un faltante común posterior. Así I1 no deshace el corte del cambio de régimen. Se mantienen
separados: el tratamiento de rotas sigue con dos observaciones. Si I1 se adopta, unificar los dos es otro cambio
medido (decisión pendiente de la propuesta).

### 5. Hiperparámetros fijos (default propuesto, confirmar)

Los de `cf01` (300 rondas, sin optimización), igual que P01 y M01. `busqueda-de-hiperparametros` no se adoptó, así que
no hay búsqueda sobre la cual medir. Limitación declarada: el relleno podría pedir otros hiperparámetros, igual que en
el grupo.

### 6. Protocolo I01, escrito antes de entrenar

Va a `docs/PLAN_PRUEBAS.md` § 31 y se commitea antes de fabricar un brazo. Se ejecuta como L01: `--paso 1`, `--paso 2`
y `--siguiente` en `experimentos/i01_relleno.py`, con `evaluar_catalogo` de `experimentos/l01_limpieza`.

- **Brazos:** `cf01_i1` (I1) y `cf01_i2` (I2), derivados de `cf01`: todo igual (760 variables, tratamiento «último
  valor», target versión 2, train 201903–201906 completo, f = 1, hiperparámetros, 300 rondas, binado, 20 + 20
  semillas) salvo el relleno. Se reentrenan **las dos estrategias** (las variables cambian para las dos), así el
  catálogo del brazo se puede correr tal cual. La regla mira el binario (la recomendada); el multiclase se informa.
- **Referencia I0:** `cf01`, reutilizado si pasa las tres comprobaciones de M01 (§ 25).
- **Corte de cada brazo:** procedimiento de `cf01` (`cf01_cortes.cortar`) sobre sus 20 semillas.
- **Regla de mejora:** la de `evaluacion/regla_mejora.py` (P01, § 27): ensamble mayor en 201908 **y** 201909; al
  menos 15 de 20 semillas pareadas a favor en cada mes; transferencia ≤ la de la referencia + τ del binario de `cf01`
  (0,0086).
- **Comparaciones declaradas** (para no elegir el mejor de tres por azar):
  1. I1 contra I0. Si mejora, el ganador provisional es I1; si no, I0.
  2. I2 contra el ganador del paso 1 (I1 si ganó; si no, I0). Si mejora, se adopta I2; si no, el ganador del paso 1.
  Ante un empate (ninguno mejora al otro), gana el más simple.
- **Se informa además**, sin entrar en la regla: el multiclase de cada brazo con la misma regla, AUC de BAJA+2, la
  ganancia en el corte de `cf01`, celdas rellenadas por mes y variable, tiempo de entrenar por semilla y tiempo de la
  etapa `features`.
- **I3 (Ridge):** se corre solo si el ganador no es I0, contra ese ganador, con un protocolo propio que se agrega al
  § 31 antes de entrenarlo. Si el ganador es I0, I3 no se corre y queda escrito por qué.

### 7. Orden con `limpieza-de-datos-rotos`

El § Orden planeado pide medir encima de la limpieza adoptada. L01 terminó sin adoptar nada (§ 30), así que I0 es
`cf01` y no hay nada que volver a medir. El código igual encadena la limpieza antes del relleno, por si un catálogo
futuro declara las dos.

### 8. Adopción y versión de la clase

Adoptar un relleno cambia la referencia de los experimentos siguientes, no la versión de la clase por sí mismo. Si
entra a la clase lo decide el equipo con el resultado; entonces se repiten cortes, tiempo y ensayo 202001–202006 y se
vuelve a congelar (`docs/OPERACION.md` § Versión de la clase).

### 9. Tiempo

Se mide la etapa `features` con el relleno en la VM, procesando 201912 (historia 201901–201911), y se extrapola por
filas a la historia de 202108. El tiempo real lo confirma el ensayo 202001–202006 si se adopta.

## Risks / Trade-offs

- [En train el último valor solo mira hasta 201901 y en producción mira años] → la proporción de faltantes que
  encuentra valor crece con la historia; se informa la proporción rellenada por mes (201903 contra 201909) para
  verlo.
- [Rellenar quita al árbol la decisión de a qué lado mandar el NaN] → el control es el NaN nativo y las variables de
  faltante casi total quedan fuera.
- [Una mediana de train mala para 2021] → la corrida informa las celdas rellenadas por mes; el reporte puede mostrarlo.
- [El relleno cambia los tipos y la corrida falla] → `CAST` al tipo de la columna y prueba de igualdad de tipos con
  `catalogo/predictores.json`.
- [15 de 20 en cada mes es exigente; un efecto chico y real puede no pasar] → se informa la diferencia completa; un
  «no mejora» bien medido también es una fila de `docs/MEJORAS.md`.

## Migration Plan

Los catálogos existentes no cambian (sin `relleno`, el camino es el de hoy). Los brazos se fabrican en una VM y se suben
a `gs://agustinarazanov_buckito2026/catalogo/<nombre>/`. Si no se adopta, quedan en el bucket como evidencia.

## Open Questions

- Si el ganador no es I0: el protocolo de I3 (tamaño de la muestra para ajustar, variables por imputación, cómo se
  guarda y verifica el imputador) se escribe antes de entrenarlo, en el § 31.
