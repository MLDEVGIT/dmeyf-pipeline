"""Catálogo de estrategias del pipeline mensual, armado a partir de modelos ya entrenados.

Catálogos (CATALOGOS), cada uno con un binario y un multiclase de peso 1, 300 rondas, sin optimización:
  e01          catalogo/estrategias.json             E01, 5 semillas, target versión 1 (experimento_sampling/03). Se conserva.
  tc01         catalogo/estrategias_tc01.json        TC01, 5 semillas, target versión 2 (evaluacion/target.py).
  cf01         catalogo/estrategias_cf01.json        ce02 con el tratamiento último valor; cortes 2,40 % / 2,575 %. De la clase hasta la v5; se pide por nombre.
  ce02         catalogo/estrategias_ce02.json        CE02, 20 + 20 semillas, cortes MVE 2,35 % / 2,725 %. CANDIDATO.
  ce02_b20m10  catalogo/estrategias_ce02_b20m10.json CE02, binario 20 + multiclase 10 (semillas 0–9). Respaldo de tiempo.
  cf01_m50     catalogo/estrategias_cf01_m50.json    cf01 con muestreo de CONTINUA f = 0,5 (peso 2). Brazo de M01.
  cf01_m25     catalogo/estrategias_cf01_m25.json    cf01 con muestreo de CONTINUA f = 0,25 (peso 4). Activo del 6 al 7-dic (activar-cf01-m25).
  cf01_m10     catalogo/estrategias_cf01_m10.json    cf01 con muestreo de CONTINUA f = 0,1 (peso 10). Exploratorio de M01.
  ce02_m25     catalogo/estrategias_ce02_m25.json    ce02 (sin tratar) con muestreo f = 0,25. Control de fidelidad de M01 (5.4).
  cf01_p03     catalogo/estrategias_cf01_p03.json    cf01 con el binario a BAJA+1 peso 0,3 (multiclase de cf01). Brazo de P01.
  cf01_p05     catalogo/estrategias_cf01_p05.json    cf01 con el binario a BAJA+1 peso 0,5 (multiclase de cf01). Brazo de P01.
  cf01_lt      catalogo/estrategias_cf01_lt.json     cf01 con la limpieza de cierre de trimestre. Brazo de L01, paso 1.
  cf01_ltd     catalogo/estrategias_cf01_ltd.json    cf01 con cierre de trimestre y cambio de definición. L01, paso 2.
  cf01_ld      catalogo/estrategias_cf01_ld.json     cf01 con el cambio de definición solo. L01, paso 2 si el 1 no se adopta.
  cf01_i1      catalogo/estrategias_cf01_i1.json     cf01 con los faltantes rellenados con el último valor. Brazo de I01.
  cf01_i2      catalogo/estrategias_cf01_i2.json     cf01_i1 y la mediana de train para lo que queda. Brazo de I01.
  cf01_b3025   catalogo/estrategias_cf01_b3025.json  cf01 con el binario y BAJA+3 (201903–201905) a peso 0,25. Brazo de P03.
  cf01_b305    catalogo/estrategias_cf01_b305.json   cf01 con el binario y BAJA+3 (201903–201905) a peso 0,5. Brazo de P03.
  cf01_vt      catalogo/estrategias_cf01_vt.json     cf01 con el bloque de variables «tendencia». Brazo de V01.
  cf01_vr      catalogo/estrategias_cf01_vr.json     cf01 con el bloque de variables «razones». Brazo de V01.
  cf01_ve      catalogo/estrategias_cf01_ve.json     cf01 con el bloque de variables «evento». Brazo de V01.
  cf01_rj      catalogo/estrategias_cf01_rj.json     cf01 (mismos modelos y huellas) más una alternativa de reajuste mensual.
  cf01_m25_p05, cf01_m25_b305, cf01_m25_p05_b305     cf01_m25 con el binario a BAJA+1 peso 0,5, con BAJA+3 a peso 0,5, y
                                                     con los dos (este, solo si los otros dos mejoran). Brazos de R02,
                                                     con 20 semillas nuevas. cf01_m25_s2: cf01_m25 con esas semillas.
  cf01_m25_sh, cf01_m25_shr                          cf01_m25_s2 con menos variables: solo las 152 del mes (sin lags ni
                                                     deltas), y además sin las 10 que la detección marcó rotas en
                                                     201901–201905. Brazos de S01 (modelo-de-respaldo, PLAN_PRUEBAS.md § 43).
  cf01_m25_rs  catalogo/estrategias_cf01_m25_rs.json cf01_m25 y, como tercera estrategia, el respaldo (el brazo de S01
                                                     que entre, `con_respaldo`). Se registra y se deriva solo después
                                                     de S01.
Variables por estrategia (modelo-de-respaldo): una estrategia puede declarar `variables` ({"solo_mes": true,
"excluidas": [...]}); entrena y puntúa con esa parte de la lista del catálogo (`predictores_de`), en su orden. Sin el
campo, todas, como siempre. Una estrategia con `respaldo: true` es una alternativa más: no decide la salida.
  cf01_m25_t10                                       la receta de cf01_m25 entrenada con toda la clase de 2019,
                                                     201903–201910 (`meses_train`); cortes heredados de cf01_m25; sin
                                                     validación propia (todos-los-meses, PLAN_PRUEBAS.md § 47).
  cf01_m25_t10_rj                                    cf01_m25_t10 (mismos modelos y huellas) con el binario reentrenado
                                                     en cada corrida como RECOMENDACIÓN y el estático como sustituta.
                                                     ACTIVO desde el 7-dic (todos-los-meses, tarea 9.1).
  cf01_m25_hr, cf01_m25_hb                           cf01_m25 con las rondas de la curva de H01 (k*) y con los
                                                     hiperparámetros y rondas de la búsqueda de H01 (PLAN_PRUEBAS.md
                                                     § 41); con las semillas nuevas de R02. Se derivan de los
                                                     resultados versionados de H01, después de escribirlos.
  cf01_m25_c10                                       el binario de cf01_m25 con el 10 % de CONTINUA (peso 10) y 60
                                                     semillas nuevas; multiclase de cf01_m25. Brazo de MB01, solo para
                                                     los pliegues (modelos-mas-baratos, PLAN_PRUEBAS.md § 49).
Roles: binario = RECOMENDACIÓN PROVISIONAL, score P(BAJA+1 ∪ BAJA+2); multiclase = ALTERNATIVA, score P(BAJA+2).
Un catálogo puede tener más alternativas (n-estrategias): `validar` exige al menos dos estrategias, exactamente una
recomendada y ids distintos.
En tc01 los roles salen de la decisión registrada en su resumen (regla de E02 aplicada a los modelos corregidos);
CE02 no los reevaluó y los conserva.

Cada estrategia = N modelos (una semilla cada uno) + promedio de probabilidades + corte por fracción de clientes.
La fracción se lee del resumen versionado del experimento:
  e01, tc01: resultados.<brazo>.corte.fraccion (minimax; e01: resultados/e02_peso_baja1.json, que reproduce E01;
             tc01: resultados/tc01_target_corregido.json);
  ce02*:     recomendacion.<brazo>.corte_recomendado de resultados/ce02_ensambles_20.json (mínimo volumen equivalente
             del ensamble de 20, PLAN_PRUEBAS.md § 13–14). El minimax queda registrado al lado (binario 3,675 %).
Las semillas de ce02* son un prefijo de la lista registrada antes de entrenar (resultados/ce02_composicion.json,
ensambles anidados): 20 = índices 0–19, 10 = índices 0–9.

Los modelos de E01 se guardaron sin nombres de features. Acá se copian con la línea `feature_names`
reemplazada (en bytes, sin tocar los árboles) y se verifica que la copia prediga exactamente igual.
Las copias van a RUTAS.modelos/<id>/ (fuera del repo). El índice versionado es catalogo/estrategias.json
y la lista ordenada de predictores con sus tipos es catalogo/predictores.json.

Desde el 28-nov los manifiestos versionados de tc01, ce02 y ce02_b20m10 son los de la fábrica (entrenamiento.fabrica,
desde el crudo, con los sha256 de esos modelos); cada modelo conserva en `sha256_equipo` el de la notebook de Martín.
Los modelos viven en el bucket (gs://…/catalogo/<nombre>/): `bajar` los copia a RUTAS.modelos y verifica cada sha256
contra el manifiesto versionado; un modelo que falta o no coincide se informa y el comando termina con 1.

Los brazos de M01 (cf01_m50, cf01_m25, cf01_m10) se derivan de cf01, y ce02_m25 de ce02 (`derivar`): las mismas estrategias, semillas,
hiperparámetros y tratamiento, con `muestreo_continua` declarado en cada estrategia y su propia carpeta de modelos
(la fábrica reanuda por existencia de archivo y no debe tomar un modelo de cf01 como hecho). Los sha256 quedan vacíos
hasta que la fábrica los entrena; el corte es el de cf01 hasta que experimentos/m01_muestreo deriva el del brazo.

Origen de los hiperparámetros (H01, busqueda-de-hiperparametros): una estrategia puede declarar `hiperparametros_de`
con `origen` «sin búsqueda», «curva de rondas» o «búsqueda» y, en los dos últimos, los meses de búsqueda, la prueba
del estudio (búsqueda) y los resultados versionados con su sha256. Una estrategia sin el campo se fabrica igual que
siempre. Los brazos de H01 lo escriben al derivarse (`hiperparametros_h01`); su multiclase dice «sin búsqueda».

Reajuste mensual (cambio reajuste-mensual): cf01_rj tiene las dos estrategias de cf01 sin tocar y una tercera con
`tipo: "reajuste"`, sin modelos: una `receta` (hiperparámetros, rondas, semillas, ventana de meses, plazo) que la
corrida aplica cada mes (reajuste.py) y el corte heredado del binario estático. `validar` la rechaza si es la
recomendada, si es la primera alternativa o si a la receta le falta un campo. Sus modelos son los de cf01: `bajar` los
toma de gs://…/catalogo/cf01/ (`modelos_de`).

Todos los meses (cambio todos-los-meses, PLAN_PRUEBAS.md § 47; design decisiones 5, 7 a 10). Un catálogo puede
declarar `meses_train` (cf01_m25_t10: 201903–201910): la fábrica entrena y sube con esa ventana, y el catálogo dice en
`validacion` que no tiene validación propia y de dónde heredó cada corte. Un reajuste puede ser la RECOMENDADA si nombra
una `sustituta`: una estrategia estática del mismo objetivo, la primera alternativa, con la misma receta (params, rondas
y muestreo de CONTINUA) y cuyas primeras semillas son las del reajuste; el corte se hereda de ella. Cada mes, la salida
es la del reajuste si está disponible y la de la sustituta si no (etapas/inferencia.py). La ventana puede no tener tope
(`max_meses: null`: 201903…M−2 entera).

Uso: python -m pipeline_competencia02.catalogo bajar --catalogo tc01 [--destino DIR]
     python -m pipeline_competencia02.catalogo verificar --catalogo tc01 [--destino DIR]
     python -m pipeline_competencia02.catalogo derivar --catalogo cf01_m50
     python -m pipeline_competencia02.catalogo derivar --catalogo cf01_rj [--semillas 7] [--plazo 680]
     python -m pipeline_competencia02.catalogo derivar --catalogo cf01_m25_t10_rj [--semillas N] [--plazo S]
     python -m pipeline_competencia02.catalogo construir --catalogo tc01 --modelos-de ejecuciones/tc01/<marca>   # histórico
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np

from . import features as FE
from .comun import ROL_ALTERNATIVA, ROL_OFICIAL
from .config import RAIZ, RUTAS, gcloud, mostrar
from .tablero.pagina import LIMITE_S   # el límite de la consigna por mes (900 s): el plazo del reajuste es menor

CATALOGO = RAIZ / "catalogo" / "estrategias.json"  # e01 (se conserva)
PREDICTORES = RAIZ / "catalogo" / "predictores.json"
RESUMEN_E02 = RAIZ / "resultados" / "e02_peso_baja1.json"
BUCKET = os.environ.get("DMEYF_BUCKET", "gs://agustinarazanov_buckito2026")
CATALOGOS = {
    "e01": {"archivo": CATALOGO, "resumen": RESUMEN_E02, "sufijo": "e01", "target_version": 1,
            "candidato": "300 rondas, sin optimización (E01)",
            "estado": ("candidatos de E01: 300 rondas, hiperparámetros fijos, sin optimización; target versión 1 "
                       "(experimento_sampling/03); la recomendación es provisional (PLAN_PRUEBAS.md § 5 y § 8)")},
    "tc01": {"archivo": RAIZ / "catalogo" / "estrategias_tc01.json",
             "resumen": RAIZ / "resultados" / "tc01_target_corregido.json", "sufijo": "tc01", "target_version": 2,
             "candidato": "300 rondas, sin optimización (TC01 = E01 con target versión 2)",
             "estado": ("candidatos de TC01: misma configuración que E01 reentrenada con el target versión 2 "
                        "(evaluacion/target.py); la recomendación es provisional (PLAN_PRUEBAS.md § 9 y § 10)")},
    "ce02": {"archivo": RAIZ / "catalogo" / "estrategias_ce02.json",
             "resumen": RAIZ / "resultados" / "ce02_ensambles_20.json", "sufijo": "ce02", "target_version": 2,
             "semillas": {"binario": 20, "multiclase_p1": 20},
             "candidato": "300 rondas, sin optimización (CE02: ensamble de 20 semillas, target versión 2)",
             "estado": ("CANDIDATO, no activo: 20 semillas por objetivo y cortes por mínimo volumen equivalente "
                        "(CE02, PLAN_PRUEBAS.md § 13–15); la recomendación es provisional")},
    "ce02_b20m10": {"archivo": RAIZ / "catalogo" / "estrategias_ce02_b20m10.json",
                    "resumen": RAIZ / "resultados" / "ce02_ensambles_20.json", "sufijo": "ce02", "target_version": 2,
                    "semillas": {"binario": 20, "multiclase_p1": 10},
                    "candidato": "300 rondas, sin optimización (CE02: binario 20 semillas, multiclase 10)",
                    "estado": ("RESPALDO DE TIEMPO, no activo: binario de 20 semillas y multiclase de 10 (semillas "
                               "0–9), cortes de CE02; se mide sólo si el de 20 + 20 no entra en el tiempo del vivo "
                               "(PLAN_PRUEBAS.md § 15)")},
    "cf01": {"archivo": RAIZ / "catalogo" / "estrategias_cf01.json",
             "resumen": RAIZ / "resultados" / "cf01_cortes.json", "sufijo": "cf01", "target_version": 2,
             "semillas": {"binario": 20, "multiclase_p1": 20},
             "candidato": "300 rondas, sin optimización (ce02 con el tratamiento de variables rotas de C02)",
             "estado": ("CONGELADO para la clase (7.7): ce02 reentrenado con el tratamiento último valor; fue el predeterminado hasta el 6-dic (activar-cf01-m25) y se sigue pidiendo por nombre")},
}
for _f, _sufijo in ((0.5, "cf01_m50"), (0.25, "cf01_m25"), (0.1, "cf01_m10")):
    CATALOGOS[_sufijo] = {
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01", "fraccion": _f,
        "sufijo": _sufijo, "target_version": 2,
        "estado": (f"{'EXPLORATORIO' if _f < 0.25 else 'BRAZO'} DE M01, no activo: cf01 entrenado con todas las bajas y el {_f:.0%} de CONTINUA con peso "
                   f"{1 / _f:g} (muestreo-de-continua, PLAN_PRUEBAS.md § 25)")}
CATALOGOS["ce02_m25"] = {   # tarea 5.4 de muestreo-de-continua: C02 (tratado contra sin tratar) con f = 0,25
    "archivo": RAIZ / "catalogo" / "estrategias_ce02_m25.json", "deriva_de": "ce02", "fraccion": 0.25,
    "sufijo": "ce02_m25", "target_version": 2,
    "estado": ("CONTROL DE FIDELIDAD DE M01, no activo: ce02 (sin tratamiento de variables rotas) entrenado con todas "
               "las bajas y el 25 % de CONTINUA con peso 4; el lado «sin tratar» de C02 con muestreo "
               "(muestreo-de-continua, tarea 5.4)")}
for _w, _sufijo in ((0.3, "cf01_p03"), (0.5, "cf01_p05")):   # P01 (peso-de-baja1, PLAN_PRUEBAS.md § 27)
    CATALOGOS[_sufijo] = {
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01",
        "pesos_clase": {"CONTINUA": 1, "BAJA+1": _w, "BAJA+2": 1}, "objetivos": ("binary",),
        "sufijo": _sufijo, "target_version": 2,
        "estado": (f"BRAZO DE P01, no activo: cf01 con el binario entrenado con BAJA+1 a peso {_w:g} (CONTINUA y BAJA+2 "
                   "a 1); el multiclase es el de cf01 (peso-de-baja1, PLAN_PRUEBAS.md § 27)")}
RESUMEN_TC03 = RAIZ / "resultados" / "tc03_target_b3.json"   # la etiqueta BAJA+3 (experimentos/tc03_target_b3)
for _w, _sufijo in ((0.25, "cf01_b3025"), (0.5, "cf01_b305")):   # P03 (peso-de-baja3, PLAN_PRUEBAS.md § 33)
    CATALOGOS[_sufijo] = {
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01",
        "pesos_clase": {"CONTINUA": 1, "BAJA+1": 1, "BAJA+2": 1, "BAJA+3": _w}, "baja3": True,
        "objetivos": ("binary",), "sufijo": _sufijo, "target_version": 2,
        "estado": (f"BRAZO DE P03, no activo: cf01 con el binario entrenado además con BAJA+3 (se va al tercer mes; "
                   f"solo 201903–201905) como positiva a peso {_w:g}; el multiclase es el de cf01 (peso-de-baja3, "
                   "PLAN_PRUEBAS.md § 33)")}
# R02 (remedicion-sobre-m25, PLAN_PRUEBAS.md § 39): los cambios de P01 y P03 encima de cf01_m25. Derivan de cf01_m25,
# así que traen su muestreo de CONTINUA; pesos y BAJA+3 solo en el binario. El combinado se fabrica solo si los otros
# dos mejoran (§ 39, punto 5). Los binarios usan 20 semillas nuevas (evaluacion.pliegues.SEMILLAS_NUEVAS), no las del
# catálogo: cf01_m25_s2 es cf01_m25 con esas semillas y nada más (la fila 0b, el control nulo de los brazos).
SEMILLAS_R02 = (20261224, 20261243)
CATALOGOS["cf01_m25_s2"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf01_m25_s2.json", "deriva_de": "cf01_m25", "objetivos": ("binary",),
    "semillas": SEMILLAS_R02, "sufijo": "cf01_m25_s2", "target_version": 2,
    "evaluador": "el cambio que lo adopte (R02 mide en la banda, sin corte por brazo)",
    "estado": ("FILA 0b DE R02, no activo: el binario de cf01_m25 sin ningún cambio, con las 20 semillas nuevas de los "
               "brazos (control nulo de esas semillas; remedicion-sobre-m25, PLAN_PRUEBAS.md § 39)")}
for _sufijo, _b1, _b3, _texto in (("cf01_m25_p05", 0.5, None, "BAJA+1 a peso 0,5"),
                                  ("cf01_m25_b305", 1, 0.5, "BAJA+3 (201903–201905) como positiva a peso 0,5"),
                                  ("cf01_m25_p05_b305", 0.5, 0.5,
                                   "BAJA+1 a peso 0,5 y BAJA+3 (201903–201905) como positiva a peso 0,5")):
    CATALOGOS[_sufijo] = {
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01_m25",
        "pesos_clase": {"CONTINUA": 1, "BAJA+1": _b1, "BAJA+2": 1, **({} if _b3 is None else {"BAJA+3": _b3})},
        "baja3": _b3 is not None, "objetivos": ("binary",), "sufijo": _sufijo, "target_version": 2,
        "semillas": SEMILLAS_R02,
        "evaluador": "el cambio que lo adopte (R02 mide en la banda, sin corte por brazo)",
        "estado": (f"BRAZO DE R02{', CONDICIONADO' if _b1 != 1 and _b3 else ''}, no activo: cf01_m25 (todas las bajas "
                   f"y el 25 % de CONTINUA con peso 4) con el binario entrenado además con {_texto}, con 20 semillas "
                   "nuevas; el multiclase es el de cf01_m25 (remedicion-sobre-m25, PLAN_PRUEBAS.md § 39)")}
# S01 (modelo-de-respaldo, PLAN_PRUEBAS.md § 43): el respaldo es el binario de cf01_m25 con menos variables. Los dos
# brazos derivan de cf01_m25_s2 (las 20 semillas nuevas de los brazos de R02): con la misma semilla sortean las mismas
# CONTINUA, así que contra la fila 0b solo cambian las variables. `shr` saca además las variables que la detección
# marcó rotas hasta 201905, el mes anterior al primer validado: ningún pliegue elige la lista con su futuro.
CALIDAD_2019 = RAIZ / "resultados" / "c01_calidad_2019.json"
ROTAS_HASTA_S01 = 201905
for _sufijo, _vars, _texto in (
        ("cf01_m25_sh", {"solo_mes": True}, "solo las 152 variables del mes (sin lags ni deltas)"),
        ("cf01_m25_shr", {"solo_mes": True, "sin_rotas_hasta": ROTAS_HASTA_S01},
         f"las variables del mes sin las que la detección marcó rotas en 2019 hasta {ROTAS_HASTA_S01}")):
    CATALOGOS[_sufijo] = {
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01_m25_s2",
        "objetivos": ("binary",), "variables": _vars, "sufijo": _sufijo, "target_version": 2,
        "evaluador": "el cambio que lo adopte (S01 mide en la banda, sin corte por brazo)",
        "estado": (f"BRAZO DE S01, no activo: el binario de cf01_m25_s2 (cf01_m25 con las 20 semillas de los brazos "
                   f"de R02) entrenado con {_texto}; respaldo que no depende de la historia (modelo-de-respaldo, "
                   "PLAN_PRUEBAS.md § 43)")}


def con_respaldo(brazo: str) -> dict:
    """La entrada de CATALOGOS del catálogo con respaldo (cf01_m25_rs): cf01_m25 sin tocar y el binario de `brazo`, el
    brazo de S01 que entre, como tercera estrategia (derivar_respaldo). Se registra solo con el resultado de S01
    (tarea 8.1 de modelo-de-respaldo): CATALOGOS["cf01_m25_rs"] = con_respaldo("<brazo>")."""
    return {"archivo": RAIZ / "catalogo" / "estrategias_cf01_m25_rs.json", "deriva_de": "cf01_m25",
            "respaldo": brazo, "sufijo": "cf01_m25_rs", "target_version": 2,
            "estado": (f"CANDIDATO DE S01, no activo: cf01_m25 (mismos modelos y huellas) y, como tercera estrategia, "
                       f"el binario de {brazo}: un respaldo sin historia que se puntúa y se muestra sin decidir la "
                       "salida (modelo-de-respaldo, PLAN_PRUEBAS.md § 43)")}


# EP01 (estrategias-del-podio, PLAN_PRUEBAS.md § 45): los segundos modelos de los dos brazos que se combinan por rangos
# con el binario de cf01_m25_s2, con sus mismas 20 semillas (y por eso, sus mismas filas). cf01_m25_s2mc: el multiclase
# de cf01_m25 (su binario queda el de cf01_m25 y no se fabrica). cf01_m25_z: cf01_m25 con los montos en rango de cero
# fijo por mes (features.escalar); se fabrica solo su binario.
CATALOGOS["cf01_m25_s2mc"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf01_m25_s2mc.json", "deriva_de": "cf01_m25",
    "objetivos": ("multiclass",), "semillas": SEMILLAS_R02, "sufijo": "cf01_m25_s2mc", "target_version": 2,
    "evaluador": "el cambio que lo adopte (EP01 mide en la banda, sin corte por brazo)",
    "estado": ("SEGUNDO MODELO DE EP01, no activo: el multiclase de cf01_m25 con las 20 semillas de la fila 0b de R02; "
               "se combina por rangos con su binario (estrategias-del-podio, PLAN_PRUEBAS.md § 45)")}
CATALOGOS["cf01_m25_z"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf01_m25_z.json", "deriva_de": "cf01_m25", "escala": "rango_cero_fijo",
    "semillas": SEMILLAS_R02, "sufijo": "cf01_m25_z", "target_version": 2,
    "evaluador": "el cambio que lo adopte (EP01 mide en la banda, sin corte por brazo)",
    "estado": ("SEGUNDO MODELO DE EP01, no activo: cf01_m25 con los montos en rango de cero fijo por mes antes de lags "
               "y deltas, con las 20 semillas de la fila 0b de R02; su binario se combina por rangos con el de "
               "cf01_m25_s2 (estrategias-del-podio, PLAN_PRUEBAS.md § 45)")}


# H01 (busqueda-de-hiperparametros, PLAN_PRUEBAS.md § 41): cf01_m25 con el binario de la curva de rondas (hr) o de la
# búsqueda (hb), con las semillas nuevas de R02 (su fila 0b es cf01_m25_s2). Los toman de los resultados versionados
# (RESULTADOS_H01) al derivarse; si la etapa dijo «no hay brazo», derivar termina con error.
RESULTADOS_H01 = {"largas": RAIZ / "resultados" / "h01_rondas_largas.json",
                  "estudio": RAIZ / "resultados" / "h01_busqueda_estudio.json",
                  "elegida": RAIZ / "resultados" / "h01_rondas_elegida.json"}
for _sufijo, _de, _texto in (("cf01_m25_hr", "curva de rondas", "las rondas de la curva de H01 (etapa 2)"),
                             ("cf01_m25_hb", "búsqueda", "los hiperparámetros y las rondas de la búsqueda de H01 (etapa 3)")):
    CATALOGOS[_sufijo] = {
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01_m25",
        "hiperparametros_de": _de, "objetivos": ("binary",), "sufijo": _sufijo, "target_version": 2,
        "semillas": SEMILLAS_R02,
        "evaluador": "el cambio que lo adopte (H01 mide en la banda, sin corte por brazo)",
        "estado": (f"BRAZO DE H01, no activo: cf01_m25 con el binario entrenado con {_texto}, con 20 semillas nuevas; "
                   "el multiclase es el de cf01_m25 (busqueda-de-hiperparametros, PLAN_PRUEBAS.md § 41)")}
LISTAS_L01 = RAIZ / "resultados" / "l01_series.json"   # las listas de L01 (PLAN_PRUEBAS.md § 29, punto 6)
for _sufijo, _patrones, _texto in (("cf01_lt", ("cierre_trimestre",), "cierre de trimestre"),
                                   ("cf01_ltd", ("cierre_trimestre", "cambio_definicion"),
                                    "cierre de trimestre y cambio de definición"),
                                   ("cf01_ld", ("cambio_definicion",), "cambio de definición")):
    CATALOGOS[_sufijo] = {
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01", "limpieza": _patrones,
        "sufijo": _sufijo, "target_version": 2,
        "estado": (f"BRAZO DE L01, no activo: cf01 reentrenado con la limpieza de {_texto} "
                   "(limpieza-de-datos-rotos, PLAN_PRUEBAS.md § 29)")}
for _metodo, _sufijo, _texto in (("ultimo_valor", "cf01_i1", "último valor del cliente sin límite"),
                                  ("ultimo_valor_mediana", "cf01_i2", "último valor del cliente y la mediana de train")):
    CATALOGOS[_sufijo] = {   # I01 (imputacion-de-faltantes, PLAN_PRUEBAS.md § 31)
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01", "relleno": _metodo,
        "sufijo": _sufijo, "target_version": 2,
        "estado": (f"BRAZO DE I01, no activo: cf01 reentrenado con los faltantes rellenados con el {_texto} "
                   "(imputacion-de-faltantes, PLAN_PRUEBAS.md § 31)")}
for _bloque, _sufijo in (("tendencia", "cf01_vt"), ("razones", "cf01_vr"), ("evento", "cf01_ve")):
    CATALOGOS[_sufijo] = {   # V01 (variables-de-tendencia-y-evento, PLAN_PRUEBAS.md § 38)
        "archivo": RAIZ / "catalogo" / f"estrategias_{_sufijo}.json", "deriva_de": "cf01", "bloques": (_bloque,),
        "sufijo": _sufijo, "target_version": 2,
        "estado": (f"BRAZO DE V01, no activo: cf01 reentrenado con el bloque de variables «{_bloque}» "
                   "(variables-de-tendencia-y-evento, PLAN_PRUEBAS.md § 38)")}
# Reajuste mensual (cambio reajuste-mensual, design decisiones 2 a 6). Las dos cantidades que fija el tiempo se
# cambian sin tocar código: `derivar --semillas N --plazo S`. Se eligieron antes de medir, con la cuenta de abajo, y
# la medición en la VM del 4-dic las sostuvo (docs/tiempos.md: mes de 564 a 610 s en 202001–202006, 7 semillas
# disponibles los seis meses). El catálogo versionado no se regeneró después de medir: su texto `receta.tiempo` sigue
# diciendo «PROVISORIO», porque cambiarlo cambia la huella del catálogo que se midió.
#   semillas = min(20, ⌊(0,75·(plazo − T_antes) − f) / t₅⌋), con T_antes ≈ 45 s, f ≈ 60 s y t₅ ≈ 57 s por semilla con
#              cinco meses (una lectura de la etapa 1 de R01, sin promediar): ⌊(0,75·635 − 60) / 57,2⌋ = 7
#   plazo    = 900 − T_después − 120 ≈ 680 s desde el inicio del comando
REAJUSTE_TIPO = "reajuste"
REAJUSTE_PRIMER_MES = 201903  # el primer mes de train de siempre (lag2 completo desde 201903)
REAJUSTE_MAX_MESES = 12       # cota de la ventana: el tiempo crece ≈ 12 s por semilla y por mes; la receta usa 5
REAJUSTE_MIN_SEMILLAS = 5   # el tamaño del ensamble de tc01: con menos, el cambio no sigue sin otra decisión
REAJUSTE_MAX_RODANTE = 2    # RE01 (PLAN_PRUEBAS.md § 47): los modelos de este mes y los de hasta dos meses anteriores
CAMPOS_RECETA = ("params", "rondas", "semillas", "ventana", "muestreo_continua", "plazo_s", "medido_en")
CAMPOS_VENTANA = ("primer_mes", "max_meses", "ultimo")
CATALOGOS["cf01_rj"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf01_rj.json", "deriva_de": "cf01", "modelos_de": "cf01",
    "sufijo": "cf01_rj", "target_version": 2,
    "reajuste": {"id": "reajuste_cf01", "de": "binario_cf01_20s", "semillas": 7, "plazo_s": 680,
                 "ventana": {"primer_mes": 201903, "max_meses": 5, "ultimo": "M-2"}},
    "estado": ("ALTERNATIVA DE REAJUSTE, no activo: cf01 con los mismos modelos y huellas, más el binario reentrenado "
               "en cada corrida con los últimos meses con clase (reajuste-mensual); la salida es la de cf01")}
# Todos los meses (todos-los-meses, PLAN_PRUEBAS.md § 47; design decisiones 4, 5 y 7 a 10). Se registran antes de
# medir; ninguno es el activo hasta el paso de adopción (tarea 9.1), que escribe en ACTIVO el que pase TR01.
#   cf01_m25_t10     la receta de cf01_m25 (la de TM01 si un brazo pasa: otro nombre, p. ej. cf01_m25_b305_t10,
#                    escrito en el § 48 antes de fabricar) con 201903–201910. Cortes heredados (decisión 5).
#   cf01_m25_t10_rj  sus mismos modelos y huellas, con el reajuste como recomendada y el binario estático como
#                    sustituta. La cantidad de semillas la fija TR01 (a) con el tiempo de la ventana más larga de la
#                    clase (17 meses): `derivar --semillas N`, nunca una ganancia; mínimo REAJUSTE_MIN_SEMILLAS.
MESES_T10 = (201903, 201904, 201905, 201906, 201907, 201908, 201909, 201910)
CATALOGOS["cf01_m25_t10"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf01_m25_t10.json", "deriva_de": "cf01_m25", "meses_train": MESES_T10,
    "sufijo": "cf01_m25_t10", "target_version": 2,
    "estado": ("CANDIDATO DE TODOS-LOS-MESES, no activo: la receta de cf01_m25 (mismos hiperparámetros, rondas, "
               "muestreo, semillas y cortes) entrenada con toda la clase de 2019, 201903–201910. No tiene validación "
               "propia en 2019 (no queda ningún mes con clase después de su train): la respaldan la decisión del 7-dic, "
               "la receta medida con pliegues (PLAN_PRUEBAS.md § 36, § 40 y TM01, § 47–48) y la evidencia descriptiva "
               "de W01 (§ 48); cortes heredados de cf01_m25 (todos-los-meses)")}
TR01_TIEMPO = RAIZ / "resultados" / "tr01_tiempo.json"   # N, f₁₇ y t₁₇ medidos en la VM (TR01 (a), § 47)
CATALOGOS["cf01_m25_t10_rj"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf01_m25_t10_rj.json", "deriva_de": "cf01_m25_t10",
    "modelos_de": "cf01_m25_t10", "sufijo": "cf01_m25_t10_rj", "target_version": 2,
    "reajuste": {"id": "reajuste_cf01_m25_t10", "de": "binario_cf01_m25_t10_20s", "semillas": None, "plazo_s": 780,
                 "ventana": {"primer_mes": REAJUSTE_PRIMER_MES, "max_meses": None, "ultimo": "M-2"},
                 "recomendado": True},
    "estado": ("CANDIDATO DE TODOS-LOS-MESES, no activo: cf01_m25_t10 con los mismos modelos y huellas; la "
               "recomendación es su binario reentrenado en cada corrida con 201903…M−2 (las primeras N semillas, N "
               "fijada por el tiempo en TR01) y, si no termina dentro del plazo, el binario estático (la sustituta). "
               "Decisión a priori del 7-dic, no validada en 2019 (PLAN_PRUEBAS.md § 47)")}
# El predeterminado de las carpetas nuevas del 6 al 7-dic (activar-cf01-m25): cf01_m25 ganó la regla de pliegues contra cf01 (R01,
# PLAN_PRUEBAS.md § 36; R02, § 40: +36,34 M pool contra pool, los cuatro pliegues a favor) y pasó el control de tiempo
# (202006 en 129,3 s de 900) y el ensayo 202001–202006 (docs/tiempos.md). Su manifiesto conserva el texto de estado
# «BRAZO DE M01» porque los catálogos de R02 fijan su sha256 (design.md, decisión 2); el estado vigente es este.
# Volver atrás es revertir el commit que cambió esta línea; las carpetas ya preparadas conservan su catálogo.
CATALOGOS["cf01_m25"]["estado"] = ("fue el predeterminado del 6 al 7-dic (activar-cf01-m25) y el de la clase hasta la v6: "
                                   "cf01 entrenado con todas las bajas y el 25 % de CONTINUA con peso 4; ganó la regla de "
                                   "pliegues contra cf01 (PLAN_PRUEBAS.md § 36 y § 40). Se pide por nombre")
# El predeterminado desde el 7-dic (todos-los-meses, tarea 9.1): la decisión de Agustina del 7-dic (usar todos los
# datos posibles), con la receta de cf01_m25 (TM01: ningún brazo la mejora con cinco pliegues, § 48), N = 8 fijado por
# el tiempo (TR01 (a)), las equivalencias cumplidas (TR01 (c)), el mes más largo del ensayo en 591,7 s de 900 (TR01, 8.4; en produccion con la v7, 596,0 s)
# y el ensayo 202001–202006 con los seis meses completos y la salida del reentrenamiento (8.4). Sus manifiestos dicen
# «CANDIDATO … no activo» porque cambiar ese texto cambia la huella del catálogo que se midió; el estado vigente es
# este. Volver atrás: revertir el commit que cambió ACTIVO (las carpetas preparadas conservan su catálogo) o correr
# con DMEYF_REAJUSTE_PLAZO_S=0 (sale la sustituta).
CATALOGOS["cf01_m25_t10"]["estado"] = ("SUSTITUTA DEL ACTIVO desde el 7-dic: la receta de cf01_m25 entrenada con "
                                       "201903–201910; es la salida del mes cuando el reentrenamiento de "
                                       "cf01_m25_t10_rj no está disponible. No tiene validación propia en 2019; cortes "
                                       "heredados de cf01_m25 (todos-los-meses, PLAN_PRUEBAS.md § 47–48)")
CATALOGOS["cf01_m25_t10_rj"]["estado"] = ("ACTIVO desde el 7-dic (todos-los-meses): la recomendación es el binario de "
                                          "cf01_m25_t10 reentrenado en cada corrida con 201903…M−2 y 8 semillas, y si no "
                                          "termina dentro del plazo, el estático (la sustituta). Decisión a priori del "
                                          "7-dic, no validada en 2019; tiempo y ensayo en PLAN_PRUEBAS.md § 48")
ACTIVO = "cf01_m25_t10_rj"
CATALOGOS["cf02_e4_luis"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf02_e4_luis.json", "deriva_de": "cf01_m25_t10",
    "sufijo": "cf02_e4_luis", "target_version": 2, "bloques": ("fe_pdf",), "e4_luis": True,
    "estado": "CANDIDATO E4_fe_pdf_poda95 (Luis): fe_pdf + poda 95% + PARAMS_CONS_A + w_baja1=0.40 sobre m25_t10"}
CATALOGOS["cf02_e4_luis_rj"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf02_e4_luis_rj.json", "deriva_de": "cf02_e4_luis",
    "modelos_de": "cf02_e4_luis", "sufijo": "cf02_e4_luis_rj", "target_version": 2,
    "reajuste": {"id": "reajuste_cf02_e4_luis", "de": "binario_cf02_e4_luis_8s", "semillas": 8, "plazo_s": 780,
                 "ventana": {"primer_mes": REAJUSTE_PRIMER_MES, "max_meses": None, "ultimo": "M-2"}, "recomendado": True},
    "estado": "CANDIDATO E4_fe_pdf_poda95 REAJUSTADO (Luis): binario fe_pdf poda 95% reentrenado en 201903..M-2 (8 semillas)"}
# MB01 (modelos-mas-baratos, PLAN_PRUEBAS.md § 49): una sola palanca sobre cf01_m25, CONTINUA al 10 % con peso 10. Solo
# el binario (el reentrenamiento entrena solo el binario; el multiclase queda el de cf01_m25 y no se fabrica), con 60
# semillas que nada usó (las usadas: 20261124–20261208 y 20261224–20261243): con la misma semilla, la muestra de
# f = 0,10 es un subconjunto de la de f = 0,25 y los dos pools quedarían correlacionados (§ 49, punto 3). Se fabrica
# solo en los cinco pliegues; nunca se publica. El corte no se deriva: se hereda (2,325 %) y se controla (punto 13).
SEMILLAS_MB01 = (20261244, 20261303)
CATALOGOS["cf01_m25_c10"] = {
    "archivo": RAIZ / "catalogo" / "estrategias_cf01_m25_c10.json", "deriva_de": "cf01_m25", "fraccion": 0.1,
    "objetivos": ("binary",), "semillas": SEMILLAS_MB01, "sufijo": "cf01_m25_c10", "target_version": 2,
    "evaluador": ("un cambio posterior (MB01 no lo deriva: lo hereda y lo controla con C1 y C2, experimentos/"
                  "mb01_baratos, PLAN_PRUEBAS.md § 49, punto 13)"),
    "estado": ("BRAZO DE MB01, no activo: el binario de cf01_m25 con todas las bajas y el 10 % de CONTINUA con peso 10 "
               "(una sola palanca), con 60 semillas nuevas; el multiclase es el de cf01_m25. Solo para los pliegues; "
               "nunca se publica (modelos-mas-baratos, PLAN_PRUEBAS.md § 49)")}


def limpieza_l01(patrones) -> dict:
    """La limpieza de un brazo de L01 con las listas de resultados/l01_series.json (solo los patrones pedidos)."""
    s = json.loads(LISTAS_L01.read_text(encoding="utf-8"))
    out = {"fuente": "resultados/l01_series.json (PLAN_PRUEBAS.md § 29)"}
    if "cierre_trimestre" in patrones:
        out["cierre_trimestre"] = list(s["lista_cierre"])
    if "cambio_definicion" in patrones:
        out["cambio_definicion"] = dict(s["cambio_definicion"])
    return out
DEFINICION_FEATURES = ("152 variables crudas + lag1, delta1, lag2, delta2 de cada una (760). lag_k = k-ésima observación "
                       "previa del cliente (por fila, ordenado por foto_mes); delta_k = x − lag_k. Sin imputaciones. "
                       "Igual a experimento_sampling/04 y pipeline_competencia02/features.py.")
ESTRATEGIAS = [
    {"id": "binario_e01_300r", "rol": "recomendacion_provisional", "brazo_e02": "binario", "archivo_e01": "binario",
     "objetivo": "binary", "columna_score": None,
     "score": "P(BAJA+1 ∪ BAJA+2): probabilidad del objetivo binario del baseline 208135 (positivo = BAJA+1 o BAJA+2)"},
    {"id": "multiclase_p1_e01_300r", "rol": "alternativa", "brazo_e02": "multiclase_p1", "archivo_e01": "multiclase",
     "objetivo": "multiclass", "columna_score": 2,
     "score": "P(BAJA+2): columna 2 del multiclase CONTINUA/BAJA+1/BAJA+2 (BAJA+1 con peso 1)"},
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha_lista(nombres: list[str]) -> str:
    return hashlib.sha256("\n".join(nombres).encode("utf-8")).hexdigest()


def bloques(cat: dict) -> tuple[str, ...]:
    """Los bloques de variables que declara un catálogo o un manifiesto (`variables.bloques`); ninguno: ()."""
    return FE.comprobar_bloques((cat.get("variables") or {}).get("bloques"))


def escala(cat: dict) -> str:
    """La escala de los montos que declara un catálogo o un manifiesto (`variables.escala`); ninguna: «ninguna»."""
    return FE.comprobar_escala((cat.get("variables") or {}).get("escala"))


def meses_train(cat: dict) -> tuple[int, ...]:
    """Los meses con que se entrenan y se publican los modelos del catálogo: los que declara (`meses_train`,
    todos-los-meses: cf01_m25_t10, 201903–201910) o, sin el campo, los de siempre (201903–201906)."""
    from evaluacion.particiones import ENTRENAMIENTO
    return tuple(int(m) for m in cat.get("meses_train") or ENTRENAMIENTO)


def predictores(cat: dict | None = None) -> dict:
    """La lista ordenada de variables de un catálogo, con sus tipos, en el formato de catalogo/predictores.json.
    Sin bloques es ese archivo; con bloques, features.nombres sobre las columnas originales (el primer quinto de la
    lista de 760) y los tipos de features.tipos_nuevos para las que se agregan."""
    base = json.loads(PREDICTORES.read_text(encoding="utf-8"))
    b = bloques(cat or {})
    if not b:
        return base
    cols = [c for c, _ in base["predictores"][:len(base["predictores"]) // (1 + len(FE.SUFIJOS))]]
    tipos = {**dict(base["predictores"]), **FE.tipos_nuevos(cols, b)}
    lista = FE.nombres(cols, b)
    return {"definicion": f"{base['definicion']} Más los bloques {', '.join(b)} (features.py, PLAN_PRUEBAS.md § 38).",
            "bloques": list(b), "sha256_nombres": sha_lista(lista), "predictores": [[n, tipos[n]] for n in lista]}


CLAVES_VARIABLES = ("solo_mes", "excluidas", "incluidas", "fuente", "n", "sha256_nombres")


def predictores_de(e: dict, pred: list[str]) -> list[str]:
    """Las variables con que entrena y puntúa la estrategia (o renglón de la fábrica) `e`: la lista del catálogo
    `pred`, en su orden, menos lo que saca su campo `variables` (modelo-de-respaldo). Sin el campo, `pred` entera.
      - solo_mes: sin lags ni deltas (las que terminan en _lag1, _delta1, _lag2 o _delta2): quedan las del mes;
      - excluidas: sin esas variables del mes ni sus lags y deltas.
    `n` y `sha256_nombres` (los escribe `derivar`): la lista que resulta tiene que tener esa huella. Una clave
    desconocida, una excluida que no está en la lista, otra huella o solo_mes con bloques de ventana (que también son
    historia) son errores."""
    v = e.get("variables") or {}
    if not v:
        return list(pred)
    desconocidas = sorted(set(v) - set(CLAVES_VARIABLES))
    if desconocidas:
        raise ValueError(f"{e.get('id', e.get('estrategia'))}: `variables` con claves desconocidas {desconocidas}")
    sufijos = tuple(f"_{s}" for s in FE.SUFIJOS)
    del_mes = [c for c in pred if not c.endswith(sufijos)]
    if v.get("solo_mes") and len(del_mes) * (1 + len(FE.SUFIJOS)) != len(pred):
        raise ValueError("solo_mes con una lista que no es la de las variables del mes, sus lags y sus deltas "
                         "(¿bloques de ventana?)")
    fuera = set(v.get("excluidas") or [])
    if fuera - set(del_mes):
        raise ValueError(f"variables excluidas que no están en la lista: {sorted(fuera - set(del_mes))}")
    fuera |= {f"{c}{s}" for c in fuera for s in sufijos}
    out = [c for c in pred if c not in fuera and not (v.get("solo_mes") and c.endswith(sufijos))]
    if v.get("incluidas"):
        inc = set(v["incluidas"])
        out = [c for c in out if c in inc]
    if v.get("sha256_nombres") and v["sha256_nombres"] != sha_lista(out):   # la lista con que se derivó
        raise ValueError(f"{e.get('id', e.get('estrategia'))}: sus variables no son las que declara su huella")
    return out


def rotas_hasta(mes: int) -> list[str]:
    """Las variables que la detección marcó rotas en algún mes de 2019 hasta `mes` (resultados/c01_calidad_2019.json,
    la calibración versionada de calidad.py), ordenadas."""
    r = json.loads(CALIDAD_2019.read_text(encoding="utf-8"))["rotas_por_mes"]
    return sorted({v for m, vs in r.items() if int(m) <= mes for v in vs})


def tiene_publicados(nombre: str, objetivo: str = "binary") -> bool:
    """¿El catálogo versionado tiene el sha256 de sus modelos de `objetivo`? (Un brazo recién derivado, no.)"""
    return all(m.get("sha256") for e in cargar(archivo(nombre))["estrategias"] if e["objetivo"] == objetivo
               for m in e["modelos"])


def copiar_con_nombres(origen: Path, destino: Path, pred: list[str]) -> None:
    """Copia el modelo reemplazando sólo la línea feature_names (bytes: evita \\r\\n en Windows) y verifica."""
    lineas = origen.read_bytes().split(b"\n")
    if sum(1 for l in lineas if l.startswith(b"feature_names=")) != 1:
        raise RuntimeError(f"{origen}: se esperaba exactamente una línea feature_names")
    nombres = b"feature_names=" + " ".join(pred).encode("ascii")
    destino.write_bytes(b"\n".join(nombres if l.startswith(b"feature_names=") else l for l in lineas))
    a, b = lgb.Booster(model_file=str(origen)), lgb.Booster(model_file=str(destino))
    X = np.random.default_rng(0).normal(size=(500, len(pred)))
    X[::7, ::5] = np.nan
    if a.num_trees() != b.num_trees() or b.feature_name() != pred or not np.array_equal(a.predict(X), b.predict(X)):
        raise RuntimeError(f"la copia de {origen.name} no conserva árboles, nombres o predicciones")


def corte_minimax(resumen: dict, brazo: str, spec: dict) -> dict:
    return {"fraccion": resumen["resultados"][brazo]["corte"]["fraccion"],
            "fuente": f"{spec['resumen'].relative_to(RAIZ).as_posix()} → resultados.{brazo}.corte.fraccion",
            "elegido_con": "201908 y 201909 (menor arrepentimiento máximo del ensamble)"}


def corte_ce02(resumen: dict, brazo: str, spec: dict) -> dict:
    r = resumen["recomendacion"][brazo]
    if r["tamano_recomendado"] != "20" or r["procedimiento"] != "MVE":
        raise ValueError(f"CE02 no recomendó 20 semillas con MVE para {brazo}: {r}")
    g = resumen["ganancia_y_corte"][brazo]
    extra = {} if spec["semillas"][brazo] == 20 else {
        "nota_tamano": (f"corte elegido sobre el ensamble de 20 y aplicado al de {spec['semillas'][brazo]}: en CE02 "
                        "el corte del multiclase es estable con cualquier tamaño (2,7–3,0 %); configuración sólo "
                        "para medir tiempo")}
    return {"fraccion": r["corte_recomendado"], **extra,
            "procedimiento": ("mínimo volumen equivalente (MVE) del ensamble de 20: la menor fracción cuyo peor "
                              "arrepentimiento entre 201908 y 201909 queda a τ₂₀ del mínimo; elegido por el criterio "
                              "de robustez ante una reducción simulada de BAJA+2 (PLAN_PRUEBAS.md § 11, § 13 y § 14)"),
            "minimax_ensamble_20": r["corte_minimax"], "minimax_ensamble_5": g["minimax"]["5"],
            "nota_minimax": "el minimax original del ensamble de 20 da la fracción minimax_ensamble_20; no es la usada",
            "tau_20": r["tau"], "tramos_equivalentes_20": g["conjunto_equivalente_20"]["tramos"],
            "arrepentimiento_rho_0_33": r["arrepentimiento_rho_0_33"],
            "fuente": f"{spec['resumen'].relative_to(RAIZ).as_posix()} → recomendacion.{brazo}.corte_recomendado",
            "elegido_con": "201908 y 201909 (desarrollo; octubre bloqueado; nada de 2020)"}


def archivo(nombre: str | None = None) -> Path:
    """Catálogo versionado por nombre, o la ruta de un catálogo fabricado (entrenamiento.fabrica)."""
    if nombre and nombre.endswith(".json"):
        return Path(nombre).expanduser().resolve()
    return CATALOGOS[nombre or ACTIVO]["archivo"]


def construir(e01: Path, nombre: str = "e01") -> dict:
    """e01 = carpeta del experimento con modelos/<objetivo>_<semilla>.txt y resultados.json (E01, TC01 o CE02)."""
    spec = CATALOGOS[nombre]
    cfg01 = json.loads((e01 / "resultados.json").read_text(encoding="utf-8"))
    resumen = json.loads(spec["resumen"].read_text(encoding="utf-8"))
    es_ce02 = "semillas" in spec
    origen = resumen["modelos"] if es_ce02 else resumen.get("origen_modelos", resumen.get("e01"))
    if Path(origen).name != e01.name:
        raise ValueError(f"el resumen {spec['resumen'].name} corresponde a {origen}, no a {e01}")
    if es_ce02:
        if not (resumen["verificaciones"]["todas"] and all(cfg01["checks"].values())):
            raise ValueError("CE02 tiene verificaciones o comprobaciones de entrenamiento fallidas")
    elif not resumen["compatibilidad_e01"]["compatible"] or not all(resumen.get("checks", {}).values()):
        raise ValueError("el resumen no verificó la compatibilidad con E01 o tiene comprobaciones fallidas")
    composicion = None
    if es_ce02:
        from experimentos import ce02_composicion as C
        reg = json.loads(C.REGISTRO.read_text(encoding="utf-8"))
        if sha256(C.REGISTRO) != resumen["composicion_sha256"] or reg["semillas"] != cfg01["semillas"]:
            raise ValueError("la composición registrada no coincide con la de CE02")
        composicion = {"registro": C.REGISTRO.relative_to(RAIZ).as_posix(), "sha256": sha256(C.REGISTRO),
                       "tipo": "anidado: prefijo de la lista de semillas registrada antes de entrenar",
                       "por_estrategia": {}}
    recomendado = resumen.get("decision", {}).get("recomendacion", "binario")
    pred = json.loads((RUTAS.features_2019 / "manifiesto.json").read_text(encoding="utf-8"))["predictores"]
    con = duckdb.connect()
    tipos = {c: t for c, t, *_ in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{(RUTAS.features_2019 / 'features_201908.parquet').as_posix()}')").fetchall()}
    con.close()
    PREDICTORES.parent.mkdir(exist_ok=True)
    lista = [[c, tipos[c]] for c in pred]
    PREDICTORES.write_text(json.dumps({"definicion": DEFINICION_FEATURES, "sha256_nombres": sha_lista(pred),
                                       "predictores": lista}, indent=1, ensure_ascii=False) + "\n",
                           encoding="utf-8", newline="\n")
    cat = {"version": 1, "nombre": nombre, "creado": time.strftime("%Y-%m-%dT%H:%M:%S"), "estado": spec["estado"],
           "target_version": spec["target_version"],
           "origen": {"modelos_de": mostrar(e01), "resumen": spec["resumen"].relative_to(RAIZ).as_posix(),
                      "resumen_sha256": sha256(spec["resumen"])},
           "features": {"definicion": DEFINICION_FEATURES, "n": len(pred), "sha256_nombres": sha_lista(pred),
                        "archivo": PREDICTORES.relative_to(RAIZ).as_posix(),
                        "lags": "por fila (k-ésima observación previa), NO por calendario"},
           "promedio": "media aritmética de las probabilidades de las semillas, en el orden de 'modelos'",
           "orden_y_desempate": "probabilidad descendente; a igual probabilidad, numero_de_cliente ascendente",
           "estrategias": []}
    if es_ce02:
        cat["target"] = {**cfg01["target"], "version": spec["target_version"]}
        cat["composicion"] = composicion
    for e0 in ESTRATEGIAS:
        n_sem = spec["semillas"][e0["brazo_e02"]] if es_ce02 else len(cfg01["semillas"])
        semillas = cfg01["semillas"][:n_sem]
        e = {**e0, "id": (f"{e0['id'].split('_e01_')[0]}_{spec['sufijo']}_{n_sem}s" if es_ce02
                          else e0["id"].replace("_e01_", f"_{spec['sufijo']}_")),
             "rol": "recomendacion_provisional" if e0["brazo_e02"] == recomendado else "alternativa"}
        if es_ce02:
            if reg["composiciones"]["anidados"][str(n_sem)] != list(range(n_sem)):
                raise ValueError(f"el ensamble anidado de {n_sem} no es el prefijo registrado")
            composicion["por_estrategia"][e["id"]] = {"tamano": n_sem, "indices": list(range(n_sem)),
                                                     "semillas": semillas}
        destino = RUTAS.modelos / e["id"]
        destino.mkdir(parents=True, exist_ok=True)
        modelos = []
        for s in semillas:
            origen = e01 / "modelos" / f"{e['archivo_e01']}_{s}.txt"
            copia = destino / f"semilla_{s}.txt"
            copiar_con_nombres(origen, copia, pred)
            b = lgb.Booster(model_file=str(copia))
            modelos.append({"semilla": s, "archivo": f"{e['id']}/{copia.name}", "sha256": sha256(copia),
                            "origen": mostrar(origen), "sha256_origen": sha256(origen),
                            "rondas": b.current_iteration(), "arboles": b.num_trees()})
            if es_ce02:
                modelos[-1]["entrenado_en"] = ("TC01 (copiado byte a byte por CE02)"
                                               if s in cfg01["reutilizadas_de_tc01"] else "CE02")
        corte = (corte_ce02 if es_ce02 else corte_minimax)(resumen, e["brazo_e02"], spec)
        cat["estrategias"].append({
            **{k: e[k] for k in ("id", "rol", "objetivo", "columna_score", "score")},
            "num_class": 3 if e["objetivo"] == "multiclass" else None,
            "candidato": spec["candidato"], "target_version": spec["target_version"],
            "params": cfg01["params"], "rondas": cfg01["rondas"],
            "corte": {"tipo": "fraccion_clientes", "fraccion": corte["fraccion"],
                      "redondeo": "techo(fraccion · n) (evaluacion.ganancia.envios)",
                      **{k: v for k, v in corte.items() if k != "fraccion"}},
            "modelos": modelos})
    validar(cat)
    if spec.get("e4_luis"):
        poda_file = RAIZ / "catalogo" / "poda95_e4_luis.json"
        lista_poda = json.loads(poda_file.read_text(encoding="utf-8"))["incluidas"]
        var_poda = {"incluidas": lista_poda, "fuente": "catalogo/poda95_e4_luis.json (poda 95% gain en 201903-201910)",
                    "n": len(lista_poda), "sha256_nombres": sha_lista(lista_poda)}
        for e in cat["estrategias"]:
            e["variables"] = dict(var_poda)
            if e["objetivo"] == "binary":
                e["id"] = "binario_cf02_e4_luis_8s"
                e["params"] = {**e["params"], "learning_rate": 0.035, "num_leaves": 80, "min_data_in_leaf": 200,
                               "feature_fraction": 0.45, "lambda_l2": 3.0}
                e["rondas"] = 450
                e["pesos_clase"] = {"CONTINUA": 1, "BAJA+1": 0.4, "BAJA+2": 1}
                e["modelos"] = [{"semilla": s, "archivo": f"{e['id']}/semilla_{s}.txt", "sha256": None} for s in range(20261124, 20261132)]
            else:
                e["id"] = "multiclase_p1_cf02_e4_luis_5s"
                e["modelos"] = [{"semilla": s, "archivo": f"{e['id']}/semilla_{s}.txt", "sha256": None} for s in range(20261124, 20261129)]
    spec["archivo"].write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return cat


def texto_meses(meses) -> str:
    """201903–201905 si son consecutivos; si no, la lista."""
    meses = sorted(int(m) for m in meses)
    consecutivos = all((b // 100 * 12 + b % 100) - (a // 100 * 12 + a % 100) == 1 for a, b in zip(meses, meses[1:]))
    return f"{meses[0]}–{meses[-1]}" if consecutivos and len(meses) > 1 else ", ".join(map(str, meses))


def score_con_pesos(pesos: dict, baja3: dict | None = None) -> str:
    """Significado del puntaje de un binario entrenado con pesos por clase (peso-de-baja1) o con BAJA+3
    (peso-de-baja3, `baja3` con sus meses): no es una probabilidad."""
    if "BAJA+3" in pesos:
        grupos: dict[float, list[str]] = {}
        for k in ("CONTINUA", "BAJA+1", "BAJA+2"):
            if k != "CONTINUA" or float(pesos.get(k, 1)) != 1:
                grupos.setdefault(float(pesos.get(k, 1)), []).append(k)
        partes = [" y ".join(ks) + f" a peso {w:g}" for w, ks in grupos.items()]
        return (f"puntaje del objetivo binario con {', '.join(partes)} y BAJA+3 (se va al tercer mes; solo "
                f"{texto_meses((baja3 or {})['meses'])}) a peso {float(pesos['BAJA+3']):g}; ordena clientes, "
                "no es P(BAJA+1 ∪ BAJA+2)")
    otros = " y ".join(k for k in ("CONTINUA", "BAJA+2") if float(pesos.get(k, 1)) == 1)
    return (f"puntaje del objetivo binario con BAJA+1 a peso {float(pesos['BAJA+1']):g}"
            + (f", {otros} a peso 1" if otros else "")
            + "; ordena clientes, no es P(BAJA+1 ∪ BAJA+2)")


def score_corto(e: dict) -> str:
    """Nombre corto del puntaje de una estrategia del catálogo, para el registro y el reporte (peso-de-baja1).

    El que declare el catálogo (`score_corto`); si no, con pesos por clase distintos de 1, «puntaje (BAJA+1 a peso w)»;
    si no, el de siempre: P(BAJA+1∪BAJA+2) para el binario y P(BAJA+2) para la columna 2 del multiclase."""
    if e.get("score_corto"):
        return e["score_corto"]
    pesos = e.get("pesos_clase") or {}
    if "BAJA+3" in pesos:   # peso-de-baja3: incluye las bajas al tercer mes, aunque su peso sea 1
        otros = [f"{k} a peso {float(v):g}" for k, v in pesos.items() if k != "BAJA+3" and float(v) != 1]
        return ("puntaje (" + ", ".join([*otros, f"BAJA+3 a peso {float(pesos['BAJA+3']):g}"])
                + f": incluye bajas al tercer mes, {texto_meses(e['baja3']['meses'])})")
    if any(float(v) != 1 for v in pesos.values()):
        return "puntaje (" + ", ".join(f"{k} a peso {float(v):g}" for k, v in pesos.items() if float(v) != 1) + ")"
    return "P(BAJA+1∪BAJA+2)" if e.get("columna_score") is None else "P(BAJA+2)"


def relleno_de_train(metodo: str, tratamiento: str, limpieza: dict | None = None, historia: Path | None = None,
                     meses=(201903, 201904, 201905, 201906)) -> dict:
    """El `relleno` de un brazo de I01, aprendido con la historia de 2019 hasta el último mes de train (ningún mes
    posterior se lee): máscara de rotas de calidad.py, sql_tratada y sql_limpieza como en la fábrica, y
    features.aprender_relleno sobre `meses` (variables, excluidas por > 95 % de faltantes y, con mediana, el
    reemplazo)."""
    from . import calidad
    from .features import KEYS, aprender_relleno, sql_limpieza, sql_tratada
    historia = Path(historia or RUTAS.historico_2019)
    con = duckdb.connect()
    try:
        con.execute(f"CREATE VIEW crudo AS SELECT * FROM read_parquet('{historia.as_posix()}') "
                    f"WHERE foto_mes <= {max(meses)}")
        cols = [c for c, *_ in con.execute("DESCRIBE crudo").fetchall() if c not in KEYS]
        props = calidad.proporciones_por_mes(con, "crudo", cols)
        rotas = {m: v for m, v in calidad.detectar_historia(props, calidad.umbrales()).items() if v}
        con.execute(f"CREATE VIEW src_tratada AS {sql_tratada('crudo', rotas, tratamiento)}")
        con.execute(f"CREATE TABLE src AS {sql_limpieza('src_tratada', limpieza)}")
        r = aprender_relleno(con, "src", cols, rotas, limpieza, list(meses), metodo)
    finally:
        con.close()
    return {**r, "aprendido_de": "historia de 2019 hasta el último mes de train, con la máscara de rotas, el "
                                 "tratamiento y la limpieza del catálogo (catalogo.relleno_de_train)"}


def baja3_de_tc03() -> dict:
    """El `baja3` de un brazo de P03: meses, sha256 y filas BAJA+3 por mes de resultados/tc03_target_b3.json."""
    from evaluacion.particiones import MESES_BAJA3
    r = json.loads(RESUMEN_TC03.read_text(encoding="utf-8"))
    if not all(r["checks"].values()) or [int(m) for m in r["meses"]] != list(MESES_BAJA3):
        raise ValueError(f"{RESUMEN_TC03.name}: comprobaciones fallidas o meses distintos de {MESES_BAJA3}")
    return {"meses": list(MESES_BAJA3), "sha256": r["salida"]["sha256"],
            "filas": {m: v["baja3"] for m, v in r["conteo"].items()},
            "fuente": "resultados/tc03_target_b3.json (la genera experimentos/tc03_target_b3)",
            "regla": ("presente en t+1 y en t+2 y ausente en t+3; CONTINUA en la clase ternaria, que no cambia: "
                      "solo para entrenar (evaluacion/target.etiquetar_b3)")}


def hiperparametros_h01(origen: str) -> tuple[dict, int, dict]:
    """(hiperparámetros que cambian, rondas, `hiperparametros_de`) del binario de un brazo de H01, leídos de sus
    resultados versionados. Error si la etapa dijo que no hay brazo."""
    def leer(clave):
        return json.loads(RESULTADOS_H01[clave].read_text(encoding="utf-8"))

    def fuente(clave):
        return {"archivo": mostrar(RESULTADOS_H01[clave]), "sha256": sha256(RESULTADOS_H01[clave])}

    meses = [201906, 201907]   # evaluacion.pliegues.BUSQUEDA
    if origen == "curva de rondas":
        r = leer("largas")
        if not r["hay_brazo"]:
            raise ValueError(f"la curva de rondas eligió k* = {r['k_elegido']}, las de la referencia: no hay brazo H1")
        return {}, int(r["k_elegido"]), {
            "origen": origen, "meses_de_busqueda": meses, "resultados": [fuente("largas")],
            "resumen": f"k* = {r['k_elegido']} de la grilla {r['grilla']}: máximo de M_201906 + M_201907 (5 semillas)"}
    if origen == "búsqueda":
        e, r = leer("estudio")["elegida"], leer("elegida")
        if e is None or not r.get("hay_brazo"):
            raise ValueError("la mejor prueba del estudio es la de la referencia: no hay brazo H2")
        if r["prueba"] != e["numero"]:
            raise ValueError(f"las rondas son de la prueba {r['prueba']} y la elegida es la {e['numero']}")
        return dict(e["params"]), int(r["k_elegido"]), {
            "origen": origen, "meses_de_busqueda": meses, "prueba": e["numero"],
            "resultados": [fuente("estudio"), fuente("elegida")],
            "resumen": (f"prueba {e['numero']} del estudio (la de mayor valor, muestra del 10 %); rondas k = "
                        f"{r['k_elegido']} con el train completo (5 semillas)")}
    raise ValueError(f"origen de hiperparámetros desconocido: {origen}")


def derivar(nombre: str) -> dict:
    """Catálogo de un brazo: el de `deriva_de` con lo que declara su spec, en otra carpeta de modelos.

    - `fraccion` (M01): `muestreo_continua` en cada estrategia;
    - `pesos_clase` (P01): `pesos_clase` y el `score` reescrito en las estrategias de `objetivos`; las demás quedan
      como en la base, con los mismos archivos y sha256 (la fábrica las reanuda, no las reentrena).
    - `baja3` (P03): además de `pesos_clase` con BAJA+3, `baja3` (meses, sha256 y filas de resultados/tc03_target_b3)
      en las estrategias de `objetivos` (solo el binario), y el `score` que nombra BAJA+3, su peso y sus meses.
    - `limpieza` (L01): `limpieza` en el catálogo (listas de `resultados/l01_series.json`); reentrena todas las
      estrategias.
    - `relleno` (I01): `relleno` en el catálogo, aprendido con el train de 2019 (`relleno_de_train`); reentrena todas
      las estrategias.
    - `bloques` (V01): `variables.bloques` en el catálogo, y en `features` la cantidad y la huella de la lista de
      variables que resulta (`predictores`); reentrena todas las estrategias.
    - `semillas` (R02): las estrategias de `objetivos` llevan esas semillas en vez de las de la base.
    - `variables` (S01): `variables` en las estrategias de `objetivos` (solo_mes y, con `sin_rotas_hasta`, la lista
      `excluidas` de rotas_hasta), con la cantidad y la huella de sus variables; el resto queda como en la base.
    - `hiperparametros_de` (H01): las estrategias de `objetivos` llevan los hiperparámetros y las rondas de los
      resultados de H01 (hiperparametros_h01) y su `hiperparametros_de`; las demás, «sin búsqueda».
    - `escala` (EP01): `variables.escala` en el catálogo (los montos en esa escala antes de lags y deltas, para todas
      las estrategias; las variables se llaman igual).
    - `meses_train` (todos-los-meses): `meses_train` en el catálogo (la fábrica entrena y sube con esa ventana), las
      mismas estrategias, semillas y cortes en otra carpeta de modelos, cada corte con `heredado_de`, y `validacion`:
      que no tiene validación propia, de qué receta y medición sale y qué evidencia descriptiva lo acompaña."""
    spec = CATALOGOS[nombre]
    if spec.get("reajuste"):
        return derivar_reajuste(nombre)
    if spec.get("respaldo"):
        return derivar_respaldo(nombre)
    base = spec["deriva_de"]
    cat = cargar(archivo(base))
    f = spec.get("fraccion")
    pesos = spec.get("pesos_clase")
    baja3 = baja3_de_tc03() if spec.get("baja3") else None
    objetivos = spec.get("objetivos")
    h01 = hiperparametros_h01(spec["hiperparametros_de"]) if spec.get("hiperparametros_de") else None
    cat.update({"nombre": nombre, "creado": time.strftime("%Y-%m-%dT%H:%M:%S"), "estado": spec["estado"],
                "deriva_de": {"catalogo": base, "archivo": archivo(base).relative_to(RAIZ).as_posix(),
                              "sha256": sha256(archivo(base))}})
    if spec.get("limpieza"):   # L01: cambia las variables de todas las estrategias (como `tratamiento`)
        cat["limpieza"] = limpieza_l01(spec["limpieza"])
    if spec.get("relleno"):   # I01: también cambia las variables de todas las estrategias
        cat["relleno"] = relleno_de_train(spec["relleno"], cat["tratamiento"], cat.get("limpieza"))
        cat["features"] = {**cat["features"], "relleno": (
            f"faltantes de las variables originales rellenados antes de lags y deltas ({spec['relleno']}, "
            f"features.sql_rellena; ver `relleno`)")}
    if spec.get("bloques"):   # V01: más variables para todas las estrategias
        cat["variables"] = {"bloques": list(FE.comprobar_bloques(spec["bloques"])),
                            "protocolo": "PLAN_PRUEBAS.md § 38"}
        pr = predictores(cat)
        cat["features"] = {**cat["features"], "definicion": pr["definicion"], "n": len(pr["predictores"]),
                           "sha256_nombres": pr["sha256_nombres"],
                           "archivo": "catalogo/predictores.json más los bloques (catalogo.predictores)"}
    if spec.get("meses_train"):   # todos-los-meses: otra ventana publicada; nada más cambia
        cat["meses_train"] = [int(m) for m in spec["meses_train"]]
        comprobar_meses_train(cat)
        cat["validacion"] = {
            "propia": None,
            "motivo": (f"entrenado con {texto_meses(spec['meses_train'])}: no queda ningún mes de 2019 con clase "
                       "después de su train"),
            "receta_de": (f"{base}: ganó la regla de pliegues (PLAN_PRUEBAS.md § 36 y § 40) y se volvió a juzgar con "
                          "cinco pliegues (TM01, § 47–48)"),
            "evidencia_descriptiva": "W01, largo de la ventana en 201910 (PLAN_PRUEBAS.md § 48, resultados/w01_ventanas.json)",
            "decision": "usar todos los datos posibles (decisión de Agustina del 7-dic, docs/CONSIGNA.md)",
            "cortes_heredados_de": {e["id"].replace(f"_{base}_", f"_{spec['sufijo']}_"): f"{e['id']} ({base})"
                                    for e in cat["estrategias"]}}
    if spec.get("escala"):   # EP01: los montos en otra escala, para todas las estrategias
        cat["variables"] = {**(cat.get("variables") or {}), "escala": FE.comprobar_escala(spec["escala"]),
                            "protocolo": "PLAN_PRUEBAS.md § 45"}
        cat["features"] = {**cat["features"], "escala": (
            f"montos (columnas {', '.join(FE.PREFIJOS_MONTO)}…) en {spec['escala']} dentro de su mes, antes de lags "
            "y deltas (features.escalar)")}
    for e in cat["estrategias"]:
        if objetivos and e["objetivo"] not in objetivos:
            if h01:   # H01: el multiclase conserva todo (modelos y sha256) y dice que no salió de una búsqueda
                e["hiperparametros_de"] = {"origen": "sin búsqueda"}
            continue   # igual que en la base: mismos modelos
        id_base = e["id"]
        e["id"] = e["id"].replace(f"_{base}_", f"_{spec['sufijo']}_")
        if f is not None:
            if e.get("muestreo_continua"):   # MB01: la base ya tenía muestreo (cf01_m25); el texto dice solo el nuevo
                e["candidato"] = e["candidato"].replace(
                    f"; muestreo de CONTINUA f = {e['muestreo_continua']['fraccion']:g}", "")
            e["candidato"] = f"{e['candidato']}; muestreo de CONTINUA f = {f:g}"
            e["muestreo_continua"] = {"fraccion": f, "peso": 1 / f,
                                      "muestra": ("semilla del modelo: numpy.random.default_rng(semilla) elige "
                                                  "round(f · n_continua) CONTINUA sin reposición en el orden del "
                                                  "entrenamiento (mes, cliente); todas las BAJA+1 y BAJA+2 "
                                                  "(entrenamiento.fabrica.muestra_continua)")}
        if baja3 is not None:
            b1 = float(pesos.get("BAJA+1", 1))   # R02: el combinado lleva además el peso de BAJA+1
            e["candidato"] = (f"{e['candidato']}" + (f"; BAJA+1 a peso {b1:g}" if b1 != 1 else "")
                              + f"; BAJA+3 ({texto_meses(baja3['meses'])}) a peso {float(pesos['BAJA+3']):g}")
            e["pesos_clase"] = dict(pesos)
            e["baja3"] = dict(baja3)
            e["score"] = score_con_pesos(pesos, baja3)
            e["score_corto"] = score_corto({"pesos_clase": pesos, "baja3": baja3})
        elif pesos is not None:
            e["candidato"] = f"{e['candidato']}; BAJA+1 a peso {float(pesos['BAJA+1']):g}"
            e["pesos_clase"] = dict(pesos)
            e["score"] = score_con_pesos(pesos)
            e["score_corto"] = score_corto({"pesos_clase": pesos})
        if spec.get("limpieza"):
            e["candidato"] = f"{e['candidato']}; limpieza L01: {', '.join(spec['limpieza'])}"
        if spec.get("relleno"):
            e["candidato"] = f"{e['candidato']}; relleno I01: {spec['relleno']}"
        if spec.get("bloques"):
            e["candidato"] = f"{e['candidato']}; variables V01: {', '.join(spec['bloques'])}"
        if spec.get("escala"):
            e["candidato"] = f"{e['candidato']}; montos en {spec['escala']}"
        if spec.get("variables"):   # S01: menos variables en esta estrategia; la lista del catálogo no cambia
            v = {"solo_mes": bool(spec["variables"].get("solo_mes"))}
            if spec["variables"].get("sin_rotas_hasta"):
                v["excluidas"] = rotas_hasta(spec["variables"]["sin_rotas_hasta"])
                v["fuente"] = (f"{CALIDAD_2019.relative_to(RAIZ).as_posix()}: rotas_por_mes hasta "
                               f"{spec['variables']['sin_rotas_hasta']}")
            e["variables"] = v
            pr = predictores_de(e, [c for c, _ in predictores(cat)["predictores"]])
            e["variables"].update(n=len(pr), sha256_nombres=sha_lista(pr))
            e["candidato"] = (f"{e['candidato']}; S01: {len(pr)} variables, "
                              + ("sin historia" if v["solo_mes"] else "con historia")
                              + (f" ni las {len(v['excluidas'])} rotas hasta {spec['variables']['sin_rotas_hasta']}"
                                 if v.get("excluidas") else ""))
        if h01:
            cambios, e["rondas"], e["hiperparametros_de"] = h01
            e["params"] = {**e["params"], **cambios}
            e["candidato"] = (f"{e['candidato']}; H01 ({spec['hiperparametros_de']}): {e['rondas']} rondas"
                              + "".join(f", {k} {v:g}" for k, v in cambios.items()))
        evaluador = spec.get("evaluador") or (
            "experimentos/r01_pliegues (no deriva cortes)" if spec.get("bloques")
            else "experimentos/m01_muestreo" if f is not None else "experimentos/p03_peso_baja3" if baja3
            else "experimentos/p01_peso_baja1" if pesos is not None
            else "experimentos/i01_relleno" if spec.get("relleno") else "experimentos/l01_limpieza")
        e["corte"] = {**e["corte"], "nota": (f"el corte de {base} hasta que {evaluador} derive el del "
                                             "brazo con el mismo procedimiento")}
        if spec.get("meses_train"):   # todos-los-meses: el corte se hereda y no se vuelve a derivar (decisión 5)
            e["candidato"] = f"{e['candidato']}; train {texto_meses(spec['meses_train'])}"
            e["corte"] = {**e["corte"], "heredado_de": f"{id_base} ({base})",
                          "nota": (f"heredado de {id_base} sin volver a derivarlo: no queda ningún mes de 2019 con "
                                   "clase después de su train (todos-los-meses, design decisión 5)")}
        semillas = [m["semilla"] for m in e["modelos"]]
        if spec.get("semillas"):   # R02: otras semillas que las de la base (primera y última, consecutivas)
            semillas = list(range(spec["semillas"][0], spec["semillas"][1] + 1))
            e["candidato"] = f"{e['candidato']}; semillas {semillas[0]}–{semillas[-1]}"
            if len(semillas) != len(e["modelos"]):   # MB01: 60 y no 20; el id (y la carpeta) dice cuántas
                e["id"] = e["id"].replace(f"_{len(e['modelos'])}s", f"_{len(semillas)}s")
        e["modelos"] = [{"semilla": s, "archivo": f"{e['id']}/semilla_{s}.txt", "sha256": None} for s in semillas]
    spec["archivo"].write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return cat


def derivar_respaldo(nombre: str) -> dict:
    """Catálogo con respaldo (cf01_m25_rs): las estrategias de `deriva_de` tal cual (mismos archivos, huellas y cortes)
    y, al final, el binario del brazo de S01 `respaldo` como una alternativa más, con `respaldo: true`, su carpeta de
    modelos (sha256 vacío hasta que la fábrica lo entrena con el train de siempre) y el corte de la recomendada, sin
    derivarlo: no decide la salida y así su lista tiene el mismo tamaño que la publicada (PLAN_PRUEBAS.md § 43)."""
    spec = CATALOGOS[nombre]
    base, de = spec["deriva_de"], spec["respaldo"]
    cat = cargar(archivo(base))
    (b,) = [e for e in cargar(archivo(de))["estrategias"] if e["objetivo"] == "binary"]
    (rec,) = [e for e in cat["estrategias"] if e["rol"] == ROL_OFICIAL]
    r = json.loads(json.dumps(b))
    r.update(id=f"respaldo_{de}_{len(b['modelos'])}s", rol=ROL_ALTERNATIVA, respaldo=True,
             candidato=f"{b['candidato']}; respaldo: se puntúa y se muestra, no decide la salida",
             corte={**rec["corte"], "nota": ("el de la recomendada, sin derivarlo: el respaldo no decide la salida y "
                                             "su lista tiene el mismo tamaño que la publicada (PLAN_PRUEBAS.md § 43)")})
    r["modelos"] = [{"semilla": m["semilla"], "archivo": f"{r['id']}/semilla_{m['semilla']}.txt", "sha256": None}
                    for m in b["modelos"]]
    cat["estrategias"].append(r)
    cat.update({"nombre": nombre, "creado": time.strftime("%Y-%m-%dT%H:%M:%S"), "estado": spec["estado"],
                "deriva_de": {"catalogo": base, "archivo": archivo(base).relative_to(RAIZ).as_posix(),
                              "sha256": sha256(archivo(base))},
                "respaldo": {"de": de, "archivo": archivo(de).relative_to(RAIZ).as_posix(),
                             "sha256": sha256(archivo(de))}})
    validar(cat)
    spec["archivo"].write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return cat


def derivar_reajuste(nombre: str, semillas: int | None = None, plazo_s: int | None = None) -> dict:
    """Catálogo con reajuste (cf01_rj): las estrategias de `deriva_de` tal cual (mismos archivos, huellas y cortes) y,
    al final, la de reajuste: sin modelos, con la receta del binario estático `de` (sus hiperparámetros y rondas, sus
    primeras `semillas` semillas, todas las filas) y su corte, heredado sin volver a derivarlo. `semillas` y `plazo_s`
    pisan los de CATALOGOS (los fija el tiempo medido, nunca la ganancia). Con `recomendado` en la spec
    (cf01_m25_t10_rj), derivar_reajuste_recomendado."""
    spec = CATALOGOS[nombre]
    if spec["reajuste"].get("recomendado"):
        return derivar_reajuste_recomendado(nombre, semillas, plazo_s)
    r, base = spec["reajuste"], spec["deriva_de"]
    n = r["semillas"] if semillas is None else int(semillas)
    plazo = r["plazo_s"] if plazo_s is None else int(plazo_s)
    cat = cargar(archivo(base))
    de = next(e for e in cat["estrategias"] if e["id"] == r["de"])
    if not REAJUSTE_MIN_SEMILLAS <= n <= len(de["modelos"]):
        raise ValueError(f"semillas del reajuste: {n}; tiene que estar entre {REAJUSTE_MIN_SEMILLAS} y "
                         f"{len(de['modelos'])} (las de {de['id']})")
    cat.update({"nombre": nombre, "creado": time.strftime("%Y-%m-%dT%H:%M:%S"), "estado": spec["estado"],
                "deriva_de": {"catalogo": base, "archivo": archivo(base).relative_to(RAIZ).as_posix(),
                              "sha256": sha256(archivo(base))}})
    cat["estrategias"].append({
        "id": r["id"], "rol": ROL_ALTERNATIVA, "tipo": REAJUSTE_TIPO, "objetivo": de["objetivo"],
        "columna_score": de["columna_score"], "num_class": de.get("num_class"),
        "score": (f"{de['score']}; el mismo binario reentrenado en cada corrida con los meses de la ventana "
                  "(hasta M−2)"),
        "score_corto": "P(BAJA+1∪BAJA+2), reajustado",
        "candidato": (f"reajuste mensual de {de['id']}: mismos hiperparámetros y rondas, {n} semillas, ventana de "
                      f"hasta {r['ventana']['max_meses']} meses que termina en M−2, sin búsqueda"),
        "target_version": de.get("target_version"),
        "receta": {
            "params": dict(de["params"]), "rondas": de["rondas"],
            "semillas": [m["semilla"] for m in de["modelos"][:n]], "ventana": dict(r["ventana"]),
            "muestreo_continua": None, "plazo_s": plazo,
            "medido_en": "docs/PLAN_PRUEBAS.md § A01 (ganancia, 2019) y docs/tiempos.md (tiempo en la VM)",
            "fuentes": {
                "params y rondas": f"los de {de['id']} (catálogo {base}), sin búsqueda",
                "semillas": (f"las primeras {n} de {de['id']}; la cantidad la fija el tiempo: "
                             "min(20, ⌊(0,75·(plazo − T_antes) − f) / t₅⌋) (design de reajuste-mensual, decisión 3)"),
                "ventana": ("de 201903 a M−2 hasta cinco meses; después, los últimos cinco: la ventana más larga "
                            "que 2019 permite medir (decisión 2)"),
                "muestreo_continua": "ninguno: todas las filas con peso 1 (decisión 7)",
                "plazo_s": ("segundos desde el inicio del comando: 900 − T_después − 120 (decisión 4); se puede pisar "
                            "con DMEYF_REAJUSTE_PLAZO_S")},
            "tiempo": {"estado": ("PROVISORIO: una lectura por ventana de la etapa 1 de R01 en n2-highmem-8, sin "
                                  "promediar; T_antes, f y T_después son estimaciones. Se fija con las tareas 2.1 "
                                  "y 8.2 de reajuste-mensual"),
                       "s_por_semilla_5_meses": 57.2, "fijo_s": 60, "antes_s": 45, "despues_s": 100}},
        "corte": {"tipo": "fraccion_clientes", "fraccion": de["corte"]["fraccion"],
                  "redondeo": de["corte"]["redondeo"], "heredado_de": de["id"],
                  "fuente": f"heredado de {de['id']} ({de['corte']['fuente']})",
                  "nota": ("no se volvió a derivar para el reajuste (otro tamaño de ensamble y otra ventana): "
                           "alcanza para una alternativa; una promoción tiene que derivarlo")},
        "modelos": []})
    validar(cat)
    spec["archivo"].write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return cat


# La fórmula de N de TR01 (a), la de experimentos/tr01_tiempo (MAXIMO, FRACCION); catalogo no importa ese módulo
# (lo importa a él, vía reajuste): el texto se lee de resultados/tr01_tiempo.json y, sin medir, es este.
FORMULA_N = "N = min(30, ⌊(0,90·(plazo − T_antes) − f₁₇) / t₁₇⌋)"


def tiempo_de_tr01() -> dict:
    """Lo que TR01 (a) midió en la VM con la ventana sintética de 17 meses (resultados/tr01_tiempo.json: N, f₁₇, t₁₇ y
    el pico de memoria) o, si todavía no se midió, la estimación del § 47, marcada PROVISORIO."""
    if TR01_TIEMPO.exists():
        t = json.loads(TR01_TIEMPO.read_text(encoding="utf-8"))
        return {"estado": f"medido en TR01 (a), {mostrar(TR01_TIEMPO)}", "semillas": t["N"],
                "fijo_s": t["fijo_s"], "s_por_semilla": t["s_por_semilla"], "antes_s": t["antes_s"],
                "despues_s": t["despues_s"], "pico_memoria_mb": t.get("pico_memoria_mb"),
                "ventana_medida": t["ventana"], "formula": t.get("formula") or FORMULA_N}
    return {"estado": ("PROVISORIO: estimación del § 47 (17 meses ≈ 2,5 millones de filas, M25 ≈ 0,26 de las filas "
                       "por semilla); se fija con TR01 (a), tarea 8.2 de todos-los-meses"),
            "semillas": None, "fijo_s": 90, "s_por_semilla": 62, "antes_s": 31, "despues_s": 90, "formula": FORMULA_N}


def derivar_reajuste_recomendado(nombre: str, semillas: int | None = None, plazo_s: int | None = None) -> dict:
    """Catálogo con el reajuste como RECOMENDADA (cf01_m25_t10_rj, design de todos-los-meses, decisiones 7 a 10): el
    reajuste primero, con rol recomendada y `sustituta` = el binario estático `de`; después `de` como primera
    alternativa y las demás estrategias de `deriva_de` tal cual (mismos archivos, huellas y cortes). La receta es la del
    binario estático (params, rondas y muestreo de CONTINUA), con sus primeras N semillas; la ventana, la de la spec
    (sin tope). N: `semillas`, o la que midió TR01 (a); sin ninguna de las dos, error (N la fija el tiempo)."""
    spec = CATALOGOS[nombre]
    r, base = spec["reajuste"], spec["deriva_de"]
    tiempo = tiempo_de_tr01()
    n = semillas if semillas is not None else r["semillas"] if r["semillas"] is not None else tiempo["semillas"]
    if n is None:
        raise ValueError(f"{nombre}: la cantidad de semillas la fija TR01 (a) con el tiempo de la ventana más larga "
                         f"({mostrar(TR01_TIEMPO)}) o `derivar --semillas N`")
    n, plazo = int(n), r["plazo_s"] if plazo_s is None else int(plazo_s)
    cat = cargar(archivo(base))
    de = next(e for e in cat["estrategias"] if e["id"] == r["de"])
    if not REAJUSTE_MIN_SEMILLAS <= n <= len(de["modelos"]):
        raise ValueError(f"semillas del reajuste: {n}; tiene que estar entre {REAJUSTE_MIN_SEMILLAS} y "
                         f"{len(de['modelos'])} (las de {de['id']}); con menos de {REAJUSTE_MIN_SEMILLAS}, el "
                         f"reajuste no es la recomendación y el activo es {base}")
    v = dict(r["ventana"])
    reajuste = {
        "id": r["id"], "rol": ROL_OFICIAL, "tipo": REAJUSTE_TIPO, "sustituta": de["id"], "objetivo": de["objetivo"],
        "columna_score": de["columna_score"], "num_class": de.get("num_class"),
        "score": (f"{de['score']}; el mismo binario reentrenado en cada corrida con los meses de la ventana "
                  "(hasta M−2)"),
        "score_corto": "P(BAJA+1∪BAJA+2), reajustado",
        "candidato": (f"{de['id']} reentrenado en cada corrida: misma receta, {n} semillas, ventana "
                      f"{v['primer_mes']}…M−2 sin tope; si no está disponible, la salida es la de {de['id']}"),
        "target_version": de.get("target_version"),
        "receta": {
            "params": dict(de["params"]), "rondas": de["rondas"],
            "semillas": [m["semilla"] for m in de["modelos"][:n]], "ventana": v,
            "muestreo_continua": de.get("muestreo_continua"), "plazo_s": plazo,
            "medido_en": ("docs/PLAN_PRUEBAS.md § 47–48 (TR01: tiempo de la ventana más larga, equivalencias) y la "
                          "receta de la sustituta"),
            "fuentes": {
                "params, rondas y muestreo": f"los de la sustituta {de['id']} (catálogo {base}), sin búsqueda",
                "semillas": (f"las primeras {n} de {de['id']}; la cantidad la fija el tiempo de la ventana de 17 meses: "
                             f"{tiempo['formula']}, mínimo {REAJUSTE_MIN_SEMILLAS} y nunca más que los "
                             f"{len(de['modelos'])} modelos de la sustituta (§ 47, TR01 (a))"),
                "ventana": ("de 201903 a M−2, sin tope: todos los meses con clase madura (decisión del 7-dic; "
                            "design de todos-los-meses, decisión 8)"),
                "plazo_s": ("segundos desde el inicio del comando: 900 − T_después − 120; se puede pisar con "
                            "DMEYF_REAJUSTE_PLAZO_S (0: la salida es la de la sustituta en cualquier máquina)")},
            "tiempo": {k: x for k, x in tiempo.items() if k not in ("semillas", "formula")}},
        "corte": {"tipo": "fraccion_clientes", "fraccion": de["corte"]["fraccion"],
                  "redondeo": de["corte"]["redondeo"], "heredado_de": de["id"],
                  "fuente": f"heredado de {de['id']} ({de['corte']['fuente']})",
                  "nota": ("no se volvió a derivar para el reajuste: misma receta y mismo objetivo que la sustituta; "
                           "cambian la ventana y la cantidad de semillas (design de todos-los-meses, decisión 7)")},
        "modelos": [], **({"rodante": r["rodante"]} if r.get("rodante") else {})}
    if de.get("variables"):
        reajuste["variables"] = dict(de["variables"])
    if de.get("pesos_clase"):
        reajuste["receta"]["pesos_clase"] = dict(de["pesos_clase"])
    sustituta = {**de, "rol": ROL_ALTERNATIVA,
                 "candidato": f"{de['candidato']}; sustituta de {r['id']}: la salida cuando el reajuste no está"}
    otras = [e for e in cat["estrategias"] if e is not de]
    cat.update({"nombre": nombre, "creado": time.strftime("%Y-%m-%dT%H:%M:%S"), "estado": spec["estado"],
                "deriva_de": {"catalogo": base, "archivo": mostrar(archivo(base)),
                              "sha256": sha256(archivo(base))},
                "estrategias": [reajuste, sustituta, *otras]})
    validar(cat)
    spec["archivo"].write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return cat


def sustituta_de(cat: dict) -> dict | None:
    """La sustituta de la recomendada, si la recomendada es un reajuste (todos-los-meses); si no, None."""
    rec = next((e for e in cat["estrategias"] if e.get("rol") == ROL_OFICIAL), None)
    if rec is None or not es_reajuste(rec):
        return None
    return next((e for e in cat["estrategias"] if e.get("id") == rec.get("sustituta")), None)


def es_reajuste(e: dict) -> bool:
    """¿La estrategia se entrena en la corrida (tipo reajuste)? Sus modelos no están en el catálogo."""
    return e.get("tipo") == REAJUSTE_TIPO


def validar_reajuste(e: dict, cat: dict) -> None:
    """Una estrategia de reajuste: binaria, sin modelos, con la receta completa y el corte heredado de una estrategia
    estática del mismo objetivo. Como alternativa (cf01_rj): nunca la primera alternativa (es el par fijo de la
    coincidencia y tiene que estar todos los meses) y sin muestreo (todas las filas). Como recomendada
    (todos-los-meses): solo con una `sustituta` (validar_sustituta). El mensaje nombra el campo que falta o difiere."""
    i = e.get("id")
    recomendada = e.get("rol") == ROL_OFICIAL
    if not recomendada:
        if e.get("rol") != ROL_ALTERNATIVA:
            raise ValueError(f"{i}: una estrategia de reajuste es la recomendada (con sustituta) o una alternativa")
        primera = next(x for x in cat["estrategias"] if x.get("rol") == ROL_ALTERNATIVA)
        if primera is e:
            raise ValueError(f"{i}: la primera alternativa no puede ser de reajuste (va después de las estáticas)")
        if "sustituta" in e:
            raise ValueError(f"{i}: solo un reajuste recomendado tiene sustituta")
    elif not e.get("sustituta"):
        raise ValueError(f"{i}: un reajuste no puede ser la recomendada sin una sustituta estática (puede no estar "
                         "disponible un mes y la salida tiene que existir siempre)")
    if e.get("modelos"):
        raise ValueError(f"{i}: una estrategia de reajuste no trae modelos (se entrenan en la corrida)")
    if e.get("objetivo") != "binary":
        raise ValueError(f"{i}: el reajuste solo está definido para el objetivo binario")
    if bloques(cat) and not str(cat.get("nombre", "")).startswith("cf02_e4_"):
        raise ValueError(f"{i}: un catálogo con bloques de variables no puede traer una estrategia de reajuste")
    receta = e.get("receta")
    if not isinstance(receta, dict):
        raise ValueError(f"{i}: falta el campo receta")
    for campo in CAMPOS_RECETA:
        if campo not in receta:
            raise ValueError(f"{i}: a la receta le falta el campo {campo}")
    for campo in CAMPOS_VENTANA:
        if campo not in (receta["ventana"] or {}):
            raise ValueError(f"{i}: a la receta le falta el campo ventana.{campo}")
    v, semillas = receta["ventana"], receta["semillas"]
    entero = lambda x: isinstance(x, int) and not isinstance(x, bool)  # noqa: E731
    sin_tope = v["max_meses"] is None   # todos-los-meses: 201903…M−2 entera
    if v["ultimo"] != "M-2" or not (sin_tope or entero(v["max_meses"]) and 1 <= v["max_meses"] <= REAJUSTE_MAX_MESES):
        raise ValueError(f"{i}: la ventana termina en M-2 y tiene entre 1 y {REAJUSTE_MAX_MESES} meses o ningún tope "
                         f"(null); dice {v}")
    if not entero(v["primer_mes"]) or v["primer_mes"] < REAJUSTE_PRIMER_MES or not 1 <= v["primer_mes"] % 100 <= 12:
        raise ValueError(f"{i}: primer_mes es un mes (yyyymm) desde {REAJUSTE_PRIMER_MES}, el primero con lags "
                         f"completos; dice {v['primer_mes']!r}")
    if not recomendada and receta["muestreo_continua"] is not None:
        raise ValueError(f"{i}: la receta entrena con todas las filas (muestreo_continua tiene que ser null)")
    if not semillas or len(set(semillas)) != len(semillas) or int(receta["rondas"]) < 1:
        raise ValueError(f"{i}: la receta necesita al menos una semilla, sin repetir, y al menos una ronda")
    if "rodante" in e:   # RE01: promediar con los reajustes completos de los `rodante` meses anteriores
        r = e["rodante"]
        if not entero(r) or not 1 <= r <= REAJUSTE_MAX_RODANTE:
            raise ValueError(f"{i}: rodante es cuántos meses anteriores se promedian, entre 1 y {REAJUSTE_MAX_RODANTE} "
                             f"(sin el campo, ninguno); dice {r!r}")
    plazo = receta["plazo_s"]
    if isinstance(plazo, bool) or not isinstance(plazo, (int, float)) or not 0 <= plazo < LIMITE_S:
        raise ValueError(f"{i}: plazo_s son segundos desde el inicio del comando, entre 0 y el límite de la corrida "
                         f"({LIMITE_S} s), sin llegar a él; dice {plazo!r}")
    corte = e.get("corte") or {}
    for campo in ("fraccion", "heredado_de", "fuente"):
        if campo not in corte:
            raise ValueError(f"{i}: al corte le falta el campo {campo}")
    de = next((x for x in cat["estrategias"] if x.get("id") == corte["heredado_de"] and not es_reajuste(x)), None)
    if de is None or de.get("objetivo") != e["objetivo"] or de["corte"]["fraccion"] != corte["fraccion"]:
        raise ValueError(f"{i}: el corte se hereda de una estrategia estática del catálogo con el mismo objetivo y "
                         f"la misma fracción; heredado_de dice {corte['heredado_de']!r}")
    if receta["params"] != de.get("params") or receta["rondas"] != de.get("rondas"):
        raise ValueError(f"{i}: los hiperparámetros y las rondas de la receta son los de {de['id']} (el reajuste es "
                         "ese modelo reentrenado, sin búsqueda)")
    if semillas != [m["semilla"] for m in de["modelos"][:len(semillas)]]:
        raise ValueError(f"{i}: las semillas de la receta son las primeras de {de['id']}, en su orden")
    if recomendada:
        validar_sustituta(e, cat)


def validar_sustituta(e: dict, cat: dict) -> None:
    """El reajuste recomendado y su sustituta (todos-los-meses, design decisión 7): la sustituta es una estrategia
    estática del catálogo, del mismo objetivo, la primera alternativa y de la que se hereda el corte; la receta es la
    suya (params, rondas y muestreo de CONTINUA) y las semillas, sus primeras, al menos REAJUSTE_MIN_SEMILLAS. La
    sustituta entrena solo con la clase binaria (sin pesos por clase, BAJA+3 ni variables propias), que es lo que el
    reajuste sabe etiquetar."""
    i, receta = e["id"], e["receta"]
    s = next((x for x in cat["estrategias"] if x.get("id") == e["sustituta"]), None)
    if s is None or es_reajuste(s):
        raise ValueError(f"{i}: la sustituta {e['sustituta']!r} tiene que ser una estrategia estática del catálogo")
    primera = next((x for x in cat["estrategias"] if x.get("rol") == ROL_ALTERNATIVA), None)
    if primera is not s:
        raise ValueError(f"{i}: la sustituta {s['id']} tiene que ser la primera alternativa (el par fijo de la "
                         "coincidencia, puntuada todos los meses)")
    if s.get("objetivo") != e["objetivo"] or e["corte"]["heredado_de"] != s["id"]:
        raise ValueError(f"{i}: el corte se hereda de la sustituta {s['id']}, del mismo objetivo; heredado_de dice "
                         f"{e['corte']['heredado_de']!r}")
    for campo in ("params", "rondas"):
        if receta[campo] != s.get(campo):
            raise ValueError(f"{i}: la receta difiere de la sustituta en {campo}")
    if receta["muestreo_continua"] != s.get("muestreo_continua"):
        raise ValueError(f"{i}: la receta difiere de la sustituta en muestreo_continua")
    if len(receta["semillas"]) < REAJUSTE_MIN_SEMILLAS:
        raise ValueError(f"{i}: la receta tiene {len(receta['semillas'])} semillas; un reajuste recomendado necesita "
                         f"al menos {REAJUSTE_MIN_SEMILLAS}")
    for campo in ("pesos_clase", "baja3", "variables"):
        if s.get(campo) and not str(cat.get("nombre", "")).startswith("cf02_e4_"):
            raise ValueError(f"{i}: la sustituta declara {campo}; el reajuste solo entrena con la clase binaria y "
                             "todas las variables")
    otras = [x for x in cat["estrategias"] if x.get("rol") == ROL_ALTERNATIVA and x is not s and not es_reajuste(x)]
    if not otras:   # un mes sin el reajuste, la sustituta es la recomendada: tiene que quedar otra estrategia puntuada
        raise ValueError(f"{i}: además de la sustituta {s['id']} hace falta otra alternativa estática (un mes sin el "
                         "reajuste la sustituta es la recomendada y se puntúan al menos dos estrategias)")


def arboles_esperados(e: dict, m: dict) -> int:
    """Cuántos árboles tiene que tener el modelo `m` de la estrategia estática `e` (la inferencia lo verifica).
    El campo `arboles` del modelo, si está (lo escriben `construir` y el reajuste); si no, `rondas` de la estrategia
    por la cantidad de clases (1 en el binario): la fábrica entrena un número fijo de rondas, sin parada temprana, y no
    escribe `arboles` (activar-cf01-m25: cf01_m25 y los demás catálogos de la fábrica no lo tienen; cf01 dice 300 y
    900 con 300 rondas). Sin ninguno de los dos, error: el catálogo no se puede verificar."""
    if m.get("arboles") is not None:
        return int(m["arboles"])
    if not isinstance(e.get("rondas"), int) or isinstance(e.get("rondas"), bool) or e["rondas"] < 1:
        raise ValueError(f"{e.get('id')}: el modelo {m.get('archivo')} no dice cuántos árboles tiene y la estrategia "
                         f"no dice cuántas rondas (`arboles` del modelo o `rondas` de la estrategia)")
    return e["rondas"] * (e.get("num_class") or 1)


def comprobar_meses_train(cat: dict) -> None:
    """Un catálogo con su propia ventana publicada (`meses_train`, todos-los-meses) no puede declarar relleno ni BAJA+3:
    los dos se aprenden o se recortan con el train (fabrica.adaptar_a_meses, que toma como base 201903–201906), y
    quedarían rehechos con otra ventana que la que el catálogo declara. Para eso hace falta otro cambio."""
    if not cat.get("meses_train"):
        return
    if cat.get("relleno") or any(e.get("baja3") for e in cat.get("estrategias") or []):
        raise ValueError("un catálogo con meses_train no puede declarar relleno ni baja3: se rehacen con la ventana "
                         "201903–201906 (fabrica.adaptar_a_meses), no con la que declara el catálogo")


def validar(cat: dict) -> None:
    """Forma de las estrategias del catálogo (n-estrategias, decisión 2): al menos dos, exactamente una
    recomendada y las demás alternativas, sin ids repetidos. De una estrategia estática lee `id` y `rol` y, de cada
    modelo, que se sepa cuántos árboles tiene (arboles_esperados: así un manifiesto que la inferencia no puede
    verificar se rechaza al preparar la carpeta y no en el primer mes); una de reajuste (`tipo`) pasa además por
    validar_reajuste. Un id no puede ser un rol: el reporte usa los roles como clave de la recomendada y de la primera
    alternativa (comun.por_clave)."""
    escala(cat)   # una escala de montos desconocida se rechaza al preparar la carpeta
    comprobar_meses_train(cat)
    estr = cat.get("estrategias") or []
    roles = [e.get("rol") for e in estr]
    ids = [e.get("id") for e in estr]
    if len(estr) < 2:
        raise ValueError(f"el catálogo debe tener al menos dos estrategias; tiene {len(estr)}")
    desconocidos = sorted({str(r) for r in roles} - {ROL_OFICIAL, ROL_ALTERNATIVA})
    if desconocidos:
        raise ValueError(f"rol desconocido {desconocidos}: cada estrategia es {ROL_OFICIAL} o {ROL_ALTERNATIVA}")
    if roles.count(ROL_OFICIAL) != 1:
        raise ValueError(f"el catálogo debe tener exactamente una estrategia {ROL_OFICIAL}; "
                         f"tiene {roles.count(ROL_OFICIAL)}")
    repetidos = sorted({str(i) for i in ids if ids.count(i) > 1})
    if repetidos:
        raise ValueError(f"ids de estrategia repetidos: {repetidos}")
    if set(ids) & {ROL_OFICIAL, ROL_ALTERNATIVA}:
        raise ValueError("el id de una estrategia no puede ser el nombre de un rol")
    if sum(es_reajuste(e) for e in estr) > 1:
        raise ValueError("el catálogo admite a lo sumo una estrategia de reajuste")
    respaldos = [e for e in estr if e.get("respaldo")]   # modelo-de-respaldo: una alternativa más, nunca la salida
    if len(respaldos) > 1 or any(e.get("rol") != ROL_ALTERNATIVA or es_reajuste(e) for e in respaldos):
        raise ValueError("a lo sumo un respaldo, y tiene que ser una alternativa estática (no decide la salida)")
    for e in estr:
        if es_reajuste(e):
            validar_reajuste(e, cat)
        else:
            for m in e.get("modelos") or []:
                arboles_esperados(e, m)


def cargar(path: Path | None = None) -> dict:
    return json.loads(Path(path or archivo()).read_text(encoding="utf-8"))


def verificar(destino: Path, nombre: str | None = None) -> list[str]:
    """Modelos del catálogo versionado que faltan en `destino` o cuyo sha256 no coincide con el manifiesto."""
    malos = []
    for e in cargar(archivo(nombre))["estrategias"]:
        for m in e["modelos"]:
            p = destino / m["archivo"]
            if not p.exists():
                malos.append(f"{m['archivo']}: falta")
            elif sha256(p) != m["sha256"]:
                malos.append(f"{m['archivo']}: sha256 distinto del manifiesto")
    return sorted(set(malos))


def carpetas_de_modelos(cat: dict) -> list[str]:
    """Las carpetas de los modelos del manifiesto (una por estrategia, p. ej. binario_cf01_m25_20s), en orden."""
    carpetas = {Path(m["archivo"]).parent.as_posix() for e in cat["estrategias"] for m in e.get("modelos") or []}
    if "." in carpetas:
        raise ValueError("un modelo del manifiesto no está en la carpeta de su estrategia")
    return sorted(carpetas)


def bajar(nombre: str, destino: Path) -> list[str]:
    """Copia los modelos del bucket a `destino` y los verifica contra el manifiesto. Solo las carpetas de los modelos
    del manifiesto (gcloud storage rsync de cada una) y los .json del primer nivel de la carpeta publicada (manifiestos
    fabricados e informes de la fábrica: scripts/vm_clase.sh, ensayo_general.sh y cadena_desde_crudo.sh preparan con
    <modelos>/estrategias_<nombre>.json). La carpeta publicada trae además los modelos de otros catálogos que había en
    la máquina que la subió: la de cf01_m25 pesa 856 MB y su catálogo usa 163 MB (activar-cf01-m25, al probar el
    README sobre la muestra chica, la bajada entera se colgó horas)."""
    destino.mkdir(parents=True, exist_ok=True)
    origen = CATALOGOS[nombre].get("modelos_de", nombre)   # cf01_rj no tiene modelos propios: son los de cf01
    carpetas = carpetas_de_modelos(cargar(archivo(nombre)))   # el manifiesto versionado, antes de ir a la red
    try:   # sin sesión o sin acceso de lectura, falla esta primera copia (los manifiestos), antes de bajar ningún modelo
        subprocess.run([gcloud(), "storage", "cp", f"{BUCKET}/catalogo/{origen}/*.json", str(destino)], check=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as e:   # FileNotFoundError: gcloud no está instalado
        raise SystemExit(f"catalogo bajar: gcloud no pudo leer {BUCKET}/catalogo/{origen}/ ({e}). Hace falta gcloud "
                         "con una sesión (gcloud auth login) de una cuenta con acceso de lectura al bucket, que da la "
                         "administradora del proyecto: README, «1. Acceso» y «4. Catálogo».") from e
    for carpeta in carpetas:   # si una de estas copias se corta (red, Ctrl-C), el error es el de gcloud, tal cual
        (destino / carpeta).mkdir(parents=True, exist_ok=True)
        subprocess.run([gcloud(), "storage", "rsync", "--recursive", f"{BUCKET}/catalogo/{origen}/{carpeta}/",
                        str(destino / carpeta)], check=True)
    return verificar(destino, nombre)


def copiar_publicados(nombre: str, origen: Path, destino: Path, objetivo: str = "binary") -> list[str]:
    """Copia de `origen` (una bajada del bucket) a `destino` SOLO los modelos de `objetivo` del catálogo versionado
    `nombre`, cada uno comprobado contra su sha256. Nada más pasa: ni manifiestos ni modelos de otros catálogos que
    haya en la carpeta publicada. Si un modelo falta o no coincide, ValueError y no se copia ninguno."""
    modelos = [m for e in cargar(archivo(nombre))["estrategias"] if e["objetivo"] == objetivo for m in e["modelos"]]
    malos = [m["archivo"] for m in modelos
             if not (origen / m["archivo"]).exists() or sha256(origen / m["archivo"]) != m["sha256"]]
    if malos or not modelos:
        raise ValueError(f"{nombre}: modelos publicados que faltan o no tienen el sha256 del catálogo: {malos}")
    for m in modelos:
        (destino / m["archivo"]).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origen / m["archivo"], destino / m["archivo"])
    return [m["archivo"] for m in modelos]


def copiar_de_pliegue(nombre: str, origen: Path, destino: Path, meses, objetivo: str = "binary") -> list[str]:
    """Reutiliza los modelos que otra medición fabricó para un pliegue (R02 toma de R01 las 20 semillas de cf01_m25).
    `origen`: la carpeta de ese pliegue bajada del bucket, con su manifiesto (estrategias_<nombre>.json) y su marca
    (meses_de_train.json). Copia a `destino` los modelos de `objetivo` del manifiesto y la marca, si el manifiesto y
    la marca dicen los `meses` pedidos, el catálogo de la marca es el versionado de hoy y cada archivo tiene el sha256
    de su manifiesto. Si algo no coincide, ValueError y no se copia nada. El manifiesto no se copia: lo escribe la
    fábrica, que reanuda estos modelos y entrena los que falten."""
    meses = [int(m) for m in meses]
    man = cargar(origen / f"estrategias_{nombre}.json")
    marca = json.loads((origen / "meses_de_train.json").read_text(encoding="utf-8"))
    esperada = {"meses": meses, "catalogo": nombre, "catalogo_sha256": sha256(archivo(nombre))}
    if (man.get("fabrica") or {}).get("meses") != meses or marca != esperada:
        raise ValueError(f"{nombre}: la carpeta es de {marca} (manifiesto: {(man.get('fabrica') or {}).get('meses')}) "
                         f"y se pide {esperada}")
    modelos = [m for e in man["estrategias"] if e["objetivo"] == objetivo for m in e["modelos"]]
    malos = [m["archivo"] for m in modelos if not m.get("sha256") or not (origen / m["archivo"]).exists()
             or sha256(origen / m["archivo"]) != m["sha256"]]
    if malos or not modelos:
        raise ValueError(f"{nombre}: modelos del pliegue que faltan o no tienen el sha256 de su manifiesto: {malos}")
    for m in modelos:
        (destino / m["archivo"]).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origen / m["archivo"], destino / m["archivo"])
    shutil.copyfile(origen / "meses_de_train.json", destino / "meses_de_train.json")
    return [m["archivo"] for m in modelos]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Catálogos de estrategias: bajar del bucket, verificar o construir.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("bajar", "verificar"):
        p = sub.add_parser(c)
        p.add_argument("--catalogo", choices=sorted(CATALOGOS), default=ACTIVO)
        p.add_argument("--destino", type=Path, default=RUTAS.modelos, help="carpeta de los modelos (RUTAS.modelos)")
    p = sub.add_parser("copiar-publicados", help="de una bajada del bucket, solo los modelos propios y comprobados")
    p.add_argument("--catalogo", choices=sorted(CATALOGOS), required=True)
    p.add_argument("--origen", type=Path, required=True)
    p.add_argument("--destino", type=Path, required=True)
    p.add_argument("--objetivo", default="binary")
    p = sub.add_parser("copiar-de-pliegue", help="de la carpeta de un pliegue de otra medición, sus modelos comprobados")
    p.add_argument("--catalogo", choices=sorted(CATALOGOS), required=True)
    p.add_argument("--origen", type=Path, required=True)
    p.add_argument("--destino", type=Path, required=True)
    p.add_argument("--meses", type=int, nargs="+", required=True)
    p = sub.add_parser("derivar", help="brazo de un experimento desde su base (muestreo, pesos por clase o limpieza)")
    p.add_argument("--catalogo", choices=sorted(k for k, v in CATALOGOS.items() if "deriva_de" in v), required=True)
    p.add_argument("--semillas", type=int, help="solo con reajuste: cuántas semillas (las primeras del binario)")
    p.add_argument("--plazo", type=int, help="solo con reajuste: plazo en segundos desde el inicio del comando")
    p = sub.add_parser("construir", help="histórico: desde las corridas de un experimento con modelos sin nombres")
    p.add_argument("--catalogo", choices=sorted(CATALOGOS), default=ACTIVO)
    p.add_argument("--modelos-de", "--e01", dest="modelos_de", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "copiar-publicados":
        copiados = copiar_publicados(a.catalogo, a.origen, a.destino, a.objetivo)
        print(f"{a.catalogo}: {len(copiados)} modelos de {a.objetivo} comprobados y copiados a {a.destino}")
        return 0
    if a.cmd == "copiar-de-pliegue":
        copiados = copiar_de_pliegue(a.catalogo, a.origen, a.destino, a.meses)
        print(f"{a.catalogo}: {len(copiados)} modelos del pliegue {a.meses} comprobados y copiados a {a.destino}")
        return 0
    if a.cmd == "derivar":
        con_reajuste = bool(CATALOGOS[a.catalogo].get("reajuste"))
        if not con_reajuste and (a.semillas is not None or a.plazo is not None):
            ap.error("--semillas y --plazo son de un catálogo con reajuste")
        cat = derivar_reajuste(a.catalogo, a.semillas, a.plazo) if con_reajuste else derivar(a.catalogo)
        for e in cat["estrategias"]:
            print(e["id"], (e.get("muestreo_continua") or {}).get("fraccion", 1), e.get("pesos_clase") or "-",
                  len(e["modelos"]), "modelos")
            if es_reajuste(e):
                r = e["receta"]
                print(f"  reajuste: {len(r['semillas'])} semillas {r['semillas']}, ventana {r['ventana']}, plazo "
                      f"{r['plazo_s']} s, corte {e['corte']['fraccion']} heredado de {e['corte']['heredado_de']}")
            if e.get("baja3"):
                print(f"  baja3: meses {e['baja3']['meses']}, filas {e['baja3']['filas']}, "
                      f"sha256 {e['baja3']['sha256'][:12]}…; score: {e['score']}")
        if escala(cat) != "ninguna":
            print("escala de los montos:", escala(cat))
        if cat.get("limpieza"):
            print("limpieza:", {k: v for k, v in cat["limpieza"].items() if k != "fuente"})
        if cat.get("relleno"):
            r = cat["relleno"]
            print(f"relleno: {r['metodo']}, {len(r.get('variables') or [])} rellenables, excluidas "
                  f"{r.get('excluidas')}, {len(r.get('reemplazo') or {})} con reemplazo")
        print(f"catálogo: {mostrar(CATALOGOS[a.catalogo]['archivo'])}")
        return 0
    if a.cmd == "construir":
        cat = construir(a.modelos_de.resolve(), a.catalogo)
        for e in cat["estrategias"]:
            print(e["id"], e["rol"], e["corte"]["fraccion"], [m["sha256"][:12] for m in e["modelos"]])
        print(f"catálogo: {mostrar(CATALOGOS[a.catalogo]['archivo'])}; modelos en {RUTAS.modelos}")
        return 0
    malos = bajar(a.catalogo, a.destino) if a.cmd == "bajar" else verificar(a.destino, a.catalogo)
    for m in malos:
        print(m, file=sys.stderr)
    total = sum(len(e["modelos"]) for e in cargar(archivo(a.catalogo))["estrategias"])
    print(f"{a.catalogo}: {'todos los modelos coinciden con el manifiesto' if not malos else f'{len(malos)} con problemas'} "
          f"({total} en el catálogo) en {a.destino}")
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main())
