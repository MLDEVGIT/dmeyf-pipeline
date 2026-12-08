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
  - contra la referencia con las mismas 20 semillas (descriptiva, no entra en la regla): por pliegue y sumada.
NO_ELEGIBLES: brazos declarados de antemano que se puntúan e informan pero no se adoptan por esta medición.

R02 (PLAN_PRUEBAS.md § 39) es este mismo experimento con otra referencia, --referencia cf01_m25, y cuatro cosas más:
  - --nulo-brazos cf01_m25_s2 (fila 0b): la referencia fabricada con las 20 semillas NUEVAS de los brazos
    (pliegues.SEMILLAS_NUEVAS). Los brazos tienen que usar exactamente esas semillas (ni las del catálogo de la
    referencia ni las del pool); la lectura pareada de cada brazo es contra la fila 0b, no contra la fila 0; y si la
    fila 0 o la 0b quedan fuera de ±K·σ_S, ningún brazo es adoptable;
  - --descriptivos cf01: catálogos que se puntúan con sus 20 primeras semillas contra la referencia, fuera de la regla
    y nunca adoptables (su manifiesto puede traer además su propio pool, que no se usa);
  - CONDICIONADOS: un brazo que combina otros dos solo se puntúa junto con ellos; además de la regla se lee contra el
    mejor de los dos (`contra_el_mejor_componente`) y es adoptable solo si los dos mejoran y esa diferencia cumple;
  - --salida, --experimento y --protocolo propios: con otra referencia el script se niega a escribir el resumen de R01.

Controles (el script termina con error si fallan, salvo --sin-controles con datos de prueba):
  - 201908: el sha256 de las 20 semillas de cada catálogo es el del catálogo versionado (son los modelos publicados);
    un brazo recién derivado no tiene modelos publicados y el control no le aplica (queda en null);
  - 201908: la ganancia del ensamble de las 20 semillas de cf01 en el corte de cf01 es la de
    resultados/cf01_cortes.json (datos, clase, modelos y orden son los de siempre), si cf01 se puntúa;
  - en los cuatro pliegues, las semillas de la referencia y del pool son las del protocolo, en su orden
    (pliegues.SEMILLAS_BRAZO y SEMILLAS_POOL), y las de la fila 0b, pliegues.SEMILLAS_NUEVAS;
  - una referencia con muestreo de CONTINUA: los 60 modelos del pool de cada pliegue tienen, en el informe de la
    fábrica (fabrica_<catálogo>.json), la huella de sus filas, y las 60 son distintas. Si la fábrica se relanzó, los
    modelos reanudados no tienen huella y el control falla: el pliegue se rehace en una carpeta vacía;
  - una referencia que ya se puntuó en una medición anterior (ANTERIOR): la métrica por pliegue de cada catálogo que
    esté en las dos es la misma;
  - con brazos o descriptivos: el ruido nulo y la referencia recalculados son los de la etapa 1 escrita de esa
    referencia (ETAPA_1; la de cf01 es resultados/r01_pliegues_etapa1.json, PLAN_PRUEBAS § 36).
Un brazo recién derivado, sin modelos publicados (los de V01, § 38, y los de R02, § 39), no tiene el primer control:
sus cuatro pliegues se fabrican.

Antes de predecir se comprueba además que la lista de variables de los bloques del manifiesto es la que la fábrica
anotó (`fabrica.variables.sha256_nombres`) y que cada modelo tiene esos nombres, en ese orden.

Salida: resultados/r01_pliegues.json. Otro experimento (V01) pasa --salida, --experimento y --protocolo: con un brazo
sin modelos publicados, el script se niega a escribir el resumen de R01. Sin --brazos es la etapa 1 (ruido nulo,
referencia, potencia y fila 0).

H01 (PLAN_PRUEBAS.md § 41) puntúa sus brazos igual que R02 (--referencia cf01_m25 --nulo-brazos cf01_m25_s2), con
una cosa más: DE_BUSQUEDA declara los brazos cuya configuración se eligió con los pliegues de búsqueda (201906 y
201907); a esos la regla les agrega la condición 3 (pliegues.regla, de_busqueda=True): la suma de 201908 y 201909 tiene
que superar K·σ_confirmacion. Un catálogo cuyo binario dice en `hiperparametros_de` que salió de una búsqueda o de una
curva de rondas y no está en DE_BUSQUEDA (con esos meses) detiene la medición. σ_confirmacion (σ_fuera) sale del mismo
sorteo del pool (pliegues.ruido_nulo) y, con brazos de búsqueda, tiene que ser el de resultados/h01_nulo.json, escrito
antes de puntuar ningún brazo.

