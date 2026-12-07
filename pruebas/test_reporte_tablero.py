"""Tablero de seguimiento: lógica (Node) y dibujo de las vistas (Chrome sin interfaz).

- Lógica (pipeline_competencia02/tablero/logica.js, con Node): filtros combinados, selección vacía, meses sin target,
  agregación sólo de métricas aditivas, valores pendientes que siguen pendientes al filtrar o agregar meses, estado
  en la URL y formato.
- Dibujo (si hay Chrome): cada vista se dibuja desde el estado de la URL, sin conexión.
python -m unittest discover -s pruebas -t . -v
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pipeline_competencia02 import reporte_html as H
from pruebas.test_reporte import escribir, estrategia

LOGICA = Path(H.TABLERO / "logica.js").resolve()
NODE = shutil.which("node")
CHROME = next((c for c in (shutil.which("chrome"), shutil.which("google-chrome"), shutil.which("chromium"),
                           r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome") if c and Path(c).exists()), None)
REC, ALT = "recomendacion_provisional", "alternativa"


def ejecucion(raiz: Path):
    """202001 con target completo, 202002 parcial, 202003 pendiente (con ceros registrados sólo en 202003)."""
    escribir(raiz / "entorno.json", {"nombre": "prueba", "catalogo": {"nombre": "ce02_b20m10", "sha256": "c" * 64},
                                     "esquema_crudo": [["numero_de_cliente", "BIGINT"], ["foto_mes", "BIGINT"], ["x", "BIGINT"]]})
    for mes, envios in ((202001, 24), (202002, 25), (202003, 26)):
        fal = {"celdas": 50, "columnas_con_faltantes": 1, "por_columna": {"x": 200}}
        if mes == 202003:
            fal["ceros"] = {"celdas": 400, "celdas_observadas": 800, "por_columna": {"x": 400}}
        rep = {"mes": mes, "estado_calidad": "sin_alertas", "validacion": {"clientes": 1000, "historia_meses": [201901]},
               "features": {"clientes_sin_historia": 10}, "faltantes": fal, "incidentes": [],
               "tiempos": {"validacion_s": 10, "features_s": 20, "inferencia_b_s": 100, "inferencia_m_s": 150},
               "memoria": {"pico_working_set_mb": 3000}, "coincidencia": {"jaccard": 0.7},
               "versiones": {"python": "3.12.0"} if mes == 202003 else None,
               "estrategias": [estrategia(REC, "b", envios), estrategia(ALT, "m", envios + 4)]}
        escribir(raiz / "diagnosticos" / str(mes) / "reporte.json", rep)
        escribir(raiz / "registro" / "meses" / f"{mes}.json", {"mes": mes, "estado": "completado", "intentos": [{}],
                                                                "total_desde_entrada_s": 300.0})
    curva = {"envios": [1, 24, 50], "ganancia": [1_072_500, 3_000_000, -500_000]}
    escribir(raiz / "registro" / "retrospectiva" / "202001.json", {
        "version": 2, "disponibilidad": {"estado": "completa", "falta": []},
        "clases": {"BAJA+2": 9, "BAJA+1": 5, "CONTINUA": 986, "clientes": 1000, "definitivas": True},
        "estrategias": [{"rol": REC, "id": "b", "envios": 24, "baja2_enviados": 3, "ganancia": 2_640_000, "auc_baja2": 0.93,
                         "ganancia_maxima_ex_post": 3_000_000, "envios_ganancia_maxima_ex_post": 24, "curva": curva},
                        {"rol": ALT, "id": "m", "envios": 28, "baja2_enviados": 2, "ganancia": 1_430_000, "auc_baja2": 0.91,
                         "ganancia_maxima_ex_post": 3_000_000, "envios_ganancia_maxima_ex_post": 24, "curva": curva}]})
    escribir(raiz / "registro" / "retrospectiva" / "202002.json", {
        "disponibilidad": {"estado": "parcial", "falta": ["202004"]}, "provisional": {"ausentes_en_t1": 7},
        "estrategias": [{"rol": REC, "id": "b", "envios": 25, "provisional_ausentes_en_t1_enviados": 2}]})
    escribir(raiz / "registro" / "retrospectiva" / "202003.json", {"disponibilidad": {"estado": "pendiente", "falta": ["202004", "202005"]}})


ESCENARIOS_JS = r"""
const fs = require("fs"); const L = require(process.argv[2]);
const D = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const s = h => L.leerEstado(h, D);
const sel = h => L.seleccionar(D, s(h));
const ag = (h, rol) => L.agregarNegocio(sel(h), rol, D.importes);
const out = {
  todos: sel("").map(m => m.mes), vacio: sel("#m=ninguno").map(m => m.mes),
  combinado: { meses: sel("#m=202001,202003&t=pendiente&e=binario").map(m => m.mes), roles: L.rolesDe(s("#e=binario").e) },
  combinadoSinResultado: sel("#m=202001&t=pendiente").map(m => m.mes),
  agTodos: ag("", L.REC), agPendientes: ag("#t=pendiente", L.REC), agVacio: ag("#m=ninguno", L.REC),
  serieGanancia: L.serie(D.meses, L.REC, L.MET_NEGOCIO.ganancia, D.importes),
  serieAuc: L.serie(D.meses, L.REC, L.MET_NEGOCIO.auc, D.importes),
  serieEnvios: L.serie(D.meses, L.REC, L.MET_NEGOCIO.envios, D.importes),
  url: L.escribirEstado(s("#v=modelo&m=202001,202003&e=multiclase&t=parcial&c=202001")),
  urlVacia: L.escribirEstado(s("#m=ninguno")), invalido: s("#v=xx&m=209901&e=zz&t=qq&c=1"),
  fmt: [L.nd(-1234.56, 1), L.n0(1234567), L.mill(644077500), L.nd(null), L.mesTxt(202006)],
  ceros: D.meses.map(m => L.pctCeros(m, "x")), nulos: D.meses.map(m => L.pctNulos(m, "x")),
  op: L.resumenOperacion(D.meses, D.limites)
};
// agregar un mes nuevo (pendiente): los meses completos y pendientes conservan su estado; envíos suma, ganancia no
const D2 = JSON.parse(JSON.stringify(D)); const nuevo = JSON.parse(JSON.stringify(D.meses[2])); nuevo.mes = 202004;
D2.meses.push(nuevo);
out.agregado = L.agregarNegocio(L.seleccionar(D2, L.leerEstado("", D2)), L.REC, D2.importes);
out.agregadoSerie = L.serie(D2.meses, L.REC, L.MET_NEGOCIO.ganancia, D2.importes).map(p => [p.mes, p.valor, p.estado]);
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(NODE, "Node no está instalado")
class TestLogica(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ejecucion(raiz)
        cls.D = H.datos(raiz)
        f = raiz / "datos.json"
        f.write_text(json.dumps(cls.D), encoding="utf-8")
        js = raiz / "escenarios.js"
        js.write_text(ESCENARIOS_JS, encoding="utf-8")
        r = subprocess.run([NODE, str(js), str(LOGICA), str(f)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode:
            raise RuntimeError(r.stderr)
        cls.o = json.loads(r.stdout)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_seleccion_y_filtros_combinados(self):
        self.assertEqual(self.o["todos"], [202001, 202002, 202003])
        self.assertEqual(self.o["combinado"], {"meses": [202003], "roles": [REC]})
        self.assertEqual(self.o["combinadoSinResultado"], [])

    def test_seleccion_vacia(self):
        self.assertEqual(self.o["vacio"], [])
        a = self.o["agVacio"]
        self.assertEqual((a["envios"], a["ganancia"], a["baja2"], a["costo"]), (None, None, None, None))

    def test_solo_metricas_aditivas_y_solo_meses_con_target(self):
        a = self.o["agTodos"]
        self.assertEqual(a["envios"], 24 + 25 + 26)
        self.assertEqual(a["costo"], (24 + 25 + 26) * 27_500)
        self.assertEqual((a["ganancia"], a["baja2"], a["completos"]), (2_640_000, 3, [202001]))
        self.assertEqual(a["sinTarget"], [{"mes": 202002, "estado": "parcial"}, {"mes": 202003, "estado": "pendiente"}])

    def test_meses_sin_target_siguen_pendientes(self):
        a = self.o["agPendientes"]
        self.assertIsNone(a["ganancia"])  # pendiente, no 0
        self.assertEqual(a["envios"], 26)
        g = self.o["serieGanancia"]
        self.assertEqual([(p["valor"], p["estado"]) for p in g], [(2.64, "ok"), (None, "parcial"), (None, "pendiente")])
        self.assertEqual([p["valor"] for p in self.o["serieEnvios"]], [24, 25, 26])  # no requiere target

    def test_auc_por_mes_sin_promedio(self):
        self.assertEqual([p["valor"] for p in self.o["serieAuc"]], [0.93, None, None])

    def test_agregar_un_mes(self):
        a = self.o["agregado"]
        self.assertEqual((a["envios"], a["ganancia"]), (24 + 25 + 26 + 26, 2_640_000))
        self.assertEqual(self.o["agregadoSerie"][-2:], [[202003, None, "pendiente"], [202004, None, "pendiente"]])

    def test_estado_en_la_url(self):
        self.assertEqual(self.o["url"], "#v=modelo&m=202001,202003&e=multiclase&t=parcial&c=202001")
        self.assertEqual(self.o["urlVacia"], "#v=negocio&m=ninguno&e=ambas&t=todos")
        self.assertEqual(self.o["invalido"], {"v": "negocio", "meses": [], "e": "ambas", "t": "todos", "c": None,
                                             "entorno": None})

    def test_formato_y_no_disponibles(self):
        self.assertEqual(self.o["fmt"], ["−1.234,6", "1.234.567", "644,1 M", "—", "2020-06"])
        self.assertEqual(self.o["ceros"], [None, None, 50.0])  # ceros no registrados: no disponible
        self.assertEqual(self.o["nulos"], [20.0, 20.0, 20.0])
        self.assertEqual(self.o["op"]["intentos"], 3)


ESCENARIOS_EN_VIVO_JS = r"""
const L = require(process.argv[2]);
const avisos = [{mes: 202001, regla: "variable_rota"}, {mes: 202001, regla: "variable_rota"},
                {mes: 202002, regla: "variable_rota"}, {mes: 202002, regla: null}, {mes: null, regla: "x"}];
const corridas = [{id: 9, tipo: "mensual", mes: 202003, estado: "en_curso"}, {id: 8, tipo: "mensual", mes: 202002, estado: "completada"},
                  {id: 7, tipo: "mensual", mes: 202002, estado: "fallida"}, {id: 6, tipo: "reconstruir", mes: 202002, estado: "completada"}];
const h = (c) => c.repeat(64);
const imp = (huella, cat, est, vars) => vars.map((v, i) => ({catalogo_sha256: huella, catalogo: cat, estrategia: est,
  puesto: i + 1, variable: v, proporcion: 0.1, semillas: 5}));
const filas = [].concat(imp(h("a"), "viejo", "binario", ["x", "y"]), imp(h("b"), "nuevo", "binario", ["x", "z"]),
                        imp(h("b"), "nuevo", "multiclase", ["w"]));
const meses = [{mes: 202001, catalogo_sha12: h("a").slice(0, 12)}, {mes: 202002, catalogo_sha12: h("a").slice(0, 12)},
               {mes: 202003, catalogo_sha12: h("b").slice(0, 12)}, {mes: 202004, catalogo_sha12: null}];
console.log(JSON.stringify({
  porRegla: L.avisosPorReglaYMes(avisos),
  respaldo: [L.ultimoRespaldo([{mes: 202003, nombre: "respaldo", estado: "fallida"}, {mes: 202002, estado: "completada"}]),
             L.ultimoRespaldo([{mes: 202002, nombre: "respaldo_datos", estado: "completada"}]), L.ultimoRespaldo([])],
  intentos: [L.intentosDelMes(corridas, corridas[1]), L.intentosDelMes(corridas, corridas[0]), L.intentosDelMes(corridas, corridas[3])],
  enCurso: L.corridaEnCurso(corridas).id,
  catalogo: L.cambiosDeCatalogo(meses).map(x => [x.mes, x.cambio]),
  importancia: L.importanciaPorCatalogo(filas, meses).map(b => ({cat: b.catalogo, meses: b.meses,
    est: b.estrategias.map(e => [e.estrategia, e.filas.map(f => f.variable + (f.nueva ? "*" : ""))])})),
  inicial: [L.entornoInicial(["pruebas_x", "produccion", "ensayo"], undefined),
            L.entornoInicial(["pruebas_x", "produccion", "ensayo"], "ensayo"),
            L.entornoInicial(["pruebas_x", "produccion"], "borrado"),
            L.entornoInicial(["pruebas_x", "ensayo"], undefined)]
}));
"""


@unittest.skipUnless(NODE, "Node no está instalado")
class TestLogicaEnVivo(unittest.TestCase):
    """Las funciones de logica.js que usan lo que pasa en vivo (E, del registro)."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            js = Path(d) / "en_vivo.js"
            js.write_text(ESCENARIOS_EN_VIVO_JS, encoding="utf-8")
            r = subprocess.run([NODE, str(js), str(LOGICA)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode:
            raise RuntimeError(r.stderr)
        cls.o = json.loads(r.stdout)

    def test_cantidad_por_regla_y_mes(self):
        self.assertEqual(self.o["porRegla"], {"meses": [202001, 202002],
                                              "reglas": {"variable_rota": {"202001": 2, "202002": 1},
                                                         "(sin regla)": {"202002": 1}}})

    def test_estado_del_ultimo_respaldo(self):
        self.assertEqual(self.o["respaldo"], [{"mes": 202003, "nombre": "respaldo", "estado": "fallida", "fallo": True},
                                              {"mes": 202002, "nombre": "respaldo_datos", "estado": "completada",
                                               "fallo": False}, None])

    def test_intentos_de_un_mes(self):
        self.assertEqual(self.o["intentos"], [2, 1, 1])   # los de otro tipo (reconstruir) no cuentan
        self.assertEqual(self.o["enCurso"], 9)

    def test_cambio_de_catalogo(self):
        self.assertEqual(self.o["catalogo"], [[202001, False], [202002, False], [202003, True], [202004, False]])

    def test_entorno_inicial_produccion_salvo_el_de_la_url(self):
        # sin entorno en la URL o con uno que ya no existe: produccion; sin produccion: el de la corrida más reciente
        self.assertEqual(self.o["inicial"], ["produccion", "ensayo", "produccion", "pruebas_x"])

    def test_importancia_asignada_por_huella_y_marca_nueva(self):
        self.assertEqual(self.o["importancia"], [
            {"cat": "nuevo", "meses": [202003], "est": [["binario", ["x", "z*"]], ["multiclase", ["w"]]]},
            {"cat": "viejo", "meses": [202001, 202002], "est": [["binario", ["x", "y"]]]}])


@unittest.skipUnless(CHROME, "Chrome no está instalado")
class TestDibujo(unittest.TestCase):
    """Abre el archivo local (file://, sin red) con cada estado y lee el DOM ya dibujado."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ejecucion(raiz)
        cls.url = H.generar(raiz).resolve().as_uri()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def dom(self, h: str) -> str:
        with tempfile.TemporaryDirectory() as perfil:
            r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={perfil}",
                                "--virtual-time-budget=3000", "--dump-dom", self.url + h],
                               capture_output=True, text=True, encoding="utf-8", timeout=120)
        texto = r.stdout
        return texto[texto.index('<div id="app">'):texto.index('<script id="datos"')]

    def test_negocio(self):
        d = self.dom("#v=negocio")
        for t in ("Ganancia acumulada", "suma de 1 campaña", "2,6 M", "Confirmación para C02 pendiente", "Sin target completo",
                  'aria-selected="true">Negocio', "copia del ", "tablero en vivo", "Solo en el tablero en vivo"):
            self.assertIn(t, d)

    def test_copia_sin_pestañas_en_vivo(self):
        d = self.dom("#v=corridas")   # la copia no tiene Corridas ni Avisos: vuelve a Negocio
        self.assertIn('aria-selected="true">Negocio', d)
        self.assertNotIn(">Corridas</button>", d)
        self.assertNotIn(">Avisos</button>", d)

    def test_meses_sin_target(self):
        d = self.dom("#v=negocio&t=pendiente")
        self.assertIn('<b class="p">pendiente</b>', d)
        self.assertNotIn("suma de 1 campaña", d)

    def test_seleccion_vacia(self):
        self.assertIn("Ningún mes cumple los filtros", self.dom("#v=operacion&m=ninguno"))

    def test_modelo_con_filtro_de_estrategia(self):
        d = self.dom("#v=modelo&e=multiclase")
        self.assertIn("multiclase = P(BAJA+2)", d)
        self.assertNotIn("binario = P(BAJA+1", d)
        self.assertIn("Indicadores de deriva", d)

    def test_operacion(self):
        d = self.dom("#v=operacion")
        for t in ("límite 900 s", "dentro del límite", "Versiones", "3.12.0", "no disponible"):
            self.assertIn(t, d)
        self.assertNotIn("margen", d)


@unittest.skipUnless(CHROME, "Chrome no está instalado")
class TestDibujoCambioDeScore(TestDibujo):
    """peso-de-baja1, tarea 3.1: un mes con otro catálogo cuyo binario tiene pesos muestra el score del catálogo y el
    mes en que cambió."""
    PESO = "puntaje (BAJA+1 a peso 0.3)"

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ejecucion(raiz)
        p = raiz / "diagnosticos" / "202003" / "reporte.json"
        rep = json.loads(p.read_text(encoding="utf-8"))
        rep["estrategias"][0] = {**rep["estrategias"][0], "score_corto": cls.PESO, "score": "largo"}
        escribir(p, rep)
        cls.url = H.generar(raiz).resolve().as_uri()

    def test_banda_y_score_del_catalogo(self):
        d = self.dom("#v=negocio")
        self.assertIn("Cambió el significado del score", d)
        self.assertIn("202003 · binario: P(BAJA+1∪BAJA+2) → " + self.PESO, d)
        self.assertIn(self.PESO, d)

    test_negocio = test_copia_sin_pestañas_en_vivo = test_meses_sin_target = None
    test_seleccion_vacia = test_modelo_con_filtro_de_estrategia = test_operacion = None


@unittest.skipUnless(CHROME, "Chrome no está instalado")
class TestDibujoSaltoDeCierre(TestDibujo):
    """limpieza-de-datos-rotos, tarea 2.4: un mes de cierre con la limpieza del catálogo muestra el salto que llegó y
    el tratado en Modelo y datos."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ejecucion(raiz)
        p = raiz / "diagnosticos" / "202003" / "reporte.json"
        rep = json.loads(p.read_text(encoding="utf-8"))
        rep.setdefault("calidad", {})["salto_cierre"] = {
            "Visa_mpagado": {"media_llego": 30000.0, "media_tratada": 10000.0, "media_mes_anterior": 10500.0}}
        escribir(p, rep)
        cls.datos = H.datos(raiz)
        cls.url = H.generar(raiz).resolve().as_uri()

    def test_datos_del_mes(self):
        m = {x["mes"]: x for x in self.datos["meses"]}
        self.assertEqual(m[202003]["salto_cierre"]["Visa_mpagado"]["media_tratada"], 10000.0)
        self.assertIsNone(m[202001]["salto_cierre"])

    def test_tabla_en_modelo_y_datos(self):
        d = self.dom("#v=modelo")
        self.assertIn("Saltos de cierre de trimestre (1 meses)", d)
        self.assertIn("Visa_mpagado", d)

    test_negocio = test_copia_sin_pestañas_en_vivo = test_meses_sin_target = None
    test_seleccion_vacia = test_modelo_con_filtro_de_estrategia = test_operacion = None


# ------------------------------------------------------------------ graficos-de-calidad
def ejecucion_con_calidad(raiz: Path):
    """La ejecución de siempre con tres variables (x, y, z) y la etapa calidad: 202001 con PSI por variable (y sobre
    0,25), 202002 de una versión anterior (sin PSI, con y rota), 202003 con z en cambio de régimen y la historia de 2019
    (x rota en 201905). La importancia del catálogo, con variables del modelo (lags, deltas y dos sin columna)."""
    ejecucion(raiz)
    p = raiz / "entorno.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cfg["esquema_crudo"] += [["y", "BIGINT"], ["z", "BIGINT"]]
    escribir(p, cfg)
    cal = {202001: {"rotas": [], "cambio_de_regimen": [], "psi": {"x": 0.05, "y": 0.31, "z": 0.12}},
           202002: {"rotas": ["y"], "cambio_de_regimen": []},
           202003: {"rotas": ["z"], "cambio_de_regimen": ["z"], "psi": {"x": 0.02, "y": 0.40, "z": 0.26},
                    "meses_con_rotas_en_la_historia": {"201905": ["x"], "202002": ["y"]}}}
    for mes, c in cal.items():
        p = raiz / "diagnosticos" / str(mes) / "reporte.json"
        rep = json.loads(p.read_text(encoding="utf-8"))
        rep["calidad"] = {"tratamiento": "ninguno", "degradado": False, **c}
        rep["catalogo"] = {"sha256": "c" * 64}
        if mes == 202003:
            rep["faltantes"] = {"por_columna": {"x": 200, "y": 100}, "ceros": {"por_columna": {"x": 400, "z": 140}}}
            rep["incidentes"] = [{"regla": "cambio_tasa_nulos", "variables": ["y"]},
                                 {"regla": "constante_no_nula", "variables": ["x", "z"]}]
            rep["calidad_historia"] = {str(m): {"x": [0.5, 0.2], "y": [None, 1.0], "z": [0.1, 0.0]}
                                       for m in list(range(201901, 201913)) + [202001, 202002]}
        escribir(p, rep)
    imp = [("x_lag1", 0.3), ("y", 0.2), ("razon_a", 0.15), ("z_delta2", 0.12), ("x", 0.1), ("meses_presentes4", 0.05)]
    escribir(raiz / "diagnosticos" / f"importancia_{'c' * 12}.json",
             [{"catalogo_sha256": "c" * 64, "catalogo": "ce02_b20m10", "estrategia": e, "puesto": i + 1, "variable": v,
               "proporcion": x, "semillas": 2} for e in ("b", "m") for i, (v, x) in enumerate(imp if e == "b" else imp[::-1])])


class TestDatosDeCalidad(unittest.TestCase):
    """graficos-de-calidad, tarea 1.1: el PSI por variable de cada mes y la historia de 2019 en los datos del reporte;
    un reporte de una versión anterior da None (sin dato), no ceros."""

    def test_psi_por_variable_e_historia_de_2019(self):
        with tempfile.TemporaryDirectory() as tmp:
            ejecucion_con_calidad(Path(tmp))
            d = H.datos(Path(tmp))
        m = {x["mes"]: x for x in d["meses"]}
        self.assertEqual(m[202001]["psi_var"], {"x": 0.05, "y": 0.31, "z": 0.12})
        self.assertIsNone(m[202002]["psi_var"])
        h = d["historia_2019"]
        self.assertEqual([x["mes"] for x in h], list(range(201901, 201913)))   # 2020 no entra
        self.assertEqual(h[4], {"mes": 201905, "props": {"x": [0.5, 0.2], "y": [None, 1.0], "z": [0.1, 0.0]}, "rotas": ["x"]})
        self.assertEqual(h[0]["rotas"], [])

    def test_reporte_de_una_version_anterior(self):
        with tempfile.TemporaryDirectory() as tmp:
            ejecucion(Path(tmp))
            d = H.datos(Path(tmp))
        self.assertIsNone(d["historia_2019"])
        self.assertEqual([x["psi_var"] for x in d["meses"]], [None, None, None])

    def test_redondeo(self):
        self.assertEqual(H.psi_var({"psi": {"a": 0.123456}}), {"a": 0.1235})
        self.assertIsNone(H.psi_var({"rotas": []}))
        self.assertIsNone(H.historia_2019({"calidad": {}}))


ESCENARIOS_CALIDAD_JS = r"""
const fs = require("fs"); const L = require(process.argv[2]);
const D = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const V = JSON.parse(fs.readFileSync(process.argv[4], "utf8"));   // el mismo reporte de una versión anterior
const g = L.grilla(D, D.meses, 0.25);
const fila = v => g.filas.filter(f => f.variable === v)[0];
// cambio de catálogo entre meses: a en 202001, b en 202002
const h = c => c.repeat(64);
const C = { variables: ["x", "y", "z"], importancia: [
    { catalogo_sha256: h("a"), estrategia: "b", variable: "x_lag2", proporcion: 0.5 }, { catalogo_sha256: h("a"), estrategia: "b", variable: "y", proporcion: 0.3 },
    { catalogo_sha256: h("b"), estrategia: "b", variable: "z", proporcion: 0.6 }, { catalogo_sha256: h("b"), estrategia: "b", variable: "x", proporcion: 0.2 }],
  meses: [{ mes: 202001, catalogo_sha12: h("a").slice(0, 12), estr: { [L.REC]: { id: "b" } }, psi_var: { x: 0.1, y: 0.2, z: 0.3 } },
          { mes: 202002, catalogo_sha12: h("b").slice(0, 12), estr: { [L.REC]: { id: "b" } }, psi_var: { x: 0.4, y: 0.5, z: 0.6 } }] };
console.log(JSON.stringify({
  columnas: g.columnas.map(c => c.mes), orden: g.filas.map(f => f.variable), sinDato: g.sinDato,
  estados: Object.fromEntries(["x", "y", "z"].map(v => [v, fila(v).celdas.map(c => c.letra || "-").join(" ")])),
  senales: g.filas.map(f => f.senales),
  textos: [fila("x").celdas[4].texto, fila("y").celdas[12].texto, fila("x").celdas[13].texto],
  viejo: L.grilla(V, V.meses, 0.25).sinDato,
  dataset: L.datasetEntero(D, D.meses).map(r => [r.mes, r.faltantes, r.ceros]),
  tabla: L.datasetEntero(D, D.meses).filter(r => r.tabla).map(r => r.tabla),
  datasetViejo: L.datasetEntero(V, V.meses).map(r => r.mes),
  porMes: L.senalesPorMes(D.meses, 0.25),
  top: [L.topPsi(D.meses[2], 2), L.topPsi(D.meses[1], 2)],
  columnaDe: ["x_lag1", "x_delta2", "razon_a", "meses_presentes4", "z"].map(v => L.columnaDe(v, D.variables)),
  importantes: L.importantesDelMes(D, D.meses[2], 2),
  deriva: L.derivaImportantes(D, D.meses, 2),
  cambio: L.derivaImportantes(C, C.meses, 1)
}));
"""


@unittest.skipUnless(NODE, "Node no está instalado")
class TestLogicaDeCalidad(unittest.TestCase):
    """graficos-de-calidad, tareas 2.1 a 2.3: grilla, dataset entero, señales por mes, PSI de un mes y deriva de las
    importantes, con cifras calculadas a mano."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            ejecucion_con_calidad(raiz / "nueva")
            ejecucion(raiz / "vieja")
            (raiz / "d.json").write_text(json.dumps(H.datos(raiz / "nueva")), encoding="utf-8")
            (raiz / "v.json").write_text(json.dumps(H.datos(raiz / "vieja")), encoding="utf-8")
            (raiz / "e.js").write_text(ESCENARIOS_CALIDAD_JS, encoding="utf-8")
            r = subprocess.run([NODE, str(raiz / "e.js"), str(LOGICA), str(raiz / "d.json"), str(raiz / "v.json")],
                               capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode:
            raise RuntimeError(r.stderr)
        cls.o = json.loads(r.stdout)

    def test_grilla_cinco_estados_y_mes_sin_psi(self):
        self.assertEqual(self.o["columnas"], list(range(201901, 201913)) + [202001, 202002, 202003])
        # 12 meses de 2019, 202001, 202002 (sin PSI: sin dato salvo la rota), 202003
        self.assertEqual(self.o["estados"], {
            "x": "- - - - R - - - - - - - - · -",
            "y": "- - - - - - - - - - - - P R P",
            "z": "- - - - - - - - - - - - - · CR"})
        self.assertEqual(self.o["sinDato"], [202002])

    def test_orden_con_senal_primero(self):
        self.assertEqual(self.o["orden"], ["y", "x", "z"])   # y con 3 señales; x y z con 1, por nombre
        self.assertEqual(self.o["senales"], [3, 1, 1])

    def test_texto_de_cada_celda(self):
        self.assertEqual(self.o["textos"], [
            "2019-05 · x: ceros 50,0 % · faltantes 20,0 % · PSI — (referencia) · rota",
            "2020-01 · y: ceros — · faltantes 0,0 % · PSI 0,31 · PSI alto",
            "2020-02 · x: ceros — · faltantes 20,0 % · PSI — · sin dato"])

    def test_reporte_de_una_version_anterior_sin_dato(self):
        self.assertEqual(self.o["viejo"], list(range(201901, 201913)) + [202001, 202002, 202003])
        self.assertEqual(self.o["datasetViejo"], [202001, 202002, 202003])   # sin historia, sin 2019

    def test_dataset_entero(self):
        d = {m: (f, c) for m, f, c in self.o["dataset"]}
        # 2019: faltantes (0,2 + 1 + 0) / 3; en 0, (0,5 × 0,8 + 0,1 × 1) / (0,8 + 1) (y no tiene observados)
        self.assertAlmostEqual(d[201901][0], 40.0)
        self.assertAlmostEqual(d[201901][1], 100 * 0.5 / 1.8)
        # 202001: 200 nulos de 1.000 × 3 celdas; ceros no registrados
        self.assertAlmostEqual(d[202001][0], 100 * 200 / 3000)
        self.assertIsNone(d[202001][1])
        # 202003: 300 nulos de 3.000; 540 ceros de 2.700 observadas
        self.assertEqual(d[202003], (10, 20))
        self.assertEqual(self.o["tabla"][2], {"celdas_faltantes": 300, "columnas_con_faltantes": 2, "observados_en_cero": 0,
                                               "columna_100_nula": 0, "constante_no_nula": 2, "cambio_tasa_nulos": 1})

    def test_senales_por_mes(self):
        self.assertEqual(self.o["porMes"], [{"mes": 202001, "rotas": 0, "psi": 1, "nulos": 0},
                                            {"mes": 202002, "rotas": 1, "psi": None, "nulos": 0},
                                            {"mes": 202003, "rotas": 1, "psi": 2, "nulos": 1}])

    def test_top_psi(self):
        self.assertEqual(self.o["top"], [[{"variable": "y", "psi": 0.4}, {"variable": "z", "psi": 0.26}], None])

    def test_importantes_llevadas_a_su_columna(self):
        self.assertEqual(self.o["columnaDe"], ["x", "x", None, None, "z"])
        i = self.o["importantes"]
        self.assertEqual((i["columnas"], i["sinColumna"]), (["x", "y"], 2))   # x = 0,3 + 0,1; y = 0,2; z = 0,12
        self.assertAlmostEqual(i["proporcion"][0], 0.4)
        s = {x["columna"]: [(p["valor"], p["estado"]) for p in x["pts"]] for x in self.o["deriva"]["series"]}
        self.assertEqual(s["x"], [(0.05, "ok"), (None, "no_disponible"), (0.02, "ok")])   # 202002 sin PSI por variable

    def test_cambio_de_catalogo(self):
        c = self.o["cambio"]
        self.assertEqual([(x["mes"], x["columnas"], x["cambio"]) for x in c["porMes"]],
                         [(202001, ["x"], False), (202002, ["z"], True)])
        s = {x["columna"]: [(p["valor"], p["estado"]) for p in x["pts"]] for x in c["series"]}
        self.assertEqual(s, {"x": [(0.1, "ok"), (None, "fuera")], "z": [(None, "fuera"), (0.6, "ok")]})


@unittest.skipUnless(CHROME, "Chrome no está instalado")
class TestDibujoDeCalidad(TestDibujo):
    """graficos-de-calidad, tarea 3.1: los bloques nuevos de Modelo y datos en el reporte guardado, sin conexión."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ejecucion_con_calidad(raiz)
        cls.url = H.generar(raiz).resolve().as_uri()

    def test_bloques_nuevos(self):
        d = self.dom("#v=modelo")
        for t in ("Calidad de datos: variable × mes", "3 de 3 variables con alguna señal", '<td class="regimen"',
                  '<td class="psi"', '<td class="rota"', '<td class="sin_dato"', "Sin PSI por variable en 2020-02",
                  "Ceros y faltantes del dataset entero", "Columnas anómalas por mes", "Variables con señales por mes",
                  "PSI por variable", 'aria-label="PSI por variable 2020-03"', "Deriva de las variables más importantes",
                  "Sin columna propia (sin PSI), entre las 20 más importantes: 2"):
            self.assertIn(t, d)
        self.assertNotIn("Variables con alertas", d)

    def test_reporte_de_una_version_anterior(self):
        with tempfile.TemporaryDirectory() as tmp:
            ejecucion(Path(tmp))
            self.url = H.generar(Path(tmp)).resolve().as_uri()
            d = self.dom("#v=modelo")
        for t in ("2019 sin dato en 12 meses", "Sin PSI por variable en 2020-01, 2020-02, 2020-03",
                  "Ningún mes de la selección trae el PSI por variable", "El reporte no trae la importancia"):
            self.assertIn(t, d)

    test_negocio = test_copia_sin_pestañas_en_vivo = test_meses_sin_target = None
    test_seleccion_vacia = test_modelo_con_filtro_de_estrategia = test_operacion = None


# ------------------------------------------------------------------ reajuste-mensual: estrategia que puede faltar
RJ = "reajuste_x"
MOTIVO = "no terminó dentro del plazo de 680 s desde el inicio del comando"


def ejecucion_con_reajuste(raiz: Path):
    """La ejecución de siempre con una tercera estrategia que se entrena en la corrida: disponible en 202001 y en
    202003, no disponible en 202002 (reajuste-mensual, tarea 6.3)."""
    ejecucion(raiz)
    for mes, ventana in ((202001, [201907, 201908, 201909, 201910, 201911]), (202002, None),
                         (202003, [201909, 201910, 201911, 201912, 202001])):
        p = raiz / "diagnosticos" / str(mes) / "reporte.json"
        rep = json.loads(p.read_text(encoding="utf-8"))
        if ventana:
            rep["estrategias"].append({**estrategia(ALT, RJ, 30, "P(BAJA+1∪BAJA+2), reajustado"), "tipo": "reajuste",
                                       "reajuste": {"ventana": ventana, "semillas": 7, "filas": 800_000,
                                                    "positivos": 9_000, "segundos": 431.5}})
            rep["tiempos"].update({"reajuste_s": 440.0, f"inferencia_{RJ}_s": 5.0})
            rep["coincidencias_extra"] = {RJ: {"jaccard": 0.8}}
        else:
            rep["estrategias_no_disponibles"] = [
                {"id": RJ, "rol": ALT, "tipo": "reajuste", "score_corto": "P(BAJA+1∪BAJA+2), reajustado",
                 "score": "largo", "fraccion": 0.024, "disponible": False, "motivo": MOTIVO}]
            rep["tiempos"]["reajuste_s"] = 635.0
        escribir(p, rep)
    p = raiz / "registro" / "retrospectiva" / "202001.json"
    retro = json.loads(p.read_text(encoding="utf-8"))
    retro["estrategias"].append({**retro["estrategias"][1], "id": RJ, "envios": 30, "baja2_enviados": 4,
                                 "ganancia": 3_575_000})
    escribir(p, retro)


ESCENARIOS_REAJUSTE_JS = r"""
const fs = require("fs"); const L = require(process.argv[2]);
const D = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const RJ = process.argv[4];
console.log(JSON.stringify({
  claves: L.claves(D), entrenadas: L.entrenadasEnLaCorrida(D.meses),
  agRj: L.agregarNegocio(D.meses, RJ, D.importes), agRec: L.agregarNegocio(D.meses, L.REC, D.importes),
  envios: L.serie(D.meses, RJ, L.MET_NEGOCIO.envios, D.importes),
  ganancia: L.serie(D.meses, RJ, L.MET_NEGOCIO.ganancia, D.importes),
  mediana: L.serieScore(D.meses, RJ, "0.5"), sinNada: L.entrenadasEnLaCorrida([{ mes: 1, estr: { a: {} } }])
}));
"""


@unittest.skipUnless(NODE, "Node no está instalado")
class TestLogicaConReajuste(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ejecucion_con_reajuste(raiz)
        cls.D = H.datos(raiz)
        (raiz / "datos.json").write_text(json.dumps(cls.D), encoding="utf-8")
        (raiz / "escenarios.js").write_text(ESCENARIOS_REAJUSTE_JS, encoding="utf-8")
        r = subprocess.run([NODE, str(raiz / "escenarios.js"), str(LOGICA), str(raiz / "datos.json"), RJ],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode:
            raise RuntimeError(r.stderr)
        cls.o = json.loads(r.stdout)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_datos(self):
        self.assertEqual(self.o["claves"], [REC, ALT, RJ])
        m = {x["mes"]: x for x in self.D["meses"]}
        self.assertEqual(m[202002]["no_disponibles"], [{"clave": RJ, "id": RJ, "motivo": MOTIVO,
                                                        "score": "P(BAJA+1∪BAJA+2), reajustado",
                                                        "score_largo": "largo", "fraccion": 0.024}])
        self.assertNotIn(RJ, m[202002]["estr"])
        self.assertEqual(m[202001]["estr"][RJ]["reajuste"], {"ventana": [201907, 201908, 201909, 201910, 201911],
                                                           "semillas": 7, "segundos": 431.5})
        self.assertNotIn("reajuste", m[202001]["estr"][REC])
        claves = [e["clave"] for e in self.D["etapas"]]
        self.assertEqual(claves[claves.index("features") + 1], "reajuste")   # la etapa, después de las features
        self.assertEqual([m[x]["etapas"]["reajuste"] for x in (202001, 202002, 202003)], [440.0, 635.0, 440.0])

    def test_una_fila_por_mes_disponible_o_no(self):
        e = self.o["entrenadas"]
        self.assertEqual([(x["mes"], x["clave"], x["disponible"]) for x in e],
                         [(202001, RJ, True), (202002, RJ, False), (202003, RJ, True)])
        self.assertEqual((e[0]["ventana"][0], e[0]["ventana"][-1], e[0]["semillas"], e[0]["segundos"]),
                         (201907, 201911, 7, 431.5))
        self.assertEqual(e[1]["motivo"], MOTIVO)
        self.assertEqual(self.o["sinNada"], [])

    def test_el_mes_no_disponible_no_suma_ni_vale_cero(self):
        ag = self.o["agRj"]
        self.assertEqual((ag["envios"], ag["noDisponible"], ag["ganancia"]), (60, [202002], 3_575_000))
        self.assertEqual(self.o["agRec"]["noDisponible"], [])
        self.assertEqual([(p["valor"], p["estado"]) for p in self.o["envios"]],
                         [(30, "ok"), (None, "no_disponible"), (30, "ok")])
        self.assertEqual(self.o["ganancia"][1], {"mes": 202002, "valor": None, "estado": "no_disponible"})
        self.assertEqual(self.o["mediana"][1]["estado"], "no_disponible")


@unittest.skipUnless(CHROME, "Chrome no está instalado")
class TestDibujoConReajuste(TestDibujo):
    """El reporte guardado con una estrategia de reajuste, abierto en Chrome: el mes en que no estuvo se ve como «no
    disponible» con el motivo, y los meses en que estuvo, con su ventana, sus semillas y su tiempo."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls.tmp.name)
        ejecucion_con_reajuste(raiz)
        cls.url = H.generar(raiz).resolve().as_uri()

    def test_negocio_dice_no_disponible_con_el_motivo(self):
        d = self.dom("#v=negocio")
        for t in ("Estrategia no disponible:", "2020-02 · " + RJ, MOTIVO, "no cuenta como 0",
                  RJ + " · 2 meses, no disponible en 1</small>",   # envíos: suma los dos meses en que estuvo
                  "binario · 3 meses</small>", '<td class="n p">no disponible</td>'):
            self.assertIn(t, d)

    def test_operacion_muestra_ventana_semillas_y_tiempo(self):
        d = self.dom("#v=operacion")
        for t in ("Estrategias que se entrenan en la corrida", "<td>2019-07 a 2019-11 (5)</td>",
                  "<td>2019-09 a 2020-01 (5)</td>", '<td class="n">7 min 12 s</td>',
                  '<span class="chip pendiente">no disponible</span>', "<td>" + MOTIVO + "</td>",
                  "Reajuste (entrenamiento en la corrida)", "Inferencia " + RJ):
            self.assertIn(t, d)

    def test_sin_reajuste_no_aparece_nada(self):
        with tempfile.TemporaryDirectory() as tmp:
            ejecucion(Path(tmp))
            self.url = H.generar(Path(tmp)).resolve().as_uri()
            d = self.dom("#v=operacion") + self.dom("#v=negocio")
        for t in ("Estrategias que se entrenan en la corrida", "Estrategia no disponible:", "Reajuste (entrenamiento"):
            self.assertNotIn(t, d)

    test_negocio = test_copia_sin_pestañas_en_vivo = test_meses_sin_target = None
    test_seleccion_vacia = test_modelo_con_filtro_de_estrategia = test_operacion = None


if __name__ == "__main__":
    unittest.main()
