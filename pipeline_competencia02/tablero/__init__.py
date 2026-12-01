"""Tablero: una sola página para el tablero en vivo y el reporte guardado (cambio tablero-unico).

  servidor.py   el servidor del tablero en vivo (Cloud Run): /, /api/entornos, /api/estado, /api/eventos
  logica.js     lógica pura de la página (selección, agregación, formato); se prueba con Node
  interfaz.js   pestañas, filtros y gráficos SVG
  tablero.css   estilos

Es un paquete para que `python -m pipeline_competencia02.tablero` arranque el servidor y para que la imagen y el
workflow del despliegue cubran la carpeta entera: un archivo nuevo del tablero queda incluido sin tocar nada.
"""
