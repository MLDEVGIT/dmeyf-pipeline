# Tasks

Rama `agustina/regla-de-mejora-con-pliegues`, PR a `main`. Solo 2019; 201910 bloqueado; nada de 2020. **En este cambio
no se crea ninguna VM, no se entrena ningún modelo real y no se calcula ninguna ganancia con la métrica nueva** hasta
que el código esté revisado: los grupos 1 a 5 se hacen con datos sintéticos; los grupos 6 y 7 quedan sin tildar.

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
- [ ] 1.3 `CLAUDE.md`, regla «Meses»: agregar que desde el 3-dic 201906 y 201907 también son meses de desarrollo y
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

## 6. Etapa 1 — referencia y ruido nulo (después de la revisión del código; no en este PR)

- [ ] 6.1 Revisión del código y del protocolo por el equipo. Verificar: aprobación en el PR
- [ ] 6.2 Correr `scripts/r01_vm.sh referencia` en una `n2-highmem-8`, traer `resultados/r01_pliegues.json`, borrar la
  VM y anotarla en `docs/nube.md`. Verificar: el control de 201908 reproduce `cf01_cortes.json` y los 240 modelos están
  en `gs://<bucket>/pliegues/`
- [ ] 6.3 Escribir en `docs/PLAN_PRUEBAS.md` § 36 σ por pliegue, σ de la suma, la referencia y la potencia para +5 M y
  +10 M por mes, y commitear **antes** de puntuar ningún brazo. Verificar: `python scripts/verificar_r01.py`

## 7. Etapa 2 — los nueve brazos (después de 6)

- [ ] 7.1 Correr `scripts/r01_vm.sh brazos …` en cuatro VMs y `evaluar` en una; borrar las VMs y anotarlas. Verificar:
  180 modelos por pliegue nuevo en el bucket y σ igual al de la etapa 1
- [ ] 7.2 Escribir los resultados (§ 36), la fila 0 y las filas de los nueve brazos en la sección nueva de
  `docs/MEJORAS.md`, y la nota en § Orden planeado. Verificar: `python scripts/verificar_r01.py`
- [ ] 7.3 Decidir con el equipo qué se hace con lo que pase la regla (catálogo completo, corte, tiempo y ensayo: otro
  cambio). Verificar: decisión escrita en `docs/MEJORAS.md`

## Workflow follow-up

- Archivar el cambio cuando 6 y 7 estén cerradas y el PR mergeado.
- Borrar la rama y el worktree después del merge.
