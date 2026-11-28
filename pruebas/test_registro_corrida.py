"""El ejecutor escribe en el registro (pipeline_competencia02/registro_corrida.py), en el Postgres local.

Corrida exitosa, etapa que falla (siguientes omitidas), árbol con cambios sin commitear, una sola etapa en curso vista
desde otra conexión a mitad de la corrida, y rechazo de un esquema con otra versión.
"""
import logging
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from pipeline_competencia02 import registro as R
from pipeline_competencia02.ejecutor import Contexto, Etapa, ejecutar
from pipeline_competencia02.registro_corrida import RegistroCorrida, estado_git
from pruebas.test_registro import base_local, hay_base_local

log = logging.getLogger("pipeline_competencia02.prueba_registro")


def filas(con, sql, *args):
    cur = con.cursor()
    cur.execute(sql, args)
    out = [list(r) for r in cur.fetchall()]
    cur.close()
    return out


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestRegistroCorrida(unittest.TestCase):
    def setUp(self):
        self.esquema = f"pruebas_rc{os.getpid()}"
        self.admin = base_local()
        R.migrar(self.admin, self.esquema)
        self.con = base_local()
        self.reg = RegistroCorrida.abrir(self.con, self.esquema, tipo="prueba", mes=202001, huella_catalogo="c" * 64)
        log.addHandler(self.reg)
        log.setLevel(logging.INFO)

    def tearDown(self):
        log.removeHandler(self.reg)
        self.con.close()
        self.admin.rollback()
        cur = self.admin.cursor()
        cur.execute(f"DROP SCHEMA IF EXISTS {self.esquema} CASCADE")
        self.admin.commit()
        self.admin.close()

    def leer(self, sql, *args):
        self.admin.rollback()
        return filas(self.admin, sql.replace("{e}", self.esquema), *args)

    def test_corrida_exitosa(self):
        def a(ctx):
            log.info("procesando a")
            return {"filas": 10}
        res = ejecutar([Etapa("a", a), Etapa("b", lambda ctx: None)], Contexto(), oyentes=[self.reg])
        self.reg.cerrar("completada", codigo=0)
        self.assertTrue(res.ok)
        corrida = self.leer("SELECT estado, codigo_salida, fin IS NOT NULL, huella_catalogo, version_python, "
                            "paquetes ? 'lightgbm' FROM {e}.corrida WHERE id = %s", self.reg.id)[0]
        self.assertEqual(corrida[:4], ["completada", 0, True, "c" * 64])
        self.assertTrue(corrida[4] and corrida[5])
        etapas = self.leer("SELECT orden, nombre, estado, filas, fin >= inicio FROM {e}.etapa "
                           "WHERE corrida_id = %s ORDER BY orden", self.reg.id)
        self.assertEqual(etapas, [[1, "a", "completada", 10, True], [2, "b", "completada", None, True]])
        self.assertEqual(self.leer("SELECT etapa, nivel, mensaje FROM {e}.evento WHERE corrida_id = %s", self.reg.id),
                         [["a", "info", "procesando a"]])

    def test_etapa_que_falla(self):
        def b(ctx):
            raise ValueError("archivo con clientes repetidos")
        res = ejecutar([Etapa("a", lambda ctx: None), Etapa("b", b), Etapa("c", lambda ctx: None)], Contexto(),
                       oyentes=[self.reg])
        self.reg.cerrar("fallida", codigo=2, motivo=res.fallida.error)
        etapas = self.leer("SELECT nombre, estado, error IS NOT NULL, traza IS NOT NULL FROM {e}.etapa "
                           "WHERE corrida_id = %s ORDER BY orden", self.reg.id)
        self.assertEqual(etapas, [["a", "completada", False, False], ["b", "fallida", True, True],
                                  ["c", "omitida", False, False]])
        self.assertEqual(self.leer("SELECT estado, codigo_salida FROM {e}.corrida WHERE id = %s", self.reg.id),
                         [["fallida", 2]])
        eventos = self.leer("SELECT etapa, nivel FROM {e}.evento WHERE corrida_id = %s", self.reg.id)
        self.assertIn(["b", "error"], eventos)

    def test_una_sola_etapa_en_curso_a_mitad(self):
        vistas = []

        def mirar(ctx):
            vistas.extend(self.leer("SELECT nombre FROM {e}.etapa WHERE corrida_id = %s AND estado = 'en_curso'",
                                    self.reg.id))
        ejecutar([Etapa("a", lambda ctx: None), Etapa("b", mirar), Etapa("c", lambda ctx: None)], Contexto(),
                 oyentes=[self.reg])
        self.assertEqual(vistas, [["b"]])

    def test_cambios_sin_commitear(self):
        with tempfile.TemporaryDirectory() as d:
            git = ["git", "-c", "user.name=p", "-c", "user.email=p@p", "-c", "commit.gpgsign=false"]
            subprocess.run(["git", "init", "-q", d], check=True)
            (Path(d) / "x.txt").write_text("1")
            subprocess.run([*git, "-C", d, "add", "x.txt"], check=True)
            subprocess.run([*git, "-C", d, "commit", "-q", "-m", "x"], check=True)
            commit, cambios = estado_git(Path(d))
            self.assertEqual(len(commit), 40)
            self.assertFalse(cambios)
            (Path(d) / "x.txt").write_text("2")
            reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="prueba", mes=202002, raiz_git=Path(d))
            self.assertEqual(self.leer("SELECT commit_git, cambios_sin_commit FROM {e}.corrida WHERE id = %s", reg.id),
                             [[commit, True]])
            reg.con.close()

    def test_rechazada_sin_fin_abierto(self):
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202003, estado="rechazada",
                                    motivo="mes completado")
        self.assertEqual(self.leer("SELECT estado, motivo, fin IS NOT NULL FROM {e}.corrida WHERE id = %s", reg.id),
                         [["rechazada", "mes completado", True]])
        reg.con.close()

    def test_conexion_con_transaccion_abierta(self):
        con = base_local()
        R.comprobar_version(con, self.esquema)   # abre una transacción, como hace mensual antes de abrir la corrida
        reg = RegistroCorrida.abrir(con, self.esquema, tipo="mensual", mes=202005)
        reg.cerrar("completada", codigo=0)
        con.close()
        self.assertEqual(self.leer("SELECT estado FROM {e}.corrida WHERE id = %s", reg.id), [["completada"]])

    def test_proceso_muerto_queda_interrumpida_y_se_reintenta(self):
        # una corrida en curso de esta máquina con un proceso que no existe (pid 1 con otra hora de creación)
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202006)
        cur = self.admin.cursor()
        cur.execute(f"UPDATE {self.esquema}.corrida SET pid = 1, proceso_creado = '2000-01-01' WHERE id = %s", (reg.id,))
        self.admin.commit()
        reg.con.close()
        nueva = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202006)
        self.assertEqual(self.leer("SELECT id, estado FROM {e}.corrida WHERE mes = 202006 ORDER BY id"),
                         [[reg.id, "interrumpida"], [nueva.id, "en_curso"]])
        nueva.con.close()

    def test_esquema_de_otra_version_se_rechaza(self):
        cur = self.admin.cursor()
        cur.execute(f"DELETE FROM {self.esquema}.migracion_aplicada")
        self.admin.commit()
        con = base_local()
        try:
            with self.assertRaises(R.VersionDistinta):
                RegistroCorrida.abrir(con, self.esquema, tipo="mensual", mes=202004)
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
