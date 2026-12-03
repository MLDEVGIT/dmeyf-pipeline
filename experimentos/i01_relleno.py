"""I01 — relleno de faltantes (PLAN_PRUEBAS.md § 31): mide I1 e I2 en dos pasos declarados con la regla de mejora.

  --paso 1   cf01_i1 (último valor) contra cf01.
  --paso 2   cf01_i2 (último valor + mediana) contra el ganador del paso 1: cf01_i1 si mejoró, cf01 si no. Lee el paso
             1 de --salida y escribe la decisión.
  --siguiente  imprime la referencia del paso 2 y termina.
  --tiempo   mide el cálculo de variables de 201912 (historia 201901–201911) con y sin relleno y lo extrapola en
             proporción a los meses de historia (≈ filas) hasta 202108; no entrena ni evalúa.

Cada catálogo se evalúa con sus variables (CF.datos con su tratamiento, su limpieza y su relleno), con
`evaluar_catalogo` de experimentos/l01_limpieza (código de M01: corte con el procedimiento de cf01, ganancia del
ensamble y de cada semilla en ese corte, transferencia, AUC) en las dos estrategias. La regla de mejora
(evaluacion/regla_mejora) se aplica al binario, con τ = el del binario de cf01; el multiclase se informa con la misma
regla, sin decidir. Se informan además las celdas rellenadas por mes (201903–201906, 201908 y 201909) y el tiempo de
entrenar por semilla (informes de la fábrica). Con la referencia cf01, las tres comprobaciones para reutilizarla (§ 25).

Decisión (§ 31): paso 1 mejora → ganador I1; paso 2 mejora → se adopta I2; si no, el ganador del paso 1. Ante un
empate gana el más simple (I0, después I1). I3 solo si el adoptado no es cf01.

Entradas, en --modelos (RUTAS.modelos): modelos y manifiestos fabricados (estrategias_<n>.json) e informes
(fabrica_<n>.json). Salida: resultados/i01_relleno.json. Con --actualizar, sha256 y cortes del brazo en su catálogo.

Uso: python -m experimentos.i01_relleno --paso 1 [--hilos 8] [--actualizar]
     python -m experimentos.i01_relleno --paso 2 [--hilos 8] [--actualizar]
     python -m experimentos.i01_relleno --tiempo
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import duckdb

from evaluacion.regla_mejora import regla_mejora
from experimentos import cf01_cortes as CF
from experimentos import m01_muestreo as M
from experimentos.l01_limpieza import evaluar_catalogo
from pipeline_competencia02 import calidad
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar
from pipeline_competencia02.features import (KEYS, conteo_relleno, crear_prev, sql_limpieza, sql_mes, sql_rellena,
                                             sql_tratada)

MESES = CF.MESES
SALIDA = RAIZ / "resultados" / "i01_relleno.json"
TAU_PROTOCOLO = 0.0086   # τ del binario de cf01 (§ 31); se comprueba contra cf01_cortes
BIN = "binario"
I0, I1, I2 = "cf01", "cf01_i1", "cf01_i2"
MESES_CONTEO = (201903, 201904, 201905, 201906, 201908, 201909)
MES_TIEMPO = 201912
MESES_HASTA_202108 = 32   # 201901–202108: la historia más larga que verá la corrida


def pasos(res: dict) -> tuple[str, str]:
    """(referencia, brazo) del paso 2 según el paso 1 (§ 31)."""
    p1 = (res.get("pasos") or {}).get("1")
    if p1 is None:
        raise SystemExit("falta el paso 1 en el resumen")
    return (I1, I2) if p1["mejora"] else (I0, I2)


def decidir(mejora_1: bool, mejora_2: bool | None) -> dict:
    """El catálogo que queda según los dos pasos (§ 31). `mejora_2` None: el paso 2 todavía no corrió."""
    ganador_1 = I1 if mejora_1 else I0
    if mejora_2 is None:
        return {"ganador_paso_1": ganador_1, "adopta": None, "motivo": "falta el paso 2"}
    adopta = I2 if mejora_2 else ganador_1
    motivo = (f"I2 mejora a {ganador_1}" if mejora_2 else
              f"I2 no mejora a {ganador_1}; " + ("I1 mejora a cf01" if mejora_1 else "ninguno mejora: queda cf01"))
    return {"ganador_paso_1": ganador_1, "adopta": adopta, "motivo": motivo,
            "i3": "corresponde (protocolo propio en el § 31 antes de entrenar)" if adopta != I0
                  else "no se corre: el ganador es cf01"}


def celdas(historia: Path, man: dict, meses=MESES_CONTEO) -> dict:
    """Celdas rellenadas por mes con el relleno del catálogo (features.conteo_relleno), sobre la historia hasta el
    último de `meses` con la máscara de rotas, el tratamiento y la limpieza del catálogo."""
    if not man.get("relleno"):
        return {}
    con = duckdb.connect()
    try:
        con.execute(f"CREATE VIEW crudo AS SELECT * FROM read_parquet('{Path(historia).as_posix()}') "
                    f"WHERE foto_mes <= {max(meses)}")
        cols = [c for c, *_ in con.execute("DESCRIBE crudo").fetchall() if c not in KEYS]
        props = calidad.proporciones_por_mes(con, "crudo", cols)
        rotas = {m: v for m, v in calidad.detectar_historia(props, calidad.umbrales()).items() if v}
        con.execute(f"CREATE VIEW t AS {sql_tratada('crudo', rotas, man['tratamiento'])}")
        con.execute(f"CREATE TABLE src AS {sql_limpieza('t', man.get('limpieza'))}")
        return conteo_relleno(con, "src", rotas, man["relleno"], man.get("limpieza"), list(meses))
    finally:
        con.close()


def tiempo_features(historia: Path, relleno: dict | None, tratamiento: str, mes: int = MES_TIEMPO) -> dict:
    """Segundos del cálculo de variables de `mes` como en la etapa features (rotas, limpieza, relleno, lags), con la
    historia hasta `mes`, y su extrapolación lineal en meses de historia (≈ filas) a 201901–202108."""
    con = duckdb.connect()
    try:
        t0 = time.perf_counter()
        con.execute(f"CREATE VIEW crudo AS SELECT * FROM read_parquet('{Path(historia).as_posix()}') "
                    f"WHERE foto_mes <= {mes}")
        cols = [c for c, *_ in con.execute("DESCRIBE crudo").fetchall() if c not in KEYS]
        props = calidad.proporciones_por_mes(con, "crudo", cols)
        rotas = {m: v for m, v in calidad.detectar_historia(props, calidad.umbrales()).items() if v}
        con.execute(f"CREATE VIEW t AS {sql_tratada('crudo', rotas, tratamiento)}")
        con.execute(f"CREATE VIEW l AS {sql_limpieza('t', None)}")
        con.execute(f"CREATE VIEW src AS {sql_rellena('l', rotas, relleno)}")
        crear_prev(con, "src")
        n = con.execute(f"SELECT count(*) FROM ({sql_mes('src', cols, mes)})").fetchone()[0]
        s = time.perf_counter() - t0
        filas, meses = con.execute("SELECT count(*), count(DISTINCT foto_mes) FROM crudo").fetchone()
    finally:
        con.close()
    return {"mes": mes, "segundos": round(s, 2), "filas_historia": int(filas), "clientes_mes": int(n),
            "extrapolado_202108_s": round(s * MESES_HASTA_202108 / meses, 2)}


def actualizar(n: str, man: dict, ev: dict, paso: str) -> None:
    """sha256 fabricados y corte de cada estrategia en el catálogo versionado del brazo."""
    cat = K.cargar(K.archivo(n))
    sha = {m["archivo"]: m["sha256"] for e in man["estrategias"] for m in e["modelos"]}
    for e in cat["estrategias"]:
        b = M.brazo_de(e)
        r = ev[b]
        for m in e["modelos"]:
            m["sha256"] = sha[m["archivo"]]
        e["corte"] = {"tipo": "fraccion_clientes", "fraccion": r["corte_recomendado"],
                      "redondeo": "techo(fraccion · n) (evaluacion.ganancia.envios)",
                      "procedimiento": (f"{r['procedimiento']} del ensamble de 20 (PLAN_PRUEBAS.md § 13–14 y § 31) con "
                                        f"los modelos de {n} y las variables con su relleno"),
                      "minimax": r["corte_minimax"], "mve": r["corte_mve"], "tau": r["tau"],
                      "fuente": f"resultados/i01_relleno.json → pasos.{paso}.catalogos.{n}.{b}.corte_recomendado",
                      "elegido_con": "201908 y 201909 (desarrollo; octubre bloqueado; nada de 2020)"}
    K.archivo(n).write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--paso", choices=("1", "2"))
    g.add_argument("--siguiente", action="store_true", help="imprime la referencia del paso 2 y termina")
    g.add_argument("--tiempo", action="store_true", help="tiempo del cálculo de variables de 201912 con relleno")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos)
    ap.add_argument("--historia", type=Path, default=RUTAS.historico_2019)
    ap.add_argument("--cortes-ref", type=Path, default=M.CORTES_REF, help="'-' = no hay (muestra chica)")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--actualizar", action="store_true")
    a = ap.parse_args(argv)
    res = json.loads(a.salida.read_text(encoding="utf-8")) if a.salida.exists() else {
        "experimento": "i01_relleno", "protocolo": "PLAN_PRUEBAS.md § 31", "pasos": {}}
    if a.siguiente:
        print(pasos(res)[0])
        return 0
    if a.tiempo:
        sin = tiempo_features(a.historia, None, K.cargar(K.archivo(I0))["tratamiento"])
        res["tiempo_features"] = {"sin_relleno": sin}
        for n in (I1, I2):
            cat = K.cargar(K.archivo(n))
            res["tiempo_features"][n] = tiempo_features(a.historia, cat["relleno"], cat["tratamiento"])
        a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(res["tiempo_features"], ensure_ascii=False))
        return 0
    t0 = time.perf_counter()
    ref, brazo = (I0, I1) if a.paso == "1" else pasos(res)
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    man = {n: json.loads((a.modelos / f"estrategias_{n}.json").read_text(encoding="utf-8")) for n in (ref, brazo)}
    if man[brazo].get("tratamiento") != man[ref].get("tratamiento"):
        raise SystemExit(f"{brazo}: otro tratamiento que {ref}")
    cortes_ref = None if str(a.cortes_ref) == "-" else json.loads(a.cortes_ref.read_text(encoding="utf-8"))
    ev, ens, datos = {}, {}, {}
    for n in (ref, brazo):
        ev[n], ens[n], datos[n], _ = evaluar_catalogo(man[n], a.modelos, pred, a.hilos)
        for b, r in ev[n].items():
            print(f"{n} {b}: corte {r['corte_recomendado']:.5f}, ganancia "
                  + ", ".join(f"{m} {v['ganancia'] / 1e6:.2f} M" for m, v in r["por_mes"].items())
                  + f", transferencia {r['transferencia_peor_caso']:.4f}", flush=True)
    if cortes_ref is not None:
        tau = cortes_ref["estrategias"][BIN]["tau"]
        if round(tau, 4) != TAU_PROTOCOLO:
            raise SystemExit(f"τ del binario de cf01 = {tau:.5f}, no el del protocolo ({TAU_PROTOCOLO})")
    else:
        tau = ev[ref][BIN]["tau"]
    meta = {m: (datos[ref][m][1], datos[ref][m][2]) for m in MESES}
    bloque = {"inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "referencia": ref, "brazo": brazo,
              "relleno": {n: (man[n].get("relleno") or {}).get("metodo", "ninguno") for n in (ref, brazo)},
              "tau": tau, "catalogos": {}}
    if ref == I0:
        bloque["reutilizacion_referencia"] = M.comprobar_referencia(datos[ref], a.modelos, man[ref],
                                                                    K.cargar(K.archivo(ref)), ev[ref], cortes_ref)
    for n in (ref, brazo):
        bloque["catalogos"][n] = {b: {**{k: v for k, v in r.items() if k != "_curvas"},
                                      "ganancia_en_corte_de_la_referencia":
                                          M.en_corte_de(ens[n][b], meta, ev[ref][b]["corte_recomendado"])}
                                  for b, r in ev[n].items()}
        inf = a.modelos / f"fabrica_{n}.json"
        if n != I0 and inf.exists():
            bloque["catalogos"][n]["tiempo"] = M.tiempo_por_semilla(json.loads(inf.read_text(encoding="utf-8")))
    bloque["celdas_rellenadas"] = celdas(a.historia, man[brazo])
    bloque["regla_binario"] = regla_mejora(ev[brazo][BIN], ev[ref][BIN], tau)
    bloque["multiclase_informado"] = regla_mejora(ev[brazo]["multiclase_p1"], ev[ref]["multiclase_p1"],
                                                  ev[ref]["multiclase_p1"]["tau"])
    bloque["mejora"] = bloque["regla_binario"]["mejora"]
    bloque["segundos"] = round(time.perf_counter() - t0, 1)
    res["pasos"][a.paso] = bloque
    if a.paso == "1":
        res["pasos"].pop("2", None)   # el paso 2 depende del 1
    p2 = res["pasos"].get("2")
    res["decision"] = decidir(res["pasos"]["1"]["mejora"], None if p2 is None else p2["mejora"])
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"paso {a.paso}: {brazo} contra {ref}: {'MEJORA' if bloque['mejora'] else 'no mejora'}; "
          f"decisión: {res['decision']['adopta'] or '(falta el paso 2)'}; resumen en {mostrar(a.salida)}")
    if a.actualizar:
        actualizar(brazo, man[brazo], ev[brazo], a.paso)
        print(f"{mostrar(K.archivo(brazo))} actualizado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
