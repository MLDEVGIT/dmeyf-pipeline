#!/usr/bin/env bash
# Prueba de humo del tablero (design de tablero-unico, decisión 8): la usa el workflow contra la revisión candidata,
# antes de mandarle tráfico, y se puede correr a mano contra cualquier dirección del tablero.
#
#   bash scripts/tablero_humo.sh https://candidata---dmeyf-tablero-….run.app
#
# Comprueba /, /api/entornos, /api/estado y /api/reporte del primer entorno (el de la corrida más reciente): código 200
# y JSON, y que /api/estado esté en modo público (sin quién corrió, máquina, trazas ni errores). Sale con código
# distinto de 0 en la primera que falla.
set -euo pipefail
URL="${1:?uso: tablero_humo.sh <dirección del tablero>}"
URL="${URL%/}"
pedir() { curl -fsS --max-time 60 "$URL$1"; }

PAGINA="$(pedir /)"
grep -q "<!doctype html>" <<< "$PAGINA" || { echo "/: no devolvió la página"; exit 1; }
echo "/ ok"
ENTORNO="$(pedir /api/entornos | python3 -c 'import json, sys; e = json.load(sys.stdin); assert e, "sin entornos"; print(e[0])')"
echo "/api/entornos ok (primero: $ENTORNO)"
pedir "/api/estado?entorno=$ENTORNO" | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert "corridas" in d, d
def claves(o):   # el modo público: ni quién corrió, ni la máquina, ni trazas ni errores
    return (set(o) | {k for v in o.values() for k in claves(v)}) if isinstance(o, dict) else \
        {k for v in o for k in claves(v)} if isinstance(o, list) else set()
prohibidas = claves(d) & {"quien", "maquina", "latido", "traza", "error"}
assert not prohibidas, f"el tablero no está en modo público: {prohibidas}"' 
echo "/api/estado ok"
pedir "/api/reporte?entorno=$ENTORNO" | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert "disponible" in d, d
detalle = str(len(d["datos"]["meses"])) + " meses" if d["disponible"] else "no disponible: " + d["motivo"]
print("/api/reporte ok (" + detalle + ")")'
