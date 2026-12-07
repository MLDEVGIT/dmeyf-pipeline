"""Regla de mejora con pliegues (PLAN_PRUEBAS.md § 35), con datos sintéticos: los pliegues y sus candados, que las
variables de un mes no miran meses posteriores, la métrica de banda, el ruido nulo, la regla, la potencia, la variante
de la fábrica y el experimento completo con modelos chicos."""
import dataclasses
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb
import numpy as np

from entrenamiento import fabrica as F
from evaluacion import ganancia as G
from evaluacion import particiones as P
from evaluacion import pliegues as PL
from pruebas.test_fabrica import PARAMS, catalogo, datos


class TestPliegues(unittest.TestCase):
    def test_las_cinco_ventanas_del_protocolo(self):
        # PLAN_PRUEBAS § 47 (decisión del 7-dic): 201910 es el quinto pliegue, con seis meses de train
        self.assertEqual({d: PL.train_de(d) for d in PL.VALIDACION}, {
            201906: (201903, 201904), 201907: (201903, 201904, 201905),
            201908: (201903, 201904, 201905, 201906), 201909: (201903, 201904, 201905, 201906, 201907),
            201910: (201903, 201904, 201905, 201906, 201907, 201908)})
        self.assertEqual(PL.VALIDACION[:4], PL.CUATRO_PLIEGUES)   # las mediciones de antes del 7-dic, como se hicieron

    def test_todo_mes_de_train_cumple_t_mas_2(self):
        for d in PL.VALIDACION:
            self.assertTrue(all(P.mes_mas(t, 2) <= d for t in PL.train_de(d)))
            self.assertEqual(PL.comprobar_ventana(list(PL.train_de(d)), d), PL.train_de(d))

    def test_el_pliegue_de_201908_es_el_catalogo_de_la_clase(self):
        self.assertEqual(PL.train_de(201908), P.ENTRENAMIENTO)

    def test_noviembre_y_posteriores_rechazados(self):
        # hasta el 7-dic esta prueba exigía 201910 bloqueado; desde la decisión del 7-dic (PLAN_PRUEBAS § 47) es el
        # quinto pliegue, y lo que se rechaza es todo lo posterior
        for d in (201911, 201912, 202001):
            with self.assertRaisesRegex(PermissionError, "nada después de 201910"):
                PL.comprobar_ventana(PL.train_de(201909), d)
        self.assertEqual(PL.comprobar_ventana(list(range(201903, 201909)), 201910), PL.train_de(201910))
        with self.assertRaisesRegex(PermissionError, "201909"):   # un train con 201909 no valida 201910
            PL.comprobar_ventana(list(range(201903, 201910)), 201910)
        self.assertEqual(PL.VALIDACION[-1], 201910)

    def test_train_con_un_mes_de_mas_o_de_menos(self):
        with self.assertRaisesRegex(PermissionError, "201907"):   # julio no puede entrenar para agosto
            PL.comprobar_ventana((201903, 201904, 201905, 201906, 201907), 201908)
        with self.assertRaises(PermissionError):
            PL.comprobar_ventana((201903, 201904, 201905), 201908)
        with self.assertRaises(PermissionError):                   # el modelo de la clase no vale para 201906
            PL.comprobar_ventana(P.ENTRENAMIENTO, 201906)

    def test_manifiesto_sin_meses(self):
        with self.assertRaisesRegex(PermissionError, "no dice"):
            PL.comprobar_ventana(None, 201908)


class TestParticionesConJulio(unittest.TestCase):
    def test_julio_y_octubre_permitidos_y_noviembre_en_adelante_no(self):
        # hasta el 7-dic 201910 estaba bloqueado acá; desde el § 47 se permite, desde su archivo aparte
        self.assertIn(201907, P.PERMITIDOS_DESARROLLO)
        self.assertIn(201910, P.PERMITIDOS_DESARROLLO)
        self.assertFalse(hasattr(P, "EVALUACION_FINAL"))
        con = duckdb.connect()
        for m in (201911, 201912):
            with self.assertRaises(PermissionError):
                P.leer_target(con, ["a.parquet", "b.parquet"], [201907, m])

    def test_el_catalogo_de_la_clase_no_cambia(self):
        from experimentos import tc01_target_2019 as TC1
        self.assertEqual(P.ENTRENAMIENTO, (201903, 201904, 201905, 201906))
        self.assertEqual(P.DESARROLLO, (201908, 201909))
        self.assertEqual(TC1.MESES, [201903, 201904, 201905, 201906, 201908, 201909])   # su archivo no cambia

    def test_rutas_target(self):
        r = mock.Mock(target_2019_v2=Path("/x/v2.parquet"), target_2019_jul=Path("/x/jul.parquet"),
                      target_2019_oct=Path("/x/oct.parquet"))
        self.assertEqual(P.rutas_target(r, [201903, 201906]), ["/x/v2.parquet"])
        self.assertEqual(P.rutas_target(r, [201906, 201907]), ["/x/v2.parquet", "/x/jul.parquet"])
        self.assertEqual(P.rutas_target(r, [201908, 201910]), ["/x/v2.parquet", "/x/oct.parquet"])
        self.assertEqual(P.rutas_target(r, range(201903, 201911)),
                         ["/x/v2.parquet", "/x/jul.parquet", "/x/oct.parquet"])

    def test_leer_target_de_dos_archivos(self):
        with tempfile.TemporaryDirectory() as d:
            con = duckdb.connect()
            for nombre, mes in (("v2", 201906), ("jul", 201907)):
                con.execute(f"COPY (SELECT 1 AS numero_de_cliente, {mes} AS foto_mes, 'CONTINUA' AS clase_ternaria) "
                            f"TO '{d}/{nombre}.parquet' (FORMAT parquet)")
            filas = P.leer_target(con, [f"{d}/v2.parquet", f"{d}/jul.parquet"], [201906, 201907]).fetchall()
            self.assertEqual(sorted(f[1] for f in filas), [201906, 201907])
            self.assertEqual(len(P.leer_target(con, f"{d}/v2.parquet", [201906]).fetchall()), 1)

    def test_meses_baja3_de(self):
        self.assertEqual(P.meses_baja3_de((201903, 201904)), (201903,))
        self.assertEqual(P.meses_baja3_de((201903, 201904, 201905)), (201903, 201904))
        self.assertEqual(P.meses_baja3_de(P.ENTRENAMIENTO), P.MESES_BAJA3)
        self.assertEqual(P.meses_baja3_de(PL.train_de(201909)), P.MESES_BAJA3)   # 201906 no tiene etiqueta (tc03)
        for d in PL.VALIDACION:   # ninguna etiqueta BAJA+3 pasa del mes de validación
            self.assertTrue(all(P.mes_mas(m, 3) <= d for m in P.meses_baja3_de(PL.train_de(d))))


