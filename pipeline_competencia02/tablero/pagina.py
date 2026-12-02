"""La página del tablero: un solo HTML para el tablero en vivo y el reporte guardado (design de tablero-unico,
decisión 4).

  html(R)     el reporte guardado: la página con los datos R incrustados en <script id="datos">. Sin vivo.js, así
              que no tiene ningún pedido de red: abre sin conexión. Dice «copia del <fecha>» con el enlace al tablero.
  html()      el tablero en vivo: la misma página sin datos, más vivo.js, que los pide al servidor (/api/estado,
              /api/reporte) y escucha los cambios.

R es lo que arma reporte_html.datos(carpeta). El CSS y el JavaScript van dentro del archivo (sin recursos externos).
Solo biblioteca estándar: la imagen del tablero no lleva pandas ni el paquete evaluacion.
"""
from __future__ import annotations

import html as _html
import json
import os
from pathlib import Path

CARPETA = Path(__file__).parent
# el enlace que el reporte guardado ofrece para ver lo mismo en vivo (Cloud Run, scripts/tablero_desplegar.sh)
ENLACE_TABLERO = os.environ.get("DMEYF_TABLERO_URL",
                                "https://dmeyf-tablero-411419693023.northamerica-northeast2.run.app")
# lo que se dibuja como límite y margen, en el reporte guardado y en el tablero en vivo (los dos importan de acá):
# el límite de la consigna (15 min) y el techo propio (600 s desde el 2-dic; antes, la mitad del límite). El aviso
# de la corrida usa umbrales.margen_tiempo_s de politica_incidentes.json; una prueba (test_reporte) exige que sea
# igual a MARGEN_S.
LIMITE_S, MARGEN_S = 900, 600


def html(R: dict | None = None) -> str:
    leer = lambda nombre: (CARPETA / nombre).read_text(encoding="utf-8")  # noqa: E731
    scripts = [leer("logica.js"), leer("interfaz.js")]
    if R is None:
        datos, meses_attr, enlace = "", "", ""
        aviso = "Este tablero necesita JavaScript habilitado en el navegador."
        scripts.append(leer("vivo.js"))
    else:   # "</" escapado: un texto de los datos no puede cerrar el <script>
        payload = json.dumps(R, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        datos = f'<script id="datos" type="application/json">{payload}</script>\n'
        meses_attr = ",".join(str(x["mes"]) for x in R["meses"])
        enlace = f' data-tablero="{_html.escape(ENLACE_TABLERO)}"'
        aviso = "Este tablero necesita JavaScript habilitado en el navegador (no usa conexión a internet)."
    codigo = "\n".join(f"<script>{s}</script>" for s in scripts)
    return f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tablero de seguimiento</title>
<style>{leer("tablero.css")}</style></head>
<body data-meses="{meses_attr}"{enlace}>
<div id="app"><noscript>{aviso}</noscript></div>
{datos}{codigo}
</body></html>
'''
