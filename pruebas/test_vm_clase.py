"""clase-con-cf01-m25 (tarea 1.1): scripts/vm_clase.sh baja y prueba cf01_m25, el catálogo de la clase desde la v6.
Si el script volviera a nombrar `cf01` solo, la VM de la clase bajaría otro catálogo que el de `produccion`."""
import re
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "vm_clase.sh"


class TestVmClase(unittest.TestCase):
    def test_sintaxis(self):
        subprocess.run(["bash", "-n", str(SCRIPT)], check=True)

    def test_solo_cf01_m25(self):
        # la etiqueta (clase-cf01-m25-v6) y el nombre del cambio (clase-con-cf01-m25) no son catálogos
        texto = re.sub(r"clase-(con-)?cf01-m25(-v\d+)?", "", SCRIPT.read_text())
        catalogos = set(re.findall(r"cf01\w*", texto))
        self.assertEqual(catalogos, {"cf01_m25"})
        self.assertIn("catalogo bajar --catalogo cf01_m25", texto)
        self.assertIn("modelos/estrategias_cf01_m25.json", texto)

    def test_ejemplo_con_la_v6(self):
        texto = SCRIPT.read_text()
        self.assertIn("clase-cf01-m25-v6", texto)
        self.assertNotIn("clase-cf01-v5", texto)


if __name__ == "__main__":
    unittest.main()
