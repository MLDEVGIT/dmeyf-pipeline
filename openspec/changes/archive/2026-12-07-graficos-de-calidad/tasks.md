# Tasks

## 1. Datos del reporte

- [x] 1.1 `reporte_html.mes_datos` con `psi_var` (PSI de cada variable del mes, 4 decimales) y `datos()` con
  `historia_2019` (ceros, faltantes y rotas de 201901–201912, del `reporte.json` del último mes). Verificar: prueba
  con una carpeta sintética (con y sin esos campos: un reporte viejo da `null`, no ceros) y el tamaño del reporte
  guardado de la muestra antes y después
  Hecho: `reporte_html.psi_var` e `historia_2019`; `TestDatosDeCalidad` (un reporte viejo da `None`). Copia guardada
  de la muestra (`e2e_96899`, tres meses): 139 KB → 239 KB (77 KB de datos, 22 KB de código).

## 2. Lógica (logica.js, probada en Node)

- [x] 2.1 Grilla: estado de cada celda variable × mes (rota o cambio de régimen > PSI > 0,25 > sana > sin dato; 2019
  sin PSI), orden (con señal primero) y texto de cada celda. Verificar: pruebas en Node con los cinco estados y un
  mes sin PSI
  Hecho: `L.grilla`, `L.celda`, `L.columnasCalidad`; `TestLogicaDeCalidad` (cinco estados, 202002 sin PSI, orden y
  textos).
- [x] 2.2 Dataset entero: % de celdas faltantes y % de celdas en 0 entre observadas por mes, y la tabla por mes de
  columnas anómalas. Verificar: prueba en Node con cifras calculadas a mano
  Hecho: `L.datasetEntero` (2019 incluido, desde la historia); prueba con 40 %, 27,8 %, 10 % y 20 % calculados a
  mano.
- [x] 2.3 Conteo de señales por mes (rotas, PSI > 0,25, cambio de tasa de nulos), top 20 de PSI de un mes y deriva
  de las 10 columnas más importantes de la recomendada (variables del modelo llevadas a su columna; las sin columna
  se cuentan aparte). Verificar: pruebas en Node, incluido un cambio de catálogo entre meses
  Hecho: `L.senalesPorMes`, `L.topPsi`, `L.columnaDe`, `L.importantesDelMes`, `L.derivaImportantes`; pruebas con el
  cambio de catálogo (las columnas fuera de las 10 de un mes quedan «fuera», sin hueco).

## 3. Página (interfaz.js, tablero.css)

- [x] 3.1 Modelo y datos: la grilla (tabla con color y letra por celda, «solo con señales», desplazamiento propio con
  encabezados fijos; tocar una fila elige la variable de la línea) en lugar de «Variables con alertas»; el gráfico y
  la tabla del dataset entero; el conteo de señales; PSI por variable con selector de mes; deriva de las importantes.
  Verificar: Chrome (pruebas existentes de mismas cifras en vivo y guardado, ampliadas a los bloques nuevos) y a mano
  con el reporte de la muestra en tema claro, oscuro y ancho de teléfono
  Hecho: `panelGrilla`, `panelDataset`, `panelSenales`, `panelPsi` (con `barrasPsi`), `panelDerivaImportantes`;
  `lineas` con líneas de referencia y una etiqueta sí y una no con más de 12 meses. `TestDibujoDeCalidad` (Chrome) y
  `test_mismas_cifras_en_vivo_y_en_el_guardado` con `ejecucion_con_calidad`; mirado a mano con la muestra en claro,
  oscuro y 390 px. `pruebas/referencia_dos_estrategias.json` regenerada: solo suma `psi_var` e `historia_2019`
  (null).
- [x] 3.2 `docs/reporte.md` (tabla de pestañas y bloques, de dónde sale cada cifra) y `README.md` si cambia algo de
  lo que se ve. Verificar: la suite pasa; `openspec validate graficos-de-calidad --strict` pasa
  Hecho: `docs/reporte.md` § Gráficos de calidad y fila de la tabla de pestañas; `README.md`. Suite: 722 pruebas en
  verde; `validate --strict` pasa.
- [x] 3.3 Control de tiempo del mes más largo (`scripts/control_de_tiempo.py --catalogo cf01_m25 --mes 202006
  --limite 900`) con la duración de la etapa `agregados_y_reporte` antes y después, y cuánto sobra, en
  `docs/tiempos.md`
  Abierta: no se hizo como está escrita. Lo que hay: no se corrió `control_de_tiempo.py --catalogo cf01_m25` antes y después; los seis meses de `produccion` con la `v7` (este código del tablero y `cf01_m25_t10_rj`) tardaron 433,3 a 596,0 s de 900 (sobran ≥ 304 s), con `agregados_y_reporte` adentro (`docs/OPERACION.md` § Rehecho con la `v7`). La duración de esa etapa sola, antes y después, no se midió; generar la página del reporte de la muestra: 9 ms → 13 ms
  Cerrada el 7-dic por `cierres-de-la-v7` (tarea 1.3), sin VM y sin `control_de_tiempo.py`: la duración de `agregados_y_reporte` de los seis meses de `produccion` `v6` y `v7`, leída de sus registros (`resultados/cierres_v7.json`), en `docs/tiempos.md` § «El tiempo del tablero»: de 0,9–1,7 s a 1,0–2,1 s (+0,085 a +0,370 s), y 202006 deja 304,0 s de 900. Es una cota, no el costo aislado: también cambió el catálogo
