# Tasks

## 1. Antes de medir

- [x] 1.1 Buscar todo lo que supone `cf01` como predeterminado o fija el sha256 del manifiesto de `cf01_m25`
  (código, pruebas, scripts, catálogos derivados, resultados). Verificar: lista escrita en `design.md` (decisión 2
  resuelta: se reescribe el manifiesto o no)
- [x] 1.2 `scripts/activar_vm.sh` con las acciones `tiempo` (bajar y verificar los modelos de `cf01_m25`,
  `control_de_tiempo.py --catalogo cf01_m25 --limite 900` en 202001 y 202006) y `ensayo` (202001–202006 en carpetas
  nuevas, sin base de registro; resumen con verificaciones, segundos y envíos por mes, sin ganancias). Verificar:
  `bash -n scripts/activar_vm.sh` y una prueba que comprueba que el resumen del ensayo no trae ninguna ganancia
- [x] 1.3 Revisión del script y de la prueba por otra persona o agente antes de correr. Verificar: revisión anotada
  en el PR

## 2. Medición en la VM

- [x] 2.1 Control de tiempo en una `n2-highmem-8` nueva. Verificar: `resultados/activar_tiempo.json` con los dos
  meses por debajo de 900 s; segundos que sobran escritos en `docs/tiempos.md`
- [x] 2.2 Ensayo 202001–202006. Verificar: `resultados/activar_ensayo.json` con los seis meses en `ok` y todas las
  verificaciones de la salida en verdadero; ningún mes por encima de 900 s
- [x] 2.3 Borrar la VM y anotarla en `docs/nube.md`. Verificar: `bash scripts/vm.sh lista` vacío

## 3. Activación (solo si 2.1 y 2.2 pasan)

- [x] 3.1 `ACTIVO = "cf01_m25"` y los textos de estado (y el manifiesto, según 1.1), en un commit aparte. Verificar:
  la suite entera pasa; `python -m pipeline_competencia02.catalogo` sin `--catalogo` muestra `cf01_m25`
- [x] 3.2 Prueba de los escenarios del requisito: carpeta nueva sin catálogo queda con `cf01_m25`; carpeta preparada
  con `cf01` sigue usando `cf01`; `--catalogo cf01` da las mismas salidas que antes. Verificar: pruebas nuevas en
  verde
- [x] 3.3 (No corresponde: 2.1 y 2.2 pasaron el 6-dic.) Si 2.1 o 2.2 no pasan: no activar y escribir el motivo en `docs/MEJORAS.md`. Verificar: `ACTIVO` sigue en
  `cf01` y el motivo está escrito

## 4. Documentación y cierre

- [x] 4.1 `README.md`, `docs/INTEGRACION.md`, `docs/fabrica.md`, `docs/tiempos.md` y el mapa de `CLAUDE.md` con
  `cf01_m25` como catálogo de la corrida, el comando para bajar sus modelos y el porqué (§ 36 y § 40). Verificar: los
  comandos escritos corren tal cual sobre la muestra chica
- [x] 4.2 `docs/MEJORAS.md`: decisión de adopción (cierra la 8.2 de `remedicion-sobre-m25` y la 8.3 de
  `regla-de-mejora-con-pliegues`), el multiclase de `cf01_m25` como no medido con la regla, y `cf01_m25` como
  referencia de `busqueda-de-hiperparametros`. Verificar: `openspec validate activar-cf01-m25 --strict` pasa
- [ ] 4.3 Decidir con el equipo la etiqueta de versión de la clase. Verificar: decisión escrita en `docs/MEJORAS.md`

## Workflow follow-up

- PR a `main`, archivo del cambio y limpieza de la rama y del worktree.
- Después: archivar `remedicion-sobre-m25` y `regla-de-mejora-con-pliegues` (sus tareas de decisión quedan cerradas
  por 4.2) y actualizar la referencia de `busqueda-de-hiperparametros` a `cf01_m25`.
