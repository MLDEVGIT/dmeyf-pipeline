"""R01 — regla de mejora con pliegues (PLAN_PRUEBAS.md § 35): mide la referencia y su ruido nulo en los cuatro
pliegues y aplica la regla a cada brazo. Solo el binario. Las fórmulas están en evaluacion/pliegues.py.

Entrada, en --modelos: una carpeta por mes de validación (201906, 201907, 201908, 201909) con los modelos y el
manifiesto que dejó la fábrica para ese pliegue (estrategias_<catálogo>.json, con `fabrica.meses`):
  - la referencia (cf01) con 60 semillas (--semillas-extra 40);
  - cada brazo con sus 20.
Para cada pliegue y catálogo: se comprueba que el manifiesto dice el train del pliegue (pliegues.comprobar_ventana,
antes de leer la clase), se calculan las variables del mes de validación con la historia cortada en ese mes y con el
tratamiento, la limpieza y el relleno del manifiesto (cf01_cortes.datos con un solo mes), y se predice.

Controles (el script termina con error si fallan, salvo --sin-controles con datos de prueba):
  - 201908: el sha256 de las 20 primeras semillas de cada catálogo es el del catálogo versionado (son los modelos
    publicados, no otros);
  - 201908: la ganancia del ensamble de las 20 primeras semillas de la referencia en el corte de cf01 es la de
    resultados/cf01_cortes.json (datos, clase, modelos y orden son los de siempre).

Salida: resultados/r01_pliegues.json. Sin --brazos es la etapa 1 (referencia, ruido nulo y potencia).

Uso: python -m experimentos.r01_pliegues --modelos <dir>/pliegues [--brazos cf01_b305 …] [--hilos 8]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np

from evaluacion import ganancia as G
from evaluacion import pliegues as PL
from experimentos import cf01_cortes as CF
from pipeline_competencia02 import catalogo as K
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

REFERENCIA = "cf01"
SALIDA = RAIZ / "resultados" / "r01_pliegues.json"
CORTES_REF = RAIZ / "resultados" / "cf01_cortes.json"
MES_PUBLICADO = 201908          # el pliegue cuyos modelos son los del catálogo publicado (train 201903–201906)
EFECTOS = (5e6, 10e6)           # potencia para +5 M y +10 M por mes


def binario(man: dict) -> dict:
    (e,) = [e for e in man["estrategias"] if e["objetivo"] == "binary"]
    return e


def puntajes(nombre: str, carpeta: Path, d: int, pred: list[str], cache: dict, hilos: int) -> tuple:
    """(matriz semillas × clientes, es_baja2, clientes, manifiesto) del binario de `nombre` en el pliegue d."""
    man = json.loads((carpeta / f"estrategias_{nombre}.json").read_text(encoding="utf-8"))
    PL.comprobar_ventana((man.get("fabrica") or {}).get("meses"), d)   # candado: antes de leer la clase
    clave = json.dumps([man.get("tratamiento"), man.get("limpieza"), man.get("relleno")], sort_keys=True)
    if clave not in cache:   # las variables del mes d, con la historia hasta d
        datos, _ = CF.datos(pred, man.get("tratamiento", "ninguno"), man.get("limpieza"), man.get("relleno"),
                            meses=(d,))
        cache[clave] = datos[d]
    X, clase, cli = cache[clave]
    P_ = np.vstack([lgb.Booster(model_file=str(carpeta / m["archivo"])).predict(X, num_threads=hilos)
                    for m in binario(man)["modelos"]])
    return P_, clase == 2, cli, man


def modelos_publicados(nombre: str, man: dict) -> bool:
    """¿Las 20 primeras semillas del manifiesto tienen el sha256 del catálogo versionado?"""
    versionado = [m["sha256"] for m in binario(K.cargar(K.archivo(nombre)))["modelos"]]
    return [m["sha256"] for m in binario(man)["modelos"][:len(versionado)]] == versionado


def reproduce_cf01(P_: np.ndarray, es_baja2, cli) -> dict:
    """La ganancia de las 20 primeras semillas de la referencia en el corte de cf01, contra cf01_cortes.json."""
    r = json.loads(CORTES_REF.read_text(encoding="utf-8"))["estrategias"]["binario"]
    esperada = r["por_mes"][str(MES_PUBLICADO)]
    g = G.curva(P_[:PL.TAM].mean(axis=0), es_baja2, cli)
    k = G.envios(r["corte_recomendado"], len(cli))
    return {"envios": [k, esperada["envios"]], "ganancia": [float(g[k - 1]), esperada["ganancia"]],
            "ok": bool(k == esperada["envios"] and float(g[k - 1]) == esperada["ganancia"])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues", help="carpeta con una subcarpeta por mes")
    ap.add_argument("--referencia", default=REFERENCIA)
    ap.add_argument("--brazos", nargs="*", default=[])
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--sin-controles", action="store_true", help="datos de prueba: sin los dos controles de 201908")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    pred = [c for c, _ in json.loads(K.PREDICTORES.read_text(encoding="utf-8"))["predictores"]]
    ref, meta, metrica, controles, pliegues = {}, {}, {n: {} for n in a.brazos}, {}, {}
    for d in PL.VALIDACION:
        cache: dict = {}   # variables del mes, por tratamiento + limpieza + relleno; se libera al cambiar de pliegue
        ref[d], b2, cli, man = puntajes(a.referencia, a.modelos / str(d), d, pred, cache, a.hilos)
        meta[d] = (b2, cli)
        pliegues[str(d)] = {"train": list(PL.train_de(d)), "clientes": int(len(cli)), "baja2": int(b2.sum()),
                            "semillas_referencia": int(len(ref[d]))}
        if d == MES_PUBLICADO and not a.sin_controles:
            controles = {"modelos_publicados": {a.referencia: modelos_publicados(a.referencia, man)},
                         "reproduce_cf01_cortes": reproduce_cf01(ref[d], b2, cli)}
        for n in a.brazos:
            P_, b2_n, cli_n, man_n = puntajes(n, a.modelos / str(d), d, pred, cache, a.hilos)
            if len(P_) != PL.TAM or not np.array_equal(cli_n, cli) or not np.array_equal(b2_n, b2):
                raise SystemExit(f"{n} en {d}: {len(P_)} semillas (tienen que ser {PL.TAM}) u otros clientes")
            metrica[n][d] = PL.ganancia_banda(P_.mean(axis=0), b2, cli)
            if d == MES_PUBLICADO and not a.sin_controles:
                controles["modelos_publicados"][n] = modelos_publicados(n, man_n)
        print(f"{d}: train {PL.train_de(d)[0]}–{PL.train_de(d)[-1]}, {len(ref[d])} semillas de referencia", flush=True)
    if not a.sin_controles and not (all(controles["modelos_publicados"].values())
                                    and controles["reproduce_cf01_cortes"]["ok"]):
        raise SystemExit(f"controles de {MES_PUBLICADO} fallidos: {json.dumps(controles)}")

    nulo = PL.ruido_nulo(ref, meta)
    res = {"experimento": "r01_pliegues", "protocolo": "PLAN_PRUEBAS.md § 35",
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
           "banda": list(PL.BANDA), "k": PL.K, "pliegues": pliegues, "controles": controles,
           "nulo": {**nulo, "referencia": {str(d): v for d, v in nulo["referencia"].items()},
                    "sigma": {str(d): v for d, v in nulo["sigma"].items()},
                    "que_mide": "solo el ruido de las semillas de entrenamiento, no el de los meses",
                    # descriptivo: el ensamble de las 20 semillas del catálogo y el de todas, contra la referencia
                    "primeras_20": {str(d): PL.ganancia_banda(ref[d][:PL.TAM].mean(axis=0), *meta[d]) for d in ref},
                    "todas": {str(d): PL.ganancia_banda(ref[d].mean(axis=0), *meta[d]) for d in ref}},
           "potencia": {f"{e / 1e6:g} M por mes": PL.potencia(e, nulo["sigma_suma"], pool=nulo["semillas"])
                        for e in EFECTOS},
           "brazos": {}}
    for n in a.brazos:
        r = PL.regla(metrica[n], nulo)
        res["brazos"][n] = {"metrica": {str(d): v for d, v in metrica[n].items()},
                            **{**r, "diferencia": {str(d): v for d, v in r["diferencia"].items()}}}
        print(f"{n}: suma {r['suma'] / 1e6:+.2f} M, intervalo [{r['intervalo'][0] / 1e6:+.2f}, "
              f"{r['intervalo'][1] / 1e6:+.2f}] M: {'MEJORA' if r['mejora'] else 'no mejora'}", flush=True)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"σ de la suma {nulo['sigma_suma'] / 1e6:.2f} M; resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
