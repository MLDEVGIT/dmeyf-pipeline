"""Lo que el reporte deriva de una ejecución con dos estrategias (n-estrategias, tarea 4.1), para compararlo con lo
que daba el código anterior al cambio.

`capturar()` arma las ejecuciones sintéticas de las pruebas del reporte (test_reporte, test_reporte_tablero y
test_mensual) y devuelve, para cada una, lo que producen reporte_html.datos (sin la hora de generación),
agregados.filas_del_mes y estado_mes.fila_reporte. pruebas/referencia_dos_estrategias.json es esa captura hecha con
el código de main antes de n-estrategias (commit d8d1d9f):

  python -m pruebas.referencia_dos_estrategias > pruebas/referencia_dos_estrategias.json

No se regenera para que una prueba pase: si cambia, cambió lo que el reporte muestra con el catálogo de dos
estrategias, y eso es justamente lo que la prueba tiene que detectar.

Única regeneración: graficos-de-calidad (7-dic) agrega a los datos `meses[].psi_var` y `historia_2019`, que en estas
ejecuciones valen null (no traen el PSI por variable ni la historia). Con diff, la captura nueva difiere de la anterior
solo en esas claves agregadas.
"""
import json
import sys
import tempfile
from pathlib import Path

from pipeline_competencia02 import agregados as A
from pipeline_competencia02 import comun as C
from pipeline_competencia02 import estado_mes as EM
from pipeline_competencia02 import reporte_html as H
from pruebas import test_mensual as TM
from pruebas import test_reporte as TR
from pruebas import test_reporte_tablero as TT


def _datos(raiz: Path, incluir=None) -> dict:
    d = H.datos(raiz, incluir)
    d.pop("generado")
    return json.loads(json.dumps(d))


def _filas(raiz: Path) -> dict:
    """agregados.filas_del_mes de cada mes, con lo que les falta a los reportes falsos (objetivo, corte y la
    coincidencia completa) agregado antes."""
    out = {}
    for p in sorted((raiz / "diagnosticos").iterdir()):
        if not p.name.isdigit():
            continue
        rep = json.loads((p / "reporte.json").read_text(encoding="utf-8"))
        for e in rep["estrategias"]:
            e.setdefault("objetivo", "binary")
            e.setdefault("corte", {"fuente": "prueba"})
        rep["coincidencia"] = {"interseccion": 20, "solo_recomendacion": 3, "solo_alternativa": 5,
                               "correlacion_de_rangos": 0.97, **rep["coincidencia"]}
        for i in rep["incidentes"]:
            i.setdefault("accion", "registrar")
            i.setdefault("tipo", "calidad_datos")
        (p / "reporte.json").write_text(json.dumps(rep), encoding="utf-8")
        out[p.name] = A.filas_del_mes(raiz, int(p.name))
    return out


def _fila_reporte(raiz: Path) -> dict:
    """estado_mes.fila_reporte de un mes publicado con el reporte falso de test_mensual, sin retrospectiva, con la
    parcial y con una completa."""
    for d in ("output", "historia", "diagnosticos", "registro/meses"):
        (raiz / d).mkdir(parents=True)
    (raiz / "entorno.json").write_text(json.dumps({"nombre": "t", "esquema_crudo": [], "historia": {"meses": {}}}))
    env = C.Entorno(raiz)
    r = EM.rutas_mes(env, 202001)
    r["diagnostico"].mkdir()
    (r["diagnostico"] / "decisiones_202001.csv").write_text("d\n")
    r["historia"].write_bytes(b"h")
    r["salida"].write_text("numero_de_cliente,probabilidad,enviar\n")
    rep = TM.reporte_falso(202001)
    rep["integridad"] = {"salida": C.sha256(r["salida"]), "historia": C.sha256(r["historia"]),
                         "decisiones": C.sha256(r["diagnostico"] / "decisiones_202001.csv")}
    (r["diagnostico"] / "reporte.json").write_text(json.dumps(rep))
    parcial = {"version": 2, "disponibilidad": {"estado": "parcial", "requiere": [202002, 202003], "falta": ["202003"]},
               "clases": {"clientes": 100, "definitivas": False}, "provisional": {"ausentes_en_t1": 7},
               "estrategias": [{"id": "rec", "rol": C.ROL_OFICIAL, "provisional_ausentes_en_t1_enviados": 3},
                               {"id": "alt", "rol": C.ROL_ALTERNATIVA, "provisional_ausentes_en_t1_enviados": 2}]}
    completa = {"version": 2, "disponibilidad": {"estado": "completa", "requiere": [202002, 202003], "falta": []},
                "clases": {"clientes": 100, "BAJA+1": 3, "BAJA+2": 4, "CONTINUA": 93, "definitivas": True,
                           "ausentes_en_t1_que_vuelven_en_t2": 0},
                "estrategias": [{"id": "rec", "rol": C.ROL_OFICIAL, "baja1_enviados": 1, "baja2_enviados": 3,
                                 "ganancia": 3_025_000, "auc_baja2": 0.9, "ganancia_maxima_ex_post": 3_100_000,
                                 "envios_ganancia_maxima_ex_post": 8},
                                {"id": "alt", "rol": C.ROL_ALTERNATIVA, "baja1_enviados": 0, "baja2_enviados": 2,
                                 "ganancia": 1_925_000, "auc_baja2": 0.8, "ganancia_maxima_ex_post": 2_000_000,
                                 "envios_ganancia_maxima_ex_post": 5}]}
    return {nombre: json.loads(json.dumps(EM.fila_reporte(env, 202001, {"estado": "completado"}, retro), default=str))
            for nombre, retro in (("sin_retro", None), ("parcial", parcial), ("completa", completa))}


def capturar() -> dict:
    out = {}
    for nombre, armar, incluir in (("tablero", TT.ejecucion, None), ("anterior", TR.ejecucion_falsa, None),
                                   ("nueva", TR.ejecucion_nueva, 202006)):
        with tempfile.TemporaryDirectory() as d:
            armar(Path(d))
            out[nombre] = {"datos": _datos(Path(d), incluir)}
            if nombre != "tablero":   # el reporte de test_reporte_tablero no tiene validacion ni coincidencia completas
                out[nombre]["filas_del_mes"] = _filas(Path(d))
    with tempfile.TemporaryDirectory() as d:
        out["fila_reporte"] = _fila_reporte(Path(d))
    return out


if __name__ == "__main__":
    json.dump(capturar(), sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n")
