# Tasks

Rama `agustina/regla-de-mejora-con-pliegues`, PR a `main`. Solo 2019; 201910 bloqueado; nada de 2020. **En este cambio
no se crea ninguna VM, no se entrena ningún modelo real y no se calcula ninguna ganancia con la métrica nueva** hasta
que el código esté revisado: los grupos 1 a 6 se hacen con datos sintéticos; los grupos 7 y 8 quedan sin tildar.

## 1. Protocolo (antes de escribir el código que mide)

- [x] 1.1 Escribir `docs/PLAN_PRUEBAS.md` § 35 «R01 — regla de mejora con pliegues (protocolo, escrito antes de
  calcular)» con lo del design: los cuatro pliegues, la clase de 201907, las fugas revisadas, la métrica de banda y su
  limitación, el ruido nulo y la referencia, la regla con K = 2 y sus porcentajes, la fórmula de la potencia con el
  lugar para completar, los nueve brazos que se vuelven a puntuar, lo que se espera, las dos etapas y las limitaciones.
  Actualizar el § 1 (tabla de meses y la frase sobre `leer_target`). Verificar: la sección está commiteada antes del
  primer commit con `evaluacion/pliegues.py`
- [x] 1.2 En `docs/MEJORAS.md`: párrafo del protocolo nuevo, sección nueva de la tabla (vacía, con la fila 0 por
  medir) y nota en § Orden planeado de que los experimentos siguientes usan esta regla. Verificar: `grep -n "§ 35"
  docs/MEJORAS.md` encuentra las referencias y las filas 0 a 7 no cambiaron (diff sin líneas quitadas)
- [x] 1.3 `CLAUDE.md`, regla «Meses»: agregar que desde el 3-dic 201906 y 201907 también son meses de desarrollo y
  201907 también de train, cada uno en su pliegue (§ 35), y que 201910 sigue reservado. **La hace Agustina a mano:**
  el agente que aplicó el cambio no modifica `CLAUDE.md` por instrucción de otro agente; el texto propuesto está en la
  descripción del PR. Verificar: `grep -n "§ 35" CLAUDE.md`

## 2. Pliegues, clase de 201907 y candados

- [x] 2.1 `evaluacion/particiones.py`: 201907 en `PERMITIDOS_DESARROLLO`, `rutas_target`, `leer_target` con lista de
  archivos y `meses_baja3_de`; `experimentos/tc01_target_2019.py` con sus meses fijos. Verificar: pruebas en
  `pruebas/test_evaluacion.py` (201907 permitido; 201910, 201911 y 201912 rechazados; `rutas_target` agrega el archivo
  de julio solo si se pide 201907; `meses_baja3_de` da 201903 para train 201903–201904 y 201903–201905 para train
  hasta 201907) y `tc01.MESES` sigue siendo 201903–201906, 201908 y 201909
- [x] 2.2 `RUTAS.target_2019_jul` en `pipeline_competencia02/config.py` y `config.ejemplo.toml`, y
  `experimentos/tc04_target_201907.py` (regla versión 2, dos implementaciones, cobertura). Verificar:
  `pruebas/test_pliegues.py` (`TestTC04`) con una historia sintética de tres meses: las clases son las esperadas a mano, no se
  sobrescribe y una fuente sin 201909 termina con error
- [x] 2.3 `evaluacion/pliegues.py`: `VALIDACION`, `train_de`, `comprobar_ventana`. Verificar: `pruebas/test_pliegues.py`:
  las cuatro ventanas del protocolo; 201910 rechazado; train con un mes de más o de menos rechazado; todo mes de train
  cumple t + 2 ≤ d
- [x] 2.4 `experimentos/cf01_cortes.datos` con el argumento `meses` y prueba de causalidad con una historia sintética:
  las variables de un mes calculadas con `fabrica.vista_features` (tratamiento «último valor», limpieza de cierre y
  relleno) son idénticas con la historia cortada en ese mes y con meses posteriores agregados (uno de ellos con una
  variable rota). Verificar: la prueba pasa y falla si se cambia una ventana `PRECEDING` por `FOLLOWING` (comprobado a
  mano una vez y anotado acá)
  - Hecho (3-dic): con `sql_tratada` mirando `1 FOLLOWING AND 2 FOLLOWING` la prueba falla, y con `sql_rellena` mirando
    `1 FOLLOWING AND UNBOUNDED FOLLOWING` también; con el código real, pasa. Además `TestCargaConJulio` comprueba que
    la fábrica y la evaluación dan las mismas variables para 201907

## 3. Métrica, ruido nulo y regla

