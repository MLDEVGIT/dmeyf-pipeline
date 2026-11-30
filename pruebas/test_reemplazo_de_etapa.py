"""6.10: una etapa se reemplaza por otra de mentira sin modificar ninguna otra. Etapas reales (recepción, validación,
calidad) con un perfil de mentira en el medio, sobre una carpeta sintética, registradas en la base local."""
import os
import unittest

import psutil

from pipeline_competencia02 import incidentes as I
from pipeline_competencia02 import registro as R
from pipeline_competencia02.comun import Entorno
from pipeline_competencia02.ejecutor import Contexto, Etapa, ejecutar
from pipeline_competencia02.etapas import calidad, recepcion, validacion
from pipeline_competencia02.registro_corrida import RegistroCorrida
from pruebas.test_archivos_rechazados import BIEN, TestArchivosRechazados
from pruebas.test_registro import base_local, hay_base_local


class TestReemplazoDeEtapa(TestArchivosRechazados):
    def test_perfil_de_mentira(self):
        llamada = {}

        def perfil_de_mentira(ctx):   # mismo contrato que etapas/perfil.py: devuelve las columnas del mes
            llamada["filas"] = ctx.resultados["validacion"]["filas"]
            return {"columnas": ["a", "b"]}

        (self.raiz / "input" / "202003.csv").write_text(BIEN)
        etapas = [Etapa("recepcion", recepcion.correr), Etapa("validacion", validacion.correr),
                  Etapa("perfil", perfil_de_mentira), Etapa("calidad", calidad.correr)]   # mismo lugar y nombre
        ctx = Contexto(mes=202003, carpeta=self.raiz, datos={
            "env": Entorno(self.raiz), "rep": {"entrada": {"archivo": "input/202003.csv"}}, "pol": I.Politica(),
            "tiempos": {}, "proc": psutil.Process(), "entrada": self.raiz / "input" / "202003.csv",
            "trabajo": self.raiz / "tmp" / "t", "registro": None})
        (self.raiz / "tmp" / "t").mkdir(parents=True)
        oyentes, reg, esquema = [], None, f"pruebas_reemplazo{os.getpid()}"
        if hay_base_local():
            admin = base_local()
            R.migrar(admin, esquema)
            reg = RegistroCorrida.abrir(base_local(), esquema, tipo="prueba", mes=202003)
            oyentes.append(reg)
        try:
            res = ejecutar(etapas, ctx, oyentes=oyentes)
            self.assertTrue(res.ok, res.fallida)
            self.assertEqual(llamada["filas"], 3)                                  # recibió lo de validación
            self.assertIn("calidad", ctx.resultados)                               # y la calidad usó lo suyo
            self.assertEqual(ctx.resultados["calidad"]["filas"], 2)
            if reg is not None:
                cur = admin.cursor()
                cur.execute(f"SELECT nombre, estado FROM {esquema}.etapa WHERE corrida_id = %s ORDER BY orden",
                            (reg.id,))
                self.assertEqual([list(f) for f in cur.fetchall()],
                                 [["recepcion", "completada"], ["validacion", "completada"],
                                  ["perfil", "completada"], ["calidad", "completada"]])
        finally:
            if ctx.datos.get("con") is not None:
                ctx.datos["con"].close()
            if reg is not None:
                reg.con.close()
                cur = admin.cursor()
                cur.execute(f"DROP SCHEMA {esquema} CASCADE")
                admin.commit()
                admin.close()

    # los casos de archivos rechazados ya corren en su propio archivo
    test_cada_caso_se_rechaza_con_su_motivo_y_despues_pasa = None
    test_archivo_que_falta = None


if __name__ == "__main__":
    unittest.main()