class TestVariablesSinMesesPosteriores(unittest.TestCase):
    """Las variables de un mes son las mismas con la historia cortada en ese mes y con meses posteriores agregados
    (uno con una variable rota), con tratamiento «último valor», limpieza y relleno."""
    LIM = {"cierre_trimestre": ["v"], "cambio_definicion": {"d": 201905}}
    REL = {"metodo": "ultimo_valor_mediana", "variables": ["v", "d", "y", "z"], "reemplazo": {"z": 7.0}}

    def vista(self, historia, meses):
        con = duckdb.connect()
        rotas = F.vista_features(con, meses, "ultimo_valor", historia=historia, limpieza=self.LIM, relleno=self.REL)
        return rotas, {m: con.execute(f"SELECT * FROM f WHERE foto_mes = {m} ORDER BY numero_de_cliente").fetchall()
                       for m in meses}

    def test_agregar_meses_posteriores_no_cambia_el_mes(self):
        with tempfile.TemporaryDirectory() as d:
            historia = Path(d) / "h.parquet"
            # y: rota (toda cero) en 201906 y en 201908; z: faltante en uno de cada tres clientes y distinta cada mes
            duckdb.connect().execute(f"""COPY (
                SELECT r AS numero_de_cliente, m AS foto_mes,
                       (r % 9 + m % 100 + CASE WHEN m % 100 IN (3, 6, 9) THEN 100 ELSE 0 END)::DOUBLE AS v,
                       (r % 5 * (m % 100))::DOUBLE AS d,
                       CASE WHEN m IN (201906, 201908) THEN 0 ELSE r % 4 + 1 END::DOUBLE AS y,
                       CASE WHEN (r + m) % 3 = 0 THEN NULL ELSE (r % 11 + m % 100) END::DOUBLE AS z
                FROM range(300) t(r), (SELECT unnest(range(201901, 201910)) AS m)
                WHERE NOT (r % 7 = 0 AND m = 201905)) TO '{historia.as_posix()}' (FORMAT parquet)""")
            for mes in (201906, 201907):
                rotas_corta, corta = self.vista(historia, [mes])
                rotas_larga, larga = self.vista(historia, [mes, 201909])
                self.assertEqual(corta[mes], larga[mes])
                self.assertEqual(rotas_corta.get(mes), rotas_larga.get(mes))
                self.assertNotIn(201908, rotas_corta)
                self.assertEqual(rotas_larga[201908], ["y"])   # el mes posterior sí estaba roto
            self.assertEqual(rotas_corta[201906], ["y"])       # y el tratamiento se aplicó en el mes probado
            self.assertEqual(len(corta[mes]), 300)


def mes_sintetico(n=1000, semilla=0):
    rng = np.random.default_rng(semilla)
    return rng.random(n) < 0.03, np.arange(n) * 3 + 5


class TestGananciaBanda(unittest.TestCase):
    def test_promedio_de_la_curva_entre_los_dos_envios(self):
        b2, cli = mes_sintetico()
        score = np.random.default_rng(1).random(1000) + b2
        g = G.curva(score, b2, cli)
        self.assertEqual((G.envios(0.020, 1000), G.envios(0.035, 1000)), (20, 35))
        self.assertAlmostEqual(PL.ganancia_banda(score, b2, cli), float(np.mean(g[19:35])))   # 16 envíos: 20 … 35

    def test_a_mano(self):
        # 100 clientes; banda 10 %–30 %: envíos 10 … 30. Los 5 primeros son BAJA+2: G(k) = 5·1,1 M − 27.500·k
        b2 = np.arange(100) < 5
        m = PL.ganancia_banda(-np.arange(100.0), b2, np.arange(100), banda=(0.10, 0.30))
        self.assertAlmostEqual(m, 5 * G.PREMIO_BRUTO - G.COSTO_ENVIO * 20)   # k promedio = 20

    def test_empates_por_numero_de_cliente(self):
        b2 = np.array([False, True, False, False])
        a = PL.ganancia_banda(np.ones(4), b2, np.array([4, 1, 2, 3]), banda=(0.25, 0.25))   # primero el cliente 1
        b = PL.ganancia_banda(np.ones(4), b2, np.array([1, 4, 2, 3]), banda=(0.25, 0.25))
        self.assertEqual((a, b), (float(G.GANANCIA_NETA_ACIERTO), float(-G.COSTO_ENVIO)))


