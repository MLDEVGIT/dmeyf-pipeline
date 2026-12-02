# Design

## Context

Motivo en `proposal.md`. Hoy el número 450 está escrito en cinco lugares de código, sin nada que los ate:

| Dónde | Para qué | Corre en |
| --- | --- | --- |
| `politica_incidentes.json`, `umbrales.margen_tiempo_s` (versión 6) | umbral del aviso `tiempo_cerca_del_limite` | la corrida |
| `etapas/publicacion.py`, `.get("margen_tiempo_s", 450)` | valor por defecto si la política no lo trae (la política siempre lo trae) | la corrida |
| `reporte_html.py`, `LIMITE_S, MARGEN_S = 900, 450` | `limites` del reporte guardado | la corrida (`agregados_y_reporte`) |
| `tablero/servidor.py`, `"limite_s": 900, "margen_s": 450` | franja y vista Corridas del tablero en vivo | Cloud Run |
| `tablero/interfaz.js`, textos «(450 s)» y «margen interno 7 min 30 s» | ayuda de Operación y detalle de una corrida | navegador |

Además `scripts/control_de_tiempo.py` tiene `--margen 450` por defecto y su docstring dice «la mitad de los 15 minutos».

Restricción: la imagen del tablero (`Dockerfile`) copia solo `tablero/`, `config.py`, `registro.py` y `__init__.py`;
no lleva `reporte_html.py`, `evaluacion/` ni `politica_incidentes.json`. El servidor no puede importar el margen de
ninguno de esos.

## Goals / Non-Goals

**Goals:**

- Que el número del techo esté en dos lugares con nombre y una prueba que los compare, en vez de cinco sueltos.
- Que una corrida hecha con el techo viejo se distinga en el reporte de una hecha con el nuevo.

**Non-Goals:**

- Volver a evaluar los meses ya corridos contra 450 s: sus avisos quedan como se registraron.
- Hacer el techo configurable por catálogo o por entorno más allá de `DMEYF_MARGEN_TIEMPO_S`, que ya existe para
  probar el aviso.
- Gastar los 150 s nuevos: es de `reajuste-mensual`, `busqueda-de-hiperparametros` y `estrategias-del-podio`.

## Decisions

### 1. Dos fuentes con nombre: la política para el aviso, `tablero/pagina.py` para lo que se dibuja

- **Aviso:** `politica_incidentes.json`, `umbrales.margen_tiempo_s = 600`. Es la configuración de la corrida, con
  versión y sha256 guardados en cada `reporte.json`, y ahí se busca qué regla se aplicó en un mes.
  `publicacion.py` lee `pol.umbrales["margen_tiempo_s"]` sin valor por defecto: un 450 o un 600 de repuesto es
  justamente el número suelto que se quiere sacar, y si la política no lo trae la corrida debe fallar en la prueba,
  no avisar con otro techo.
- **Dibujo:** `LIMITE_S = 900` y `MARGEN_S = 600` pasan de `reporte_html.py` a `tablero/pagina.py`. `reporte_html.py`
  ya importa `pagina`; `servidor.py` también, y `pagina.py` entra en la imagen. Los dos arman `limites` con las mismas
  constantes.
- **El lazo:** una prueba compara `umbrales.margen_tiempo_s` de la política con `pagina.MARGEN_S`.

Alternativas: (a) que todo lea la política, copiando el JSON a la imagen: suma un archivo y una ruta al `Dockerfile` y
al workflow del tablero para leer un solo número, y ata el despliegue del tablero a cada cambio de la política.
(b) dejar cinco constantes y cambiarlas a mano: es lo que dejó 450 en el texto de `interfaz.js` aunque los números se
leyeran del servidor. (c) una sola constante en Python que lea también la corrida: la política dejaría de describir
por sí sola qué hizo la corrida.

### 2. `interfaz.js` sin números escritos

La ayuda «Línea punteada: margen interno (450 s)» y el «margen interno 7 min 30 s» de la vista Corridas pasan a
armarse con `lim.margen_s` / `E.margen_s` (con la misma función `seg()` que ya formatea duraciones). El JavaScript no
tiene que cambiar la próxima vez que se mueva el techo.

### 3. La política pasa a versión 7

Cambian el umbral y el `criterio` de `tiempo_cerca_del_limite` («la mitad de los 15 minutos» → «el techo propio de
600 s, decisión del 2-dic»). El reporte ya muestra la versión de la política por mes (Operación · Versiones), así que
queda a la vista qué meses se corrieron con 450 y cuáles con 600 sin agregar un campo.

Alternativa: conservar la versión 6 porque solo cambia un número. Se descarta: el sha256 cambia igual y la versión es
lo que se lee en el reporte y en el examen.

### 4. El reporte dibuja el techo actual para todos los meses

`limites.margen_s` es uno solo para el reporte entero: los meses corridos con 450 se ven contra 600. El aviso de cada
corrida conserva en su detalle el `margen_s` con que se evaluó, así que la historia no se pierde. Guardar el margen
mes por mes en el reporte y dibujar una línea quebrada no paga: hay seis meses del ensayo, todos por debajo de 140 s.

### 5. Los documentos viejos quedan como historia

`docs/tiempos.md` cambia la frase del encabezado (con la fecha de la decisión) y las cuentas que comparan contra el
techo vigente («el 31 % de los 450 s» se deja, con una nota de que hoy son el 23 % de 600 s). La columna «¿Entra en
450 s?» de la medición del 28-nov conserva su título: fue la pregunta de ese día. `resultados/*.json` no se tocan.

## Risks / Trade-offs

- [La versión de la clase `clase-cf01-v4` sigue con 450 s, y el tablero en vivo (Cloud Run, desplegado desde `main`)
  pasa a 600 s apenas se mergea] → `produccion` mostraría 600 en vivo y 450 en el reporte guardado. Se decide en el PR
  si se etiqueta `clase-cf01-v5` (no hay migraciones, así que `produccion` no se rehace; `docs/OPERACION.md`
  § Versión de la clase). Si no entra, se anota en `docs/OPERACION.md` que la diferencia es esperada.
- [Las dos fuentes divergen en un cambio futuro] → la prueba del lazo (decisión 1) falla antes del commit.
- [600 s deja 300 s contra la VM de la clase, que no se midió] → el ensayo general de la clase usa 140 s; el margen
  está para eso, y el aviso sigue saltando antes de los 900 s.

## Migration Plan

Sin migraciones de base ni datos. Mergear el PR despliega el tablero en vivo con 600 s. Volver atrás es revertir el
commit; las corridas hechas en el medio quedan con la política 7 en su `reporte.json`.
