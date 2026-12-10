# Proposal

## Why

Dos gráficos de calidad de datos se perdieron en las reescrituras del tablero, y hoy la vista Modelo y datos los
reemplaza por tablas de texto:

- **La grilla variable × mes** (variables rotas y cambio de régimen en rojo, PSI > 0,25 en amarillo, con ceros,
  faltantes y PSI al pasar el cursor). Vivía en `tablero.html` y se borró con él en `d7ce9aa` (`tablero-unico`). Hoy
  queda la tabla «Variables con alertas»: solo las variables con aviso, con letras y sin colores.
- **La evolución de ceros y faltantes de todo el dataset** (las 152 columnas, mes a mes, con una tabla por mes).
  Vivía en `reporte_html.py` y se borró en `e4251af`. Hoy hay una sola línea, la de la variable elegida.

La corrida sigue produciendo todos esos datos (`reporte.json` de cada mes: ceros y faltantes por columna, PSI por
variable, rotas, cambio de régimen e historia de 2019); el tablero no los dibuja. El criterio «Medición» de la consigna
evalúa qué informa el reporte y cómo. Agustina decidió el 6-dic que estos gráficos lleguen a la clase del 10-dic con
una versión nueva de la clase (`v7`).

## What Changes

- **Grilla variable × mes** en Modelo y datos, desde 201901 hasta el último mes: rojo (rota o cambio de régimen),
  amarillo (PSI > 0,25), gris (sin dato); al pasar el cursor, ceros, faltantes, PSI y decisión; al tocar una fila,
  la línea de esa variable. Primero las variables con alguna señal.
- **Ceros y faltantes de todo el dataset**: el % de celdas en 0 (entre las observadas) y el % de celdas faltantes por
  mes, con la tabla por mes (columnas todas en 0, 100 % nulas, constantes, con cambio de tasa de nulos, celdas
  faltantes).
- **Otros gráficos con datos que ya se producen:**
  - **Variables con señales por mes**: cantidad de rotas, con PSI > 0,25 y con cambio de tasa de nulos.
  - **PSI por variable de un mes**: las 20 de mayor PSI, con las líneas de 0,10 y 0,25.
  - **Deriva de las variables más importantes**: el PSI de cada mes de las 10 más importantes de la estrategia
    recomendada (cumple el «corrimiento de las variables más importantes» de «Señales para decidir», que hoy no se
    dibuja).
- **El reporte de cada mes lleva el PSI por variable y la historia de 2019** (hoy lleva solo el PSI máximo del mes).
  Todo sale de la carpeta, así que también está en la copia guardada.
- **Versión de la clase `clase-cf01-m25-v7`** sobre `main` después del merge, se borra la `v6`, y `produccion` se
  rehace otra vez con el procedimiento de `docs/OPERACION.md` (como hoy con la `v6`), para que su reporte traiga los
  datos nuevos.
- **No entra:** cambios en la detección de variables rotas, en el PSI o en sus umbrales; el catálogo (`cf01_m25`
  sigue); la tarde de la clase (la VM de la clase se arma el 9-dic con `vm_clase.sh`, que elige la etiqueta `clase-*`
  más reciente).

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `reporte-de-seguimiento`: «Calidad de datos por mes» pasa a pedir la grilla con PSI, la vista de todo el dataset y
  el conteo de señales por mes; se agrega el PSI por variable y la deriva de las variables más importantes, también
  en la copia guardada.

## Impact

- Código: `pipeline_competencia02/reporte_html.py` (datos de cada mes), `tablero/logica.js` e `interfaz.js` (los
  gráficos), `tablero.css`; pruebas en Python y en Node.
- Tiempo: el reporte se arma dentro del reloj de 900 s (etapa `agregados_y_reporte`); se mide el mes más largo.
- Tamaño del reporte guardado: + PSI de 152 variables por mes y la historia de 2019 (decenas de KB).
- Nube: una VM ≈ 1 h para rehacer `produccion`; el tablero de Cloud Run se vuelve a desplegar.
- Equipo: Martín y Luis ven `produccion` vacío durante el rehecho (Agustina les avisa).