- [x] 3.1 `ganancia_banda` en `evaluacion/pliegues.py`. Verificar: prueba con un mes sintético de curva conocida (el
  promedio a mano entre el primer y el último envío de la banda) y con empates de puntaje (desempate por cliente)
- [x] 3.2 `ruido_nulo` y `potencia`. Verificar: pruebas: reproducible con la misma semilla; menos de 40 semillas es
  error; con semillas idénticas σ = 0 y la referencia es la métrica de cualquiera; con puntajes sintéticos de ruido
  conocido, σ de la suma ≈ raíz de la suma de varianzas por pliegue; `potencia` vale 0,5 cuando 4·δ = 2·σ y crece con δ
- [x] 3.3 `regla`. Verificar: pruebas con casos a mano: pasa; suma dentro del ruido; suma grande con un pliegue vetado
  (el resultado lo nombra); el intervalo es suma ± 2·σ; pliegues distintos entre brazo y nulo es error

## 4. Fábrica en una ventana

- [x] 4.1 `solo_objetivo`, `con_semillas_extra`, `adaptar_a_meses`, `fabrica.meses` en el manifiesto, la clase leída
  con `rutas_target` y las opciones `--objetivo` y `--semillas-extra` con el rechazo de `--subir`. Verificar: pruebas en
  `pruebas/test_pliegues.py`: semillas siguientes a la última y archivos en la misma carpeta; los modelos presentes se
  reanudan; `adaptar_a_meses` recorta BAJA+3 (201903 para 201903–201904; error si no queda ninguno), llama a
  `relleno_de_train` con los meses de la ventana y no toca el catálogo con la ventana de siempre; el manifiesto dice
  los meses; `--subir` con una variante termina con error; `comprobar_carpeta` rechaza otra ventana en la misma carpeta; sin
  opciones nuevas, el catálogo es el mismo objeto (y `pruebas/test_fabrica.py` sigue comprobando la huella)
- [x] 4.2 Documentar en `docs/fabrica.md` las opciones nuevas y dónde quedan los modelos de los pliegues. Verificar:
  cada opción y función que nombra existe (`grep`)

## 5. Experimento, scripts y PR

- [x] 5.1 `experimentos/r01_pliegues.py` (design, decisión 10). Verificar: prueba con modelos LightGBM chicos sobre
  datos sintéticos (sin el dataset): el script completo corre con las funciones de datos reemplazadas, escribe el JSON
  con el nulo, la potencia y la regla de cada brazo, y un manifiesto con otra ventana o sin `fabrica.meses` lo detiene
- [x] 5.2 `scripts/r01_vm.sh` (`referencia`, `brazos`, `evaluar`) y `scripts/verificar_r01.py`. Verificar: `bash -n
  scripts/r01_vm.sh`; `python scripts/verificar_r01.py` comprueba las constantes del § 35 contra el código y sale con 0
- [x] 5.3 Pruebas completas en verde, rama pusheada y PR a `main` abierto (sin mergear). Verificar: `python -m unittest
  discover -s pruebas -t .` sin fallas y la URL del PR anotada acá
  - Hecho (3-dic): 447 pruebas, 25 salteadas (muestra chica y Docker), sin fallas;
    https://github.com/MLDEVGIT/dmeyf-pipeline/pull/37. **Acá se detiene este cambio hasta la revisión.**

## 6. Enmiendas de la revisión del PR #37 (design, decisión 11; antes de cualquier corrida)

- [x] 6.1 Enmendar `docs/PLAN_PRUEBAS.md` § 35 (puntos 4 a 7 y nota de enmienda), `docs/MEJORAS.md` Sección 2, el
  design (decisión 11) y las specs, **antes** del código. Verificar: commit propio, anterior al del código
- [x] 6.2 A: pool de 60 semillas que ningún brazo usa, `cf01` como brazo (fila 0) y lectura pareada descriptiva en
  `experimentos/r01_pliegues.py`; constantes de semillas en `evaluacion/pliegues.py`; `scripts/verificar_r01.py`.
  Verificar: pruebas (semilla de un brazo en el pool es error; la fila 0 y la lectura pareada salen en el JSON)
- [x] 6.3 B: `NO_ELEGIBLES` en el experimento, con `elegible`, `contaminados` y `adoptable` en el resultado. Verificar:
  prueba con un brazo declarado que cumple la regla y no es adoptable
- [x] 6.4 C y D: carpeta por catálogo y pliegue; `catalogo.copiar_publicados` (solo los modelos propios, comprobados);
  sha256 de cada modelo al puntuar; marca de carpeta con catálogo y sha256 de la receta. Verificar: pruebas de la copia
  (no copia manifiestos ni modelos de otro catálogo; falla si falta o no coincide), del sha256 al puntuar y de la marca
