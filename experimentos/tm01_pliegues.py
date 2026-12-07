"""TM01 — nueva juzgada en cinco pliegues (PLAN_PRUEBAS.md § 47, cambio todos-los-meses). Solo 2019.

Desde la decisión del 7-dic, 201910 es el quinto pliegue (train 201903–201908). TM01 vuelve a juzgar, con la regla de
siempre sobre cinco pliegues (evaluacion/pliegues.py), los cuatro brazos declarados en BRAZOS: los que no mejoraron con
cuatro pliegues y cuyo mecanismo puede depender del largo del train. Los que no se vuelven a juzgar están en
NO_SE_VUELVEN_A_JUZGAR, con el motivo (§ 47, punto 3).

Reuso. Los modelos de los cuatro pliegues viejos no se vuelven a fabricar: son los de R02, H01 y EP01 (los baja
scripts/tm01_vm.sh). Su métrica en cada pliegue viejo tiene que ser la escrita en resultados/r02_pliegues.json,
h01_busqueda.json y ep01_podio.json (control `cuatro_pliegues_iguales`, tolerancia relativa 1e-9; si no, la medición
termina con error y nombra el brazo y el pliegue), y σ_d y R_d de los pliegues viejos, los de
resultados/r02_pliegues_etapa1.json (control `nulo_igual_a_la_etapa_1`). Solo el pliegue de 201910 es nuevo.

Etapa 1 (sin --brazos, `nulo`): la referencia cf01_m25 en los cinco pliegues (sus 20 semillas, fila 0, y el pool de
60), con los mismos 1.000 sorteos: σ_201910, σ_S5 (desvío de la suma de los cinco), σ_fuera3 (de la suma de 201908,
201909 y 201910), R_201910 y, con la lectura de cuatro pliegues ya publicada de cada brazo (S4), lo que la regla le pide
en 201910 (§ 47, puntos 6 y 7):
    U = 2·σ_S5 − S4                                   (condición 1 como umbral sobre Δ_201910)
    U3 = 2·σ_fuera3 − (Δ_201908 + Δ_201909)           (condición 3, solo los brazos de H01)
    P(pasar sin efecto en 201910) = 1 − Φ(max(U, U3) / (c·σ_201910)),   c = √((1 + 20/60)/2) ≈ 0,82
y la familia (cota de la unión), la potencia incondicional con cinco pliegues y la condicional (si el efecto verdadero
fuera la media de sus cuatro pliegues). Escribe resultados/tm01_etapa1.json, que se commitea ANTES de puntuar ningún
brazo en 201910. No escribe ninguna métrica de brazo.

Etapa 2 (--brazos): los mismos cálculos (tienen que dar la etapa 1 escrita) y cada brazo con la regla de cinco pliegues:
    1. S5 > 2·σ_S5;  2. Δ_d ≥ −2·σ_d en los cinco;  3. (cf01_m25_hr y cf01_m25_hb) S_fuera3 > 2·σ_fuera3.
rango_bz (½·rango(B) + ½·rango(Z), B = cf01_m25_s2, Z = cf01_m25_z, experimentos/ep01_podio) se recomienda solo si
además S40_5 > 0 (contra la media de ensambles de 40 semillas del pool). Un brazo es adoptable si mejora y las filas 0
(cf01_m25 con sus 20) y 0b (cf01_m25_s2) quedan dentro de ±2·σ_S5. `candidato`: el adoptable (y, si agrega modelos,
recomendado) de mayor S5, o None: entonces la receta del catálogo estático y del reentrenamiento es la de cf01_m25
(§ 47, punto 8). Un brazo sin modelos del pliegue de 201910 detiene la medición antes de puntuar nada.

Entrada, en --modelos: <mes>/<catálogo>/ con los modelos y el manifiesto de cada pliegue (como r01_pliegues).

Uso: python -m experimentos.tm01_pliegues --modelos <dir>/pliegues [--hilos 8]                   (etapa 1)
     python -m experimentos.tm01_pliegues --modelos <dir>/pliegues --brazos cf01_m25_hr cf01_m25_hb \\
            cf01_m25_b305 rango_bz                                                              (etapa 2)
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from evaluacion import pliegues as PL
from experimentos import ep01_podio as EP
from experimentos import r01_pliegues as R
from pipeline_competencia02.config import RAIZ, RUTAS, mostrar

REFERENCIA = "cf01_m25"
FILA_0B = "cf01_m25_s2"
CAMBIAN_LA_RECETA = ("cf01_m25_hr", "cf01_m25_hb")   # tarea 1.4: el reentrenamiento los entrena tal cual
NUEVO = 201910                    # el único pliegue que se fabrica (§ 47, punto 2)
RESULTADOS = RAIZ / "resultados"
ETAPA_1 = RESULTADOS / "tm01_etapa1.json"
SALIDA = RESULTADOS / "tm01_pliegues.json"
ETAPA_1_R02 = RESULTADOS / "r02_pliegues_etapa1.json"   # σ_d y R_d de los cuatro pliegues viejos
# Los brazos que se vuelven a juzgar, declarados antes de calcular (§ 47, punto 3): de qué resumen sale su lectura de
# cuatro pliegues y qué catálogos puntúa cada uno en cada pliegue.
BRAZOS = {
    "cf01_m25_hr": {"medicion": "H01, § 41–42", "resumen": "h01_busqueda.json", "catalogos": ("cf01_m25_hr",),
                    "por_que": "el número de rondas que conviene crece con las filas de train"},
    "cf01_m25_hb": {"medicion": "H01, § 41–42", "resumen": "h01_busqueda.json", "catalogos": ("cf01_m25_hb",),
                    "por_que": "min_data_in_leaf y las hojas escalan con la cantidad de datos; se buscaron con 2 y 3 "
                               "meses"},
    "cf01_m25_b305": {"medicion": "R02, § 39–40", "resumen": "r02_pliegues.json", "catalogos": ("cf01_m25_b305",),
                      "por_que": "las BAJA+3 pesan distinto con más meses"},
    "rango_bz": {"medicion": "EP01, § 45–46", "resumen": "ep01_podio.json", "catalogos": (FILA_0B, "cf01_m25_z"),
                 "por_que": "la deriva en pesos que corrige el rango crece con la distancia entre train y mes"},
}
DE_BUSQUEDA = tuple(R.DE_BUSQUEDA)          # cf01_m25_hr y cf01_m25_hb: además, la condición 3 sobre FUERA_TM01
AGREGAN_MODELOS = EP.AGREGAN_MODELOS         # rango_bz: además, S40_5 > 0 para recomendarlo
NO_SE_VUELVEN_A_JUZGAR = {
    "cf01_m25_sh": "S01 (§ 44): el respaldo pierde de 14 a 27 veces σ_S; un modelo sin historia",
    "cf01_m25_shr": "S01 (§ 44): ídem",
    "rango_bm": "EP01 (§ 46): −12,69 M con 201907 vetando; el multiclase pierde contra el binario en los cuatro pliegues",
    "rango_de_semillas": "EP01 (§ 46): −8,74 M, descriptivo; una forma de promediar",
}
# Filas de control y su lectura de cuatro pliegues en el resumen de R02
FILAS = {"fila_0": (REFERENCIA, "vigente_como_brazo"), "fila_0b": (FILA_0B, "nulo_de_los_brazos")}
C_BRAZO = math.sqrt((1 + PL.TAM / PL.POOL) / 2)   # desvío de brazo − referencia en un pliegue, en unidades de σ_d
EFECTOS = R.EFECTOS


def phi(z: float) -> float:
    """Φ, la acumulada de la normal estándar."""
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def lectura_de_cuatro(resultados: Path = RESULTADOS) -> dict:
    """clave -> {"metrica": {d: M_d}, "diferencia": {d: Δ_d}, "suma": S4} de los cuatro pliegues viejos, tal como la
    escribieron R02, H01 y EP01 (los brazos y las filas 0 y 0b)."""
    leer = lambda nombre: json.loads((resultados / nombre).read_text(encoding="utf-8"))  # noqa: E731
    out = {}
    for b, spec in BRAZOS.items():
        r = leer(spec["resumen"])["brazos"][b]
        out[b] = {"metrica": r["metrica"], "diferencia": r["diferencia"], "suma": r["suma"]}
    r02 = leer("r02_pliegues.json")
    for k, (_, campo) in FILAS.items():
        out[k] = {"metrica": r02[campo]["metrica"], "diferencia": r02[campo]["diferencia"], "suma": r02[campo]["suma"]}
    return out


def cuatro_pliegues_iguales(metrica: dict, antes: dict) -> dict:
    """¿La métrica de cada brazo (y fila) en cada pliegue viejo es la escrita? Mismos modelos y mismos datos: tienen
    que coincidir. Si no, termina con error y nombra el brazo y el pliegue."""
    distintos = [(k, d) for k, m in metrica.items() for d in PL.CUATRO_PLIEGUES
                 if not R.casi_igual(m[d], antes[k]["metrica"][str(d)])]
    if distintos:
        raise SystemExit("cuatro_pliegues_iguales: la métrica no es la escrita en " + ", ".join(
            f"{k} {d} ({metrica[k][d]:.2f} contra {antes[k]['metrica'][str(d)]:.2f})" for k, d in distintos))
    return {"catalogos": sorted(metrica), "pliegues": list(PL.CUATRO_PLIEGUES), "ok": True}


def nulo_viejo_igual(nulo: dict, archivo: Path = ETAPA_1_R02) -> dict:
    """σ_d y R_d de los cuatro pliegues viejos, recalculados con los mismos sorteos, son los de la etapa 1 de R02 (el
    quinto pliegue no cambia las permutaciones de los otros). σ de la suma no se compara: es la de cinco."""
    e1 = json.loads(archivo.read_text(encoding="utf-8"))["nulo"]
    ok = all(R.casi_igual(nulo[k][d], e1[k][str(d)]) for k in ("sigma", "referencia") for d in PL.CUATRO_PLIEGUES)
    return {"archivo": mostrar(archivo), "ok": ok}


def nulo_igual_a_la_etapa_1(nulo: dict, archivo: Path = ETAPA_1) -> dict:
    """En la etapa 2: σ_d, R_d, σ_S5 y σ_fuera3 recalculados son los escritos en la etapa 1 de TM01."""
    if not archivo.exists():
        raise SystemExit(f"falta {mostrar(archivo)}: la etapa 1 se escribe y se commitea antes de puntuar ningún brazo "
                         "en 201910 (§ 47, punto 4)")
    e1 = json.loads(archivo.read_text(encoding="utf-8"))["nulo"]
    pares = [(nulo["sigma_suma"], e1["sigma_suma"]), (nulo["sigma_confirmacion"], e1["sigma_confirmacion"])]
    pares += [(nulo[k][d], e1[k][str(d)]) for k in ("sigma", "referencia") for d in PL.VALIDACION]
    return {"archivo": mostrar(archivo), "ok": all(R.casi_igual(x, y) for x, y in pares)}


def umbrales(nulo: dict, antes: dict) -> dict:
    """Lo que la regla le pide a cada brazo en 201910, dado lo ya visto (§ 47, puntos 6 y 7), con el error condicional
    (sin efecto en 201910) y la potencia condicional (si el efecto verdadero fuera la media de sus cuatro pliegues).
    Para los de H01 cuentan las dos condiciones: el umbral que manda es el mayor."""
    s5, s3, s10 = nulo["sigma_suma"], nulo["sigma_confirmacion"], nulo["sigma"][NUEVO]
    escala = C_BRAZO * s10   # desvío de Δ_201910 sin efecto
    out = {}
    for b in BRAZOS:
        s4 = antes[b]["suma"]
        u = PL.K * s5 - s4
        r = {"S4": s4, "U": u}
        manda = u
        if b in DE_BUSQUEDA:
            ya = sum(antes[b]["diferencia"][str(d)] for d in PL.FUERA_TM01 if d != NUEVO)
            r.update(U3=PL.K * s3 - ya, delta_201908_mas_201909=ya)
            manda = max(u, r["U3"])
        r["umbral_que_manda"] = manda
        r["p_pasar_sin_efecto"] = 1 - phi(manda / escala)
        r["potencia_si_el_efecto_es_su_media_de_cuatro"] = phi((s4 / len(PL.CUATRO_PLIEGUES) - manda) / escala)
        out[b] = r
    return out


def familia(nulo: dict, por_brazo: dict) -> dict:
    """Error de la familia: incondicional (cada brazo, P(S5 > 2·σ_S5) sin efecto; cota de la unión) y condicional a
    lo ya visto (la suma de los P(pasar sin efecto en 201910))."""
    una = PL.potencia(0.0, nulo["sigma_suma"], pliegues=len(PL.VALIDACION), pool=nulo["semillas"])
    return {"incondicional_por_brazo": una, "incondicional_familia": len(BRAZOS) * una,
            "condicional_familia": sum(r["p_pasar_sin_efecto"] for r in por_brazo.values()),
            "nota": "cota de la unión: los brazos comparten semillas y la fila 0b"}


def lectura(nombre: str, metrica: dict, nulo: dict, fila_0b: dict | None, antes: dict) -> dict:
    """La regla de cinco pliegues (con la condición 3 sobre FUERA_TM01 si es de H01), la pareada contra la fila 0b
    (descriptiva) y, al lado, la lectura de cuatro pliegues ya publicada."""
    r = PL.regla(metrica, nulo, de_busqueda=nombre in DE_BUSQUEDA, confirmacion=PL.FUERA_TM01)
    texto = lambda m: {str(d): v for d, v in m.items()}  # noqa: E731
    out = {"metrica": texto(metrica), **{**r, "diferencia": texto(r["diferencia"])},
           "delta_201910": r["diferencia"][NUEVO], "lectura_de_cuatro_pliegues": antes.get(nombre)}
    if "suma_confirmacion" in out:
        out["pliegues_de_la_condicion_3"] = list(PL.FUERA_TM01)
    if fila_0b is not None:
        par = {d: metrica[d] - fila_0b[d] for d in sorted(metrica)}
        out["contra_fila_0b"] = {"diferencia": texto(par), "suma": sum(par.values()), "entra_en_la_regla": False}
    return out


def controlar_brazos(brazos: list[str], modelos: Path) -> None:
    """Antes de puntuar nada: brazos declarados y, para cada uno, los modelos de sus catálogos en el pliegue de
    201910 (la regla no se aplica con cuatro)."""
    for b in brazos:
        if b in NO_SE_VUELVEN_A_JUZGAR:
            raise SystemExit(f"{b} no se vuelve a juzgar (§ 47, punto 3): {NO_SE_VUELVEN_A_JUZGAR[b]}")
        if b not in BRAZOS:
            raise SystemExit(f"{b} no es un brazo declarado de TM01: {sorted(BRAZOS)}")
        for c in BRAZOS[b]["catalogos"]:
            for d in PL.VALIDACION:
                if not (modelos / str(d) / c / f"estrategias_{c}.json").exists():
                    raise SystemExit(f"{b}: faltan los modelos de {c} en el pliegue de {d}; la regla de cinco pliegues "
                                     "no se aplica con menos")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues",
                    help="carpeta con <mes>/<catálogo>/ por pliegue")
    ap.add_argument("--brazos", nargs="*", default=[], help=f"etapa 2: {', '.join(BRAZOS)}")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, help="por defecto, resultados/tm01_etapa1.json o tm01_pliegues.json")
    ap.add_argument("--resultados", type=Path, default=RESULTADOS,
                    help="de dónde se leen los resúmenes de R02, H01 y EP01 (pruebas: otra carpeta)")
    ap.add_argument("--sin-controles", action="store_true", help="datos de prueba: sin los controles de reuso")
    a = ap.parse_args(argv)
    etapa_2 = bool(a.brazos)
    salida = a.salida or (SALIDA if etapa_2 else ETAPA_1)
    controlar_brazos(a.brazos, a.modelos)
    antes = lectura_de_cuatro(a.resultados)
    catalogos = sorted({c for b in a.brazos for c in BRAZOS[b]["catalogos"]} | ({FILA_0B} if etapa_2 else set()))
    t0 = time.perf_counter()
    pool, meta, pliegues = {}, {}, {}
    metrica = {k: {} for k in ["fila_0", *(["fila_0b", *a.brazos] if etapa_2 else [])]}
    nuevas, controles = R.de(PL.SEMILLAS_NUEVAS), {"semillas_del_protocolo": True, "muestras_distintas": None,
                                                   "mismas_filas": None}
    for d in PL.VALIDACION:
        cache: dict = {}   # variables del mes, por tratamiento, bloques y escala

        def leer(nombre):
            P_, b2, cli, man = R.puntajes(nombre, a.modelos / str(d) / nombre, d, cache, a.hilos)
            if d in meta and not (np.array_equal(cli, meta[d][1]) and np.array_equal(b2, meta[d][0])):
                raise SystemExit(f"{nombre} en {d}: otros clientes u otra clase que la referencia")
            return P_, R.semillas(man), (b2, cli), man

        P_ref, sem, meta[d], man = leer(REFERENCIA)
        if len(P_ref) != PL.TAM + PL.POOL:
            raise SystemExit(f"{REFERENCIA} en {d}: {len(P_ref)} modelos; tienen que ser {PL.TAM} + {PL.POOL}")
        controles["semillas_del_protocolo"] &= sem == R.de(PL.SEMILLAS_BRAZO) + R.de(PL.SEMILLAS_POOL)
        if d == NUEVO and not a.sin_controles:   # el pool de 201910 es nuevo: 60 muestras de CONTINUA distintas
            controles["muestras_distintas"] = R.muestras_distintas(REFERENCIA, a.modelos / str(d) / REFERENCIA, man)
        pool[d] = P_ref[PL.TAM:]
        metrica["fila_0"][d] = PL.ganancia_banda(P_ref[:PL.TAM].mean(axis=0), *meta[d])
        puntos = {}
        for c in catalogos:
            P_, sem, _, _ = leer(c)
            if sem != nuevas:   # los brazos y la fila 0b: las 20 semillas nuevas de R02, en su orden
                raise SystemExit(f"{c} en {d}: semillas {sem[:2]}…; tienen que ser {nuevas[0]}–{nuevas[-1]}")
            puntos[c] = P_.mean(axis=0)
        if etapa_2:
            metrica["fila_0b"][d] = PL.ganancia_banda(puntos[FILA_0B], *meta[d])
            for b in a.brazos:
                cs = BRAZOS[b]["catalogos"]
                score = EP.combinar(puntos[cs[0]], puntos[cs[1]]) if len(cs) == 2 else puntos[cs[0]]
                metrica[b][d] = PL.ganancia_banda(score, *meta[d])
            if d == NUEVO and "rango_bz" in a.brazos and not a.sin_controles:   # Z con las filas de B (§ 47, p. 10)
                otras = EP.mismas_filas(EP.huellas(a.modelos / str(d) / FILA_0B, FILA_0B, "binary"),
                                        EP.huellas(a.modelos / str(d) / "cf01_m25_z", "cf01_m25_z", "binary"), nuevas)
                controles["mismas_filas"] = {"ok": not otras, "semillas_distintas": otras}
        pliegues[str(d)] = {"train": list(PL.train_de(d)), "clientes": int(len(meta[d][1])),
                            "baja2": int(meta[d][0].sum()), "nuevo": d == NUEVO}
        print(f"{d}: train {PL.train_de(d)[0]}–{PL.train_de(d)[-1]}, {len(P_ref)} de la referencia"
              f"{', ' + ', '.join(catalogos) if catalogos else ''}", flush=True)
    nulo = PL.ruido_nulo(pool, meta, confirmacion=PL.FUERA_TM01)
    if not a.sin_controles:
        controles["nulo_igual_a_la_etapa_1"] = nulo_viejo_igual(nulo)
        if etapa_2:
            controles["nulo_igual_a_la_etapa_1_de_tm01"] = nulo_igual_a_la_etapa_1(nulo)
        controles["cuatro_pliegues_iguales"] = cuatro_pliegues_iguales(metrica, antes)   # termina si no
        fallan = [k for k in ("nulo_igual_a_la_etapa_1", "nulo_igual_a_la_etapa_1_de_tm01", "muestras_distintas",
                              "mismas_filas") if controles.get(k) is not None and not controles[k]["ok"]]
        fallan += [] if controles["semillas_del_protocolo"] else ["semillas_del_protocolo"]
        if fallan:
            raise SystemExit(f"controles fallidos: {fallan}: {json.dumps(controles, ensure_ascii=False)}")
    texto = lambda m: {str(d): v for d, v in m.items()}  # noqa: E731
    por_brazo = umbrales(nulo, antes)
    res = {"experimento": "tm01_pliegues" if etapa_2 else "tm01_etapa1", "protocolo": "PLAN_PRUEBAS.md § 47",
           "referencia": REFERENCIA, "fila_0b": FILA_0B, "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
           "banda": list(PL.BANDA), "k": PL.K, "pliegues": pliegues, "controles": controles,
           "nulo": {**nulo, "referencia": texto(nulo["referencia"]), "sigma": texto(nulo["sigma"]),
                    "sigma_fuera3": nulo["sigma_confirmacion"], "pliegues_fuera3": list(PL.FUERA_TM01)},
           "sigma_201910": nulo["sigma"][NUEVO], "R_201910": nulo["referencia"][NUEVO],
           "umbrales": por_brazo, "error_de_familia": familia(nulo, por_brazo),
           "potencia": {f"{e / 1e6:g} M por mes": PL.potencia(e, nulo["sigma_suma"], pliegues=len(PL.VALIDACION),
                                                                pool=nulo["semillas"]) for e in EFECTOS},
           "brazos_declarados": {b: {k: v for k, v in s.items() if k != "catalogos"} for b, s in BRAZOS.items()},
           "no_se_vuelven_a_juzgar": NO_SE_VUELVEN_A_JUZGAR}
    filas = {}
    for k in metrica if not etapa_2 else ("fila_0", "fila_0b"):
        f = lectura(k, metrica[k], nulo, None, antes)
        filas[k] = {**f, "catalogo": FILAS[k][0], "dentro_de_k_sigma": bool(abs(f["suma"]) <= PL.K * nulo["sigma_suma"])}
    res["filas_0"] = filas
    if etapa_2:
        compuerta = all(f["dentro_de_k_sigma"] for f in filas.values())
        r40 = EP.referencia_de(pool, meta)
        brazos = {}
        for b in a.brazos:
            r = lectura(b, metrica[b], nulo, metrica["fila_0b"], antes)
            r["U"], r["supera_U"] = por_brazo[b]["U"], bool(r["delta_201910"] > por_brazo[b]["U"])
            r["adoptable"] = bool(r["mejora"] and compuerta)
            if b in AGREGAN_MODELOS:
                d40 = {d: metrica[b][d] - r40[d] for d in metrica[b]}
                r["contra_40_semillas"] = {"diferencia": texto(d40), "suma": sum(d40.values()), "entra_en_la_regla": False}
                r["recomendado"] = EP.recomendado(b, r["adoptable"], sum(d40.values()))
            else:
                r["recomendado"] = r["adoptable"]
            brazos[b] = r
        # tarea 1.4 (§ 47, punto 8): solo los brazos que el reentrenamiento entrena tal cual cambian la receta; b305 y
        # rango_bz, si son recomendables, quedan registrados y van a un cambio siguiente
        recomendados = [b for b in brazos if brazos[b]["recomendado"] and b in CAMBIAN_LA_RECETA]
        res.update(compuerta=compuerta, referencia_40=texto(r40), brazos=brazos,
                   candidato=max(recomendados, key=lambda b: brazos[b]["suma"]) if recomendados else None)
        res["receta"] = res["candidato"] or REFERENCIA
    for k, r in [*filas.items(), *res.get("brazos", {}).items()]:
        print(f"{k}: S5 {r['suma'] / 1e6:+.2f} M, Δ_201910 {r['delta_201910'] / 1e6:+.2f} M: "
              f"{'MEJORA' if r['mejora'] else 'no mejora'}", flush=True)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"σ_201910 {nulo['sigma'][NUEVO] / 1e6:.2f} M, σ_S5 {nulo['sigma_suma'] / 1e6:.2f} M, σ_fuera3 "
          f"{nulo['sigma_confirmacion'] / 1e6:.2f} M; resumen en {mostrar(salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
