# Tasks

## 1. El aviso de la corrida

- [x] 1.1 `politica_incidentes.json`: versión 8, sin `umbrales.margen_tiempo_s` y sin la regla
  `tiempo_cerca_del_limite` (design, decisión 2); verificar con `grep -n "margen_tiempo_s\|tiempo_cerca" pipeline_competencia02/`
  que no queda ninguno después de 1.2.
- [x] 1.2 `etapas/publicacion.py`: borrar `avisar_si_pasa_el_techo`, su llamada y `DMEYF_MARGEN_TIEMPO_S`; en
  `pruebas/test_incidentes.py`, reemplazar la clase de pruebas del aviso por una que compruebe que la política no tiene
  la regla ni el umbral; verificar que `python -m unittest pruebas.test_incidentes` pasa.
- [x] 1.3 `scripts/control_de_tiempo.py`: `--limite` (900 por defecto) en lugar de `--margen`, salida con `limite_s` y
  `sobra_s`, docstring sin el techo (decisión 4); verificar con `python scripts/control_de_tiempo.py --help` y con
  `grep -rn "\-\-margen" scripts docs README.md` que nadie lo llama con la opción vieja.

## 2. El reporte y el tablero

- [x] 2.1 `tablero/pagina.py`: queda `LIMITE_S = 900` con su comentario; `reporte_html.py` y `tablero/servidor.py`
  dejan de pasar `margen_s`; en `pruebas/test_reporte.py`, `limites` es `{"limite_s": 900}` y se borra
  `test_el_margen_dibujado_es_el_del_aviso`; verificar que `python -m unittest pruebas.test_reporte` pasa.
- [x] 2.2 `tablero/logica.js`: sin `sobreMargen`; `tablero/interfaz.js`: sin la línea punteada ni su leyenda, tarjeta
  «Meses sobre 900 s», estados «dentro del límite» / «sobre el límite», barra de la corrida en curso contra el límite
  y sin «margen interno» (decisión 3); borrar de `tablero.css` los estilos que queden sin uso; verificar con
  `grep -n "margen" pipeline_competencia02/tablero/*.js pipeline_competencia02/tablero/*.py` que no queda ninguno.
- [x] 2.3 `pruebas/test_reporte_tablero.py` (y `pruebas/navegador.js` si lo nombra): la vista Operación muestra
  «límite 900 s» y no contiene «margen»; verificar que `python -m unittest pruebas.test_reporte_tablero pruebas.test_tablero pruebas.test_imagen_tablero`
  pasa.
- [x] 2.4 Generar el reporte de una carpeta de ensayo local (`python -m pipeline_competencia02.reporte_html`) y
  comprobar a ojo en Operación que hay una sola línea (900 s) y que un mes bajo 900 s dice «dentro del límite».

## 3. Documentos

- [x] 3.1 `CLAUDE.md` § Tiempo y `docs/CONSIGNA.md` § Fechas: el límite es 900 s por mes, sin techo propio (decisión
  del 3-dic; el techo de 600 s rigió del 2 al 3-dic); verificar con `grep -n "600 s" CLAUDE.md docs/CONSIGNA.md` que
  cada 600 que queda está fechado como historia.
- [x] 3.2 `docs/tiempos.md` (encabezado y el párrafo del aviso y del control), `docs/reporte.md` («tiempo por etapa
  con 900 s», «barra de 15 min») y `docs/OPERACION.md` § Versión de la clase (qué cambia en el tablero en vivo y qué
  muestra el reporte guardado hasta la versión siguiente); verificar con
  `grep -n "margen\|techo" docs/tiempos.md docs/reporte.md docs/OPERACION.md` que lo que queda es historia fechada.
- [x] 3.3 Propuestas abiertas: `reajuste-mensual/proposal.md` (la línea del escenario «Catálogo elegido con margen»)
  y `busqueda-de-hiperparametros/proposal.md` («el margen es 450 s») citan el límite de 900 s y el escenario nuevo;
  verificar con `openspec validate --all --strict`.

## 4. Cierre

- [x] 4.1 `openspec validate sin-techo-propio --strict` y la suite completa (`python -m unittest discover -s pruebas -t .`)
  pasan; commit en `agustina/sin-techo-propio`.
- [x] 4.2 PR a `main`, con la nota de que mergear despliega el tablero en vivo y de que falta decidir la etiqueta de
  la versión de la clase.

## Workflow follow-up

- Mergear el PR a `main` y comprobar que el workflow del tablero despliega y que Operación muestra solo 900 s.
- Decidir si entra a la versión de la clase y etiquetarla (`docs/OPERACION.md` § Versión de la clase).
- Archivar el cambio (`/opsx:archive`) y limpiar worktree y rama.
