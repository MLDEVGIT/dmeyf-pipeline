"""S01 — el respaldo sin historia con variables rotas inyectadas (PLAN_PRUEBAS.md § 43, protocolo escrito antes de
calcular). Solo el binario; los cuatro pliegues del § 35; referencia cf01_m25 (su pool de 60 semillas, de R02).

Los meses sanos los mide experimentos/r01_pliegues (la regla de siempre: resultados/s01_sanos.json). Este script mide
los meses rotos: para cada escenario (un patrón de C02 en cero en el mes validado d o en el anterior, d − 1) y cada
pliegue, calcula las variables de d con la rotura (fabrica.vista_features con `inyectar`: la detección de calidad.py y
el tratamiento del manifiesto la ven como a una rotura real; la historia se corta en d) y puntúa:
  - el pool de cf01_m25 (60 semillas): la referencia R_d y el ruido σ_d, σ_S bajo esa misma rotura (ruido_nulo);
  - la fila 0b (cf01_m25_s2, las 20 semillas de los brazos): el control nulo de esas semillas bajo la rotura;
  - cada brazo (20 semillas, las de la fila 0b): la regla del § 35 contra el pool roto y la lectura pareada contra la
    fila 0b rota (mismas semillas y mismas filas: solo cambian las variables).
El escenario «limpio» (sin inyectar) es el control: su ruido es el de la etapa 1 de R02 y sus métricas, las de R02 y
las de s01_sanos.json.

Decisión (§ 43, escrita antes de calcular): un brazo «salva» en un escenario si cumple la regla del § 35 ahí (S > 2·σ_S
y ningún pliegue por debajo de −2·σ_d) con la fila 0b dentro de ±2·σ_S. Un brazo ENTRA (como tercera estrategia que
se muestra, sin decidir la salida) si salva en alguno de los DECISIVOS: 20 o 40 variables rotas en el mes validado,
que la corrida marcaría como mes degradado. Si entran los dos, entra el que pierde menos en los meses sanos.

Uso: python -m experimentos.s01_respaldo --modelos <dir>/pliegues [--hilos 8] [--escenarios limpio n40_d]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from evaluacion import pliegues as PL
from experimentos import r01_pliegues as R1
from pipeline_competencia02 import calidad
from pipeline_competencia02.config import RAIZ, mostrar
from pipeline_competencia02.features import meses_ventana

REFERENCIA, FILA_0B = "cf01_m25", "cf01_m25_s2"
BRAZOS = ("cf01_m25_sh", "cf01_m25_shr")
C02 = RAIZ / "resultados" / "c02_tratamiento.json"            # los patrones de C02 (PLAN_PRUEBAS.md § 23)
PATRONES = {"real": 7, "n9": 9, "n20": 20, "n40": 40}          # nombre -> cantidad de variables
CASOS = ("d", "d-1")                                          # el mes roto: el validado o el anterior
DECISIVOS = ("n20_d", "n40_d")                                # más rotas que el límite de degradación (10)
SANOS = RAIZ / "resultados" / "s01_sanos.json"                # la medición de los meses sanos (r01_pliegues)
R02 = RAIZ / "resultados" / "r02_pliegues.json"               # la fila 0b de R02, sin romper nada
SALIDA = RAIZ / "resultados" / "s01_rotos.json"


def patrones() -> dict[str, list[str]]:
    """Los patrones de C02, tal como quedaron en su resumen; con otros tamaños, error."""
    p = json.loads(C02.read_text(encoding="utf-8"))["patrones"]
    if {k: len(p.get(k, [])) for k in PATRONES} != PATRONES:
        raise SystemExit(f"{mostrar(C02)}: los patrones no son {PATRONES}")
    return {k: sorted(p[k]) for k in PATRONES}


def escenarios() -> list[str]:
    return ["limpio"] + [f"{p}_{c}" for p in PATRONES for c in CASOS]


def inyeccion(escenario: str, d: int, pat: dict) -> dict | None:
    """{mes: variables} del escenario en el pliegue d; None sin inyección. El mes roto es d o d − 1, y nunca un mes
    de train del pliegue (el último es d − 2)."""
    if escenario == "limpio":
        return None
    p, caso = escenario.split("_", 1)
    mes = d if caso == "d" else meses_ventana(d)[1]
    if mes <= max(PL.train_de(d)):
        raise ValueError(f"{escenario} en {d}: {mes} es un mes de train")
    return {mes: pat[p]}


def huellas(nombre: str, carpeta: Path) -> dict:
    """semilla -> huella de las filas con que la fábrica entrenó cada modelo (su informe)."""
    hechos = json.loads((carpeta / f"fabrica_{nombre}.json").read_text(encoding="utf-8"))["resultado"]
    return {h["semilla"]: (h.get("muestra") or {}).get("sha256_filas") for h in hechos}


def medir(escenario: str, modelos: Path, brazos, pat: dict, hilos: int) -> tuple[dict, dict]:
    """El escenario en los cuatro pliegues: (lo que se escribe, métricas por catálogo y pliegue)."""
    pool, meta, metrica, deteccion = {}, {}, {n: {} for n in (FILA_0B, *brazos)}, {}
    limite = calidad.umbrales()["limite_degradado"]
    for d in PL.CUATRO_PLIEGUES:
        iny, cache = inyeccion(escenario, d, pat), {}
        P_, b2, cli, man = R1.puntajes(REFERENCIA, modelos / str(d) / REFERENCIA, d, cache, hilos, inyectar=iny)
        if len(P_) != PL.TAM + PL.POOL or R1.semillas(man)[PL.TAM:] != R1.de(PL.SEMILLAS_POOL):
            raise SystemExit(f"{REFERENCIA} en {d}: no tiene las {PL.TAM} + {PL.POOL} semillas del protocolo")
        pool[d], meta[d] = P_[PL.TAM:], (b2, cli)
        if iny:   # lo que la detección vio de la rotura, como la corrida
            (mes, vs), = iny.items()
            rotas = set(cache[R1.clave_datos(man, iny)][3].get(mes, []))
            deteccion[str(d)] = {"mes": mes, "no_detectadas": sorted(set(vs) - rotas), "rotas_del_mes": len(rotas),
                                 "degradado": len(rotas) > limite}
        for n in (FILA_0B, *brazos):
            Pn, b2n, clin, mn = R1.puntajes(n, modelos / str(d) / n, d, cache, hilos, inyectar=iny)
            if R1.semillas(mn) != R1.de(PL.SEMILLAS_NUEVAS) or not np.array_equal(clin, cli):
                raise SystemExit(f"{n} en {d}: no usa las semillas de la fila 0b u otros clientes")
            metrica[n][d] = PL.ganancia_banda(Pn.mean(axis=0), b2n, clin)
        print(f"{escenario} {d}: listo", flush=True)
    nulo = PL.ruido_nulo(pool, meta)
    s = lambda x: {str(d): v for d, v in x.items()}  # noqa: E731
    fila0b = PL.regla(metrica[FILA_0B], nulo)
    out = {"inyeccion": {str(d): {str(m): len(v) for m, v in (inyeccion(escenario, d, pat) or {}).items()}
                         for d in PL.CUATRO_PLIEGUES},
           "deteccion": deteccion,
           "nulo": {**nulo, "referencia": s(nulo["referencia"]), "sigma": s(nulo["sigma"])},
           "fila_0b": {**fila0b, "diferencia": s(fila0b["diferencia"]), "metrica": s(metrica[FILA_0B]),
                       "dentro_de_k_sigma": bool(abs(fila0b["suma"]) <= PL.K * nulo["sigma_suma"])},
           "potencia": {f"{e / 1e6:g} M por mes": PL.potencia(e, nulo["sigma_suma"]) for e in R1.EFECTOS},
           "brazos": {}}
    for n in brazos:
        r = PL.regla(metrica[n], nulo)
        par = {d: metrica[n][d] - metrica[FILA_0B][d] for d in metrica[n]}
        out["brazos"][n] = {**r, "diferencia": s(r["diferencia"]), "metrica": s(metrica[n]),
                            "contra_fila_0b": {"diferencia": s(par), "suma": sum(par.values())},
                            "salva": bool(r["mejora"] and out["fila_0b"]["dentro_de_k_sigma"])}
    return out, nulo


def decidir(res: dict, brazos) -> dict:
    """La regla del § 43 sobre los escenarios medidos: qué brazo entra como respaldo, si alguno."""
    e = res["escenarios"]
    por_brazo = {n: {"salva_en": [x for x in DECISIVOS if e[x]["brazos"][n]["salva"]],
                     "suma_en_limpio": e["limpio"]["brazos"][n]["suma"]} for n in brazos}
    for v in por_brazo.values():
        v["entra"] = bool(v["salva_en"])
    entran = [n for n in brazos if por_brazo[n]["entra"]]
    elegido = max(entran, key=lambda n: por_brazo[n]["suma_en_limpio"]) if entran else None
    return {"por_brazo": por_brazo, "entra": elegido,
            "motivo": ("ningún brazo salva con 20 ni con 40 variables rotas en el mes validado: no entra ningún "
                       "respaldo" if not entran else f"{elegido} salva en {por_brazo[elegido]['salva_en']}"
                       + (" y pierde menos en los meses sanos que el otro" if len(entran) > 1 else ""))}


def controles(res: dict, nulo_limpio: dict | None, modelos: Path, brazos) -> dict:
    """Sin inyectar, la medición repite lo ya escrito; y cada brazo sortea las mismas filas que la fila 0b."""
    out = {}
    if nulo_limpio is not None:
        out["nulo_igual_a_la_etapa_1"] = R1.nulo_de_la_etapa_1(REFERENCIA, nulo_limpio)
        limpio = res["escenarios"]["limpio"]
        antes = json.loads(R02.read_text(encoding="utf-8"))["nulo_de_los_brazos"]["metrica"]
        out["fila_0b_igual_a_r02"] = {"ok": all(R1.casi_igual(limpio["fila_0b"]["metrica"][d], antes[d]) for d in antes)}
        sanos = json.loads(SANOS.read_text(encoding="utf-8"))["brazos"] if SANOS.exists() else {}
        out["brazos_iguales_a_sanos"] = {"ok": bool(sanos) and all(
            R1.casi_igual(limpio["brazos"][n]["metrica"][d], sanos[n]["metrica"][d])
            for n in brazos for d in sanos[n]["metrica"]), "archivo": mostrar(SANOS)}
    out["mismas_filas_que_la_fila_0b"] = {"ok": all(
        huellas(n, modelos / str(d) / n) == huellas(FILA_0B, modelos / str(d) / FILA_0B)
        and None not in huellas(n, modelos / str(d) / n).values() for n in brazos for d in PL.CUATRO_PLIEGUES)}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, required=True, help="carpeta con <mes>/<catálogo>/ por pliegue")
    ap.add_argument("--brazos", nargs="+", default=list(BRAZOS))
    ap.add_argument("--escenarios", nargs="+", choices=escenarios(), default=escenarios(),
                    help="un subconjunto, solo para probar: sin todos, no hay decisión")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--sin-controles", action="store_true", help="datos de prueba: sin comparar con lo ya escrito")
    a = ap.parse_args(argv)
    completo = set(a.escenarios) == set(escenarios()) and tuple(a.brazos) == BRAZOS
    if completo and not a.sin_controles and not SANOS.exists():
        raise SystemExit(f"falta {mostrar(SANOS)}: primero la medición de los meses sanos (s01_vm.sh evaluar)")
    t0, pat = time.perf_counter(), patrones()
    res = {"experimento": "s01_rotos", "protocolo": "PLAN_PRUEBAS.md § 43", "referencia": REFERENCIA,
           "fila_0b": FILA_0B, "brazos": list(a.brazos), "patrones": pat, "decisivos": list(DECISIVOS),
           "banda": list(PL.BANDA), "k": PL.K, "limite_degradado": calidad.umbrales()["limite_degradado"],
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "escenarios": {}}
    nulo_limpio = None
    for esc in a.escenarios:
        res["escenarios"][esc], nulo = medir(esc, a.modelos, a.brazos, pat, a.hilos)
        if esc == "limpio":
            nulo_limpio = nulo
        for n, b in res["escenarios"][esc]["brazos"].items():
            print(f"{esc} {n}: S {b['suma'] / 1e6:+.2f} M (±{PL.K * nulo['sigma_suma'] / 1e6:.2f}), contra la fila 0b "
                  f"{b['contra_fila_0b']['suma'] / 1e6:+.2f} M: {'SALVA' if b['salva'] else 'no salva'}", flush=True)
    if "limpio" in res["escenarios"]:   # cuánto le cuesta la rotura a la recomendada (descriptivo)
        r0 = res["escenarios"]["limpio"]["nulo"]["referencia"]
        for esc, x in res["escenarios"].items():
            x["costo_de_la_rotura"] = sum(x["nulo"]["referencia"][d] - r0[d] for d in r0)
    if not a.sin_controles:
        res["controles"] = controles(res, nulo_limpio if "limpio" in a.escenarios else None, a.modelos, a.brazos)
        fallan = [k for k, v in res["controles"].items() if not v["ok"]]
        if fallan:
            raise SystemExit(f"controles fallidos: {fallan}: {json.dumps(res['controles'], ensure_ascii=False)}")
    if completo:
        res["decision"] = decidir(res, a.brazos)
        print("decisión:", res["decision"]["motivo"], flush=True)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