def referencia_sintetica(semillas=60, pliegues=PL.CUATRO_PLIEGUES, ruido=6.0):
    rng = np.random.default_rng(3)
    meta, P_ = {}, {}
    for i, d in enumerate(pliegues):
        b2, cli = mes_sintetico(2000, i)
        meta[d] = (b2, cli)
        P_[d] = b2 + rng.normal(scale=ruido, size=(semillas, 2000))
    return P_, meta


class TestRuidoNulo(unittest.TestCase):
    def test_reproducible_y_distinto_con_otra_semilla(self):
        P_, meta = referencia_sintetica()
        a, b = PL.ruido_nulo(P_, meta, sorteos=30), PL.ruido_nulo(P_, meta, sorteos=30)
        self.assertEqual(a, b)
        self.assertNotEqual(a["sigma_suma"], PL.ruido_nulo(P_, meta, sorteos=30, semilla=1)["sigma_suma"])
        self.assertEqual((a["semillas"], a["tam"], set(a["sigma"])), (60, 20, set(PL.CUATRO_PLIEGUES)))

    def test_menos_de_40_semillas_o_distintas_por_pliegue(self):
        P_, meta = referencia_sintetica(semillas=39)
        with self.assertRaises(ValueError):
            PL.ruido_nulo(P_, meta, sorteos=2)
        P_, meta = referencia_sintetica()
        P_[201906] = P_[201906][:50]
        with self.assertRaises(ValueError):
            PL.ruido_nulo(P_, meta, sorteos=2)

    def test_semillas_identicas_no_tienen_ruido(self):
        P_, meta = referencia_sintetica()
        P_ = {d: np.tile(p[:1], (60, 1)) for d, p in P_.items()}
        r = PL.ruido_nulo(P_, meta, sorteos=5)
        self.assertEqual(r["sigma_suma"], 0.0)
        for d in P_:
            self.assertAlmostEqual(r["referencia"][d], PL.ganancia_banda(P_[d][0], *meta[d]))

    def test_sigma_de_la_suma_con_pliegues_independientes(self):
        P_, meta = referencia_sintetica()
        r = PL.ruido_nulo(P_, meta, sorteos=300)
        esperado = np.sqrt(sum(s ** 2 for s in r["sigma"].values()))
        self.assertGreater(r["sigma_suma"], 0)
        self.assertLess(abs(r["sigma_suma"] / esperado - 1), 0.25)   # pliegues con ruido independiente
        # la referencia es la media de ensambles de 20: queda cerca del ensamble de 20 típico, no del de 60
        for d in P_:
            m20 = PL.ganancia_banda(P_[d][:20].mean(axis=0), *meta[d])
            self.assertLess(abs(r["referencia"][d] - m20), 4 * r["sigma"][d])


NULO = {"referencia": {d: 100.0 for d in PL.CUATRO_PLIEGUES}, "sigma": {d: 2.0 for d in PL.CUATRO_PLIEGUES}, "sigma_suma": 4.0}


def brazo(*dif):
    return {d: 100.0 + x for d, x in zip(PL.CUATRO_PLIEGUES, dif)}


class TestRegla(unittest.TestCase):
    def test_mejora(self):
        r = PL.regla(brazo(3, 3, 4, -1), NULO)   # suma 9 > 2·4; el peor pliegue −1 ≥ −4
        self.assertTrue(r["mejora"])
        self.assertEqual((r["suma"], r["intervalo"]), (9.0, [1.0, 17.0]))
        self.assertEqual(r["descriptivo"]["pliegues_a_favor"], 3)

    def test_suma_dentro_del_ruido(self):
        r = PL.regla(brazo(2, 2, 2, 2), NULO)   # suma 8, no supera 8: el límite no alcanza
        self.assertFalse(r["1_suma_mayor_que_k_sigma"])
        self.assertTrue(r["2_ningun_pliegue_pierde_mas_que_k_sigma"])
        self.assertFalse(r["mejora"])
        self.assertEqual(r["intervalo"], [0.0, 16.0])   # se informa igual

    def test_un_pliegue_veta(self):
        r = PL.regla(brazo(10, 10, 10, -5), NULO)   # suma 25, pero 201909 pierde 5 > 2·2
        self.assertTrue(r["1_suma_mayor_que_k_sigma"])
        self.assertEqual(r["pliegues_que_vetan"], [201909])
        self.assertFalse(r["mejora"])
        self.assertTrue(PL.regla(brazo(10, 10, 10, -4), NULO)["mejora"])   # justo en −2·σ no veta

    def test_pliegues_distintos(self):
        with self.assertRaises(ValueError):
            PL.regla({201908: 1.0, 201909: 1.0}, NULO)


class TestPotencia(unittest.TestCase):
    def test_un_medio_en_el_umbral_y_creciente(self):
        self.assertAlmostEqual(PL.potencia(2.0, 4.0), 0.5)   # 4·δ = 2·σ
        with self.assertRaises(ValueError):
            PL.potencia(5.0, 0.0)
        p = [PL.potencia(e, 4.0) for e in (0.0, 1.0, 2.0, 3.0, 5.0)]
        self.assertEqual(p, sorted(p))
        # sin efecto: P(Z > 2 / √(2/3)) = P(Z > 2,449) ≈ 0,7 %, el porcentaje del protocolo
        self.assertAlmostEqual(PL.potencia(0.0, 4.0), 0.0072, places=4)
        self.assertLess(9 * PL.potencia(0.0, 4.0), 0.065)   # nueve brazos: a lo sumo 6,4 %


def catalogo_con_baja3():
    cat = catalogo()
    cat["estrategias"] = cat["estrategias"][:2]
    cat["estrategias"][0].update(pesos_clase={"BAJA+3": 0.5}, baja3={
        "meses": [201903, 201904, 201905], "sha256": "s", "filas": {"201903": 5, "201904": 6, "201905": 7}})
    return cat


