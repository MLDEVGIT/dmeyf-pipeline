"""Tablero: una sola página para el tablero en vivo y el reporte guardado (cambio tablero-unico).

  servidor.py   el servidor del tablero en vivo (Cloud Run): /, /api/entornos, /api/estado, /api/reporte, /api/eventos
  pagina.py     arma la página: con datos, el reporte guardado; sin datos, la del tablero en vivo
  logica.js     lógica pura de la página (selección, agregación, formato); se prueba con Node
  interfaz.js   pestañas, filtros y gráficos SVG; sin pedidos de red
  vivo.js       el transporte del tablero en vivo (pedidos, eventos, sondeo, insignia); el reporte guardado no lo lleva
  tablero.css   estilos

Es un paquete para que `python -m pipeline_competencia02.tablero` arranque el servidor y para que la imagen y el
workflow del despliegue cubran la carpeta entera: un archivo nuevo del tablero queda incluido sin tocar nada.
"""