Uso: python -m experimentos.r01_pliegues --modelos <dir>/pliegues [--brazos cf01_b305 …] [--hilos 8]
     python -m experimentos.r01_pliegues --modelos <dir>/pliegues --brazos cf01_vt cf01_vr cf01_ve \
            --salida resultados/v01_variables.json --experimento v01_variables --protocolo "PLAN_PRUEBAS.md § 38"
     python -m experimentos.r01_pliegues --modelos <dir>/pliegues --referencia cf01_m25 --descriptivos cf01 \\
            --nulo-brazos cf01_m25_s2 --brazos cf01_m25_p05 cf01_m25_b305 --salida resultados/r02_pliegues.json --experimento r02_pliegues \\
            --protocolo "PLAN_PRUEBAS.md § 39"
     python -m experimentos.r01_pliegues --referencia cf01_m25 --comprobar-anterior     (antes de bajar nada)
     python -m experimentos.r01_pliegues --puede-fabricarse cf01_m25_p05_b305 --salida resultados/r02_pliegues.json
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
# Por referencia: el resumen de su etapa 1 (σ y R_d escritos antes de puntuar ningún brazo: § 36 y § 40) y, si antes
# fue un brazo, el resumen de esa medición (R02: cf01_m25 fue un brazo de R01).
ETAPA_1 = {"cf01": RAIZ / "resultados" / "r01_pliegues_etapa1.json",
           "cf01_m25": RAIZ / "resultados" / "r02_pliegues_etapa1.json"}
ANTERIOR = {"cf01_m25": RAIZ / "resultados" / "r01_pliegues.json"}
TOLERANCIA = 1e-9               # relativa, al comparar con un resumen escrito: la aritmética de otra máquina
MES_PUBLICADO = 201908          # el pliegue cuyos modelos son los del catálogo publicado (train 201903–201906)
EFECTOS = (5e6, 10e6)           # potencia para +5 M y +10 M por mes
# Declarados antes de correr (PLAN_PRUEBAS § 35, punto 6): se puntúan y se informan, pero no se adoptan por esta medición.
NO_ELEGIBLES = {"cf01_ld": {
    "pliegues_contaminados": [201906, 201907],
    "motivo": ("la fecha de su cambio de definición (201906) se detectó con datos del mes validado (201906) o del "
               "anterior (201907), y en esos pliegues el brazo entrena con las dos columnas en NULL mientras la "
               "referencia entrena con la definición vieja y se puntúa con la nueva")}}
# Declarado antes de fabricar (PLAN_PRUEBAS § 39, punto 5): el brazo que combina otros dos se fabrica solo si los dos
# mejoran, se puntúa junto con ellos y se lee además contra el mejor de los dos.
CONDICIONADOS = {"cf01_m25_p05_b305": ("cf01_m25_p05", "cf01_m25_b305")}
# Por referencia: el catálogo que es la referencia con las semillas de los brazos (fila 0b). Con esa referencia, los
# brazos no se puntúan sin él (§ 39, punto 3).
NULO_DE_BRAZOS = {"cf01_m25": "cf01_m25_s2"}
# Declarados antes de buscar (PLAN_PRUEBAS § 41, punto 6): brazos elegidos con los pliegues de búsqueda; se adoptan
# solo si además cumplen la condición 3 con los de confirmación.
DE_BUSQUEDA = {"cf01_m25_hr": {"etapa": "curva de rondas (etapa 2)", "pliegues_de_busqueda": list(PL.BUSQUEDA)},
               "cf01_m25_hb": {"etapa": "búsqueda de Optuna (etapa 3)", "pliegues_de_busqueda": list(PL.BUSQUEDA)}}
ORIGENES_DE_BUSQUEDA = ("curva de rondas", "búsqueda")   # valores de `hiperparametros_de.origen` que piden declararse
SIGMA_FUERA = RAIZ / "resultados" / "h01_nulo.json"     # σ_confirmacion escrito antes de puntuar los brazos de H01


def estrategia(man: dict, objetivo: str = "binary") -> dict:
    """La única estrategia del manifiesto con ese objetivo."""
    (e,) = [e for e in man["estrategias"] if e["objetivo"] == objetivo]
    return e


def binario(man: dict) -> dict:
    return estrategia(man, "binary")


def clave_datos(man: dict, inyectar: dict | None = None) -> str:
    """Dos catálogos con la misma clave usan las mismas variables del mes (la caché de `puntajes`). La escala de los
    montos va en la clave: las variables se llaman igual con y sin escala."""
    return json.dumps([man.get("tratamiento"), man.get("limpieza"), man.get("relleno"), K.bloques(man), K.escala(man),
                       {str(m): sorted(v) for m, v in (inyectar or {}).items()}], sort_keys=True)


