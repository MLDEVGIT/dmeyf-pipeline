# Tasks

Rama `agustina/remedicion-sobre-m25`, PR a `main`. Solo 2019; 201910 bloqueado; nada de 2020. **En este cambio no se
crea ninguna VM, no se entrena ningún modelo real y no se calcula ninguna ganancia** hasta que el código esté
revisado: los grupos 1 a 5 se hacen con datos sintéticos; los grupos 6 a 8 quedan sin tildar.

## 1. Protocolo (antes de escribir el código que mide)

- [x] 1.1 Escribir `docs/PLAN_PRUEBAS.md` § 39 «R02 — remedición sobre M25 (protocolo, escrito antes de calcular)»:
  referencia y pool, cómo se sortean las filas, fila 0 y fila 0b, los dos brazos con sus semillas nuevas y por qué no `cf01_p03` ni `cf01_i2`, el brazo
  condicionado y su lectura, `cf01` descriptivo, error de la familia, potencia con los lugares ⟨etapa 1⟩, etapas y
  limitaciones. Verificar: la sección está commiteada antes del primer commit que toca `experimentos/r01_pliegues.py`
- [x] 1.2 `docs/MEJORAS.md`: Sección 3 (protocolo del § 39, por medir) con la fila 0 y los brazos declarados.
  Verificar: `grep -n "§ 39" docs/MEJORAS.md` y las secciones anteriores sin líneas quitadas

## 2. Catálogos de los brazos y pesos

- [x] 2.1 `CATALOGOS` con `cf01_m25_p05`, `cf01_m25_b305` y `cf01_m25_p05_b305` (derivan de `cf01_m25`),
  `catalogo.tiene_publicados` y los tres manifiestos derivados (`python -m pipeline_competencia02.catalogo derivar`).
  Verificar: `pruebas/test_r02.py` (`TestBrazosR02`): muestreo de la base, pesos y BAJA+3 solo en el binario,
  multiclase igual al de `cf01_m25`, sin sha256 en el binario, `fabrica.plan` los acepta
- [x] 2.2 Prueba a mano de la composición de pesos (muestreo × peso de clase × BAJA+3) con doce filas, y de que el
  sorteo cambia con cada semilla del protocolo. Verificar: `pruebas/test_r02.py` (`TestPesosR02`)
- [x] 2.3 Huella de las filas de cada muestra en el informe de la fábrica (`muestra.sha256_filas`). Verificar:
  `pruebas/test_r02.py` (`TestPesosR02.test_etiqueta_y_peso_que_usa_lightgbm_y_huella_en_el_informe`)

## 3. Medición con otra referencia

- [x] 3.1 `experimentos/r01_pliegues.py`: `--descriptivos`, `--experimento`, `--protocolo`, `CONDICIONADOS` con
  `contra_el_mejor_componente`, `modelos_publicados` con tres estados y `reproduce_cf01_cortes` según lo puntuado.
  Verificar: `pruebas/test_r02.py` (`TestR02Completo`) de punta a punta con datos sintéticos
- [x] 3.2 Controles `igual_a_la_medicion_anterior`, `nulo_igual_a_la_etapa_1` y `muestras_distintas`. Verificar:
  `pruebas/test_r02.py` con el control activado: pasa con los archivos correctos y termina con error con una métrica
  cambiada, sin el resumen anterior, con otro ruido y con dos muestras iguales
- [x] 3.3 Las constantes y los nombres del § 39 son los del código. Verificar: `pruebas/test_r02.py`
  (`TestProtocoloR02`)

## 4. Script de la VM

- [x] 4.1 `scripts/r01_vm.sh` con `R01_REFERENCIA`, `R01_NOMBRE`, `R01_PROTOCOLO`, `R01_DESCRIPTIVOS` y
  `R01_PLIEGUES`; un brazo sin modelos publicados se entrena también en 201908. `scripts/r02_vm.sh`. Verificar:
  `bash -n` de los dos y `pruebas/test_r02.py` (`TestComandosDeLaVM`), que corre el script con `gcloud` y Python
  falsos: sin variables, los comandos de R01 son los de antes; con `r02_vm.sh`, los de R02
- [x] 4.2 `openspec validate remedicion-sobre-m25 --strict` y pruebas completas en verde. Verificar:
  `python -m unittest discover -s pruebas -t .`

## 5. Enmiendas de la revisión (antes de cualquier corrida)

- [x] 5.1 A: protocolo (§ 39, design decisiones 10 y 11, delta de la spec, Sección 3 de MEJORAS): la fila 0 como
  lectura del efecto de selección, brazos y fila 0b con las semillas 20261224–20261243, pareada contra la fila 0b.
  Código: `pliegues.SEMILLAS_NUEVAS`, `semillas` en `derivar`, catálogo `cf01_m25_s2`, los tres brazos derivados otra
  vez, `--nulo-brazos` y `NULO_DE_BRAZOS`. Verificar: `pruebas/test_r02.py`: las semillas no las usa ningún otro
  catálogo; un brazo con semillas del catálogo o del pool detiene la medición; sin la fila 0b no se puntúan brazos; la
  pareada nombra a `cf01_m25_s2`
