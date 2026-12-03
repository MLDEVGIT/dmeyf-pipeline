"""L01 — limpieza de datos rotos (PLAN_PRUEBAS.md § 29): mide los dos patrones en orden con la regla de mejora.

  --paso 1   cf01_lt (cierre de trimestre) contra cf01.
  --paso 2   el brazo con el cambio de definición contra la referencia que dejó el paso 1: cf01_ltd contra cf01_lt si
             el cierre mejoró, cf01_ld contra cf01 si no. Lee el paso 1 de --salida.
  --siguiente  imprime el brazo del paso 2 (para scripts/l01_vm.sh) y termina.

Cada catálogo se evalúa con sus variables (CF.datos con su tratamiento y su limpieza), con el código de M01
(experimentos/m01_muestreo: corte del brazo con el procedimiento de cf01, ganancia del ensamble y de cada semilla en
ese corte, transferencia) en las dos estrategias. La regla de mejora (evaluacion/regla_mejora) se aplica al binario,
con τ = el del binario de cf01; el multiclase se informa con la misma regla, sin decidir. Se informa además, para cada
columna de la lista de cierre, la media cruda, tratada y del mes anterior en 201909, el único cierre de desarrollo.
Con la referencia cf01, las tres comprobaciones para reutilizarla sin reentrenar (§ 25).

Entradas, en --modelos (RUTAS.modelos): modelos y manifiestos fabricados (estrategias_<n>.json). Salida:
resultados/l01_limpieza.json (un bloque por paso). Con --actualizar, sha256 y cortes del brazo en su catálogo.

Uso: python -m experimentos.l01_limpieza --paso 1 [--hilos 8] [--actualizar]
     python -m experimentos.l01_limpieza --siguiente
     python -m experimentos.l01_limpieza --paso 2 [--hilos 8] [--actualizar]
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
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar
from pipeline_competencia02.features import sql_limpieza

MESES = CF.MESES
SALIDA = RAIZ / "resultados" / "l01_limpieza.json"
TAU_PROTOCOLO = 0.0086   # τ del binario de cf01 (§ 29); se comprueba contra cf01_cortes
BIN = "binario"
CIERRE_DESARROLLO = 201909


def pasos(res: dict) -> tuple[str, str]:
    """(referencia, brazo) del paso 2 según el paso 1 (§ 29, punto 3)."""
    p1 = (res.get("pasos") or {}).get("1")
    if p1 is None:
        raise SystemExit("falta el paso 1 en el resumen")
    return ("cf01_lt", "cf01_ltd") if p1["mejora"] else ("cf01", "cf01_ld")


def salto_cierre(historia: Path, limpieza: dict, mes: int = CIERRE_DESARROLLO) -> dict:
    """Por columna de la lista de cierre: media cruda en `mes`, media tratada en `mes` y media cruda del mes anterior."""
    cols = list(limpieza.get("cierre_trimestre") or [])
    if not cols:
        return {}
    con = duckdb.connect()
    con.execute(f"CREATE VIEW crudo AS SELECT * FROM read_parquet('{Path(historia).as_posix()}') "
                f"WHERE foto_mes IN ({mes - 1}, {mes})")
    con.execute(f"CREATE VIEW tratada AS {sql_limpieza('crudo', {'cierre_trimestre': cols})}")
    out = {}
    for c in cols:
        crudo, anterior = con.execute(f'SELECT avg("{c}") FILTER (WHERE foto_mes = {mes}), '
                                      f'avg("{c}") FILTER (WHERE foto_mes = {mes - 1}) FROM crudo').fetchone()
        tratado = con.execute(f'SELECT avg("{c}") FROM tratada WHERE foto_mes = {mes}').fetchone()[0]
        out[c] = {"media_cruda": crudo, "media_tratada": tratado, "media_mes_anterior": anterior}
    con.close()
    return out


def evaluar_catalogo(man: dict, modelos: Path, pred: list[str], hilos: int) -> tuple[dict, dict, dict, dict]:
    """(evaluación por estrategia, predicciones, datos, máscara) de un catálogo, con sus variables (su tratamiento,
    su limpieza y su relleno; I01 la reutiliza)."""
    d, rotas = CF.datos(pred, man["tratamiento"], man.get("limpieza"), man.get("relleno"))
    meta = {m: (d[m][1], d[m][2]) for m in MESES}
    ens = M.predecir(man, modelos, d, hilos)
    ev = {b: M.evaluar(P_, meta) for b, P_ in ens.items()}
    return ev, ens, d, rotas


def actualizar(n: str, man: dict, ev: dict, paso: str) -> None:
    cat = K.cargar(K.archivo(n))
    sha = {m["archivo"]: m["sha256"] for e in man["estrategias"] for m in e["modelos"]}
    for e in cat["estrategias"]:
        b = M.brazo_de(e)
        r = ev[b]
        for m in e["modelos"]:
            m["sha256"] = sha[m["archivo"]]
        e["corte"] = {"tipo": "fraccion_clientes", "fraccion": r["corte_recomendado"],
                      "redondeo": "techo(fraccion · n) (evaluacion.ganancia.envios)",
                      "procedimiento": (f"{r['procedimiento']} del ensamble de 20 (PLAN_PRUEBAS.md § 13–14 y § 29) con "
                                        f"los modelos de {n}, las variables tratadas y la limpieza"),
                      "minimax": r["corte_minimax"], "mve": r["corte_mve"], "tau": r["tau"],
                      "fuente": f"resultados/l01_limpieza.json → pasos.{paso}.catalogos.{n}.{b}.corte_recomendado",
                      "elegido_con": "201908 y 201909 (desarrollo; octubre bloqueado; nada de 2020)"}
    K.archivo(n).write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--paso", choices=("1", "2"))
    g.add_argument("--siguiente", action="store_true", help="imprime el brazo del paso 2 y termina")
    ap.add_argument("--referencia", help="(solo para pruebas) referencia del paso 1")
    ap.add_argument("--brazo", help="(solo para pruebas) brazo del paso 1")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos)
    ap.add_argument("--historia", type=Path, default=RUTAS.historico_2019)
    ap.add_argument("--cortes-ref", type=Path, default=M.CORTES_REF, help="'-' = no hay (muestra chica)")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--actualizar", action="store_true")
    a = ap.parse_args(argv)
    res = json.loads(a.salida.read_text(encoding="utf-8")) if a.salida.exists() else {
        "experimento": "l01_limpieza", "protocolo": "PLAN_PRUEBAS.md § 29", "pasos": {}}
    if a.siguiente:
        print(pasos(res)[1])
        return 0
    t0 = time.perf_counter()
    ref, brazo = (a.referencia or "cf01", a.brazo or "cf01_lt") if a.paso == "1" else pasos(res)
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
              "limpieza": {n: man[n].get("limpieza") for n in (ref, brazo)}, "tau": tau, "catalogos": {}}
    if ref == "cf01" or a.referencia:
        cat_ref = K.cargar(K.archivo(ref))
        bloque["reutilizacion_referencia"] = M.comprobar_referencia(datos[ref], a.modelos, man[ref], cat_ref, ev[ref],
                                                                    cortes_ref if ref == "cf01" else None)
    for n in (ref, brazo):
        bloque["catalogos"][n] = {b: {**{k: v for k, v in r.items() if k != "_curvas"},
                                      "ganancia_en_corte_de_la_referencia":
                                          M.en_corte_de(ens[n][b], meta, ev[ref][b]["corte_recomendado"])}
                                  for b, r in ev[n].items()}
    bloque["regla_binario"] = regla_mejora(ev[brazo][BIN], ev[ref][BIN], tau)
    bloque["multiclase_informado"] = regla_mejora(ev[brazo]["multiclase_p1"], ev[ref]["multiclase_p1"],
                                                  ev[ref]["multiclase_p1"]["tau"])
    bloque["mejora"] = bloque["regla_binario"]["mejora"]
    bloque["salto_201909"] = salto_cierre(a.historia, man[brazo].get("limpieza") or {})
    bloque["segundos"] = round(time.perf_counter() - t0, 1)
    res["pasos"][a.paso] = bloque
    if a.paso == "1":
        res["pasos"].pop("2", None)   # el paso 2 depende del 1
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"paso {a.paso}: {brazo} contra {ref}: {'MEJORA' if bloque['mejora'] else 'no mejora'}; "
          f"resumen en {mostrar(a.salida)}")
    if a.actualizar:
        actualizar(brazo, man[brazo], ev[brazo], a.paso)
        print(f"{mostrar(K.archivo(brazo))} actualizado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