def puntajes(nombre: str, carpeta: Path, d: int, cache: dict, hilos: int, primeros: int | None = None,
             objetivo: str = "binary", inyectar: dict | None = None, ventana=PL.comprobar_ventana) -> tuple:
    """(matriz semillas × clientes, es_baja2, clientes, manifiesto) de la estrategia de `objetivo` de `nombre` en el
    pliegue d. `carpeta` es la del catálogo en ese pliegue. Las variables son las del manifiesto: sus tratamientos, sus
    bloques y su escala de montos; una estrategia que declara `variables` (S01) predice con esas columnas
    (catalogo.predictores_de). `primeros`: solo los N primeros modelos del manifiesto (un descriptivo: sus 20
    semillas del catálogo, sin su pool). Un multiclase da la columna `columna_score` de su predicción (EP01: P(BAJA+2)).
    `inyectar`: {mes: variables} en cero antes de detectar y tratar (S01, PLAN_PRUEBAS.md § 43); la máscara de rotas
    que resultó queda en la caché, cuarto elemento. `ventana`: el candado de los meses de train (el de los pliegues;
    W01, PLAN_PRUEBAS.md § 47, pasa el suyo)."""
    man = json.loads((carpeta / f"estrategias_{nombre}.json").read_text(encoding="utf-8"))
    ventana((man.get("fabrica") or {}).get("meses"), d)   # candado: antes de leer la clase
    e = estrategia(man, objetivo)
    modelos = verificar_modelos(nombre, carpeta, man, d, objetivo)[:primeros]
    bloques, pr = K.bloques(man), K.predictores(man)
    pred = [c for c, _ in pr["predictores"]]
    declarada = ((man.get("fabrica") or {}).get("variables") or {}).get("sha256_nombres")
    if declarada and declarada != pr["sha256_nombres"]:   # la lista con la que se fabricó es la que se va a calcular
        raise SystemExit(f"{nombre} en {d}: la lista de variables del manifiesto no es la de sus bloques {bloques}")
    escala = K.escala(man)
    clave = clave_datos(man, inyectar)
    if clave not in cache:   # las variables del mes d, con la historia hasta d
        datos, rotas = CF.datos(pred, man.get("tratamiento", "ninguno"), man.get("limpieza"), man.get("relleno"),
                                meses=(d,), bloques=bloques, escala=escala, inyectar=inyectar)
        cache[clave] = (*datos[d], rotas)
    X, clase, cli, _ = cache[clave]
    pred_e = K.predictores_de(e, pred)   # S01: el respaldo predice con sus columnas
    if pred_e != pred:
        X = X[:, [pred.index(c) for c in pred_e]]
    ps = []
    for m in modelos:
        b = lgb.Booster(model_file=str(carpeta / m["archivo"]))
        if b.feature_name() != pred_e:   # como etapas/inferencia.py: mismas variables, en el mismo orden
            raise SystemExit(f"{nombre} en {d}: {m['archivo']} no se entrenó con las variables de su manifiesto")
        p = b.predict(X, num_threads=hilos)
        ps.append(p if p.ndim == 1 else p[:, e["columna_score"]])
    return np.vstack(ps), clase == 2, cli, man


def verificar_modelos(nombre: str, carpeta: Path, man: dict, d: int, objetivo: str = "binary") -> list[dict]:
    """Los modelos de la estrategia de `objetivo` del manifiesto, cada archivo comprobado contra su sha256: el que se
    carga es el que fabricó la fábrica para esa carpeta. También lo usa experimentos/a01_reajuste.py."""
    modelos = estrategia(man, objetivo)["modelos"]
    for m in modelos:
        if not m.get("sha256") or K.sha256(carpeta / m["archivo"]) != m["sha256"]:
            raise SystemExit(f"{nombre} en {d}: {m['archivo']} no tiene el sha256 de su manifiesto")
    return modelos


def de(rango: tuple[int, int]) -> list[int]:
    """(primera, última) -> la lista de semillas consecutivas."""
    return list(range(rango[0], rango[1] + 1))


def semillas(man: dict, objetivo: str = "binary") -> list[int]:
    return [m["semilla"] for m in estrategia(man, objetivo)["modelos"]]


def modelos_publicados(nombre: str, man: dict) -> bool | None:
    """¿Las 20 primeras semillas del manifiesto tienen el sha256 del catálogo versionado? None si el catálogo
    versionado no tiene modelos publicados (un brazo recién derivado: no hay con qué comparar)."""
    versionado = [m["sha256"] for m in binario(K.cargar(K.archivo(nombre)))["modelos"]]
    if not any(versionado):
        return None
    return [m["sha256"] for m in binario(man)["modelos"][:len(versionado)]] == versionado