class TestFabricaEnOtraVentana(unittest.TestCase):
    def test_sin_opciones_el_catalogo_es_el_mismo(self):
        cat = catalogo()
        self.assertIs(F.solo_objetivo(cat, None), cat)
        self.assertEqual(F.con_semillas_extra(cat, 0), cat)
        self.assertIs(F.adaptar_a_meses(cat, list(P.ENTRENAMIENTO)), cat)

    def test_solo_objetivo(self):
        self.assertEqual([e["id"] for e in F.solo_objetivo(catalogo(), "binary")["estrategias"]], ["bin", "bin_corto"])
        with self.assertRaises(ValueError):
            F.solo_objetivo({"estrategias": []}, "binary")

    def test_semillas_extra_siguen_a_la_ultima_y_se_reanuda(self):
        cat = F.con_semillas_extra(F.solo_objetivo(catalogo(), "multiclass"), 2)
        self.assertEqual([(m["semilla"], m["archivo"]) for m in cat["estrategias"][0]["modelos"]],
                         [(1, "multi/semilla_1.txt"), (2, "multi/semilla_2.txt"),
                          (3, "multi/semilla_3.txt"), (4, "multi/semilla_4.txt")])
        with self.assertRaises(ValueError):
            F.con_semillas_extra(catalogo(), -1)
        X, clase, pred = datos()
        with tempfile.TemporaryDirectory() as d:
            base = F.entrenar(F.plan(F.solo_objetivo(catalogo(), "multiclass")), X, clase, pred, Path(d), 1)
            todos = F.entrenar(F.plan(cat), X, clase, pred, Path(d), 1)
            self.assertEqual([h["origen"] for h in todos], ["reanudado", "reanudado", "fabrica", "fabrica"])
            self.assertEqual([h["sha256"] for h in todos[:2]], [h["sha256"] for h in base])
            man = F.manifiesto(cat, todos, "cf01", meses=(201903, 201904))
        self.assertEqual(man["fabrica"]["meses"], [201903, 201904])
        self.assertEqual(len(man["estrategias"][0]["modelos"]), 4)

    def test_manifiesto_dice_los_meses_de_siempre(self):
        X, clase, pred = datos()
        cat = F.solo_objetivo(catalogo(), "multiclass")
        with tempfile.TemporaryDirectory() as d:
            man = F.manifiesto(cat, F.entrenar(F.plan(cat), X, clase, pred, Path(d), 1), "cf01")
        self.assertEqual(man["fabrica"]["meses"], list(P.ENTRENAMIENTO))

    def test_baja3_recortada_al_horizonte(self):
        cat = catalogo_con_baja3()
        b3 = F.adaptar_a_meses(cat, (201903, 201904))["estrategias"][0]["baja3"]
        self.assertEqual((b3["meses"], b3["filas"]), ([201903], {"201903": 5}))   # 201904 necesitaría 201907
        self.assertEqual(F.adaptar_a_meses(cat, PL.train_de(201909))["estrategias"][0]["baja3"]["meses"],
                         [201903, 201904, 201905])
        self.assertEqual(cat["estrategias"][0]["baja3"]["meses"], [201903, 201904, 201905])   # el original no cambia
        with self.assertRaisesRegex(ValueError, "ningún mes"):
            F.adaptar_a_meses(cat, (201903,))
        F.plan(F.adaptar_a_meses(cat, (201903, 201904)))   # el recortado pasa validar_baja3

    def test_relleno_aprendido_con_los_meses_de_la_ventana(self):
        cat = {**catalogo(), "tratamiento": "ultimo_valor", "limpieza": {"cierre_trimestre": ["v"]},
               "relleno": {"metodo": "ultimo_valor_mediana", "variables": ["a"], "reemplazo": {"a": 1.0}}}
        with mock.patch.object(F.K, "relleno_de_train", return_value={"metodo": "ultimo_valor_mediana",
                                                                      "variables": ["b"]}) as aprender:
            out = F.adaptar_a_meses(cat, (201903, 201904))
        aprender.assert_called_once_with("ultimo_valor_mediana", "ultimo_valor", {"cierre_trimestre": ["v"]},
                                         meses=(201903, 201904))
        self.assertEqual(out["relleno"]["variables"], ["b"])
        self.assertEqual(cat["relleno"]["variables"], ["a"])
        with mock.patch.object(F.K, "relleno_de_train") as aprender:   # sin relleno no se aprende nada
            F.adaptar_a_meses(catalogo(), (201903, 201904))
        aprender.assert_not_called()

    def test_una_variante_no_se_sube(self):
        for extra in (["--objetivo", "binary"], ["--semillas-extra", "40"], ["--meses", "201903", "201904"]):
            with self.assertRaises(SystemExit) as e, mock.patch("sys.stderr"):
                F.main(["--catalogo", "cf01", "--subir", *extra])
            self.assertEqual(e.exception.code, 2)   # error de argumentos: antes de leer ningún dato

    def test_una_carpeta_por_catalogo_y_ventana(self):
        archivos = ["bin/semilla_1.txt"]

        def marca(meses, catalogo="cf01", receta="r1"):
            return {"meses": list(meses), "catalogo": catalogo, "catalogo_sha256": receta}
        corta = marca([201903, 201904])
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            F.comprobar_carpeta(d, marca(P.ENTRENAMIENTO), archivos, variante=False)   # lo de siempre: sin marca
            self.assertFalse((d / F.MARCA_VENTANA).exists())
            F.comprobar_carpeta(d, corta, archivos, variante=True)                     # carpeta vacía: queda marcada
            self.assertEqual(json.loads((d / F.MARCA_VENTANA).read_text()), corta)
            F.comprobar_carpeta(d, corta, archivos, variante=True)                     # relanzar igual: reanuda
            for otra in (marca(P.ENTRENAMIENTO), marca([201903, 201904, 201905]),      # otra ventana,
                         marca([201903, 201904], catalogo="cf01_b305"),               # otro catálogo
                         marca([201903, 201904], receta="r2")):                       # o el catálogo cambió
                for variante in (True, False):
                    with self.assertRaisesRegex(F.MesNoPermitido, "una carpeta por"):
                        F.comprobar_carpeta(d, otra, archivos, variante=variante)
        with tempfile.TemporaryDirectory() as d:                       # modelos de 201903–201906 ya presentes
            d = Path(d)
            (d / "bin").mkdir()
            (d / "bin" / "semilla_1.txt").write_text("modelo")
            with self.assertRaisesRegex(F.MesNoPermitido, "otra carpeta"):
                F.comprobar_carpeta(d, corta, archivos, variante=True)
            self.assertFalse((d / F.MARCA_VENTANA).exists())
            # con la ventana publicada sí: son los modelos publicados que se copiaron (pliegue de 201908)
            F.comprobar_carpeta(d, marca(P.ENTRENAMIENTO), archivos, variante=True)
            self.assertTrue((d / F.MARCA_VENTANA).exists())


