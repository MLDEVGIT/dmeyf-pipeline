"""La página del tablero: un solo HTML para el tablero en vivo y el reporte guardado (design de tablero-unico,
decisión 4).

  html(R)     el reporte guardado: la página con los datos R incrustados en <script id="datos">; abre sin red.
  html()      el tablero en vivo: la misma página sin datos; los pide al servidor (/api/estado, /api/reporte).

R es lo que arma reporte_html.datos(carpeta). El CSS y el JavaScript van dentro del archivo (sin recursos externos).
Solo biblioteca estándar: la imagen del tablero no lleva pandas ni el paquete evaluacion.
"""
from __future__ import annotations

import json
from pathlib import Path

CARPETA = Path(__file__).parent


def html(R: dict | None = None) -> str:
    css = (CARPETA / "tablero.css").read_text(encoding="utf-8")
    logica = (CARPETA / "logica.js").read_text(encoding="utf-8")
    interfaz = (CARPETA / "interfaz.js").read_text(encoding="utf-8")
    if R is None:
        datos, meses_attr = "", ""
    else:   # "</" escapado: un texto de los datos no puede cerrar el <script>
        payload = json.dumps(R, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        datos = f'<script id="datos" type="application/json">{payload}</script>\n'
        meses_attr = ",".join(str(x["mes"]) for x in R["meses"])
    return f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tablero de seguimiento</title>
<style>{css}</style></head>
<body data-meses="{meses_attr}">
<div id="app"><noscript>Este tablero necesita JavaScript habilitado en el navegador (no usa conexión a internet).</noscript></div>
{datos}<script>{logica}</script>
<script>{interfaz}</script>
</body></html>
'''
