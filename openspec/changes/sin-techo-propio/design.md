# Design

## Context

Ver `proposal.md` § Why. El techo propio vive hoy en estos lugares (cambio archivado `techo-de-600-segundos`):

| Dónde | Qué hace |
| --- | --- |
| `politica_incidentes.json`: `umbrales.margen_tiempo_s = 600` y la regla `tiempo_cerca_del_limite` (versión 7) | define el aviso |
| `etapas/publicacion.py`: `avisar_si_pasa_el_techo`, llamada al publicar; `DMEYF_MARGEN_TIEMPO_S` | emite el aviso |
| `tablero/pagina.py`: `LIMITE_S, MARGEN_S = 900, 600` | lo que importan el reporte y el tablero en vivo |
| `reporte_html.py` y `tablero/servidor.py`: `limites.margen_s` / `margen_s` | lo pasan a la página |
| `tablero/logica.js`: `sobreMargen` | cuenta los meses sobre el margen |
| `tablero/interfaz.js`: línea punteada, leyenda, tarjeta «Meses sobre 600 / 900 s», estado «sobre el margen», barra de la corrida en curso | lo dibujan |
| `scripts/control_de_tiempo.py`: `--margen 600` | falla si el mes pasa el techo |
| `pruebas/test_incidentes.py`, `test_reporte.py`, `test_reporte_tablero.py` | lo comprueban |

Cada incidente registrado guarda su `criterio` (`incidentes.Politica.registrar`), y el tablero cuenta los avisos por el
nombre que trae el registro (`logica.js`), no por las reglas de la política vigente.

## Goals / Non-Goals

**Goals:**
- Que el único número de tiempo en el código, la spec y los documentos vigentes sea 900 s.
- Menos piezas para explicar a mano: se van un umbral, una regla, una variable de entorno y una constante.

**Non-Goals:**
- Gastar el tiempo liberado: eso es de `reajuste-mensual`, `busqueda-de-hiperparametros` y `estrategias-del-podio`.
- Cortar una corrida que pasa los 900 s: hoy sigue y termina, y el reporte la marca «sobre el límite». No cambia.
- Reescribir avisos o mediciones viejas (450 s, 600 s): quedan como historia, fechados.

## Decisions

**1. Se quita el margen entero, no se lo iguala al límite.** La alternativa era dejar el mecanismo con
`margen_tiempo_s = 900`. Se descarta: el tablero dibujaría dos líneas en el mismo lugar y quedarían una regla y una
constante que no dicen nada distinto del límite. Sin margen hay un solo concepto para explicar.

**2. La regla `tiempo_cerca_del_limite` se borra de la política (versión 8), sin reemplazo.** Un aviso «pasó los
900 s» repetiría lo que el reporte ya muestra con el total del mes. Los registros viejos no se rompen: el incidente
trae su criterio y el tablero cuenta por el nombre guardado. `avisar_si_pasa_el_techo` y `DMEYF_MARGEN_TIEMPO_S` se
borran con ella. Alternativa descartada: un aviso nuevo a un porcentaje del límite (por ejemplo 90 %); es otro techo
con otro nombre, lo que la decisión del 3-dic saca.

**3. En la página, `limites` queda con `limite_s` solo.** `logica.js` deja de calcular `sobreMargen`; la tarjeta pasa a
«Meses sobre 900 s»; el estado es «✓ dentro del límite» o «⚠ sobre el límite»; la barra de la corrida en curso se pone
roja al pasar el límite. Un reporte guardado antes del cambio trae sus datos incrustados con `margen_s`: el campo de
más se ignora.

**4. `scripts/control_de_tiempo.py` conserva su función con `--limite` (900).** Sigue siendo la medición que respalda
«entra en el tiempo»; su salida informa `limite_s` y los segundos que sobran (`sobra_s`), que es lo que el escenario
«Catálogo elegido contra el límite» pide dejar escrito.

**5. Documentos: se corrige lo vigente, no la historia.** `CLAUDE.md` § Tiempo, `docs/CONSIGNA.md` § Fechas,
`docs/tiempos.md` (encabezado y el párrafo del aviso), `docs/reporte.md` y `docs/OPERACION.md` dicen que el límite es
900 s y que el techo propio rigió del 2 al 3-dic. `docs/PLAN_PRUEBAS.md`, `docs/INTEGRACION.md` y `resultados/` no se
tocan. En las propuestas abiertas se cambia solo la línea que cita el techo.

## Risks / Trade-offs

- [Sin margen, una VM de la clase más lenta que la medida puede pasar los 900 s] → cada cambio que gaste tiempo mide su
  mes más largo en la `n2-highmem-8` con `control_de_tiempo.py` y escribe cuánto sobra; la variación vista en la VM es
  de 110 a 137 s para el mismo catálogo (≈ 25 %), y en la laptop cargada llegó a 37 % (202002, `PLAN_PRUEBAS.md` § 18).
  Cuánto dejar lo decide ese cambio con su medición, no una regla fija.
- [Se pierde el aviso temprano en el registro] → el reporte y el tablero en vivo siguen mostrando el tiempo contra
  900 s, y la barra de la corrida en curso.
- [El tablero en vivo cambia al mergear y el reporte guardado de `produccion` recién con la versión siguiente de la
  clase] → igual que con `techo-de-600-segundos`: se anota en `docs/OPERACION.md`.

## Migration Plan

Sin migraciones de base ni de datos. Mergear el PR despliega el tablero en vivo sin la línea del margen. Volver atrás
es revertir el PR.