class TestCopiarPublicados(unittest.TestCase):
    """Del bucket a la carpeta del pliegue pasan solo los modelos propios del catálogo, comprobados."""
    def setUp(self):
        from pipeline_competencia02 import catalogo as K
        self.K = K
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        self.origen, self.destino = d / "bajada", d / "pliegue"
        for carpeta, nombres in (("bin_x", ("semilla_1.txt", "semilla_2.txt")), ("multi_x", ("semilla_1.txt",)),
                                 ("bin_otro", ("semilla_1.txt",))):
            (self.origen / carpeta).mkdir(parents=True)
            for n in nombres:
                (self.origen / carpeta / n).write_text(f"modelo {carpeta} {n}")
        (self.origen / "estrategias_x.json").write_text("{}")          # manifiestos viejos en la carpeta publicada
        (self.origen / "estrategias_otro.json").write_text("{}")

        def modelos(carpeta, nombres):
            return [{"semilla": i, "archivo": f"{carpeta}/{n}", "sha256": K.sha256(self.origen / carpeta / n)}
                    for i, n in enumerate(nombres)]
        self.cat = {"estrategias": [
            {"id": "b", "objetivo": "binary", "modelos": modelos("bin_x", ("semilla_1.txt", "semilla_2.txt"))},
            {"id": "m", "objetivo": "multiclass", "modelos": modelos("multi_x", ("semilla_1.txt",))}]}
        (d / "x.json").write_text(json.dumps(self.cat))
        parche = mock.patch.dict(K.CATALOGOS, {"x": {"archivo": d / "x.json"}})
        parche.start()
        self.addCleanup(parche.stop)

    def test_solo_los_modelos_propios_del_objetivo(self):
        copiados = self.K.copiar_publicados("x", self.origen, self.destino)
        self.assertEqual(copiados, ["bin_x/semilla_1.txt", "bin_x/semilla_2.txt"])
        en_destino = sorted(f.relative_to(self.destino).as_posix() for f in self.destino.rglob("*") if f.is_file())
        self.assertEqual(en_destino, copiados)   # ni manifiestos, ni el multiclase, ni modelos de otro catálogo

    def test_sha256_distinto_o_faltante_no_copia_nada(self):
        (self.origen / "bin_x" / "semilla_2.txt").write_text("otro modelo")
        with self.assertRaisesRegex(ValueError, "semilla_2"):
            self.K.copiar_publicados("x", self.origen, self.destino)
        self.assertFalse(self.destino.exists())
        (self.origen / "bin_x" / "semilla_2.txt").unlink()
        with self.assertRaisesRegex(ValueError, "semilla_2"):
            self.K.copiar_publicados("x", self.origen, self.destino)


class TestClaseDeJulioSinMezclar(unittest.TestCase):
    def archivos(self, d, v2_meses="201906", jul_filas="(1, 201907)"):
        con = duckdb.connect()
        con.execute(f"COPY (SELECT 1 AS numero_de_cliente, m AS foto_mes, 'CONTINUA' AS clase_ternaria "
                    f"FROM (SELECT unnest([{v2_meses}]) AS m)) TO '{d}/v2.parquet' (FORMAT parquet)")
        con.execute(f"COPY (SELECT c AS numero_de_cliente, m AS foto_mes, 'BAJA+2' AS clase_ternaria "
                    f"FROM (VALUES {jul_filas}) t(c, m)) TO '{d}/jul.parquet' (FORMAT parquet)")
        return con, [f"{d}/v2.parquet", f"{d}/jul.parquet"]

    def test_julio_sin_su_archivo(self):
        with tempfile.TemporaryDirectory() as d:
            con, rutas = self.archivos(d)
            for una in (rutas[0], [rutas[0]]):   # como lo pasan c02, e06 y tc03: solo el target versión 2
                with self.assertRaisesRegex(ValueError, "rutas_target"):
                    P.leer_target(con, una, [201906, 201907])
            self.assertEqual(len(P.leer_target(con, rutas[0], [201906]).fetchall()), 1)   # sin julio, como siempre

    def test_julio_tambien_en_el_target_version_2(self):
        with tempfile.TemporaryDirectory() as d:
            con, rutas = self.archivos(d, v2_meses="201906, 201907")
            with self.assertRaisesRegex(ValueError, "más de un archivo"):
                P.leer_target(con, rutas, [201906, 201907])

    def test_filas_repetidas(self):
        with tempfile.TemporaryDirectory() as d:
            con, rutas = self.archivos(d, jul_filas="(1, 201907), (1, 201907)")
            with self.assertRaisesRegex(ValueError, "repetidas"):
                P.leer_target(con, rutas, [201906, 201907])

    def test_los_experimentos_viejos_no_piden_julio(self):
        from experimentos import c02_tratamiento as C02
        from experimentos import tc03_target_b3 as TC3
        self.assertNotIn(P.MES_APARTE, C02.TRAIN + C02.DESARROLLO)
        self.assertNotIn(P.MES_APARTE, [P.mes_mas(m, k) for m in TC3.MESES for k in (0, 1)])


