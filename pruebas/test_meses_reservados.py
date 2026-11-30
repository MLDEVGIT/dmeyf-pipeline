"""Candado de los meses reservados y medición eventual (pipeline_competencia02/meses_reservados.py), en el Postgres
local: una prueba por rechazo y una de que la medición no toca produccion."""
import unittest

from pipeline_competencia02 import meses_reservados as MR
from pipeline_competencia02 import registro as R
from pruebas.test_registro import base_local, hay_base_local

LIMPIO = lambda: ("a" * 40, False)       # noqa: E731
SUCIO = lambda: ("a" * 40, True)         # noqa: E731


class SinBase(unittest.TestCase):
    def test_meses_anteriores_pasan(self):
        self.assertIsNone(MR.comprobar([202001, 202006]))

    def test_202007_en_un_ensayo_se_rechaza(self):
        with self.assertRaises(MR.MesReservado):
            MR.comprobar([202006, 202007])

    def test_sin_motivo(self):
        with self.assertRaisesRegex(MR.MesReservado, "motivo"):
            MR.comprobar([202007], medicion=1, motivo=" ", git=LIMPIO)

    def test_cambios_sin_commitear(self):
        with self.assertRaisesRegex(MR.MesReservado, "git"):
            MR.comprobar([202007], medicion=1, motivo="ver 202007", git=SUCIO)

    def test_tope(self):
        with self.assertRaisesRegex(MR.MesReservado, "tope"):
            MR.comprobar([202007], medicion=MR.TOPE_MEDICIONES + 1, motivo="x", git=LIMPIO)

    def test_entornos_de_medicion(self):
        self.assertTrue(MR.es_entorno_de_medicion("medicion_2"))
        for nombre in ("produccion", "ensayo", "medicion_", "medicion_0", None):
            self.assertFalse(MR.es_entorno_de_medicion(nombre))


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class ConBase(unittest.TestCase):
    def setUp(self):
        self.con = base_local()
        for e in ("medicion_1", "produccion_prueba_mr"):
            R.migrar(self.con, e)

    def tearDown(self):
        self.con.rollback()
        cur = self.con.cursor()
        for e in ("medicion_1", "produccion_prueba_mr"):
            cur.execute(f"DROP SCHEMA IF EXISTS {e} CASCADE")
        self.con.commit()
        self.con.close()

    def test_medicion_se_registra_una_sola_vez_y_no_toca_produccion(self):
        r = MR.comprobar([202007, 202008], medicion=1, motivo="efecto de 202006 en los lags", con=self.con, git=LIMPIO)
        self.assertEqual((r["esquema"], r["meses"]), ("medicion_1", [202007, 202008]))
        cur = self.con.cursor()
        cur.execute("SELECT mes FROM medicion_1.medicion_eventual ORDER BY mes")
        self.assertEqual([f[0] for f in cur.fetchall()], [202007, 202008])
        cur.execute("SELECT count(*) FROM produccion_prueba_mr.medicion_eventual")
        self.assertEqual(cur.fetchone()[0], 0)
        cur.execute("SELECT count(*) FROM produccion_prueba_mr.corrida")
        self.assertEqual(cur.fetchone()[0], 0)
        with self.assertRaisesRegex(MR.MesReservado, "ya se usó"):      # el tope cuenta: n no se repite
            MR.comprobar([202009], medicion=1, motivo="otra", con=self.con, git=LIMPIO)

    def test_entorno_que_no_existe(self):
        with self.assertRaisesRegex(MR.MesReservado, "no existe"):
            MR.comprobar([202007], medicion=2, motivo="x", con=self.con, git=LIMPIO)


if __name__ == "__main__":
    unittest.main()
