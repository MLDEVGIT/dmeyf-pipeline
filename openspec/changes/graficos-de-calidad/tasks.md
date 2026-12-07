# Tasks

## 1. Datos del reporte

- [ ] 1.1 `reporte_html.mes_datos` con `psi_var` (PSI de cada variable del mes, 4 decimales) y `datos()` con
  `historia_2019` (ceros, faltantes y rotas de 201901–201912, del `reporte.json` del último mes). Verificar: prueba
  con una carpeta sintética (con y sin esos campos: un reporte viejo da `null`, no ceros) y el tamaño del reporte
  guardado de la muestra antes y después

## 2. Lógica (logica.js, probada en Node)

- [ ] 2.1 Grilla: estado de cada celda variable × mes (rota o cambio de régimen > PSI > 0,25 > sana > sin dato; 2019
  sin PSI), orden (con señal primero) y texto de cada celda. Verificar: pruebas en Node con los cinco estados y un
  mes sin PSI
- [ ] 2.2 Dataset entero: % de celdas faltantes y % de celdas en 0 entre observadas por mes, y la tabla por mes de
  columnas anómalas. Verificar: prueba en Node con cifras calculadas a mano
- [ ] 2.3 Conteo de señales por mes (rotas, PSI > 0,25, cambio de tasa de nulos), top 20 de PSI de un mes y deriva
  de las 10 columnas más importantes de la recomendada (variables del modelo llevadas a su columna; las sin columna
  se cuentan aparte). Verificar: pruebas en Node, incluido un cambio de catálogo entre meses

## 3. Página (interfaz.js, tablero.css)

- [ ] 3.1 Modelo y datos: la grilla (tabla con color y letra por celda, «solo con señales», desplazamiento propio con
  encabezados fijos; tocar una fila elige la variable de la línea) en lugar de «Variables con alertas»; el gráfico y
  la tabla del dataset entero; el conteo de señales; PSI por variable con selector de mes; deriva de las importantes.
  Verificar: Chrome (pruebas existentes de mismas cifras en vivo y guardado, ampliadas a los bloques nuevos) y a mano
  con el reporte de la muestra en tema claro, oscuro y ancho de teléfono
- [ ] 3.2 `docs/reporte.md` (tabla de pestañas y bloques, de dónde sale cada cifra) y `README.md` si cambia algo de
  lo que se ve. Verificar: la suite pasa; `openspec validate graficos-de-calidad --strict` pasa
- [ ] 3.3 Control de tiempo del mes más largo (`scripts/control_de_tiempo.py --catalogo cf01_m25 --mes 202006
  --limite 900`) con la duración de la etapa `agregados_y_reporte` antes y después, y cuánto sobra, en
  `docs/tiempos.md`
- [ ] 3.4 PR a `main`, CI en verde y merge

## 4. Versión de la clase y produccion

- [ ] 4.1 Etiqueta `clase-cf01-m25-v7` sobre el commit del merge (con `gh`) y borrar `clase-cf01-m25-v6` (local y
  remota); `docs/OPERACION.md` § Versión de la clase con la `v7`. Verificar: `git ls-remote --tags origin 'clase-*'`
  muestra solo la `v7`
- [ ] 4.2 Exportar y comprobar `produccion` (v6): `registro exportar` a `~/datos/archivo/produccion-v6-<fecha>/` y la
  carpeta del bucket y el reporte público a `gs://…/archivo/produccion-v6/`. Verificar: seis meses en la exportación,
  la copia igual al original y las seis salidas
- [ ] 4.3 Solo después de 4.2: vaciar `produccion` (esquema como `operador`, `acceso entorno`, `registro migrar`,
  carpeta del bucket, reporte público). Verificar: `registro estado` sin meses
- [ ] 4.4 VM nueva desde la `v7`, árbol limpio: `correr_meses --nueva produccion --desde 202001 --hasta 202006
  --catalogo cf01_m25 …` y restauración contra el Postgres local. Verificar: seis meses con código 0, sin checks
  fallidos, ninguno sobre 900 s; «carpeta y base coinciden»; el reporte guardado de `produccion` trae la grilla con PSI
  y la historia de 2019; sin comparar ganancias
- [ ] 4.5 Desplegar el tablero desde `main` (`bash scripts/tablero_desplegar.sh`). Verificar: la página en vivo de
  `produccion` muestra los cinco bloques nuevos con las mismas cifras que la copia guardada
- [ ] 4.6 Borrar la VM, anotarla en `docs/nube.md` y lo hecho en `docs/OPERACION.md` (rama y PR aparte). Verificar:
  `bash scripts/vm.sh lista` vacío

## 5. Cierre

- [ ] 5.1 Archivo del cambio y limpieza de las ramas y del worktree