class TestCargaConJulio(unittest.TestCase):
    """La fábrica y la evaluación leen la clase de 201907 del archivo aparte, con una historia y dos targets
    sintéticos: julio es todo BAJA+2 y el resto CONTINUA, para ver de qué archivo sale cada fila."""
    PRED = ["v", "v_lag1", "v_delta2"]

    def rutas(self, d: Path):
        from pipeline_competencia02.config import RUTAS
        con = duckdb.connect()
        con.execute(f"COPY (SELECT r AS numero_de_cliente, m AS foto_mes, (r * (m % 100))::DOUBLE AS v "
                    f"FROM range(50) t(r), (SELECT unnest(range(201901, 201910)) AS m)) "
                    f"TO '{(d / 'h.parquet').as_posix()}' (FORMAT parquet)")
        for nombre, meses, clase in (("v2", "201903, 201904, 201905, 201906, 201908, 201909", "CONTINUA"),
                                     ("jul", "201907", "BAJA+2")):
            con.execute(f"COPY (SELECT r AS numero_de_cliente, m AS foto_mes, '{clase}' AS clase_ternaria "
                        f"FROM range(50) t(r), (SELECT unnest([{meses}]) AS m)) "
                        f"TO '{(d / (nombre + '.parquet')).as_posix()}' (FORMAT parquet)")
        return dataclasses.replace(RUTAS, historico_2019=d / "h.parquet", target_2019_v2=d / "v2.parquet",
                                   target_2019_jul=d / "jul.parquet")

    def test_train_del_pliegue_de_201909_y_validacion_de_201907(self):
        from experimentos import cf01_cortes as CF
        with tempfile.TemporaryDirectory() as d:
            rutas = self.rutas(Path(d))
            with mock.patch.object(F, "RUTAS", rutas), mock.patch.object(CF, "RUTAS", rutas):
                X, clase = F.cargar_entrenamiento(self.PRED, PL.train_de(201909), "ultimo_valor")
                self.assertEqual(X.shape, (250, 3))
                self.assertEqual(list(clase[:200]), [0] * 200)    # 201903–201906: del target versión 2
                self.assertEqual(list(clase[200:]), [2] * 50)     # 201907: del archivo de julio
                X4, _ = F.cargar_entrenamiento(self.PRED, P.ENTRENAMIENTO, "ultimo_valor")
                np.testing.assert_array_equal(X4, X[:200])        # julio no cambia las filas de los otros meses
                datos_, _ = CF.datos(self.PRED, "ultimo_valor", meses=(201907,))
                Xv, clase_v, _ = datos_[201907]
                self.assertEqual(set(clase_v.tolist()), {2})
                np.testing.assert_array_equal(Xv, X[200:])        # mismas variables por la fábrica y la evaluación
                # hasta el 7-dic acá se exigía octubre bloqueado; desde el § 47 es el quinto pliegue (TestClaseDeOctubre,
                # pruebas/test_todos_los_meses.py) y lo bloqueado por los dos caminos es noviembre
                with self.assertRaises(PermissionError):
                    CF.datos(self.PRED, "ultimo_valor", meses=(201911,))
                with self.assertRaises(PermissionError):
                    F.cargar_entrenamiento(self.PRED, (201909, 201911), "ultimo_valor")


