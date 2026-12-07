# Tasks

Rama `agustina/estrategias-del-podio`, PR a `main`. Solo 2019; 201910 bloqueado; nada de 2020. **En este cambio no se
crea ninguna VM ni se calcula ninguna ganancia hasta que el código esté revisado:** los grupos 1 a 6 se hacen con datos
sintéticos y con la muestra chica; los grupos 7 y 8 quedan sin tildar.

## 1. Elección y protocolo (antes de escribir el código que mide)

- [x] 1.1 Elegir las candidatas con su porqué y la evidencia, y decidir entre los rangos de cero fijo y
  `correccion-por-inflacion`. Verificar: `design.md`, decisiones 1 y 5
- [x] 1.2 Escribir `docs/PLAN_PRUEBAS.md` § 45 «EP01 — dos modelos combinados por rangos (protocolo, escrito antes de
  calcular)» y el § 46 vacío. Verificar: la sección está commiteada antes del primer commit que toca código
- [x] 1.3 `docs/MEJORAS.md`: Sección 4 con los brazos declarados y el paso 8 y el 10 del orden planeado; nota de la
  decisión en la propuesta de `correccion-por-inflacion`. Verificar: `grep -n "§ 45" docs/MEJORAS.md`
- [x] 1.4 `openspec validate estrategias-del-podio --strict`

## 2. Escala por mes de los montos

- [x] 2.1 `features.py`: `ESCALAS`, `comprobar_escala`, `montos` y `escalar`; el paso `src_escalada` en
  `crear_src` y en `etapas/features.py`, con la escala de `variables.escala` del catálogo. Verificar:
  `pruebas/test_escala.py`: valores conocidos, empates, cero y faltante, solo el mes, lag del rango, sin escala la
  consulta de siempre, escala desconocida
- [x] 2.2 La escala por la fábrica (`vista_features`, `cargar_entrenamiento`, informe y manifiesto), la evaluación
  (`cf01_cortes.datos`) y el reajuste (`guardar_variables`). Verificar: `pruebas/test_escala.py`: fábrica y corrida
  dan las mismas variables con la escala

## 3. Catálogos de los segundos modelos

- [x] 3.1 `CATALOGOS` con `cf01_m25_s2mc` (multiclase de M25 con las semillas de R02) y `cf01_m25_z` (M25 con la
  escala y esas semillas); `catalogo.escala`; `derivar` con `escala`; los dos manifiestos derivados. Verificar:
  `pruebas/test_ep01.py` (`TestCatalogosEP01`): semillas, muestreo, escala, sin sha256 en lo que se fabrica, el
  binario de `cf01_m25_s2mc` igual al de `cf01_m25`, `fabrica.plan` los acepta

## 4. Medición

- [x] 4.1 `experimentos/r01_pliegues.py`: `puntajes` con `objetivo` y con la escala en la clave de su caché. Verificar:
  las pruebas de R01 y R02 sin cambios
- [x] 4.2 `experimentos/ep01_podio.py`: rangos, los dos brazos, descriptivos, R40 y S40, controles
  (`nulo_igual_a_la_etapa_1`, `igual_a_r02`, semillas, `mismas_filas`, clientes) y adopción. Verificar:
  `pruebas/test_ep01.py` de punta a punta con datos sintéticos, y que cada control termina con error cuando falla
- [x] 4.3 Las constantes del § 45 son las del código. Verificar: `scripts/verificar_ep01.py` y `pruebas/test_ep01.py`

## 5. Script de la VM

- [x] 5.1 `scripts/r01_vm.sh` con `R01_OBJETIVO` (por defecto `binary`) y modelos publicados del objetivo que fabrica;
  `scripts/ep01_vm.sh` (`brazo`, `evaluar`). Verificar: `bash -n` y `pruebas/test_ep01.py` (`TestComandosDeLaVM`) con
  programas falsos: R01 y R02 hacen lo de antes; `ep01_vm.sh` fabrica en `ep01/pliegues/` con su objetivo, baja R02 y
  EP01 y evalúa

## 6. Humo y cierre del código

- [x] 6.1 Humo con la muestra chica (`scripts/muestra_chica.py`, 1/20 de los clientes): los cuatro catálogos en los
  cuatro pliegues (`fabrica --muestra`) y `ep01_podio --sin-controles`; `mismas_filas` comprobado aparte sobre esos
  modelos. Verificar: termina, el manifiesto de `cf01_m25_z` dice la escala, 20 de 20 huellas iguales por pliegue
  (hecho el 6-dic: medición en 45 s; el multiclase ≈ 3,1 veces el binario por modelo; las cifras de la muestra no
  miden nada)
- [x] 6.2 `openspec validate estrategias-del-podio --strict` y pruebas completas en verde. Verificar:
  `python -m unittest discover -s pruebas -t .`

## 7. Corrida (7-dic)

- [x] 7.1 Actualizar la rama con `main` y pushearla. Verificar: pruebas en verde
- [x] 7.2 `scripts/ep01_vm.sh brazo cf01_m25_s2mc` y `brazo cf01_m25_z` en dos `n2-highmem-8`; `evaluar` en la de
  `cf01_m25_z`; traer `resultados/ep01_podio.json`, borrar las VMs y anotarlas en `docs/nube.md`. Verificar: los
  controles del resumen en verdadero (cumplidos: ruido de R02, filas 0 y 0b iguales a R02, semillas, mismas filas)

## 8. Resultado

- [x] 8.1 Escribir el § 46 y las filas de la Sección 4 de `docs/MEJORAS.md`. Verificar: `scripts/verificar_ep01.py`
  (47 cifras, 0 faltan)
- [x] 8.2 Adopción: **no corresponde**. Ningún brazo mejora (`rango_bm` S = −12,69 M con 201907 vetando; `rango_bz`
  S = +7,15 M contra 9,85 M), así que no hay estrategia «combinación», corte por MVE, control de tiempo ni ensayo que
  hacer; `cf01_m25` sigue de referencia
- [x] 8.3 `correccion-por-inflacion`: se archiva sin implementar (`design.md`, decisión 5; nota de cierre en su
  propuesta y paso 10 de `docs/MEJORAS.md`)
