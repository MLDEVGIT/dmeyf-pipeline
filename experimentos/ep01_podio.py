"""EP01 — dos modelos combinados por rangos (PLAN_PRUEBAS.md § 45). Solo 2019, los cuatro pliegues de R01 y la regla
del § 35 contra la referencia cf01_m25, con su pool, su ruido y su fila 0b de R02 (§ 40), sin reentrenarlos.

Brazos (score de cada cliente en el mes d; B = media de probabilidades de las 20 semillas del binario de la fila 0b,
cf01_m25_s2; rango(x) = posición en el mes de menor a mayor, con empates promediados, dividida por n):
    rango_bm = ½·rango(B) + ½·rango(Mc)   Mc: P(BAJA+2) del multiclase de cf01_m25_s2mc (E04)
    rango_bz = ½·rango(B) + ½·rango(Z)    Z: binario de cf01_m25_z, con los montos en rango de cero fijo (E03)
Los dos segundos modelos usan las mismas 20 semillas que B y, por eso, las mismas filas (control `mismas_filas`).

Descriptivos (fuera de la regla, nunca adoptables): Mc solo, Z solo y B con la media de los rangos de cada semilla.
Para cada brazo, además: la lectura pareada contra la fila 0b y S40, la suma de sus diferencias contra la media de
ensambles de 40 semillas del pool (un brazo promedia 40 modelos). rango_bz agrega modelos a la corrida: se recomienda
adoptarlo solo si además S40 > 0.

Entrada, en --modelos: <mes>/<catálogo>/ con los modelos y el manifiesto de cada pliegue: cf01_m25 (80: sus 20 y el
pool de 60) y cf01_m25_s2 (20), los de R02; cf01_m25_s2mc y cf01_m25_z (20 cada uno), los de EP01.

Controles (termina con error si alguno falla, salvo --sin-controles con datos de prueba): el ruido y la referencia
recalculados son los de la etapa 1 de R02; la métrica de las filas 0 y 0b es la de resultados/r02_pliegues.json; las
semillas son las del protocolo; por semilla, cada segundo modelo entrenó con las filas del binario de la fila 0b
(huella del informe de la fábrica); y todos los catálogos de un pliegue puntúan los mismos clientes con la misma clase.

Uso: python -m experimentos.ep01_podio --modelos <dir>/pliegues [--hilos 8]
Salida: resultados/ep01_podio.json.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from evaluacion import pliegues as PL
from experimentos import r01_pliegues as R
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

REFERENCIA = "cf01_m25"
FILA_0B = "cf01_m25_s2"
SEGUNDO = {"rango_bm": ("cf01_m25_s2mc", "multiclass"),    # brazo -> (catálogo, objetivo) del segundo modelo
           "rango_bz": ("cf01_m25_z", "binary")}
DESCRIPTIVO = {"multiclase": "rango_bm", "cero_fijo": "rango_bz"}   # el segundo modelo solo
AGREGAN_MODELOS = ("rango_bz",)   # en la corrida suman 20 modelos: se recomiendan solo con S40 > 0 (§ 45, punto 4)
PESO = 0.5                        # del rango de B; fijo de antemano (§ 45, punto 1)
TAM_40 = 40
ANTERIOR = RAIZ / "resultados" / "r02_pliegues.json"
SALIDA = RAIZ / "resultados" / "ep01_podio.json"


def rango(x: np.ndarray) -> np.ndarray:
    """Posición de cada valor de menor a mayor, con empates promediados, dividida por n: en (0, 1]."""
    return rankdata(x, method="average") / len(x)


def combinar(a: np.ndarray, b: np.ndarray, peso: float = PESO) -> np.ndarray:
    return peso * rango(a) + (1 - peso) * rango(b)


def rango_de_semillas(P_: np.ndarray) -> np.ndarray:
    """La media de los rangos de cada semilla (descriptivo), en vez de la media de sus probabilidades."""
    return np.mean([rango(p) for p in P_], axis=0)


def referencia_de(pool: dict, meta: dict, tam: int = TAM_40, sorteos: int = PL.SORTEOS,
                  semilla: int = PL.SEMILLA_SORTEO) -> dict:
    """R40_d: la media de M_d de los ensambles de `tam` semillas del pool, las `tam` primeras de cada permutación del
    mismo sorteo que pliegues.ruido_nulo (mismo generador, misma semilla)."""
    rng, n = np.random.default_rng(semilla), len(next(iter(pool.values())))
    suma = {d: 0.0 for d in pool}
    for _ in range(sorteos):
        elegidas = rng.permutation(n)[:tam]
        for d in pool:
            suma[d] += PL.ganancia_banda(pool[d][elegidas].mean(axis=0), *meta[d])
    return {d: s / sorteos for d, s in suma.items()}


def recomendado(brazo: str, adoptable: bool, s40: float) -> bool:
    """Adoptable y, si en la corrida agrega modelos, además mejor que 40 semillas del mismo binario (S40 > 0)."""
    return bool(adoptable and (brazo not in AGREGAN_MODELOS or s40 > 0))


def huellas(carpeta: Path, nombre: str, objetivo: str) -> dict:
    """semilla -> huella de las filas con que la fábrica entrenó cada modelo de `objetivo` (informe de la fábrica)."""
    informe = json.loads((carpeta / f"fabrica_{nombre}.json").read_text(encoding="utf-8"))
    return {h["semilla"]: (h.get("muestra") or {}).get("sha256_filas")
            for h in informe["resultado"] if h["objetivo"] == objetivo and h.get("origen") == "fabrica"}


def mismas_filas(base: dict, otro: dict, semillas: list[int]) -> list[int]:
    """Las semillas en que el segundo modelo no tiene huella o no entrenó con las filas del binario de la fila 0b."""
    return [s for s in semillas if base.get(s) is None or otro.get(s) != base[s]]


def igual_a_r02(metrica: dict) -> dict:
    """La métrica por pliegue de la fila 0 y de la fila 0b es la que escribió R02 (mismos modelos, mismos datos)."""
    r = json.loads(ANTERIOR.read_text(encoding="utf-8"))
    antes = {"fila_0": r["vigente_como_brazo"]["metrica"], "fila_0b": r["nulo_de_los_brazos"]["metrica"]}
    iguales = {k: all(R.casi_igual(metrica[k][d], antes[k][str(d)]) for d in metrica[k]) for k in antes}
    return {"archivo": mostrar(ANTERIOR), "filas": iguales, "ok": all(iguales.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues",
                    help="carpeta con <mes>/<catálogo>/ por pliegue")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--sin-controles", action="store_true", help="datos de prueba: sin los controles contra R02")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    nuevas = R.de(PL.SEMILLAS_NUEVAS)
    claves = ["fila_0", "fila_0b", *SEGUNDO, *DESCRIPTIVO, "rango_de_semillas"]
    pool, meta, metrica, pliegues = {}, {}, {k: {} for k in claves}, {}
    controles: dict = {"semillas_del_protocolo": True, "mismas_filas": {}}
    for d in PL.CUATRO_PLIEGUES:
        cache: dict = {}   # variables del mes, por tratamiento, bloques y escala

        def leer(nombre, objetivo="binary"):
            P_, b2, cli, man = R.puntajes(nombre, a.modelos / str(d) / nombre, d, cache, a.hilos, objetivo=objetivo)
            if d in meta and not (np.array_equal(cli, meta[d][1]) and np.array_equal(b2, meta[d][0])):
                raise SystemExit(f"{nombre} en {d}: otros clientes u otra clase que la referencia")
            return P_, R.semillas(man, objetivo), (b2, cli)

        P_ref, sem_ref, meta[d] = leer(REFERENCIA)
        if len(P_ref) != PL.TAM + PL.POOL:
            raise SystemExit(f"{REFERENCIA} en {d}: {len(P_ref)} modelos; tienen que ser {PL.TAM} + {PL.POOL}")
        controles["semillas_del_protocolo"] &= sem_ref == R.de(PL.SEMILLAS_BRAZO) + R.de(PL.SEMILLAS_POOL)
        pool[d] = P_ref[PL.TAM:]
        P_b, sem_b, _ = leer(FILA_0B)
        segundo = {}
        for brazo, (nombre, objetivo) in SEGUNDO.items():
            segundo[brazo], sem, _ = leer(nombre, objetivo)
            if sem != sem_b or sem_b != nuevas:   # mismas semillas que B, y son las nuevas de R02
                raise SystemExit(f"{nombre} en {d}: semillas {sem[:2]}…; tienen que ser las de {FILA_0B}: "
                                 f"{nuevas[0]}–{nuevas[-1]}")
            if not a.sin_controles:   # mismas semillas y mismas filas que B
                otras = mismas_filas(huellas(a.modelos / str(d) / FILA_0B, FILA_0B, "binary"),
                                     huellas(a.modelos / str(d) / nombre, nombre, objetivo), nuevas)
                controles["mismas_filas"][f"{nombre} {d}"] = not otras
                if otras:
                    raise SystemExit(f"{nombre} en {d}: las semillas {otras} no entrenaron con las filas de {FILA_0B}")
        B = P_b.mean(axis=0)
        scores = {"fila_0": P_ref[:PL.TAM].mean(axis=0), "fila_0b": B, "rango_de_semillas": rango_de_semillas(P_b)}
        for brazo, P2 in segundo.items():
            scores[brazo] = combinar(B, P2.mean(axis=0))
        for desc, brazo in DESCRIPTIVO.items():
            scores[desc] = segundo[brazo].mean(axis=0)
        for k, s in scores.items():
            metrica[k][d] = PL.ganancia_banda(s, *meta[d])
        pliegues[str(d)] = {"train": list(PL.train_de(d)), "clientes": int(len(meta[d][1])),
                            "baja2": int(meta[d][0].sum())}
        print(f"{d}: {len(P_ref)} modelos de la referencia, 20 de {FILA_0B} y de cada segundo modelo", flush=True)
    nulo = PL.ruido_nulo(pool, meta)
    r40 = referencia_de(pool, meta)
    if not a.sin_controles:
        controles["nulo_igual_a_la_etapa_1"] = R.nulo_de_la_etapa_1(REFERENCIA, nulo)
        controles["igual_a_r02"] = igual_a_r02(metrica)
        fallan = [k for k in ("nulo_igual_a_la_etapa_1", "igual_a_r02") if not controles[k]["ok"]]
        fallan += [] if controles["semillas_del_protocolo"] else ["semillas_del_protocolo"]
        if fallan:
            raise SystemExit(f"controles fallidos: {fallan}: {json.dumps(controles, ensure_ascii=False)}")
    texto = lambda m: {str(d): v for d, v in m.items()}  # noqa: E731
    filas = {}   # las filas 0 y 0b de R02: si alguna queda fuera de ±K·σ_S, ningún brazo es adoptable
    for k in ("fila_0", "fila_0b"):
        f = R.lectura(k, metrica[k], nulo, None, True)
        filas[k] = {**f, "dentro_de_k_sigma": bool(abs(f["suma"]) <= PL.K * nulo["sigma_suma"])}
    compuerta = all(f["dentro_de_k_sigma"] for f in filas.values())
    brazos = {}
    for k in SEGUNDO:
        r = R.lectura(k, metrica[k], nulo, metrica["fila_0b"], True)
        r["contra_vigente_mismas_semillas"]["contra"] = FILA_0B
        d40 = {d: metrica[k][d] - r40[d] for d in metrica[k]}
        r["contra_40_semillas"] = {"diferencia": texto(d40), "suma": sum(d40.values()), "entra_en_la_regla": False}
        r["adoptable"] = bool(r["adoptable"] and compuerta)
        r["recomendado"] = recomendado(k, r["adoptable"], sum(d40.values()))
        brazos[k] = r
    recomendados = [k for k in brazos if brazos[k]["recomendado"]]
    res = {"experimento": "ep01_podio", "protocolo": "PLAN_PRUEBAS.md § 45", "referencia": REFERENCIA,
           "fila_0b": FILA_0B, "segundos_modelos": {k: list(v) for k, v in SEGUNDO.items()}, "peso": PESO,
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "banda": list(PL.BANDA), "k": PL.K,
           "pliegues": pliegues, "controles": controles,
           "nulo": {**nulo, "referencia": texto(nulo["referencia"]), "sigma": texto(nulo["sigma"])},
           "referencia_40": texto(r40), "filas_0": filas, "compuerta": compuerta, "brazos": brazos,
           "descriptivos": {k: {**R.lectura(k, metrica[k], nulo, None, True), "entra_en_la_regla": False,
                                "adoptable": False} for k in (*DESCRIPTIVO, "rango_de_semillas")},
           "candidato": max(recomendados, key=lambda k: brazos[k]["suma"]) if recomendados else None}
    for k, r in [*filas.items(), *brazos.items(), *res["descriptivos"].items()]:
        extra = f", S40 {r['contra_40_semillas']['suma'] / 1e6:+.2f} M" if k in brazos else ""
        print(f"{k}: suma {r['suma'] / 1e6:+.2f} M{extra}: "
              f"{'descriptivo' if k in res['descriptivos'] else 'MEJORA' if r['mejora'] else 'no mejora'}", flush=True)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"candidato: {res['candidato']}; resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