class TestR01Completo(unittest.TestCase):
    """El experimento entero con modelos LightGBM chicos y un mes sintético por pliegue (sin el dataset). La
    referencia tiene 20 semillas propias (0–19) y 60 de pool (20–79); el brazo usa las 20 propias."""
    def setUp(self):
        from experimentos import r01_pliegues as R
        self.R = R
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        X, clase, pred = datos()
        self.X, self.clase, self.leido = X, clase, []
        # los modelos de esta prueba tienen las variables de `datos()`: esa es la lista «del catálogo» (el evaluador
        # exige que cada modelo tenga los nombres de catalogo.predictores de su manifiesto)
        lista = {"predictores": [[c, "DOUBLE"] for c in pred], "sha256_nombres": F.K.sha_lista(pred)}
        falso = mock.patch.object(F.K, "predictores", lambda cat=None: lista)
        falso.start()
        self.addCleanup(falso.stop)
        for d in PL.CUATRO_PLIEGUES:
            for nombre, n, rondas in (("ref", PL.TAM + PL.POOL, 5), ("brazo", PL.TAM, 6)):
                self.fabricar(d, nombre, range(n), rondas)

    def fabricar(self, d, nombre, semillas, rondas=6):
        X, clase, pred = datos()
        cat = {"tratamiento": "ultimo_valor", "target_version": 2, "estrategias": [
            {"id": f"bin_{nombre}", "objetivo": "binary", "num_class": None, "columna_score": None,
             "params": {**PARAMS, "feature_fraction": 0.5}, "rondas": rondas,   # la semilla cambia el modelo
             "modelos": [{"semilla": s, "archivo": f"bin_{nombre}/semilla_{s}.txt", "sha256": None}
                         for s in semillas]}]}
        carpeta = self.dir / str(d) / nombre
        hechos = F.entrenar(F.plan(cat), X, clase, pred, carpeta, 1)
        man = F.manifiesto(cat, hechos, "cf01", meses=PL.train_de(d))
        (carpeta / f"estrategias_{nombre}.json").write_text(json.dumps(man), encoding="utf-8")
        return man

    def datos_falsos(self, pred, tratamiento, limpieza=None, relleno=None, meses=None, bloques=(), escala=None,
                     inyectar=None):
        (d,) = meses   # un mes por vez: la historia se corta en el mes de validación
        self.assertIn(d, PL.CUATRO_PLIEGUES)
        self.leido.append(d)
        return {d: (self.X, self.clase, np.arange(len(self.clase)))}, {}

    def correr(self, *extra):
        rapido = mock.patch.object(PL.ruido_nulo, "__defaults__", (PL.TAM, 20, 1))   # 20 sorteos
        with mock.patch.object(self.R.CF, "datos", self.datos_falsos), mock.patch("builtins.print"), rapido:
            self.R.main(["--modelos", str(self.dir), "--referencia", "ref", "--hilos", "1", "--sin-controles",
                         "--salida", str(self.dir / "r01.json"), *extra])
        return json.loads((self.dir / "r01.json").read_text(encoding="utf-8"))

    def test_etapa_1_y_etapa_2(self):
        r1 = self.correr()
        r2 = self.correr("--brazos", "brazo")
        self.assertEqual(r1["brazos"], {})
        self.assertEqual(r1["nulo"]["sigma"], r2["nulo"]["sigma"])   # la etapa 2 repite el σ de la etapa 1
        self.assertEqual((r1["nulo"]["semillas"], r1["pliegues"]["201906"]["semillas_pool"]), (PL.POOL, PL.POOL))
        self.assertEqual(r1["pliegues"]["201906"]["train"], [201903, 201904])
        self.assertEqual(set(r1["potencia"]), {"5 M por mes", "10 M por mes"})
        self.assertIn("sha256", r1["entradas"]["target_2019_jul"])
        # fila 0: el vigente con sus 20 semillas, puntuado como un brazo contra el pool
        f0 = r1["vigente_como_brazo"]
        self.assertEqual(f0["catalogo"], "ref")
        self.assertEqual(f0["dentro_de_k_sigma"], abs(f0["suma"]) <= 2 * r1["nulo"]["sigma_suma"])
        self.assertNotIn("contra_vigente_mismas_semillas", f0)
        b = r2["brazos"]["brazo"]
        self.assertAlmostEqual(b["suma"], sum(b["diferencia"].values()))
        self.assertAlmostEqual(b["intervalo"][1] - b["intervalo"][0], 4 * r2["nulo"]["sigma_suma"])
        self.assertEqual(b["mejora"], b["1_suma_mayor_que_k_sigma"] and b["2_ningun_pliegue_pierde_mas_que_k_sigma"])
        for d in PL.CUATRO_PLIEGUES:
            self.assertAlmostEqual(b["diferencia"][str(d)], b["metrica"][str(d)] - r2["nulo"]["referencia"][str(d)])
        # lectura pareada, descriptiva: brazo − vigente con las mismas semillas
        par = b["contra_vigente_mismas_semillas"]
        self.assertTrue(par["mismas_semillas"])
        self.assertFalse(par["entra_en_la_regla"])
        self.assertAlmostEqual(par["suma"], b["suma"] - r2["vigente_como_brazo"]["suma"])
        self.assertTrue(b["elegible"])
        self.assertEqual(b["adoptable"], b["mejora"] and r2["vigente_como_brazo"]["dentro_de_k_sigma"])

    def test_brazo_declarado_no_elegible_no_es_adoptable_aunque_cumpla(self):
        declarado = {"pliegues_contaminados": [201906, 201907], "motivo": "prueba"}
        vigente = {d: 100.0 for d in PL.CUATRO_PLIEGUES}
        libre = self.R.lectura("brazo", brazo(3, 3, 4, -1), NULO, vigente, True)   # cumple la regla (TestRegla)
        self.assertEqual((libre["mejora"], libre["elegible"], libre["adoptable"]), (True, True, True))
        self.assertEqual(libre["contra_vigente_mismas_semillas"]["suma"], 9.0)
        with mock.patch.dict(self.R.NO_ELEGIBLES, {"brazo": declarado}):
            b = self.R.lectura("brazo", brazo(3, 3, 4, -1), NULO, vigente, True)
            en_el_json = self.correr("--brazos", "brazo")["brazos"]["brazo"]
        self.assertTrue(b["mejora"])                 # la regla se calcula igual
        self.assertEqual((b["elegible"], b["adoptable"], b["no_elegible"]), (False, False, declarado))
        self.assertEqual((en_el_json["elegible"], en_el_json["adoptable"]), (False, False))
        self.assertEqual(en_el_json["no_elegible"], declarado)

    def test_cf01_ld_esta_declarado(self):
        self.assertEqual(self.R.NO_ELEGIBLES["cf01_ld"]["pliegues_contaminados"], [201906, 201907])

    def test_semilla_de_un_brazo_en_el_pool(self):
        self.fabricar(201907, "brazo", [*range(19), 25])   # la 25 es del pool de la referencia
        with self.assertRaisesRegex(SystemExit, "pool"):
            self.correr("--brazos", "brazo")

    def test_referencia_sin_el_pool_completo(self):
        p = self.dir / "201906" / "ref" / "estrategias_ref.json"
        man = json.loads(p.read_text(encoding="utf-8"))
        man["estrategias"][0]["modelos"] = man["estrategias"][0]["modelos"][:60]
        p.write_text(json.dumps(man), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "pool"):
            self.correr()

    def test_modelo_cambiado_despues_de_fabricar(self):
        archivo = self.dir / "201908" / "brazo" / "bin_brazo" / "semilla_3.txt"
        otro = self.dir / "201908" / "brazo" / "bin_brazo" / "semilla_4.txt"
        archivo.write_text(otro.read_text())   # un modelo válido, pero no el que dice el manifiesto
        with self.assertRaisesRegex(SystemExit, "semilla_3"):
            self.correr("--brazos", "brazo")
        self.assertFalse((self.dir / "r01.json").exists())

    def cambiar_manifiesto(self, d, nombre, meses):
        p = self.dir / str(d) / nombre / f"estrategias_{nombre}.json"
        man = json.loads(p.read_text(encoding="utf-8"))
        if meses is None:
            del man["fabrica"]["meses"]
        else:
            man["fabrica"]["meses"] = meses
        p.write_text(json.dumps(man), encoding="utf-8")

    def test_modelo_de_otra_ventana_detiene_antes_de_leer_la_clase(self):
        self.cambiar_manifiesto(201906, "ref", [201903, 201904, 201905])   # el primer catálogo del primer pliegue
        with self.assertRaisesRegex(PermissionError, "201906"):
            self.correr("--brazos", "brazo")
        self.assertEqual(self.leido, [])   # no se leyó ni la clase ni las variables de ningún mes
        self.assertFalse((self.dir / "r01.json").exists())

    def test_brazo_de_otra_ventana(self):
        self.cambiar_manifiesto(201908, "brazo", [201903, 201904, 201905, 201906, 201907])
        with self.assertRaisesRegex(PermissionError, "201908"):
            self.correr("--brazos", "brazo")
        self.assertNotIn(201909, self.leido)   # se detuvo en 201908
        self.assertFalse((self.dir / "r01.json").exists())

    def test_manifiesto_sin_meses(self):
        self.cambiar_manifiesto(201906, "ref", None)
        with self.assertRaisesRegex(PermissionError, "no dice"):
            self.correr()
        self.assertEqual(self.leido, [])

    def test_brazo_con_otra_cantidad_de_semillas(self):
        p = self.dir / "201907" / "brazo" / "estrategias_brazo.json"
        man = json.loads(p.read_text(encoding="utf-8"))
        man["estrategias"][0]["modelos"] = man["estrategias"][0]["modelos"][:19]
        p.write_text(json.dumps(man), encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.correr("--brazos", "brazo")


class TestTC04(unittest.TestCase):
    def correr(self, d: Path, meses):
        from experimentos import tc04_target_201907 as TC
        from pipeline_competencia02.config import RUTAS
        # cliente 1: sigue; 2: falta en 201909 (BAJA+2); 3: falta en 201908 y 201909 (BAJA+1); 4: vuelve en 201909
        filas = [(1, 201907), (1, 201908), (1, 201909), (2, 201907), (2, 201908), (3, 201907), (4, 201907),
                 (4, 201909), (5, 201908)]
        valores = ", ".join(f"({c}, {m})" for c, m in filas if m in meses)
        duckdb.connect().execute(f"COPY (SELECT * FROM (VALUES {valores}) t(numero_de_cliente, foto_mes)) "
                                 f"TO '{(d / 'h.parquet').as_posix()}' (FORMAT parquet)")
        rutas = dataclasses.replace(RUTAS, historico_2019=d / "h.parquet", target_2019_jul=d / "jul.parquet")
        with mock.patch.object(TC, "RUTAS", rutas), mock.patch("builtins.print"):
            TC.main()
        return rutas

    def test_clases_a_mano_y_no_se_sobrescribe(self):
        with tempfile.TemporaryDirectory() as d:
            rutas = self.correr(Path(d), (201907, 201908, 201909))
            filas = duckdb.connect().execute(
                f"SELECT * FROM read_parquet('{rutas.target_2019_jul.as_posix()}') ORDER BY 1").fetchall()
            self.assertEqual(filas, [(1, 201907, "CONTINUA"), (2, 201907, "BAJA+2"), (3, 201907, "BAJA+1"),
                                     (4, 201907, "CONTINUA")])
            self.assertTrue(rutas.target_2019_jul.with_suffix(".json").exists())
            with self.assertRaisesRegex(SystemExit, "no se sobrescribe"):
                self.correr(Path(d), (201907, 201908, 201909))

    def test_sin_201909_no_hay_clase(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(SystemExit, "201909"):
                self.correr(Path(d), (201907, 201908))
            self.assertFalse((Path(d) / "jul.parquet").exists())


class TestSensibilidad(unittest.TestCase):
    """`experimentos/r01_sensibilidad.py` (descriptivo, posterior a la etapa 2): su promedio de banda es la métrica."""

    def test_la_banda_del_protocolo_es_la_metrica_de_la_regla(self):
        from experimentos import r01_sensibilidad as RS
        rng = np.random.default_rng(7)
        score, baja2, cli = rng.random(4000), rng.random(4000) < 0.01, np.arange(4000)
        g = G.curva(score, baja2, cli)
        self.assertEqual(RS.BANDAS["protocolo_2,0_3,5"], PL.BANDA)
        self.assertEqual(RS.media(g, *PL.BANDA), PL.ganancia_banda(score, baja2, cli))
        self.assertEqual(RS.media(g, 0.02, 0.02), float(g[G.envios(0.02, 4000) - 1]))   # una banda de un solo envío


if __name__ == "__main__":
    unittest.main()
