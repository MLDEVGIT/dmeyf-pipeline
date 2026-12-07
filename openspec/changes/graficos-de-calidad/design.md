# Design

## Context

Ver `proposal.md` para el porqué. Estado al 6-dic:

- La etapa `calidad` deja en `diagnosticos/<mes>/reporte.json`: `calidad.rotas`, `calidad.cambio_de_regimen`,
  `calidad.degradado`, `calidad.psi` (PSI de cada variable contra 201903–201906), `calidad.meses_con_rotas_en_la_historia`
  y `calidad_historia` (ceros y faltantes por variable de cada mes anterior, 2019 incluido). La etapa `perfil` deja
  `faltantes.por_columna` y `faltantes.ceros.por_columna` (solo las columnas con valor distinto de 0).
- `reporte_html.mes_datos` pasa a la página `nulos`, `ceros`, `tratamiento` (rotas, régimen, degradado) y
  `psi_mes` (solo el máximo, su variable y las que pasan 0,25). `calidad_historia` y el PSI por variable no llegan.
- `datos()` ya trae `importancia` (filas de `diagnosticos/importancia_<huella>.json`: catálogo × estrategia × puesto)
  y `variables` (el esquema).
- La página es una sola para el tablero en vivo y el reporte guardado (`tablero/`); los gráficos son SVG escritos a
  mano (`lineas`, `barrasTiempo` en `interfaz.js`), sin bibliotecas. Las pruebas de la lógica corren en Node y las de
  la página en Chrome (`pruebas/test_reporte_tablero.py`, `pruebas/test_tablero.py`).
- `produccion` corre solo desde una etiqueta; hoy `clase-cf01-m25-v6` (`2c1689d`), rehecho el 7-dic.

## Goals / Non-Goals

**Goals:**
- Los cinco gráficos de la propuesta en Modelo y datos, con los mismos datos en vivo y en la copia guardada.
- La clase del 10-dic los muestra: `v7` y `produccion` rehecho antes del 9-dic (VM de la clase).

**Non-Goals:**
- Nada nuevo desde el registro (E): todo sale de la carpeta (R).
- Cambiar umbrales, detección o PSI.

## Decisions

1. **Datos nuevos en `mes_datos`, no en la base.** Cada mes suma `psi_var` (el `calidad.psi` completo, redondeado a
   4 decimales). El último mes suma la historia de 2019 (`calidad_historia` filtrada a 2019 y
   `meses_con_rotas_en_la_historia` de 2019) como `datos().historia_2019`. Alternativa descartada: leer `h_calidad` del
   registro; no estaría en la copia guardada y la consigna valora el reporte, no el tablero.
2. **La grilla es una tabla HTML con celdas de color, no un SVG.** 152 filas × hasta 18 meses; una tabla con
   `title` en cada celda anda igual en vivo y guardado y se explica a mano. Colores por clase CSS con tokens del tema
   (rojo `--mal`, amarillo `--curso`, gris sin dato), y cada celda con su letra (R, CR, P) para no depender solo del
   color. Orden: primero las variables con alguna señal, después el resto alfabético; un botón «solo con señales»
   (encendido de entrada) esconde las demás.
3. **Precedencia de color:** rota o cambio de régimen > PSI > 0,25 > sana > sin dato. En 2019 no hay PSI (es la
   referencia) y la celda se pinta solo por rota o sana.
4. **El dataset entero se calcula en `logica.js`** con lo que ya llega: celdas faltantes = suma de `nulos` /
   (clientes × columnas); % en 0 = suma de `ceros` / celdas observadas. La tabla por mes cuenta las alertas de calidad
   del mes (`observados_en_cero`, `columna_100_nula`, `constante_no_nula`, `cambio_tasa_nulos`), que ya están en
   `alertas`. Sin cambios en `reporte.json`.
5. **Las 10 más importantes salen del catálogo de cada mes** (`catalogo_sha12` del mes contra `importancia`), por
   ganancia en la recomendada. La importancia es por variable del modelo (con lags y deltas) y el PSI por columna del
   crudo: cada variable del modelo se lleva a su columna sacando el sufijo (`_lag1`, `_delta1`, `_lag2`, `_delta2`,
   como los arma `features.nombres`), se suma la proporción de gain por columna y quedan las 10 columnas con más.
   Las variables de los bloques sin columna propia (razones, `meses_presentes4`) no tienen PSI y no entran; el
   gráfico dice cuántas quedaron afuera. Si el catálogo cambia, cambian las variables y el gráfico lo marca, como ya
   lo hace «Catálogo de cada mes».
6. **Funciones nuevas puras en `logica.js`** (grilla, dataset entero, conteo por mes, top PSI, deriva de importantes),
   probadas en Node con datos sintéticos; `interfaz.js` solo dibuja. Así cada cifra se prueba sin navegador.
7. **`v7` y `produccion` con el procedimiento de hoy** (`docs/OPERACION.md` § Versión de la clase): exportar y
   comprobar `produccion` (v6) en `~/datos/archivo/produccion-v6-<fecha>/` y `gs://…/archivo/produccion-v6/`, recién
   entonces vaciar, seis meses desde la etiqueta en una VM, restauración contra el Postgres local. La `v6` se borra al
   etiquetar la `v7`. El tablero de Cloud Run se vuelve a desplegar desde `main` (`scripts/tablero_desplegar.sh`) para
   que la página en vivo tenga los gráficos.

## Risks / Trade-offs

- [Rehacer `produccion` por segunda vez en dos días, a 3 días de la clase] → mismo procedimiento que el 6/7-dic, que
  salió en ≈ 30 min de VM; la vuelta es restaurar el archivo de la `v6` y re-etiquetar `2c1689d`.
- [La `v7` trae código nuevo en la etapa del reporte, dentro del reloj] → pruebas, control de tiempo del mes más largo
  y el ensayo de seis meses en el rehecho; `vm_clase.sh` vuelve a probar un mes el 9-dic.
- [Grilla grande en pantallas chicas] → la tabla va en un contenedor con desplazamiento propio y encabezados fijos.
- [Desplegar el tablero cambia lo que ven Martín y José en todos los entornos] → los entornos viejos ven «sin dato»
  donde falta el PSI por variable (escenario «Reporte armado con una versión anterior»).