- [x] 5.2 B: `catalogo.copiar_de_pliegue` y `R01_REUSAR`: las 20 de `cf01_m25` se copian de la carpeta de R01,
  comprobadas, y se entrena solo el pool. Verificar: `TestReutilizarElPliegueDeR01` (copia modelos y marca, y la
  fábrica acepta la carpeta; otro pliegue, otro catálogo o un modelo cambiado no copian nada) y `TestComandosDeLaVM`
- [x] 5.3 C: `r01_vm.sh` termina con error con otra referencia y el nombre o la carpeta de R01. Verificar:
  `test_otra_referencia_con_el_nombre_o_la_carpeta_de_r01`
- [x] 5.4 D: `muestras_distintas` exige las 60 huellas del pool por pliegue. Verificar:
  `test_la_fabrica_relanzada_no_pasa_por_un_subconjunto` y `test_las_20_reutilizadas_no_necesitan_huella`
- [x] 5.5 E: semillas de la referencia y del pool, en su orden, en los cuatro pliegues. Verificar:
  `test_el_pool_en_otro_orden_en_un_pliegue_que_no_es_201908`
- [x] 5.6 F: `candidato` es `null` si nada es adoptable, prueba del camino positivo y candado de fabricación del
  combinado (`--puede-fabricarse`, `R01_FORZAR`). Verificar: `TestLecturasR02` y
  `test_el_combinado_no_se_fabrica_si_la_etapa_2_no_lo_habilita`
- [x] 5.7 H: `--comprobar-anterior` y su llamada al empezar `nulo`. Verificar:
  `test_comprobar_anterior_termina_antes_de_leer_modelos`

## 6. Etapa 1 — referencia y ruido nulo (después de la revisión; no en este PR)

- [x] 6.1 **Primero: actualizar la rama con `main`** (el PR #40 ya está mergeado; hace falta
  `resultados/r01_pliegues.json` con los nueve brazos) y pushearla. Verificar:
  `python -m experimentos.r01_pliegues --referencia cf01_m25 --comprobar-anterior` termina sin error, y las pruebas
- [x] 6.2 `scripts/r02_vm.sh referencia-pliegue <mes>` en cuatro `n2-highmem-8` y `nulo` en una; traer
  `resultados/r02_pliegues.json`, borrar las VMs y anotarlas en `docs/nube.md`. Verificar: 80 modelos por pliegue en
  `gs://<bucket>/r02/pliegues/<mes>/cf01_m25/`, los controles del resumen en verdadero y `muestras_distintas` con 60
  de 60 en los cuatro pliegues
- [x] 6.3 Completar los ⟨etapa 1⟩ del § 39, escribir el § 40 (σ, referencia, fila 0, potencia), guardar
  `resultados/r02_pliegues_etapa1.json`, commitear y pushear **antes** de puntuar ningún brazo. Verificar: `grep -c
  "⟨etapa 1⟩" docs/PLAN_PRUEBAS.md` da 0

## 7. Etapa 2 — los dos brazos y la fila 0b (después de 6)

- [x] 7.1 `scripts/r02_vm.sh brazos <catálogo>` en tres VMs (`cf01_m25_p05`, `cf01_m25_b305` y `cf01_m25_s2`) y
  `evaluar cf01_m25_p05 cf01_m25_b305` en una; borrarlas y anotarlas. Verificar: 20 modelos por catálogo y pliegue en
  el bucket y `nulo_igual_a_la_etapa_1` en verdadero
- [x] 7.2 Escribir los resultados (§ 40) y las filas de la Sección 3 de `docs/MEJORAS.md`; guardar
  `resultados/r02_pliegues.json`, commitear y pushear. Verificar: cada cifra escrita está en el JSON

## 8. Etapa 3 — el brazo combinado (solo si los dos mejoran)

- [x] 8.1 `scripts/r02_vm.sh brazos cf01_m25_p05_b305` (se niega si el JSON de 7.2 no lo habilita) y
  `R01_NOMBRE=r02_combinado scripts/r02_vm.sh evaluar` con los tres; resultados en el § 40 y en MEJORAS. Verificar:
  `resultados/r02_combinado.json` con `contra_el_mejor_componente`
  - No corresponde (5-dic): ninguno de los dos brazos mejoró (§ 40, etapa 2), así que el combinado no se fabricó ni se
    puntuó; no hay `resultados/r02_combinado.json`.
- [x] 8.2 Decidir con el equipo qué catálogo se fabrica entero (otro cambio). Verificar: decisión escrita en
  `docs/MEJORAS.md`
  - Cerrada el 6-dic por la tarea 4.2 de `activar-cf01-m25`: no hizo falta fabricar nada; se adoptó `cf01_m25` tal como estaba publicado (`docs/MEJORAS.md`, Sección 3, «Decisión de adopción»).

## Workflow follow-up

- Archivar el cambio cuando 6 a 8 estén cerradas y el PR mergeado.
- Borrar la rama y el worktree después del merge.