def muestras_distintas(nombre: str, carpeta: Path, man: dict, desde: int = PL.TAM) -> dict | None:
    """Para una referencia con muestreo de CONTINUA: ¿cada modelo del pool de esta carpeta sorteó otras filas? Busca,
    para cada uno de los 60, la huella que la fábrica anotó al entrenarlo (`muestra.sha256_filas` en su informe) y
    exige las 60 y distintas. Un modelo reanudado o copiado no tiene huella: si la fábrica se relanzó sobre la
    carpeta, el control falla y lo dice. None si el catálogo no sortea filas. Es lo que hace que el ruido del pool
    incluya el del sorteo (PLAN_PRUEBAS § 39, punto 2). `desde`: dónde empieza el pool en el manifiesto (después de
    las 20 del catálogo; MB01 pasa 0: cf01_m25_c10 es solo el pool de 60)."""
    if (binario(man).get("muestreo_continua") or {}).get("fraccion", 1) >= 1:
        return None
    informe = carpeta / f"fabrica_{nombre}.json"
    if not informe.exists():
        return {"ok": False, "motivo": f"falta {informe.name}"}
    hechos = {h["archivo"]: h for h in json.loads(informe.read_text(encoding="utf-8"))["resultado"]}
    del_pool = [hechos.get(m["archivo"], {}) for m in binario(man)["modelos"][desde:]]
    huellas = [(h.get("muestra") or {}).get("sha256_filas") if h.get("origen") == "fabrica" else None for h in del_pool]
    sin = sum(h is None for h in huellas)
    out = {"del_pool": len(huellas), "con_huella": len(huellas) - sin, "distintas": len(set(huellas) - {None}),
           "ok": bool(len(huellas) == PL.POOL and not sin and len(set(huellas)) == len(huellas))}
    if sin:
        out["motivo"] = (f"{sin} modelos del pool sin huella en {informe.name}: la fábrica se relanzó sobre la carpeta "
                         "(los reanudados no la tienen); rehacer el pliegue en una carpeta vacía")
    return out


def reproduce_cf01(P_: np.ndarray, es_baja2, cli) -> dict:
    """La ganancia de las 20 semillas de cf01 en el corte de cf01, contra cf01_cortes.json."""
    r = json.loads(CORTES_REF.read_text(encoding="utf-8"))["estrategias"]["binario"]
    esperada = r["por_mes"][str(MES_PUBLICADO)]
    g = G.curva(P_.mean(axis=0), es_baja2, cli)
    k = G.envios(r["corte_recomendado"], len(cli))
    return {"envios": [k, esperada["envios"]], "ganancia": [float(g[k - 1]), esperada["ganancia"]],
            "ok": bool(k == esperada["envios"] and float(g[k - 1]) == esperada["ganancia"])}


def casi_igual(a: float, b: float) -> bool:
    return abs(a - b) <= TOLERANCIA * abs(b)


def nulo_de_la_etapa_1(referencia: str, nulo: dict) -> dict:
    """¿σ por pliegue, σ de la suma y la referencia recalculados son los de la etapa 1 de esa referencia? Mismos
    modelos, mismos datos y mismo sorteo: tienen que coincidir."""
    archivo = ETAPA_1.get(referencia)
    if archivo is None or not archivo.exists():
        raise SystemExit(f"{referencia}: falta el resumen de su etapa 1 ({mostrar(archivo) if archivo else 'ETAPA_1'}); "
                         "se escribe y se commitea antes de puntuar ningún brazo")
    e1 = json.loads(archivo.read_text(encoding="utf-8"))["nulo"]
    pares = [(nulo["sigma_suma"], e1["sigma_suma"])]
    pares += [(nulo[k][d], e1[k][str(d)]) for k in ("sigma", "referencia") for d in nulo[k]]
    return {"archivo": mostrar(archivo), "ok": all(casi_igual(x, y) for x, y in pares)}


def metricas_anteriores(referencia: str) -> dict:
    """catálogo -> métrica por pliegue del resumen de la medición en la que la referencia fue un brazo (ANTERIOR).
    Termina con error si ese resumen no la trae: se comprueba al empezar, antes de puntuar nada."""
    archivo = ANTERIOR[referencia]
    r = json.loads(archivo.read_text(encoding="utf-8")) if archivo.exists() else {"brazos": {}}
    antes = {n: b["metrica"] for n, b in r["brazos"].items()}
    if referencia not in antes:
        raise SystemExit(f"{mostrar(archivo)} no trae a {referencia}: hace falta el resumen de la medición en la que "
                         "fue un brazo (R01, etapa 2: PR #40, ya en main; actualizar la rama)")
    return {r["vigente_como_brazo"]["catalogo"]: r["vigente_como_brazo"]["metrica"], **antes}


def igual_a_la_medicion_anterior(referencia: str, metrica: dict) -> dict:
    """La referencia fue un brazo de otra medición con los mismos pliegues (ANTERIOR): cada catálogo puntuado ahora
    que esté en aquel resumen tiene que dar la misma métrica por pliegue (mismos modelos y mismos datos)."""
    antes = metricas_anteriores(referencia)
    iguales = {n: all(casi_igual(m[d], antes[n][str(d)]) for d in m) for n, m in metrica.items() if n in antes}
    peor = max((abs(m[d] - antes[n][str(d)]) for n, m in metrica.items() if n in antes for d in m), default=0.0)
    return {"archivo": mostrar(ANTERIOR[referencia]), "catalogos": iguales, "mayor_diferencia": peor,
            "ok": all(iguales.values())}


