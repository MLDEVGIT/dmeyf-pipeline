"""Roles y permisos de la base (pipeline_competencia02/acceso.py), en el Postgres local (docker compose up -d).

Un integrante escribe en su pruebas_<usuario>, lee el entorno compartido y no puede escribir en él; la cuenta de la
VM (operador) migra y escribe el entorno compartido, y sus tablas quedan legibles para lector. Todo, dos veces.
Al migrar cualquier esquema (compartido o pruebas_<usuario>), el rol `tablero` queda con lectura de su lista cerrada
de tablas, sin otro paso: el tablero muestra todos.
"""
import os
import unittest
from unittest import mock

from pipeline_competencia02 import acceso as A
from pipeline_competencia02 import registro as R
from pruebas.test_registro import URL, base_local, hay_base_local

COMPARTIDO = "tacc_produccion"
INTEGRANTE, VM, TABLERO, CLAVE = "t_integrante", "t_vm", "t_tablero", "t_clave"


def conectar_como(usuario: str):
    url = URL.replace("://dmeyf:dmeyf@", f"://{usuario}:{CLAVE}@")
    with mock.patch.dict(os.environ, {"DMEYF_PG_URL": url}):
        return R.conectar(intentos=1)


def sin_permiso(con, sql: str) -> bool:
    cur = con.cursor()
    try:
        cur.execute(sql)
    except Exception as e:  # pg8000 informa el código SQLSTATE en el mensaje
        con.rollback()
        return "42501" in str(e)
    finally:
        cur.close()
    con.rollback()
    return False


def permisos_del_tablero(admin) -> set[tuple[str, str]]:
    cur = admin.cursor()
    cur.execute("SELECT privilege_type, table_name FROM information_schema.role_table_grants "
                "WHERE grantee = 'tablero' AND table_schema = %s", (COMPARTIDO,))
    out = {tuple(x) for x in cur.fetchall()}
    cur.close()
    admin.commit()
    return out


@unittest.skipIf(not hay_base_local(), "sin Postgres local (docker compose up -d)")
class TestAcceso(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admin = base_local()
        cls._limpiar()
        cur = cls.admin.cursor()
        for u in (INTEGRANTE, VM, TABLERO):
            cur.execute(f"CREATE ROLE {u} LOGIN PASSWORD '{CLAVE}'")
        cls.admin.commit()
        for _ in range(2):  # idempotente
            A.preparar_roles(cls.admin)
            A.preparar_entorno(cls.admin, COMPARTIDO)
            cls.esquema = A.dar_acceso_integrante(cls.admin, INTEGRANTE, "tacc")
            A.dar_acceso_vm(cls.admin, VM)
        cur.execute(f"GRANT tablero TO {TABLERO}")   # lo que hace `acceso tablero`, una vez
        cls.admin.commit()
        vm = conectar_como(VM)
        R.migrar(vm, COMPARTIDO)
        cls.permisos_1 = permisos_del_tablero(cls.admin)
        cls.aplicadas_1 = R.aplicadas(vm, COMPARTIDO)
        R.migrar(vm, COMPARTIDO)   # nada que aplicar: solo repasa los permisos
        vm.close()
        integrante = conectar_como(INTEGRANTE)
        R.migrar(integrante, "pruebas_tacc")
        integrante.close()

    @classmethod
    def tearDownClass(cls):
        cls._limpiar()
        cls.admin.close()

    @classmethod
    def _limpiar(cls):
        cur = cls.admin.cursor()
        for e in (COMPARTIDO, "pruebas_tacc"):
            cur.execute(f"DROP SCHEMA IF EXISTS {e} CASCADE")
        for u in (INTEGRANTE, VM, TABLERO):
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (u,))
            if cur.fetchone():
                cur.execute(f"DROP OWNED BY {u}")
                cur.execute(f"DROP ROLE {u}")
        cls.admin.commit()
        cur.close()

    def test_tablas_del_compartido_son_de_operador(self):
        cur = self.admin.cursor()
        cur.execute("SELECT DISTINCT tableowner FROM pg_tables WHERE schemaname = %s", (COMPARTIDO,))
        self.assertEqual([r[0] for r in cur.fetchall()], ["operador"])
        cur.close()

    def test_integrante_escribe_en_su_esquema(self):
        con = conectar_como(INTEGRANTE)
        try:
            self.assertEqual(self.esquema, "pruebas_tacc")
            R.migrar(con, self.esquema)
            self.assertEqual(R.comprobar_version(con, self.esquema), [n for n, _ in R.migraciones()])
        finally:
            con.close()

    def test_integrante_lee_el_compartido_y_no_escribe(self):
        con = conectar_como(INTEGRANTE)
        try:
            cur = con.cursor()
            cur.execute(f"SELECT count(*) FROM {COMPARTIDO}.corrida")
            self.assertEqual(cur.fetchone()[0], 0)
            con.rollback()
            self.assertTrue(sin_permiso(con, f"INSERT INTO {COMPARTIDO}.corrida DEFAULT VALUES"))
            self.assertTrue(sin_permiso(con, f"CREATE TABLE {COMPARTIDO}.x (a int)"))
            self.assertTrue(sin_permiso(con, "SET ROLE operador"))
        finally:
            con.close()

    def test_migrar_da_lectura_al_tablero_solo_de_su_lista(self):
        con = conectar_como(TABLERO)
        try:
            cur = con.cursor()
            for t in R.TABLAS_TABLERO:
                cur.execute(f"SELECT count(*) FROM {COMPARTIDO}.{t}")
                cur.fetchone()
            con.rollback()
            for t in ("control_calidad", "envios", "h_estrategia_mes", "migracion_aplicada"):
                self.assertTrue(sin_permiso(con, f"SELECT 1 FROM {COMPARTIDO}.{t}"), t)
            self.assertTrue(sin_permiso(con, "SELECT 1 FROM pruebas_tacc.envios"))   # tampoco en el de un integrante
            cur = con.cursor()   # y el tablero descubre los entornos por permiso: los dos, también el del integrante
            cur.execute("SELECT table_schema FROM information_schema.tables WHERE table_name = 'corrida' "
                        "AND table_schema IN (%s, 'pruebas_tacc') ORDER BY 1", (COMPARTIDO,))
            self.assertEqual([r[0] for r in cur.fetchall()], ["pruebas_tacc", COMPARTIDO])
        finally:
            con.close()

    def test_migrar_dos_veces_no_cambia_nada(self):
        vm = conectar_como(VM)
        try:
            self.assertEqual(R.aplicadas(vm, COMPARTIDO), self.aplicadas_1)
        finally:
            vm.close()
        self.assertEqual(permisos_del_tablero(self.admin), self.permisos_1)
        self.assertEqual({t for _, t in self.permisos_1}, set(R.TABLAS_TABLERO))

    def test_sin_el_rol_no_falla(self):
        vm = conectar_como(VM)
        try:
            cur = vm.cursor()
            self.assertEqual(R.dar_lectura_tablero(cur, COMPARTIDO, rol="t_rol_que_no_existe"), [])
            vm.rollback()
        finally:
            vm.close()

    def test_vm_no_lee_esquemas_de_integrantes(self):
        con = conectar_como(VM)
        try:
            self.assertTrue(sin_permiso(con, "CREATE TABLE pruebas_tacc.x (a int)"))
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