- [x] 6.5 G: `leer_target` (201907 sin su archivo, mes en dos archivos, filas repetidas) y sha256 del archivo de
  201907 en el JSON. Verificar: pruebas; `c02_tratamiento`, `e06_columnas_anomalas` y `tc03_target_b3` no piden 201907
- [x] 6.6 E y F: `scripts/r01_vm.sh` con `referencia-pliegue <mes>`, `nulo`, `brazos`, `evaluar`, `trap` de fallas y
  `train_de` asignado a una variable; sin borrar ni apagar la VM. Verificar: `bash -n`, y una corrida de prueba del
  `trap` con un comando que falla
  - Hecho (3-dic): con las mismas opciones y el mismo `trap` en un script de prueba, una función cuyo Python sale con
    3 deja como última línea `== … FALLO en la línea N (código 3)` y el script sale con 3, sin llegar a «fin»
- [x] 6.7 H: en `test_modelo_de_otra_ventana_detiene_antes_de_leer_la_clase`, afirmar que la clase no se leyó. Pruebas
  completas en verde y push. Verificar: `python -m unittest discover -s pruebas -t .`

## 7. Etapa 1 — referencia y ruido nulo (después de la revisión del código; no en este PR)

- [x] 7.1 Correr `scripts/r01_vm.sh referencia-pliegue <mes>` en cuatro `n2-highmem-8` (una por pliegue) y `nulo` en
  una; traer `resultados/r01_pliegues.json`, borrar las VMs y anotarlas en `docs/nube.md`. Verificar: el control de
  201908 reproduce `cf01_cortes.json` y hay 80 modelos por pliegue en `gs://<bucket>/pliegues/<mes>/cf01/`
  - Hecho (4-dic): `resultados/r01_pliegues_etapa1.json` (control de 201908: 3.163 envíos, 199.017.500; 60 semillas
    del pool por pliegue); los 80 modelos por pliegue, anotados en el § 36; VMs borradas y anotadas en `docs/nube.md`
- [x] 7.2 Escribir en `docs/PLAN_PRUEBAS.md` § 36 σ por pliegue, σ de la suma, la referencia, la fila 0 y la potencia
  para +5 M y +10 M por mes, y commitear **antes** de puntuar ningún brazo. Verificar: `python scripts/verificar_r01.py`

## 8. Etapa 2 — los nueve brazos (después de 7)

- [x] 8.1 Correr `scripts/r01_vm.sh brazos …` en cuatro VMs y `evaluar` en una; borrar las VMs y anotarlas. Verificar:
  20 modelos por brazo y pliegue en el bucket y σ igual al de la etapa 1
  - Hecho (4-dic): `resultados/r01_pliegues.json`; su bloque `nulo` y la fila 0 son idénticos a los de
    `r01_pliegues_etapa1.json`, y la evaluación puntuó los nueve brazos en los cuatro pliegues (exige 20 semillas por
    brazo y comprueba el sha256 de cada modelo contra el manifiesto de su carpeta); VMs borradas y anotadas en
    `docs/nube.md`. El conteo en el bucket no se volvió a listar al escribir esto
- [x] 8.2 Escribir los resultados (§ 36) y las filas de los nueve brazos en la Sección 2 de `docs/MEJORAS.md`
  (`cf01_ld` marcado como no elegible), y la nota en § Orden planeado. Verificar: `python scripts/verificar_r01.py`
  - Hecho (4-dic): § 36 «Etapa 2 — los nueve brazos» y «Lectura crítica y sensibilidad a la banda» (esta, posterior
    al resultado: `experimentos/r01_sensibilidad.py`, `resultados/r01_sensibilidad.json`), filas 1 a 9 de la
    Sección 2 y nota en § Orden planeado; el verificador termina con 0 faltantes
- [x] 8.3 Decidir con el equipo qué se hace con lo que pase la regla (catálogo completo, corte, tiempo y ensayo: otro
  cambio). Verificar: decisión escrita en `docs/MEJORAS.md`
  - Cerrada el 6-dic por la tarea 4.2 de `activar-cf01-m25`: se adopta `cf01_m25`; `cf01_p05` y `cf01_b305` no suman encima de él (R02); `cf01_p03` y `cf01_i2`, no (`docs/MEJORAS.md`).

## Workflow follow-up

- Archivar el cambio cuando 7 y 8 estén cerradas y el PR mergeado.
- Borrar la rama y el worktree después del merge.
