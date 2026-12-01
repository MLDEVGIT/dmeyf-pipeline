"""El ejecutor escribe en el registro (pipeline_competencia02/registro_corrida.py), en el Postgres local.

Corrida exitosa, etapa que falla (siguientes omitidas), árbol con cambios sin commitear, una sola etapa en curso vista
desde otra conexión a mitad de la corrida, y rechazo de un esquema con otra versión.
"""
import logging
import os
import subprocess
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from pipeline_competencia02 import registro as R
from pipeline_competencia02.ejecutor import Contexto, Etapa, ejecutar
import time

from pipeline_competencia02 import mensual
from pipeline_competencia02.registro_corrida import (CorridaEnCurso, CorridaReemplazada, RegistroCorrida,
                                                      cola_de_eventos, comprobar_carpeta_y_base, estado,
                                                      estado_git, huella, liberar, version_congelada)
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

    def test_control_calidad_de_una_vez(self):
        """agregados-por-lote, 3.1: las mismas idas y vueltas con 10 que con 152 variables, las filas como se pasaron, y
        todas o ninguna."""
        from pruebas.test_agregados_lote import contar_idas_y_vueltas

        def filas_de(prefijo, n):
            return [(self.reg.id, 202001, f"{prefijo}{i:03d}", i / 1000, None if i % 7 == 0 else i / 2000,
                     None if i == 0 else i / 100, "rota" if i % 50 == 1 else "sana") for i in range(n)]
        cuentas = []
        for prefijo, n in (("a", 10), ("b", 152)):
            with contar_idas_y_vueltas() as cuenta:
                self.reg.control_calidad(filas_de(prefijo, n))
            cuentas.append(cuenta["idas_y_vueltas"])
        self.assertEqual(cuentas[0], cuentas[1])
        self.assertLessEqual(cuentas[0], 3)
        guardadas = self.leer("SELECT corrida_id, mes, variable, prop_ceros, prop_faltantes, psi, decision "
                              "FROM {e}.control_calidad ORDER BY variable")
        self.assertEqual([tuple(f) for f in guardadas], filas_de("a", 10) + filas_de("b", 152))
        # una fila que choca con la clave (corrida_id, variable): no queda ninguna de las de esa llamada
        with self.assertRaises(Exception):
            self.reg.control_calidad(filas_de("c", 5) + filas_de("a", 1))
        self.assertEqual(self.leer("SELECT count(*) FROM {e}.control_calidad WHERE variable LIKE 'c%%'"), [[0]])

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

    def test_eventos_por_cola_con_su_etapa(self):
        log.removeHandler(self.reg)            # en la corrida real los eventos van por la cola, no directo
        otro = logging.getLogger("pipeline_competencia02.prueba_cola")
        otro.setLevel(logging.INFO)
        cerrar = cola_de_eventos(self.reg, otro)

        def bloques(ctx):
            for i in range(5):
                otro.info("inferencia: bloque %d", i + 1)
        ejecutar([Etapa("inferencia", bloques), Etapa("escritura", lambda ctx: otro.info("listo"))], Contexto(),
                 oyentes=[self.reg])
        cerrar()
        eventos = self.leer("SELECT etapa, mensaje FROM {e}.evento WHERE corrida_id = %s ORDER BY id", self.reg.id)
        self.assertEqual(eventos, [["inferencia", f"inferencia: bloque {i}"] for i in range(1, 6)] +
                         [["escritura", "listo"]])

    def test_dos_corridas_a_la_vez(self):
        a = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202007)
        con_b = base_local()
        with self.assertRaises(CorridaEnCurso):
            RegistroCorrida.abrir(con_b, self.esquema, tipo="mensual", mes=202007)
        RegistroCorrida.abrir(con_b, self.esquema, tipo="mensual", mes=202007, estado="rechazada",
                              motivo="ya hay una en curso")
        self.assertEqual(self.leer("SELECT estado FROM {e}.corrida WHERE mes = 202007 ORDER BY id"),
                         [["en_curso"], ["rechazada"]])
        a.con.close()
        con_b.close()

    def test_latido_sigue_durante_una_etapa_larga(self):
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202008)
        antes = self.leer("SELECT latido FROM {e}.corrida WHERE id = %s", reg.id)[0][0]
        reg.iniciar_latido(intervalo_s=0.2)
        time.sleep(1.0)                       # la "etapa larga" ocupa el hilo principal
        despues = self.leer("SELECT latido FROM {e}.corrida WHERE id = %s", reg.id)[0][0]
        reg.detener_latido()
        self.assertGreater((despues - antes).total_seconds(), 0.5)
        reg.con.close()

    def test_latido_sobrevive_a_un_corte_de_red(self):
        # 1-dic: una sola falla de red mataba el hilo del latido; ahora la anota y sigue latiendo
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202010)
        real, fallas = reg.con.cursor, [1]

        def cursor():
            if fallas:
                fallas.pop()
                raise ConnectionError("network error")
            return real()
        with mock.patch.object(reg.con, "cursor", side_effect=cursor), \
                self.assertLogs("pipeline_competencia02.registro_corrida", "WARNING"):
            antes = self.leer("SELECT latido FROM {e}.corrida WHERE id = %s", reg.id)[0][0]
            reg.iniciar_latido(intervalo_s=0.2)
            time.sleep(1.0)
            self.assertTrue(reg._hilo.is_alive())
            despues = self.leer("SELECT latido FROM {e}.corrida WHERE id = %s", reg.id)[0][0]
            reg.detener_latido()
        self.assertGreater((despues - antes).total_seconds(), 0.3)
        reg.con.close()

    def test_otra_maquina_sin_latido_queda_interrumpida(self):
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202009)
        cur = self.admin.cursor()
        cur.execute(f"UPDATE {self.esquema}.corrida SET maquina = 'otra-vm', latido = now() - interval '1 hour' "
                    f"WHERE id = %s", (reg.id,))
        self.admin.commit()
        reg.con.close()
        nueva = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202009)
        self.assertEqual(self.leer("SELECT estado, motivo FROM {e}.corrida WHERE id = %s", reg.id)[0][0],
                         "interrumpida")
        nueva.con.close()

    def test_corrida_reemplazada_no_publica(self):
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202010)
        reg.confirmar_vigente()                       # vigente: puede publicar
        cur = self.admin.cursor()
        cur.execute(f"UPDATE {self.esquema}.corrida SET estado = 'reemplazada', motivo = 'liberada' WHERE id = %s",
                    (reg.id,))
        self.admin.commit()
        with self.assertRaises(CorridaReemplazada):
            reg.confirmar_vigente()
        reg.cerrar("fallida", codigo=6)
        self.assertEqual(self.leer("SELECT estado, codigo_salida FROM {e}.corrida WHERE id = %s", reg.id),
                         [["reemplazada", 6]])
        reg.con.close()

    def test_publicacion_en_dos_pasos(self):
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202011)
        reg.publicando(202011, "s" * 64, "h" * 64, "d" * 64)
        self.assertEqual(reg.huellas_publicadas(202011),
                         {"corrida_id": reg.id, "estado": "publicando", "salida": "s" * 64, "historia": "h" * 64,
                          "decisiones": "d" * 64})
        reg.publicado()
        self.assertEqual(reg.huellas_publicadas(202011)["estado"], "publicado")
        self.assertIsNone(reg.huellas_publicadas(202012))
        reg.con.close()

    def test_reemplazada_no_anota_publicacion(self):
        reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202012)
        cur = self.admin.cursor()
        cur.execute(f"UPDATE {self.esquema}.corrida SET estado = 'interrumpida' WHERE id = %s", (reg.id,))
        self.admin.commit()
        with self.assertRaises(CorridaReemplazada):
            reg.publicando(202012, "s" * 64, "h" * 64, "d" * 64)
        self.assertEqual(self.leer("SELECT count(*) FROM {e}.publicacion WHERE mes = 202012"), [[0]])
        reg.con.close()

    def carpeta(self, d):
        d = Path(d)
        for sub in ("output", "historia", "diagnosticos/202001"):
            (d / sub).mkdir(parents=True)
        (d / "output" / "churn_202001.csv").write_text("s")
        (d / "historia" / "foto_mes=202001.parquet").write_text("h")
        (d / "diagnosticos" / "202001" / "decisiones_202001.csv").write_text("d")
        return d

    def test_carpeta_de_otro_entorno_se_rechaza(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = self.carpeta(d)
            motivo = comprobar_carpeta_y_base(self.con, raiz)         # la base no tiene nada publicado
            self.assertIn("no son del mismo entorno", motivo)
            self.assertIsNone(comprobar_carpeta_y_base(self.con, Path(d) / "vacia"))

    def test_archivo_publicado_alterado_se_rechaza(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = self.carpeta(d)
            reg = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202001)
            reg.publicando(202001, huella(raiz / "output" / "churn_202001.csv"),
                           huella(raiz / "historia" / "foto_mes=202001.parquet"),
                           huella(raiz / "diagnosticos" / "202001" / "decisiones_202001.csv"))
            self.assertIsNone(comprobar_carpeta_y_base(self.con, raiz))   # publicándose: el reintento reconcilia
            reg.publicado()
            self.assertIsNone(comprobar_carpeta_y_base(self.con, raiz))
            (raiz / "output" / "churn_202001.csv").write_text("alterado")
            self.assertIn("salida", comprobar_carpeta_y_base(self.con, raiz))
            reg.con.close()

    def test_corrida_colgada_se_libera_se_reintenta_y_no_publica(self):
        colgada = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202101)
        operador = base_local()
        self.addCleanup(operador.close)
        with self.assertRaises(ValueError):
            liberar(operador, self.esquema, 202101, " ")
        self.assertEqual(liberar(operador, self.esquema, 202101, "inferencia sin avanzar hace 20 min",
                                 quien="agustina"), [colgada.id])
        nueva = RegistroCorrida.abrir(base_local(), self.esquema, tipo="mensual", mes=202101)   # reintento
        with self.assertRaises(CorridaReemplazada):
            colgada.publicando(202101, "s" * 64, "h" * 64, "d" * 64)
        nueva.publicando(202101, "s" * 64, "h" * 64, "d" * 64)
        filas = {f["mes"]: f for f in estado(operador, self.esquema)}
        self.assertEqual((filas[202101]["corrida"], filas[202101]["estado"]), (nueva.id, "en_curso"))
        self.assertIn("liberada por agustina", self.leer("SELECT motivo FROM {e}.corrida WHERE id = %s",
                                                          colgada.id)[0][0])
        colgada.con.close()
        nueva.con.close()

    def test_produccion_solo_con_version_etiquetada_y_limpia(self):
        limpio, sucio = (lambda: ("a" * 40, False)), (lambda: ("a" * 40, True))
        con_tag, sin_tag = (lambda: "clase-2026-12-10"), (lambda: None)
        self.assertIsNone(version_congelada("ensayo", git=sucio, etiqueta=sin_tag))       # solo produccion
        self.assertIn("sin commitear", version_congelada("produccion", git=sucio, etiqueta=con_tag))
        self.assertIn("etiquetado", version_congelada("produccion", git=limpio, etiqueta=sin_tag))
        self.assertIsNone(version_congelada("produccion", git=limpio, etiqueta=con_tag))

    def test_codigos_de_salida(self):
        from pipeline_competencia02 import comun as C
        from pipeline_competencia02.registro import BaseInalcanzable
        self.assertEqual((C.EXIT_FALLA, C.EXIT_DUPLICADO, C.EXIT_BASE_INALCANZABLE, C.EXIT_REEMPLAZADA), (2, 4, 5, 6))
        self.assertTrue(mensual.es_de_la_base(BaseInalcanzable("x")))
        self.assertTrue(mensual.es_de_la_base(ConnectionError()))
        self.assertFalse(mensual.es_de_la_base(ValueError("clientes repetidos")))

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
