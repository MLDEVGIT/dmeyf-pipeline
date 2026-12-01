# Imagen del tablero público (Cloud Run, scripts/tablero_desplegar.sh): solo lectura, biblioteca estándar más la
# conexión a la base. No lleva el resto del pipeline ni sus dependencias.
FROM python:3.12.13-slim
WORKDIR /app
COPY requirements-tablero.txt .
RUN pip install --no-cache-dir -r requirements-tablero.txt
COPY pipeline_competencia02/__init__.py pipeline_competencia02/config.py pipeline_competencia02/registro.py \
     pipeline_competencia02/tablero.html pipeline_competencia02/
COPY pipeline_competencia02/tablero pipeline_competencia02/tablero
COPY pipeline_competencia02/migraciones pipeline_competencia02/migraciones
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "pipeline_competencia02.tablero"]
