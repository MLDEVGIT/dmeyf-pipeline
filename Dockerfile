# Imagen del tablero público (Cloud Run, scripts/tablero_desplegar.sh): solo lectura, biblioteca estándar más la
# conexión a la base. No lleva el resto del pipeline ni sus dependencias.
# Todo el tablero está en pipeline_competencia02/tablero/ y se copia entero: un archivo nuevo de la carpeta entra sin
# tocar esta lista (pruebas/test_imagen_tablero.py comprueba que lo que importa el servidor esté copiado).
FROM python:3.12.13-slim
WORKDIR /app
COPY requirements-tablero.txt .
RUN pip install --no-cache-dir -r requirements-tablero.txt
COPY pipeline_competencia02/__init__.py pipeline_competencia02/config.py pipeline_competencia02/registro.py \
     pipeline_competencia02/tablero.html pipeline_competencia02/
COPY pipeline_competencia02/tablero pipeline_competencia02/tablero
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "pipeline_competencia02.tablero"]
