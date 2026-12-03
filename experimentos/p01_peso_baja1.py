"""P01 — peso de BAJA+1 en el binario (PLAN_PRUEBAS.md § 27): evalúa los brazos BAJA+1 a 0,3 y 0,5 contra el binario
de cf01 (peso 1) y aplica la regla de mejora escrita antes de entrenar.

Con las 20 semillas de cada binario en 201908 y 201909 (desarrollo; octubre bloqueado; nada de 2020) y las variables
tratadas igual que en la corrida, y reutilizando el código de M01 (experimentos/m01_muestreo):
  - las tres comprobaciones para reutilizar cf01 sin reentrenar (§ 25);
  - el corte de cada binario con el procedimiento de cf01, la ganancia del ensamble y de cada semilla en ese corte,
    la transferencia, AUC de BAJA+2 y la ganancia en el corte de cf01;
  - la regla de mejora (evaluacion/regla_mejora) de cada peso contra 1, con τ = el del binario de cf01;
  - la elección (§ 27): si mejoran los dos, 0,5 salvo que 0,3 también cumpla la regla contra 0,5; si mejora uno, ese;
  - informado aparte: tiempo de entrenar por semilla del binario y el multiclase de cf01 contra el binario adoptado.
Los brazos solo cambian el binario: su multiclase es el de cf01 y no se evalúa de nuevo.

Entradas, en --modelos (RUTAS.modelos): los modelos y el manifiesto fabricado de cada catálogo (estrategias_<n>.json)
y los informes de la fábrica de los brazos (fabrica_<n>.json). Salida: resultados/p01_peso_baja1.json. Con
--actualizar, escribe en catalogo/estrategias_<brazo>.json los sha256 fabricados y el corte del binario.

Uso: python -m experimentos.p01_peso_baja1 [--hilos 8] [--actualizar]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from evaluacion.regla_mejora import regla_mejora
from experimentos import cf01_cortes as CF
from experimentos import m01_muestreo as M
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

MESES = CF.MESES
REFERENCIA = "cf01"
BRAZOS = ("cf01_p03", "cf01_p05")
SALIDA = RAIZ / "resultados" / "p01_peso_baja1.json"
TAU_PROTOCOLO = 0.0086   # τ del binario de cf01, redondeado en el § 27; la función comprueba que es el de cf01_cortes
BIN, MULTI = "binario", "multiclase_p1"


def peso_baja1(man: dict) -> float:
    b = next(e for e in man["estrategias"] if e["objetivo"] == "binary")
    return float((b.get("pesos_clase") or {}).get("BAJA+1", 1))


def solo(man: dict, objetivo: str) -> dict:
    return {**man, "estrategias": [e for e in man["estrategias"] if e["objetivo"] == objetivo]}


def preferencia_p01(pesos: dict) -> list[str]:
    """El orden del § 27: primero el cambio más chico (el peso de BAJA+1 más cerca de 1, o sea el mayor)."""
    return sorted(pesos, key=lambda n: -pesos[n])


def elegir(reglas: dict, pesos: dict, regla_entre: dict | None, preferencia: list[str] | None = None,
           clave: str = "peso_baja1", sin_cambio: float = 1.0) -> dict:
    """La elección entre dos pesos (§ 27; P03 la usa con su orden, § 33). `reglas`: {brazo: regla contra la
    referencia}; `pesos`: {brazo: peso}; `preferencia`: los brazos en orden de preferencia, primero el cambio más chico
    (por defecto, el de P01: preferencia_p01); `regla_entre`: la regla del otro brazo contra el preferido (solo si
    mejoran los dos). Si mejoran los dos, se adopta el preferido salvo que el otro cumpla la regla contra él. Si mejora
    uno, ese. Si ninguno, queda `sin_cambio` (el valor de la referencia) en `clave`."""
    orden = preferencia or preferencia_p01(pesos)
    mejoran = [n for n in orden if reglas[n]["mejora"]]
    if not mejoran:
        adopta, motivo = None, f"ningún peso mejora: queda peso {sin_cambio:g}"
    elif len(mejoran) == 1:
        adopta, motivo = mejoran[0], "mejora uno solo"
    else:
        primero, otro = mejoran[0], mejoran[-1]
        if regla_entre is None:
            raise ValueError("mejoran los dos: hace falta la regla del otro peso contra el preferido")
        adopta = otro if regla_entre["mejora"] else primero
        motivo = (f"mejoran los dos; {pesos[otro]:g} cumple la regla contra {pesos[primero]:g}" if regla_entre["mejora"]
                  else f"mejoran los dos; {pesos[otro]:g} no cumple la regla contra {pesos[primero]:g}: el cambio más chico")
    return {"mejoran": sorted(mejoran, key=lambda n: pesos[n]), "adopta": adopta,
            clave: pesos[adopta] if adopta else sin_cambio, "motivo": motivo}


def tiempo_binario(informe: dict) -> dict:
    t = [h["entrenar_s"] for h in informe["resultado"] if h.get("origen") == "fabrica" and h["objetivo"] == "binary"]
    return {"mediana_binario_s": float(np.median(t)) if t else None, "modelos": len(t),
            "maquina": informe.get("maquina"), "hilos": informe.get("hilos")}


def actualizar(n: str, man: dict, ev_bin: dict) -> None:
    """sha256 fabricados y corte del binario en el catálogo versionado del brazo (el multiclase queda el de cf01)."""
    cat = K.cargar(K.archivo(n))
    sha = {m["archivo"]: m["sha256"] for e in man["estrategias"] for m in e["modelos"]}
    for e in cat["estrategias"]:
        if e["objetivo"] != "binary":
            continue
        for m in e["modelos"]:
            m["sha256"] = sha[m["archivo"]]
        r = ev_bin
        e["corte"] = {"tipo": "fraccion_clientes", "fraccion": r["corte_recomendado"],
                      "redondeo": "techo(fraccion · n) (evaluacion.ganancia.envios)",
                      "procedimiento": (f"{r['procedimiento']} del ensamble de 20 (PLAN_PRUEBAS.md § 13–14 y § 27) con "
                                        f"los modelos de {n} y las variables tratadas"),
                      "minimax": r["corte_minimax"], "mve": r["corte_mve"], "tau": r["tau"],
                      "fuente": f"resultados/p01_peso_baja1.json → catalogos.{n}.binario.corte_recomendado",
                      "elegido_con": "201908 y 201909 (desarrollo; octubre bloqueado; nada de 2020)"}
    K.archivo(n).write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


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
    ens[a.referencia] = M.predecir(man[a.referencia], a.modelos, d, a.hilos)   # las dos: comprobación 2 y diagnóstico
    for n in a.brazos:
        ens[n] = M.predecir(solo(man[n], "binary"), a.modelos, d, a.hilos)
    for n, P in ens.items():
        ev[n] = {b: M.evaluar(P_, meta) for b, P_ in P.items()}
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
                "ganancia_en_corte_del_vigente": M.en_corte_de(ens[n][b], meta, ev_ref[b]["corte_recomendado"])}

    pesos = {n: peso_baja1(man[n]) for n in a.brazos}
    res = {"experimento": "p01_peso_baja1", "protocolo": "PLAN_PRUEBAS.md § 27",
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "tratamiento": cat_ref["tratamiento"],
           "mascara": {str(k): v for k, v in rotas.items()}, "meses": [str(m) for m in MESES], "tau": tau,
           "reutilizacion_cf01": M.comprobar_referencia(d, a.modelos, man[a.referencia], cat_ref, ev_ref, cortes_ref),
           "catalogos": {a.referencia: {"peso_baja1": 1.0, BIN: resumen(a.referencia, BIN), MULTI: resumen(a.referencia, MULTI)}},
           "regla": {}}
    for n in a.brazos:
        inf = a.modelos / f"fabrica_{n}.json"
        res["catalogos"][n] = {"peso_baja1": pesos[n], BIN: resumen(n, BIN),
                               "tiempo": tiempo_binario(json.loads(inf.read_text(encoding="utf-8"))) if inf.exists() else None}
        res["regla"][n] = regla_mejora(ev[n][BIN], ev_ref[BIN], tau)
    mejoran = sorted((n for n in a.brazos if res["regla"][n]["mejora"]), key=lambda n: pesos[n])
    entre = None
    if len(mejoran) > 1:
        entre = regla_mejora(ev[mejoran[0]][BIN], ev[mejoran[-1]][BIN], tau)
        res["regla_entre_pesos"] = {"brazo": mejoran[0], "referencia": mejoran[-1], **entre}
    res["decision"] = elegir(res["regla"], pesos, entre)
    adopta = res["decision"]["adopta"]
    if adopta:   # diagnóstico para la decisión aparte del rol del multiclase (no decide nada acá)
        res["diagnostico_multiclase_contra_binario_adoptado"] = regla_mejora(ev_ref[MULTI], ev[adopta][BIN], tau)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for n in a.brazos:
        print(f"{n} (BAJA+1 a {pesos[n]:g}): {'MEJORA' if res['regla'][n]['mejora'] else 'no mejora'}")
    print(f"decisión: {adopta or 'queda peso 1'} ({res['decision']['motivo']}); resumen en {mostrar(a.salida)}")
    if a.actualizar:
        for n in a.brazos:
            actualizar(n, man[n], ev[n][BIN])
            print(f"{mostrar(K.archivo(n))} actualizado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
