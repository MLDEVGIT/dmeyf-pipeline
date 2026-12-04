"""P03 — BAJA+3 como positiva en el binario (PLAN_PRUEBAS.md § 33): evalúa los brazos BAJA+3 a 0,25 y 0,5 contra el
binario de cf01 (w3 = 0) y aplica la regla de mejora escrita antes de entrenar.

Con las 20 semillas de cada binario en 201908 y 201909 (desarrollo; octubre bloqueado; nada de 2020), las variables
tratadas igual que en la corrida y el código de P01 y M01 (experimentos/p01_peso_baja1, experimentos/m01_muestreo):
  - las tres comprobaciones para reutilizar cf01 sin reentrenar (§ 25);
  - el corte de cada binario con el procedimiento de cf01, la ganancia del ensamble y de cada semilla en ese corte,
    la transferencia, AUC de BAJA+2 y la ganancia en el corte de cf01;
  - la regla de mejora (evaluacion/regla_mejora) de cada peso contra w3 = 0, con τ = el del binario de cf01;
  - la elección (§ 33): si mejoran los dos, 0,25 (el cambio más chico) salvo que 0,5 cumpla la regla contra 0,25;
    si mejora uno, ese; si ninguno, queda w3 = 0;
  - informado aparte: filas BAJA+3 por mes y su proporción sobre las positivas, tiempo de entrenar por semilla y el
    diagnóstico de los que se van al tercer mes: de los enviados en 201908 por cada binario, cuántos son BAJA+2 de
    201909 (estaban en 201908, que tiene clase; ahí cuentan como CONTINUA).
Los brazos solo cambian el binario: su multiclase es el de cf01 y no se evalúa de nuevo.

Entradas, en --modelos (RUTAS.modelos): los modelos y el manifiesto fabricado de cada catálogo (estrategias_<n>.json)
y los informes de la fábrica de los brazos (fabrica_<n>.json). Salida: resultados/p03_peso_baja3.json. Con
--actualizar, escribe en catalogo/estrategias_<brazo>.json los sha256 fabricados y el corte del binario.

Uso: python -m experimentos.p03_peso_baja3 [--hilos 8] [--actualizar]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from evaluacion import ganancia as G
from evaluacion.regla_mejora import regla_mejora
from experimentos import cf01_cortes as CF
from experimentos import m01_muestreo as M
from experimentos import p01_peso_baja1 as P1
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

MESES = CF.MESES
REFERENCIA = "cf01"
BRAZOS = ("cf01_b3025", "cf01_b305")
SALIDA = RAIZ / "resultados" / "p03_peso_baja3.json"
TAU_PROTOCOLO = P1.TAU_PROTOCOLO   # el mismo τ del binario de cf01 (§ 27 y § 33)
BIN, MULTI = P1.BIN, P1.MULTI
MES_DIAGNOSTICO, MES_SIGUIENTE = 201908, 201909


def peso_baja3(man: dict) -> float:
    b = next(e for e in man["estrategias"] if e["objetivo"] == "binary")
    return float((b.get("pesos_clase") or {}).get("BAJA+3", 0))


def preferencia(pesos: dict) -> list[str]:
    """El orden del § 33: primero el cambio más chico (el peso de BAJA+3 más cerca de 0, o sea el menor)."""
    return sorted(pesos, key=lambda n: pesos[n])


def elegir(reglas: dict, pesos: dict, regla_entre: dict | None) -> dict:
    """La elección del § 33, con el código de P01 y el orden de P03. `regla_entre`: la regla del peso mayor contra
    el menor (solo si mejoran los dos)."""
    return P1.elegir(reglas, pesos, regla_entre, preferencia(pesos), clave="peso_baja3", sin_cambio=0.0)


def tercer_mes(P_: dict, meta: dict, fraccion: float) -> dict:
    """De los enviados en 201908 con el ensamble y la fracción dados (orden de evaluacion.ganancia), cuántos se van
    al tercer mes: los BAJA+2 de 201909 que estaban en 201908 (ahí son CONTINUA, que es lo que cuenta la ganancia)."""
    clase8, cli8 = meta[MES_DIAGNOSTICO]
    clase9, cli9 = meta[MES_SIGUIENTE]
    se_van = np.isin(cli8, cli9[clase9 == 2])
    k = G.envios(fraccion, len(cli8))
    enviados = G.orden(P_[MES_DIAGNOSTICO].mean(axis=0), cli8)[:k]
    return {"fraccion": fraccion, "enviados": int(k), "se_van_al_tercer_mes": int(se_van[enviados].sum()),
            "en_el_mes": int(se_van.sum()), "son_continua": bool((clase8[se_van] == 0).all())}


def filas_baja3(informe: dict | None) -> dict | None:
    """Filas BAJA+3 por mes de train y su proporción sobre las BAJA+1 y BAJA+2 del mes (resultados/tc03_target_b3),
    con el sha256 que leyó la fábrica."""
    tc03 = json.loads((RAIZ / "resultados" / "tc03_target_b3.json").read_text(encoding="utf-8"))
    leida = ((informe or {}).get("entradas") or {}).get("target_2019_b3")
    return {"por_mes": {m: {k: v[k] for k in ("baja3", "baja1_y_baja2", "baja3_sobre_positivas")}
                        for m, v in tc03["conteo"].items()},
            "sha256_tc03": tc03["salida"]["sha256"], "leido_por_la_fabrica": leida}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos)
    ap.add_argument("--referencia", default=REFERENCIA)
    ap.add_argument("--brazos", nargs="+", default=list(BRAZOS))
    ap.add_argument("--cortes-ref", type=Path, default=M.CORTES_REF,
                    help="resultados de cf01_cortes para la comprobación 2 y τ ('-' = no hay, muestra chica)")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--actualizar", action="store_true", help="sha256 y corte de cada brazo en su catálogo versionado")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    cat_ref = K.cargar(K.archivo(a.referencia))
    man = {n: json.loads((a.modelos / f"estrategias_{n}.json").read_text(encoding="utf-8"))
           for n in [a.referencia, *a.brazos]}
    for n in a.brazos:
        if man[n].get("tratamiento") != cat_ref.get("tratamiento"):
            raise SystemExit(f"{n}: otro tratamiento que {a.referencia}")
    d, rotas = CF.datos(pred, cat_ref["tratamiento"])
    meta = {m: (d[m][1], d[m][2]) for m in MESES}
    cortes_ref = None if str(a.cortes_ref) == "-" else json.loads(a.cortes_ref.read_text(encoding="utf-8"))

    ens, ev = {}, {}
    ens[a.referencia] = M.predecir(man[a.referencia], a.modelos, d, a.hilos)   # las dos: comprobación 2
    for n in a.brazos:
        ens[n] = M.predecir(P1.solo(man[n], "binary"), a.modelos, d, a.hilos)
    for n, P_ in ens.items():
        ev[n] = {b: M.evaluar(x, meta) for b, x in P_.items()}
        r = ev[n][BIN]
        print(f"{n} binario: corte {r['corte_recomendado']:.5f} ({r['procedimiento']}), ganancia "
              + ", ".join(f"{m} {v['ganancia'] / 1e6:.2f} M" for m, v in r["por_mes"].items())
              + f", transferencia {r['transferencia_peor_caso']:.4f}", flush=True)
    ev_ref = ev[a.referencia]
    if cortes_ref is not None:
        tau = cortes_ref["estrategias"][BIN]["tau"]
        if round(tau, 4) != TAU_PROTOCOLO:
            raise SystemExit(f"τ del binario de cf01 = {tau:.5f}, no el del protocolo ({TAU_PROTOCOLO})")
    else:   # muestra chica: el τ recalculado del binario de la referencia
        tau = ev_ref[BIN]["tau"]

    def resumen(n, b):
        return {**{k: v for k, v in ev[n][b].items() if k != "_curvas"},
                "ganancia_en_corte_del_vigente": M.en_corte_de(ens[n][b], meta, ev_ref[b]["corte_recomendado"]),
                "tercer_mes_201908": tercer_mes(ens[n][b], meta, ev[n][b]["corte_recomendado"])}

    pesos = {n: peso_baja3(man[n]) for n in a.brazos}
    informes = {n: json.loads(p.read_text(encoding="utf-8")) if (p := a.modelos / f"fabrica_{n}.json").exists()
                else None for n in a.brazos}
    res = {"experimento": "p03_peso_baja3", "protocolo": "PLAN_PRUEBAS.md § 33",
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "tratamiento": cat_ref["tratamiento"],
           "mascara": {str(k): v for k, v in rotas.items()}, "meses": [str(m) for m in MESES], "tau": tau,
           "reutilizacion_cf01": M.comprobar_referencia(d, a.modelos, man[a.referencia], cat_ref, ev_ref, cortes_ref),
           "catalogos": {a.referencia: {"peso_baja3": 0.0, BIN: resumen(a.referencia, BIN)}},
           "regla": {}}
    for n in a.brazos:
        res["catalogos"][n] = {"peso_baja3": pesos[n], BIN: resumen(n, BIN),
                               "baja3": filas_baja3(informes[n]),
                               "tiempo": P1.tiempo_binario(informes[n]) if informes[n] else None}
        res["regla"][n] = regla_mejora(ev[n][BIN], ev_ref[BIN], tau)
    mejoran = [n for n in preferencia(pesos) if res["regla"][n]["mejora"]]
    entre = None
    if len(mejoran) > 1:   # el peso mayor contra el menor (el preferido), con τ del binario de cf01
        entre = regla_mejora(ev[mejoran[-1]][BIN], ev[mejoran[0]][BIN], tau)
        res["regla_entre_pesos"] = {"brazo": mejoran[-1], "referencia": mejoran[0], **entre}
    res["decision"] = elegir(res["regla"], pesos, entre)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for n in a.brazos:
        print(f"{n} (BAJA+3 a {pesos[n]:g}): {'MEJORA' if res['regla'][n]['mejora'] else 'no mejora'}")
    print(f"decisión: {res['decision']['adopta'] or 'queda w3 = 0'} ({res['decision']['motivo']}); "
          f"resumen en {mostrar(a.salida)}")
    if a.actualizar:
        for n in a.brazos:
            actualizar(n, man[n], ev[n][BIN])
            print(f"{mostrar(K.archivo(n))} actualizado")
    return 0


def actualizar(n: str, man: dict, ev_bin: dict) -> None:
    """sha256 fabricados y corte del binario en el catálogo versionado del brazo (el de P01, con la fuente de P03)."""
    P1.actualizar(n, man, ev_bin)
    cat = K.cargar(K.archivo(n))
    for e in cat["estrategias"]:
        if e["objetivo"] == "binary":
            e["corte"]["procedimiento"] = e["corte"]["procedimiento"].replace("§ 27", "§ 33")
            e["corte"]["fuente"] = f"resultados/p03_peso_baja3.json → catalogos.{n}.binario.corte_recomendado"
    K.archivo(n).write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
