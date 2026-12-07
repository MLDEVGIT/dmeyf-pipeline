"""TC05 — clase de 201910 con la regla versión 2, para el quinto pliegue y el catálogo con toda la clase de 2019
(PLAN_PRUEBAS.md § 47, cambio todos-los-meses).

Hasta el 7-dic, 201910 estaba reservado para una evaluación final y no tenía clase escrita. Desde la decisión del 7-dic
es la validación del quinto pliegue (train 201903–201908) y un mes de train de cf01_m25_t10. Su clase va en un archivo
aparte (RUTAS.target_2019_oct), como la de 201907 (experimentos/tc04_target_201907): el target versión 2 versionado y su
sha256, escrito en los catálogos, no cambian.

La clase sale de la presencia de clientes en 201911 y 201912 (evaluacion/target.py), con las mismas comprobaciones que
TC04 (escribir_clase): SQL igual a numpy fila a fila, y las mismas claves que la historia en 201910 sin clase nula. Si
alguna falla no se publica nada. Salida (no se sobrescribe): RUTAS.target_2019_oct y un .json de procedencia al lado.

Uso: python -m experimentos.tc05_target_201910
"""
from __future__ import annotations

import sys

from evaluacion import particiones as P
from experimentos.tc04_target_201907 import escribir_clase
from pipeline_competencia02.config import RUTAS

MES = P.MES_OCTUBRE


def main() -> int:
    return escribir_clase(MES, RUTAS.target_2019_oct, RUTAS.historico_2019,
                          "TC05: clase de 201910 (regla versión 2), para el quinto pliegue", "PLAN_PRUEBAS.md § 47")


if __name__ == "__main__":
    sys.exit(main())
