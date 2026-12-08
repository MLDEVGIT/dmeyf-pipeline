# Exploratorio Colab — Top 5 Pipelines Híbridas (solo 2019)

> **Alcance:** Medición exploratoria corrida en Colab (bloques sin fuga `201905–201907` y `201907–201909`; `201910` bloqueado y sin datos de 2020, cumpliendo R1). **No entra todavía en la Sección 2 de `docs/MEJORAS.md`**, que usa el protocolo oficial R01 de 20 semillas. Datos completos en `resultados/exploratorio_top5_colab.json`.

## Bloque 1 (201905, 201906, 201907)
Estático y poda congelados en `201901–201903`; reajuste móvil hasta `M-2`.

| Pipeline | Banda (M) | Δ cf01 (M) | @2.4% (M) | Accuracy | AUC | Prec | Recall | BAJA+2 | VM est (s) | Margen 900s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `PL09_Hibrido_Est_Rj4_B2Focus` | 858.97 | +40.94 | 845.87 | 0.9762 | 0.9207 | 0.1082 | 0.5250 | 1000 | 523 | 377 |
| `PL07_Hibrido_Est_Rj4_MC_Podado` | 858.06 | +40.03 | 848.07 | 0.9763 | 0.9203 | 0.1084 | 0.5261 | 1002 | 530 | 370 |
| `PL05_Hibrido_Est_Rj4_DobleSem` | 856.29 | +38.26 | 849.17 | 0.9763 | 0.9207 | 0.1085 | 0.5265 | 1003 | 611 | 289 |
| `PL04_Hibrido_Est_Rj4_5050` | 856.18 | +38.15 | 848.07 | 0.9763 | 0.9207 | 0.1084 | 0.5259 | 1002 | 385 | 515 |
| `PL06_Hibrido_Est_Rj4_B4Recencia` | 856.15 | +38.12 | 842.57 | 0.9762 | 0.9207 | 0.1079 | 0.5236 | 997 | 394 | 506 |
| `M00_Control_cf01` | 818.03 | +0.00 | 800.77 | 0.9760 | 0.9150 | 0.1038 | 0.5033 | 959 | 120 | 780 |

## Bloque 2 (201907, 201908, 201909)
Estático y poda congelados en `201901–201905`; reajuste móvil hasta `M-2`.

| Pipeline | Banda (M) | Δ cf01 (M) | @2.4% (M) | Accuracy | AUC | Prec | Recall | BAJA+2 | VM est (s) | Margen 900s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `PL06_Hibrido_Est_Rj4_B4Recencia` | 779.25 | +29.04 | 779.82 | 0.9762 | 0.9156 | 0.0998 | 0.5203 | 946 | 392 | 508 |
| `PL09_Hibrido_Est_Rj4_B2Focus` | 776.91 | +26.71 | 778.72 | 0.9762 | 0.9157 | 0.0997 | 0.5196 | 945 | 534 | 366 |
| `PL05_Hibrido_Est_Rj4_DobleSem` | 775.99 | +25.79 | 772.12 | 0.9762 | 0.9157 | 0.0991 | 0.5164 | 939 | 603 | 297 |
| `PL07_Hibrido_Est_Rj4_MC_Podado` | 775.59 | +25.39 | 775.42 | 0.9762 | 0.9153 | 0.0994 | 0.5181 | 942 | 540 | 360 |
| `PL04_Hibrido_Est_Rj4_5050` | 775.51 | +25.30 | 773.22 | 0.9762 | 0.9157 | 0.0992 | 0.5168 | 940 | 386 | 514 |
| `M00_Control_cf01` | 750.20 | +0.00 | 739.12 | 0.9760 | 0.9082 | 0.0959 | 0.4999 | 909 | 120 | 780 |

## Receta de las 5 pipelines candidatas

1. **`PL06_Hibrido_Est_Rj4_B4Recencia` (recomendada, ~6,5 min en VM):** 50 % Estático offline (`LGBM fe_pdf 412 vars` + `LGBM rank_cero 275 vars` + `XGBoost hist 412 vars`, 6+6+4 semillas) + 50 % Reajuste 4m (`M-5..M-2`, 4+4+3 semillas) con muestreo escalonado por recencia (`40%/30%/20%/15%` repesado `1/f`, 100 % bajas), `Logit Z-Score` y corte `2,40 %`.
2. **`PL09_Hibrido_Est_Rj4_B2Focus` (#1 en Bloque 1, ~8,9 min en VM):** 45 % Estático + 25 % Reajuste 4m + 30 % dos LightGBM focalizados en `BAJA+2` (`w_baja1=0,30`, `w_baja2=1,50`, `w_baja3=0,45`: estándar + *shallow* `max_depth=5`, `L2=10`).
3. **`PL07_Hibrido_Est_Rj4_MC_Podado` (~9,0 min en VM):** 45 % Estático + 40 % Reajuste 4m + 15 % Multiclase podado (`412 vars`, 3 semillas, `P(BAJA+2)`).
4. **`PL05_Hibrido_Est_Rj4_DobleSem` (~10,2 min en VM):** 50 % Estático + 50 % Reajuste 4m con doble semilla (`8+8+5`).
5. **`PL04_Hibrido_Est_Rj4_5050` (~6,4 min en VM):** 50 % Estático + 50 % Reajuste 4m base (`m25` plano + pesos lineales `0,5 -> 1,0`, 4+4+3 semillas).
