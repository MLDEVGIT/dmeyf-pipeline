"""scripts/vm_clase.sh baja y prueba el catálogo de la clase: cf01_m25_t10_rj desde la v7 (todos-los-meses, tarea
10.1; hasta la v6, cf01_m25, cambio clase-con-cf01-m25). Si el script nombrara otro catálogo, la VM de la clase bajaría
otro que el de `produccion`."""
import re
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "vm_clase.sh"


class TestVmClase(unittest.TestCase):
    def test_sintaxis(self):
        subprocess.run(["bash", "-n", str(SCRIPT)], check=True)

    def test_el_catalogo_de_la_v7(self):
        # la etiqueta (clase-cf01-m25-v7) y el nombre del cambio (clase-con-cf01-m25) no son catálogos; la mención
        # histórica «hasta la v6, cf01_m25» del encabezado tampoco
        texto = re.sub(r"clase-(con-)?cf01-m25(-v\d+)?", "", SCRIPT.read_text())
        texto = texto.replace("hasta la v6, cf01_m25", "")
        catalogos = set(re.findall(r"cf01\w*", texto))
        self.assertEqual(catalogos, {"cf01_m25_t10_rj", "cf01_m25_t10"})
        self.assertIn("catalogo bajar --catalogo cf01_m25_t10_rj", texto)
        self.assertIn("--catalogo cf01_m25_t10_rj >/dev/null", texto)   # el paso 5, por nombre (el _rj no está en
        self.assertNotIn("estrategias_cf01_m25", texto)                 # la carpeta del bucket)

    def test_ejemplo_con_la_v7(self):
        texto = SCRIPT.read_text()
        self.assertIn("clase-cf01-m25-v7", texto)
        self.assertNotIn("clase-cf01-m25-v6", texto)
        self.assertNotIn("clase-cf01-v5", texto)


if __name__ == "__main__":
    unittest.main()