def puede_fabricarse(nombre: str, resultado: Path) -> list[str]:
    """Motivos por los que un brazo condicionado no se fabrica todavía (lista vacía: se puede). Un brazo sin
    condición siempre se puede. El condicionado necesita el resumen de la etapa 2 con sus dos componentes en
    `mejora` (§ 39, punto 5)."""
    if nombre not in CONDICIONADOS:
        return []
    if not resultado.exists():
        return [f"falta {mostrar(resultado)} (el resumen de la etapa 2, commiteado)"]
    brazos = json.loads(resultado.read_text(encoding="utf-8")).get("brazos", {})
    return [f"{c} no está en {mostrar(resultado)}" if c not in brazos else f"{c} no mejora"
            for c in CONDICIONADOS[nombre] if c not in brazos or not brazos[c]["mejora"]]


def contra_el_mejor(nombre: str, metrica: dict, brazos: dict, nulo: dict) -> dict:
    """Lectura que decide para un brazo condicionado (§ 39, punto 5): la regla de siempre, con la métrica del mejor
    de sus dos componentes (el de mayor S) en el lugar de la referencia. `brazos`: las lecturas de los componentes."""
    componentes = CONDICIONADOS[nombre]
    mejor = max(componentes, key=lambda c: brazos[c]["suma"])
    r = PL.regla(metrica[nombre], {**nulo, "referencia": metrica[mejor]})
    no_mejoran = [c for c in componentes if not brazos[c]["mejora"]]
    return {"componentes": list(componentes), "componentes_que_no_mejoran": no_mejoran, "mejor_componente": mejor,
            "diferencia": {str(d): v for d, v in r["diferencia"].items()}, "suma": r["suma"],
            "intervalo": r["intervalo"], "pliegues_que_vetan": r["pliegues_que_vetan"], "agrega": r["mejora"]}


def aplicar_condicionados(brazos: dict, metrica: dict, nulo: dict) -> None:
    """Agrega a cada brazo condicionado su lectura contra el mejor componente y decide. Corre después de la compuerta
    de las filas 0 y 0b (el `adoptable` de cada brazo ya la incluye). El combinado es adoptable solo si ya lo era, sus
    dos componentes mejoran y agrega. `candidato`: el combinado si es adoptable; si no, el mejor componente si los dos
    mejoran y ese es adoptable; si no, ninguno (None)."""
    for n, r in brazos.items():
        if n not in CONDICIONADOS:
            continue
        c = r["contra_el_mejor_componente"] = contra_el_mejor(n, metrica, brazos, nulo)
        r["adoptable"] = bool(r["adoptable"] and c["agrega"] and not c["componentes_que_no_mejoran"])
        mejor = c["mejor_componente"]
        c["candidato"] = (n if r["adoptable"] else
                          mejor if not c["componentes_que_no_mejoran"] and brazos[mejor]["adoptable"] else None)


def declarado_de_busqueda(nombre: str, man: dict) -> None:
    """Termina con error si el binario del manifiesto dice que sus hiperparámetros salieron de una búsqueda o de una
    curva de rondas y el brazo no está en DE_BUSQUEDA con esos mismos meses de búsqueda (§ 41, punto 6)."""
    h = binario(man).get("hiperparametros_de") or {}
    if h.get("origen") not in ORIGENES_DE_BUSQUEDA:
        return
    declarado = DE_BUSQUEDA.get(nombre)
    if declarado is None or [int(m) for m in h.get("meses_de_busqueda") or []] != declarado["pliegues_de_busqueda"]:
        raise SystemExit(f"{nombre}: su binario salió de «{h['origen']}» con los meses {h.get('meses_de_busqueda')} y "
                         f"no está declarado así en DE_BUSQUEDA: no se puntúa")


def sigma_fuera_de_h01(nulo: dict) -> dict:
    """¿El σ de la suma de los pliegues de confirmación recalculado es el que H01 escribió antes de puntuar?"""
    if not SIGMA_FUERA.exists():
        raise SystemExit(f"falta {mostrar(SIGMA_FUERA)}: σ_fuera se escribe y se commitea antes de puntuar los brazos "
                         "de búsqueda (§ 41, tarea 7.1)")
    antes = json.loads(SIGMA_FUERA.read_text(encoding="utf-8"))["nulo"]["sigma_confirmacion"]
    return {"archivo": mostrar(SIGMA_FUERA), "ok": casi_igual(nulo["sigma_confirmacion"], antes)}


