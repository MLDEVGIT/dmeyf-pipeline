"""R01 — regla de mejora con pliegues (PLAN_PRUEBAS.md § 35): mide el ruido nulo y la referencia en los cuatro
pliegues y aplica la regla a cada brazo. Solo el binario. Las fórmulas están en evaluacion/pliegues.py.

Entrada, en --modelos: una carpeta por mes de validación y catálogo, <mes>/<catálogo>/, con los modelos y el
manifiesto que dejó la fábrica para ese pliegue (estrategias_<catálogo>.json, con `fabrica.meses`):
  - el catálogo vigente (cf01) con 80 modelos (--semillas-extra 60): sus 20 semillas, que se puntúan como un brazo
    (fila 0, control nulo), y las 60 siguientes, el «pool» del ruido nulo y de la referencia, que ningún brazo usa;
  - cada brazo con sus 20.
Para cada pliegue y catálogo: se comprueba que el manifiesto dice el train del pliegue (pliegues.comprobar_ventana,
antes de leer la clase) y que cada archivo de modelo tiene el sha256 de ese manifiesto; se calculan las variables del
mes de validación con la historia cortada en ese mes y con el tratamiento, la limpieza, el relleno y los bloques de
variables del manifiesto (cf01_cortes.datos con un solo mes; la lista de variables es catalogo.predictores del
manifiesto), y se predice.

Lecturas de cada brazo:
  - contra la referencia del pool (la regla): Δ_d, S, intervalo;
  - contra cf01 con las mismas 20 semillas (descriptiva, no entra en la regla): por pliegue y sumada.
NO_ELEGIBLES: brazos declarados de antemano que se puntúan e informan pero no se adoptan por esta medición.

Controles (el script termina con error si fallan, salvo --sin-controles con datos de prueba):
  - 201908: el sha256 de las 20 semillas de cada catálogo es el del catálogo versionado (son los modelos publicados);
  - 201908: la ganancia del ensamble de las 20 semillas de cf01 en el corte de cf01 es la de
    resultados/cf01_cortes.json (datos, clase, modelos y orden son los de siempre);
  - las semillas de cf01 y del pool son las del protocolo (pliegues.SEMILLAS_BRAZO y SEMILLAS_POOL);
  - con --brazos: el ruido nulo y la referencia recalculados son los de la etapa 1
    (resultados/r01_pliegues_etapa1.json, PLAN_PRUEBAS § 36).
Un brazo recién derivado, sin modelos publicados (los de V01, § 38), no tiene el primer control: sus cuatro pliegues
se fabrican.

Antes de predecir se comprueba además que la lista de variables de los bloques del manifiesto es la que la fábrica
anotó (`fabrica.variables.sha256_nombres`) y que cada modelo tiene esos nombres, en ese orden.

Salida: resultados/r01_pliegues.json. Otro experimento (V01) pasa --salida, --experimento y --protocolo: con un brazo
sin modelos publicados, el script se niega a escribir el resumen de R01. Sin --brazos es la etapa 1 (ruido nulo,
referencia, potencia y fila 0).

Uso: python -m experimentos.r01_pliegues --modelos <dir>/pliegues [--brazos cf01_b305 …] [--hilos 8]
     python -m experimentos.r01_pliegues --modelos <dir>/pliegues --brazos cf01_vt cf01_vr cf01_ve \
            --salida resultados/v01_variables.json --experimento v01_variables --protocolo "PLAN_PRUEBAS.md § 38"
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
ETAPA_1 = RAIZ / "resultados" / "r01_pliegues_etapa1.json"   # σ y referencia escritos en el § 36
MES_PUBLICADO = 201908          # el pliegue cuyos modelos son los del catálogo publicado (train 201903–201906)
EFECTOS = (5e6, 10e6)           # potencia para +5 M y +10 M por mes
# Declarados antes de correr (PLAN_PRUEBAS § 35, punto 6): se puntúan y se informan, pero no se adoptan por esta medición.
NO_ELEGIBLES = {"cf01_ld": {
    "pliegues_contaminados": [201906, 201907],
    "motivo": ("la fecha de su cambio de definición (201906) se detectó con datos del mes validado (201906) o del "
               "anterior (201907), y en esos pliegues el brazo entrena con las dos columnas en NULL mientras la "
               "referencia entrena con la definición vieja y se puntúa con la nueva")}}


def binario(man: dict) -> dict:
    (e,) = [e for e in man["estrategias"] if e["objetivo"] == "binary"]
    return e


def puntajes(nombre: str, carpeta: Path, d: int, cache: dict, hilos: int) -> tuple:
    """(matriz semillas × clientes, es_baja2, clientes, manifiesto) del binario de `nombre` en el pliegue d.
    `carpeta` es la del catálogo en ese pliegue. Las variables son las del manifiesto: sus tratamientos y sus bloques."""
    man = json.loads((carpeta / f"estrategias_{nombre}.json").read_text(encoding="utf-8"))
    PL.comprobar_ventana((man.get("fabrica") or {}).get("meses"), d)   # candado: antes de leer la clase
    modelos = verificar_modelos(nombre, carpeta, man, d)
    bloques, pr = K.bloques(man), K.predictores(man)
    pred = [c for c, _ in pr["predictores"]]
    declarada = ((man.get("fabrica") or {}).get("variables") or {}).get("sha256_nombres")
    if declarada and declarada != pr["sha256_nombres"]:   # la lista con la que se fabricó es la que se va a calcular
        raise SystemExit(f"{nombre} en {d}: la lista de variables del manifiesto no es la de sus bloques {bloques}")
    clave = json.dumps([man.get("tratamiento"), man.get("limpieza"), man.get("relleno"), bloques], sort_keys=True)
    if clave not in cache:   # las variables del mes d, con la historia hasta d
        datos, _ = CF.datos(pred, man.get("tratamiento", "ninguno"), man.get("limpieza"), man.get("relleno"),
                            meses=(d,), bloques=bloques)
        cache[clave] = datos[d]
    X, clase, cli = cache[clave]
    ps = []
    for m in modelos:
        b = lgb.Booster(model_file=str(carpeta / m["archivo"]))
        if b.feature_name() != pred:   # como etapas/inferencia.py: mismas variables, en el mismo orden
            raise SystemExit(f"{nombre} en {d}: {m['archivo']} no se entrenó con las variables de su manifiesto")
        ps.append(b.predict(X, num_threads=hilos))
    return np.vstack(ps), clase == 2, cli, man


def verificar_modelos(nombre: str, carpeta: Path, man: dict, d: int) -> list[dict]:
    """Los modelos del binario del manifiesto, cada archivo comprobado contra su sha256: el que se carga es el que
    fabricó la fábrica para esa carpeta. También lo usa experimentos/a01_reajuste.py."""
    modelos = binario(man)["modelos"]
    for m in modelos:
        if not m.get("sha256") or K.sha256(carpeta / m["archivo"]) != m["sha256"]:
            raise SystemExit(f"{nombre} en {d}: {m['archivo']} no tiene el sha256 de su manifiesto")
    return modelos


def semillas(man: dict) -> list[int]:
    return [m["semilla"] for m in binario(man)["modelos"]]


def modelos_publicados(nombre: str, man: dict) -> bool | None:
    """¿Las 20 primeras semillas del manifiesto tienen el sha256 del catálogo versionado? None si el catálogo
    versionado no tiene modelos publicados (un brazo recién derivado: no hay con qué comparar)."""
    versionado = [m["sha256"] for m in binario(K.cargar(K.archivo(nombre)))["modelos"]]
    if not any(versionado):
        return None
    return [m["sha256"] for m in binario(man)["modelos"][:len(versionado)]] == versionado


def reproduce_cf01(P_: np.ndarray, es_baja2, cli) -> dict:
    """La ganancia de las 20 semillas de cf01 en el corte de cf01, contra cf01_cortes.json."""
    r = json.loads(CORTES_REF.read_text(encoding="utf-8"))["estrategias"]["binario"]
    esperada = r["por_mes"][str(MES_PUBLICADO)]
    g = G.curva(P_.mean(axis=0), es_baja2, cli)
    k = G.envios(r["corte_recomendado"], len(cli))
    return {"envios": [k, esperada["envios"]], "ganancia": [float(g[k - 1]), esperada["ganancia"]],
            "ok": bool(k == esperada["envios"] and float(g[k - 1]) == esperada["ganancia"])}


def nulo_de_la_etapa_1(nulo: dict) -> dict:
    """¿σ por pliegue, σ de la suma y la referencia recalculados son los de la etapa 1 (§ 36)? Mismos modelos, mismos
    datos y mismo sorteo: tienen que coincidir (tolerancia relativa 1e-9, por la aritmética de otra máquina)."""
    e1 = json.loads(ETAPA_1.read_text(encoding="utf-8"))["nulo"]
    pares = [(nulo["sigma_suma"], e1["sigma_suma"])]
    pares += [(nulo[k][d], e1[k][str(d)]) for k in ("sigma", "referencia") for d in nulo[k]]
    return {"archivo": mostrar(ETAPA_1), "ok": all(abs(a - b) <= 1e-9 * abs(b) for a, b in pares)}


def lectura(nombre: str, metrica: dict, nulo: dict, vigente: dict | None, mismas_semillas: bool) -> dict:
    """La regla contra la referencia del pool; la lectura pareada contra el vigente con sus 20 semillas (None para el
    vigente mismo); y la elegibilidad declarada en NO_ELEGIBLES."""
    r = PL.regla(metrica, nulo)
    out = {"metrica": {str(d): v for d, v in metrica.items()},
           **{**r, "diferencia": {str(d): v for d, v in r["diferencia"].items()}}}
    if vigente is not None:
        par = {d: metrica[d] - vigente[d] for d in sorted(metrica)}
        out["contra_vigente_mismas_semillas"] = {
            "diferencia": {str(d): v for d, v in par.items()}, "suma": sum(par.values()),
            "mismas_semillas": mismas_semillas, "entra_en_la_regla": False}
    declarado = NO_ELEGIBLES.get(nombre)
    out["elegible"] = declarado is None
    if declarado:
        out["no_elegible"] = declarado
    out["adoptable"] = bool(r["mejora"] and declarado is None)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modelos", type=Path, default=RUTAS.modelos / "pliegues",
                    help="carpeta con <mes>/<catálogo>/ por pliegue")
    ap.add_argument("--referencia", default=REFERENCIA, help="el catálogo vigente, con sus 20 semillas y el pool")
    ap.add_argument("--brazos", nargs="*", default=[])
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--experimento", default="r01_pliegues", help="nombre en el resumen (V01: v01_variables)")
    ap.add_argument("--protocolo", default="PLAN_PRUEBAS.md § 35", help="sección del protocolo (V01: … § 38)")
    ap.add_argument("--sin-controles", action="store_true", help="datos de prueba: sin los controles de 201908 y semillas")
    a = ap.parse_args(argv)
    # el resumen de R01 es de sus nueve brazos (modelos publicados en 201908): otro experimento no lo pisa
    ajenos = [n for n in a.brazos if n in K.CATALOGOS and not K.tiene_publicados(n)]
    if ajenos and (a.salida.resolve() == SALIDA.resolve() or a.experimento == "r01_pliegues"):
        ap.error(f"{ajenos} no son brazos de R01: hacen falta --salida y --experimento propios")
    t0 = time.perf_counter()
    todos = [a.referencia, *a.brazos]
    pool, meta, metrica, controles, pliegues = {}, {}, {n: {} for n in todos}, {"modelos_publicados": {}}, {}
    mismas = {n: True for n in a.brazos}
    for d in PL.VALIDACION:
        cache: dict = {}   # variables del mes, por tratamiento + limpieza + relleno; se libera al cambiar de pliegue
        for n in todos:
            P_, b2, cli, man = puntajes(n, a.modelos / str(d) / n, d, cache, a.hilos)
            if n == a.referencia:   # las 20 del catálogo (un brazo más) y, aparte, el pool
                if len(P_) != PL.TAM + PL.POOL:
                    raise SystemExit(f"{n} en {d}: {len(P_)} modelos; tienen que ser {PL.TAM} + {PL.POOL} del pool")
                meta[d], pool[d], P_ = (b2, cli), P_[PL.TAM:], P_[:PL.TAM]
                propias, del_pool = semillas(man)[:PL.TAM], semillas(man)[PL.TAM:]
                if d == MES_PUBLICADO and not a.sin_controles:
                    controles["reproduce_cf01_cortes"] = reproduce_cf01(P_, b2, cli)
                    controles["semillas_del_protocolo"] = bool(
                        propias == list(range(PL.SEMILLAS_BRAZO[0], PL.SEMILLAS_BRAZO[1] + 1))
                        and del_pool == list(range(PL.SEMILLAS_POOL[0], PL.SEMILLAS_POOL[1] + 1)))
            else:
                en_el_pool = sorted(set(semillas(man)) & set(del_pool))
                if en_el_pool:
                    raise SystemExit(f"{n} en {d}: usa semillas del pool de la referencia: {en_el_pool}")
                if len(P_) != PL.TAM or not np.array_equal(cli, meta[d][1]) or not np.array_equal(b2, meta[d][0]):
                    raise SystemExit(f"{n} en {d}: {len(P_)} semillas (tienen que ser {PL.TAM}) u otros clientes")
                mismas[n] &= semillas(man) == propias
            metrica[n][d] = PL.ganancia_banda(P_.mean(axis=0), *meta[d])
            if d == MES_PUBLICADO and not a.sin_controles:
                controles["modelos_publicados"][n] = modelos_publicados(n, man)
        pliegues[str(d)] = {"train": list(PL.train_de(d)), "clientes": int(len(meta[d][1])),
                            "baja2": int(meta[d][0].sum()), "semillas_pool": int(len(pool[d]))}
        print(f"{d}: train {PL.train_de(d)[0]}–{PL.train_de(d)[-1]}, pool de {len(pool[d])} semillas", flush=True)
    if not a.sin_controles and not (all(v is not False for v in controles["modelos_publicados"].values())
                                    and controles["reproduce_cf01_cortes"]["ok"] and controles["semillas_del_protocolo"]):
        raise SystemExit(f"controles fallidos: {json.dumps(controles)}")

    nulo = PL.ruido_nulo(pool, meta)
    if a.brazos and not a.sin_controles:   # los brazos se miden contra el ruido y la referencia ya escritos
        controles["nulo_igual_a_la_etapa_1"] = nulo_de_la_etapa_1(nulo)
        if not controles["nulo_igual_a_la_etapa_1"]["ok"]:
            raise SystemExit(f"el ruido nulo recalculado no es el de la etapa 1: {json.dumps(controles)}")
    jul = RUTAS.target_2019_jul
    res = {"experimento": a.experimento, "protocolo": a.protocolo,
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
           "banda": list(PL.BANDA), "k": PL.K, "pliegues": pliegues, "controles": controles,
           "entradas": {"target_2019_jul": {"archivo": mostrar(jul),
                                            "sha256": K.sha256(jul) if jul.exists() else None}},
           "nulo": {**nulo, "referencia": {str(d): v for d, v in nulo["referencia"].items()},
                    "sigma": {str(d): v for d, v in nulo["sigma"].items()},
                    "que_mide": "solo el ruido de las semillas de entrenamiento, no el de los meses"},
           "potencia": {f"{e / 1e6:g} M por mes": PL.potencia(e, nulo["sigma_suma"], pool=nulo["semillas"])
                        for e in EFECTOS}}
    # fila 0: el vigente con sus 20 semillas, puntuado como un brazo; su suma debería quedar dentro de ±K·σ_suma
    fila0 = lectura(a.referencia, metrica[a.referencia], nulo, None, True)
    res["vigente_como_brazo"] = {"catalogo": a.referencia, **fila0,
                                 "dentro_de_k_sigma": bool(abs(fila0["suma"]) <= PL.K * nulo["sigma_suma"])}
    res["brazos"] = {n: lectura(n, metrica[n], nulo, metrica[a.referencia], mismas[n]) for n in a.brazos}
    for r in res["brazos"].values():   # § 35: con el control nulo afuera no se adopta nada hasta entender por qué
        r["adoptable"] = bool(r["adoptable"] and res["vigente_como_brazo"]["dentro_de_k_sigma"])
    for n, r in [(a.referencia, fila0), *res["brazos"].items()]:
        print(f"{n}: suma {r['suma'] / 1e6:+.2f} M, intervalo [{r['intervalo'][0] / 1e6:+.2f}, "
              f"{r['intervalo'][1] / 1e6:+.2f}] M: {'MEJORA' if r['mejora'] else 'no mejora'}"
              f"{'' if r['elegible'] else ' (no elegible)'}", flush=True)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"σ de la suma {nulo['sigma_suma'] / 1e6:.2f} M; resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