- [x] 3.4 PR a `main`, CI en verde y merge
  Hecho: PR #53 mergeado

## 4. Versión de la clase y produccion

- [x] 4.1 Etiqueta `clase-cf01-m25-v7` sobre el commit del merge (con `gh`) y borrar `clase-cf01-m25-v6` (local y
  remota); `docs/OPERACION.md` § Versión de la clase con la `v7`. Verificar: `git ls-remote --tags origin 'clase-*'`
  muestra solo la `v7`
  Hecho (7-dic): `clase-cf01-m25-v7` anotada con `gh api` sobre `c354f59` (el merge de #54, que trae este cambio y `todos-los-meses`), objeto `376082ff…`; `clase-cf01-m25-v6` borrada en GitHub y en la notebook: queda solo la `v7`; `docs/OPERACION.md` § Versión de la clase
- [x] 4.2 Exportar y comprobar `produccion` (v6): `registro exportar` a `~/datos/archivo/produccion-v6-<fecha>/` y la
  carpeta del bucket y el reporte público a `gs://…/archivo/produccion-v6/`. Verificar: seis meses en la exportación,
  la copia igual al original y las seis salidas
  Hecho: `registro exportar` a `~/datos/archivo/produccion-v6-2026-12-07/` (19 tablas, seis meses en `corrida` y `publicacion`); carpeta del bucket copiada a `gs://…/archivo/produccion-v6/` (132 objetos, 1,37 GiB, mismos nombres y tamaños, las seis salidas) y el reporte público a `…/reporte_publico/index.html`
- [x] 4.3 Solo después de 4.2: vaciar `produccion` (esquema como `operador`, `acceso entorno`, `registro migrar`,
  carpeta del bucket, reporte público). Verificar: `registro estado` sin meses
  Hecho: esquema vaciado como `operador` (tenía 6 corridas), `acceso entorno`, `registro migrar` (0001–0005), `registro estado` sin meses; carpeta del bucket y reporte público borrados
- [x] 4.4 VM nueva desde la `v7`, árbol limpio: `correr_meses --nueva produccion --desde 202001 --hasta 202006
  --catalogo cf01_m25 …` y restauración contra el Postgres local. Verificar: seis meses con código 0, sin checks
  fallidos, ninguno sobre 900 s; «carpeta y base coinciden»; el reporte guardado de `produccion` trae la grilla con PSI
  y la historia de 2019; sin comparar ganancias
  Hecho con `--catalogo cf01_m25_t10_rj` (el catálogo activo de `todos-los-meses`, no `cf01_m25` como decía la tarea), VM `dmeyf-produccion-v7` (64 GB): seis meses con código 0, sin checks fallidos, 433,3 a 596,0 s de 900, la salida del reentrenamiento los seis; restauración contra el Postgres local «carpeta y base coinciden» y dos salidas iguales en sha256; el reporte guardado trae `historia_2019` y `psi_var` en los seis meses; sin comparar ganancias
- [x] 4.5 Desplegar el tablero desde `main` (`bash scripts/tablero_desplegar.sh`). Verificar: la página en vivo de
  `produccion` muestra los cinco bloques nuevos con las mismas cifras que la copia guardada
  Hecho: `tablero_desplegar.sh` desde `main` (`c354f59`) → revisión `dmeyf-tablero-00034-8ph` al 100 %; `tablero_humo.sh` bien; `/api/reporte?entorno=produccion` en vivo trae `historia_2019` (12 meses), `psi_var` en los seis meses y `salida_de` en los seis Las «mismas cifras en vivo y en la copia» no se compararon a ojo: las cubre la prueba de la suite `test_mismas_cifras_en_vivo_y_en_el_guardado`, más los campos de `/api/reporte` en vivo
- [x] 4.6 Borrar la VM, anotarla en `docs/nube.md` y lo hecho en `docs/OPERACION.md` (rama y PR aparte). Verificar:
  `bash scripts/vm.sh lista` vacío
  Hecho: VM borrada (≈ 18:50 hora local), anotada en `docs/nube.md`; lo hecho en `docs/OPERACION.md` (rama `agustina/archivar-v7`)

## 5. Cierre

- [ ] 5.1 Archivo del cambio y limpieza de las ramas y del worktree
  Archivado junto con `todos-los-meses` (rama `agustina/archivar-v7`); la limpieza de las ramas y del worktree se hace después del merge de este PR