def lectura(nombre: str, metrica: dict, nulo: dict, vigente: dict | None, mismas_semillas: bool) -> dict:
    """La regla contra la referencia del pool (con la condición 3 si es un brazo de DE_BUSQUEDA); la lectura pareada
    contra el vigente con sus 20 semillas (None para el vigente mismo); y la elegibilidad declarada en NO_ELEGIBLES."""
    r = PL.regla(metrica, nulo, de_busqueda=nombre in DE_BUSQUEDA)
    out = {"metrica": {str(d): v for d, v in metrica.items()},
           **{**r, "diferencia": {str(d): v for d, v in r["diferencia"].items()}}}
    if vigente is not None:
        par = {d: metrica[d] - vigente[d] for d in sorted(metrica)}
        out["contra_vigente_mismas_semillas"] = {
            "diferencia": {str(d): v for d, v in par.items()}, "suma": sum(par.values()),
            "mismas_semillas": mismas_semillas, "entra_en_la_regla": False}
    if nombre in DE_BUSQUEDA:
        out["de_busqueda"] = DE_BUSQUEDA[nombre]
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
    ap.add_argument("--nulo-brazos", help="fila 0b: la referencia con las semillas de los brazos (R02: cf01_m25_s2)")
    ap.add_argument("--comprobar-anterior", action="store_true",
                    help="solo comprueba que está el resumen de la medición anterior de la referencia, y termina")
    ap.add_argument("--puede-fabricarse", metavar="CATÁLOGO",
                    help="solo dice si ese brazo se puede fabricar según el resumen de --salida, y termina")
    ap.add_argument("--descriptivos", nargs="*", default=[],
                    help="catálogos puntuados con sus 20 primeras semillas, fuera de la regla (R02: cf01)")
    ap.add_argument("--hilos", type=int, default=8)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--experimento", default="r01_pliegues",
                    help="nombre en el resumen (V01: v01_variables; R02: r02_pliegues)")
    ap.add_argument("--protocolo", default="PLAN_PRUEBAS.md § 35",
                    help="sección del protocolo (V01: … § 38; R02: … § 39)")
    ap.add_argument("--sin-controles", action="store_true", help="datos de prueba: sin los controles de 201908 y semillas")
    a = ap.parse_args(argv)
    if a.puede_fabricarse:
        if motivos := puede_fabricarse(a.puede_fabricarse, a.salida):
            raise SystemExit(f"{a.puede_fabricarse} no se fabrica: {'; '.join(motivos)}")
        return 0
    if a.referencia in ANTERIOR and not a.sin_controles:   # al empezar: falla en segundos, no después de puntuar
        metricas_anteriores(a.referencia)
    if a.comprobar_anterior:
        return 0
    todos = [a.referencia, *([a.nulo_brazos] if a.nulo_brazos else []), *a.brazos, *a.descriptivos]
    if len(set(todos)) != len(todos):
        ap.error(f"catálogos repetidos entre la referencia, la fila 0b, los brazos y los descriptivos: {todos}")
    if a.brazos and not a.sin_controles and a.nulo_brazos != NULO_DE_BRAZOS.get(a.referencia):
        ap.error(f"con la referencia {a.referencia} los brazos se puntúan con --nulo-brazos "
                 f"{NULO_DE_BRAZOS.get(a.referencia)} (o sin él, si no tiene)")
    for n in a.brazos:   # un brazo condicionado no se puntúa sin sus componentes
        if n in CONDICIONADOS and not set(CONDICIONADOS[n]) <= set(a.brazos):
            ap.error(f"{n} se puntúa junto con {list(CONDICIONADOS[n])}")
    if a.referencia != REFERENCIA and a.salida.resolve() == SALIDA.resolve():
        ap.error(f"con la referencia {a.referencia} hacen falta --salida, --experimento y --protocolo propios: "
                 f"{mostrar(SALIDA)} es el resumen de R01")
    # el resumen de R01 es de sus nueve brazos (modelos publicados en 201908): otro experimento no lo pisa
    ajenos = [n for n in a.brazos if n in K.CATALOGOS and not K.tiene_publicados(n)]
    if ajenos and (a.salida.resolve() == SALIDA.resolve() or a.experimento == "r01_pliegues"):
        ap.error(f"{ajenos} no son brazos de R01: hacen falta --salida y --experimento propios")
    t0 = time.perf_counter()
    pool, meta, metrica, pliegues = {}, {}, {n: {} for n in todos}, {}
    controles: dict = {"modelos_publicados": {}, "muestras_distintas": {}, "semillas_del_protocolo": True}
    mismas = {n: True for n in a.brazos}
    for d in PL.CUATRO_PLIEGUES:
        cache: dict = {}   # variables del mes, por tratamiento + limpieza + relleno; se libera al cambiar de pliegue
        for n in todos:
            carpeta = a.modelos / str(d) / n
            P_, b2, cli, man = puntajes(n, carpeta, d, cache, a.hilos,
                                        primeros=PL.TAM if n in a.descriptivos else None)
            declarado_de_busqueda(n, man)   # H01: un brazo de búsqueda sin declarar no se puntúa
            if n == a.referencia:   # las 20 del catálogo (un brazo más) y, aparte, el pool
                if len(P_) != PL.TAM + PL.POOL:
                    raise SystemExit(f"{n} en {d}: {len(P_)} modelos; tienen que ser {PL.TAM} + {PL.POOL} del pool")
                meta[d], pool[d], P_ = (b2, cli), P_[PL.TAM:], P_[:PL.TAM]
                propias, del_pool = semillas(man)[:PL.TAM], semillas(man)[PL.TAM:]
                # en los cuatro pliegues: las semillas del protocolo, en su orden
                controles["semillas_del_protocolo"] &= propias == de(PL.SEMILLAS_BRAZO) and del_pool == de(PL.SEMILLAS_POOL)
                if not a.sin_controles and (sorteo := muestras_distintas(n, carpeta, man)) is not None:
                    controles["muestras_distintas"][str(d)] = sorteo
            elif n in a.descriptivos:   # sus 20 del catálogo; su pool, si lo tiene, son otros modelos y no se usa
                if len(P_) != PL.TAM or not np.array_equal(cli, meta[d][1]) or not np.array_equal(b2, meta[d][0]):
                    raise SystemExit(f"{n} en {d}: {len(P_)} semillas (tienen que ser {PL.TAM}) u otros clientes")
            else:
                en_el_pool = sorted(set(semillas(man)) & set(del_pool))
                if en_el_pool:
                    raise SystemExit(f"{n} en {d}: usa semillas del pool de la referencia: {en_el_pool}")
                if len(P_) != PL.TAM or not np.array_equal(cli, meta[d][1]) or not np.array_equal(b2, meta[d][0]):
                    raise SystemExit(f"{n} en {d}: {len(P_)} semillas (tienen que ser {PL.TAM}) u otros clientes")
                if not a.nulo_brazos:        # R01: los brazos usan las 20 del catálogo de la referencia
                    mismas[n] &= semillas(man) == propias
                elif n == a.nulo_brazos:     # fila 0b: semillas que no son ni las del catálogo ni las del pool
                    nuevas = semillas(man)
                    controles["semillas_del_protocolo"] &= nuevas == de(PL.SEMILLAS_NUEVAS)
                    if set(nuevas) & set(propias):
                        raise SystemExit(f"{n} en {d}: usa semillas del catálogo de la referencia")
                elif semillas(man) != nuevas:   # R02: cada brazo, exactamente las semillas de la fila 0b
                    raise SystemExit(f"{n} en {d}: no usa las semillas de la fila 0b ({a.nulo_brazos})")
            metrica[n][d] = PL.ganancia_banda(P_.mean(axis=0), *meta[d])
            if d == MES_PUBLICADO and not a.sin_controles:
                controles["modelos_publicados"][n] = modelos_publicados(n, man)
                if n == REFERENCIA:   # cf01, sea la referencia o un descriptivo: sus 20 semillas del catálogo
                    controles["reproduce_cf01_cortes"] = reproduce_cf01(P_, b2, cli)
        pliegues[str(d)] = {"train": list(PL.train_de(d)), "clientes": int(len(meta[d][1])),
                            "baja2": int(meta[d][0].sum()), "semillas_pool": int(len(pool[d]))}
        print(f"{d}: train {PL.train_de(d)[0]}–{PL.train_de(d)[-1]}, pool de {len(pool[d])} semillas", flush=True)
    nulo = PL.ruido_nulo(pool, meta)
    if not a.sin_controles:
        if a.referencia in ANTERIOR:
            controles["igual_a_la_medicion_anterior"] = igual_a_la_medicion_anterior(a.referencia, metrica)
        if a.brazos or a.descriptivos:   # se miden contra el ruido y la referencia ya escritos
            controles["nulo_igual_a_la_etapa_1"] = nulo_de_la_etapa_1(a.referencia, nulo)
        if set(a.brazos) & set(DE_BUSQUEDA):   # H01: y contra el σ_fuera ya escrito
            controles["sigma_confirmacion_igual_a_h01"] = sigma_fuera_de_h01(nulo)
        fallan = ([f"modelos_publicados de {n}" for n, v in controles["modelos_publicados"].items() if v is False]
                  + [f"muestras_distintas en {d}" for d, v in controles["muestras_distintas"].items() if not v["ok"]]
                  + [k for k in ("reproduce_cf01_cortes", "igual_a_la_medicion_anterior", "nulo_igual_a_la_etapa_1",
                                 "sigma_confirmacion_igual_a_h01")
                     if k in controles and not controles[k]["ok"]]
                  + ([] if controles["semillas_del_protocolo"] else ["semillas_del_protocolo"])
                  + ([] if a.referencia != REFERENCIA or "reproduce_cf01_cortes" in controles
                     else ["reproduce_cf01_cortes (no se calculó)"]))
        if fallan:
            raise SystemExit(f"controles fallidos: {fallan}: {json.dumps(controles, ensure_ascii=False)}")
    jul = RUTAS.target_2019_jul
    res = {"experimento": a.experimento, "protocolo": a.protocolo, "referencia": a.referencia,
           "inicio_utc": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
           "banda": list(PL.BANDA), "k": PL.K, "pliegues": pliegues, "controles": controles,
           "entradas": {"target_2019_jul": {"archivo": mostrar(jul),
                                            "sha256": K.sha256(jul) if jul.exists() else None}},
           "nulo": {**nulo, "referencia": {str(d): v for d, v in nulo["referencia"].items()},
                    "sigma": {str(d): v for d, v in nulo["sigma"].items()},
                    "que_mide": ("solo el ruido de las semillas de entrenamiento (si la referencia sortea filas, "
                                 "también el de ese sorteo: una muestra por semilla), no el de los meses")},
           "potencia": {f"{e / 1e6:g} M por mes": PL.potencia(e, nulo["sigma_suma"], pool=nulo["semillas"])
                        for e in EFECTOS}}
    if "sigma_confirmacion" in nulo:   # H01: la potencia de la condición 3 (dos pliegues)
        res["potencia_confirmacion"] = {f"{e / 1e6:g} M por mes": PL.potencia(e, nulo["sigma_confirmacion"], pliegues=2,
                                                                             pool=nulo["semillas"]) for e in EFECTOS}
    # fila 0: el vigente con sus 20 semillas, puntuado como un brazo; su suma debería quedar dentro de ±K·σ_suma
    fila0 = lectura(a.referencia, metrica[a.referencia], nulo, None, True)
    res["vigente_como_brazo"] = {"catalogo": a.referencia, **fila0,
                                 "dentro_de_k_sigma": bool(abs(fila0["suma"]) <= PL.K * nulo["sigma_suma"])}
    compuerta = res["vigente_como_brazo"]["dentro_de_k_sigma"]
    filas_0 = [(a.referencia, fila0)]
    par = a.referencia   # con qué ensamble se parea cada brazo: el que tiene sus mismas semillas
    if a.nulo_brazos:    # fila 0b: la referencia con las semillas de los brazos; el control nulo de esas semillas
        par, fila0b = a.nulo_brazos, lectura(a.nulo_brazos, metrica[a.nulo_brazos], nulo, None, True)
        res["nulo_de_los_brazos"] = {"catalogo": par, **fila0b,
                                     "dentro_de_k_sigma": bool(abs(fila0b["suma"]) <= PL.K * nulo["sigma_suma"])}
        compuerta = compuerta and res["nulo_de_los_brazos"]["dentro_de_k_sigma"]
        filas_0.append((par, fila0b))
    res["brazos"] = {n: lectura(n, metrica[n], nulo, metrica[par], mismas[n]) for n in a.brazos}
    for r in res["brazos"].values():   # § 35: con un control nulo afuera no se adopta nada hasta entender por qué
        r["contra_vigente_mismas_semillas"]["contra"] = par
        r["adoptable"] = bool(r["adoptable"] and compuerta)
    aplicar_condicionados(res["brazos"], metrica, nulo)   # § 39, punto 5
    # descriptivos: la misma cuenta, fuera de la regla y nunca adoptables
    res["descriptivos"] = {n: {**lectura(n, metrica[n], nulo, None, True),
                               "entra_en_la_regla": False, "adoptable": False} for n in a.descriptivos}
    for n, r in [*filas_0, *res["brazos"].items(), *res["descriptivos"].items()]:
        print(f"{n}: suma {r['suma'] / 1e6:+.2f} M, intervalo [{r['intervalo'][0] / 1e6:+.2f}, "
              f"{r['intervalo'][1] / 1e6:+.2f}] M: "
              f"{'descriptivo' if n in a.descriptivos else 'MEJORA' if r['mejora'] else 'no mejora'}"
              f"{'' if r['elegible'] else ' (no elegible)'}", flush=True)
        if "suma_confirmacion" in r:
            print(f"  confirmación (201908 + 201909): {r['suma_confirmacion'] / 1e6:+.2f} M, condición 3 "
                  f"{'cumple' if r['3_confirmacion_mayor_que_k_sigma'] else 'NO cumple'}", flush=True)
        if "contra_el_mejor_componente" in r:
            c = r["contra_el_mejor_componente"]
            print(f"  contra {c['mejor_componente']}: {c['suma'] / 1e6:+.2f} M: "
                  f"{'agrega' if c['agrega'] else 'no agrega'}; candidato {c['candidato']}", flush=True)
    res["segundos"] = round(time.perf_counter() - t0, 1)
    a.salida.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"σ de la suma {nulo['sigma_suma'] / 1e6:.2f} M; resumen en {mostrar(a.salida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
