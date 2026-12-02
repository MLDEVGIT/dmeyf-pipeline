"""Carpeta de `produccion` en la VM de la clase (paso 3 de scripts/vm_clase.sh), sin escribir en su base.

Es lo que hace `respaldo restaurar` salvo cargar la exportación: `produccion` ya está en Cloud SQL y no se toca, así que
la base solo se lee. La carpeta ya se bajó del bucket (`gcloud storage rsync`); acá:
  1. las subcarpetas que el respaldo excluye, vacías (como respaldo.restaurar);
  2. el estado de cada mes completado en registro/meses/, desde la base (como respaldo.completar_respaldadas, sin su
     UPDATE: en Cloud SQL las corridas ya están cerradas);
  3. carpeta contra base (registro_corrida.comprobar_carpeta_y_base, la misma comprobación de cada corrida).

Corre dentro de la VM, con el código de la etiqueta; lo manda vm_clase.sh por la entrada estándar:
  python - <carpeta> < scripts/vm_clase_produccion.py
"""
import json
import sys
from pathlib import Path

from pipeline_competencia02.registro import conectar, usar_esquema
from pipeline_competencia02.registro_corrida import comprobar_carpeta_y_base

d = Path(sys.argv[1])
for sub in ("input", "output", "historia", "modelos", "diagnosticos", "registro/meses", "tmp"):
    (d / sub).mkdir(parents=True, exist_ok=True)
con = conectar()
try:
    usar_esquema(con, "produccion")
    cur = con.cursor()
    cur.execute("SELECT mes, max(id) FROM corrida WHERE tipo = 'mensual' AND estado = 'completada' GROUP BY mes")
    for mes, corrida in cur.fetchall():
        f = d / "registro" / "meses" / f"{mes}.json"
        est = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"mes": mes, "intentos": []}
        est.update({"estado": "completado", "motivo": f"según la base (corrida {corrida}), al armar la VM de la clase"})
        f.write_text(json.dumps(est, indent=2, ensure_ascii=False), encoding="utf-8")
        f.with_suffix(".lock").unlink(missing_ok=True)
    motivo = comprobar_carpeta_y_base(con, d)
finally:
    con.close()
print("carpeta y base coinciden" if motivo is None else f"NO coinciden: {motivo}")
sys.exit(0 if motivo is None else 1)
