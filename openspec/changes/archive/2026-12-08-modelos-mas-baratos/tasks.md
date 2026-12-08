# Tasks

Rama `agustina/modelos-mas-baratos`, PR a `main`. Paso 12 de `docs/MEJORAS.md` § Orden planeado; protocolo MB01 en
`docs/PLAN_PRUEBAS.md` § 49, resultados en el § 50. Orden obligatorio: **protocolo commiteado y pusheado → código
revisado (con GitHub Actions en verde) → VM → resultado commiteado → siguiente paso**. 2019 solo para elegir; 2020 solo
para el reloj y el ensayo descriptivo; 202007 en adelante no se toca. Las tareas **[VM]** corren en `n2-highmem-8`
nuevas (STANDARD, a lo sumo 4 a la vez, borradas al terminar, anotadas en `docs/nube.md`; **tope: 6 VM-hora para
medir y 12 en total**; si se fuera a pasar, se para y se informa a Agustina). Mientras una tarea [VM] corre, se mira su
log cada ≈ 10 min; cada incidente (fallo, VM rehecha, corte) se anota debajo de la tarea con la hora. Una fábrica que
se corta se rehace en una **VM nueva con la carpeta del bucket vacía**. Las pruebas
(`python -m unittest discover -s pruebas -t .`) pasan antes de cada commit.

## 1. Protocolo (antes de cualquier código o VM)

- [x] 1.1 `docs/PLAN_PRUEBAS.md` § 49 «MB01 — modelos más baratos (protocolo, escrito antes de medir)»: palanca,
  nombres, semillas, sorteos, tope, paso 1 (tiempo y N′), paso 2 (pools, ruido, regla, controles, control del corte),
  adopción y limitaciones. Verificar: ninguna ganancia de la receta nueva citada; los nombres `cf01_m25_c10*` no están
  en `catalogo/` ni en `catalogo.CATALOGOS` (`grep`)
- [x] 1.2 `proposal.md`, `design.md` (decisiones 1 a 12) y las deltas de `medicion-de-mejoras` y `corrida-mensual`.
  Verificar: `openspec validate modelos-mas-baratos --strict`
- [x] 1.3 `docs/MEJORAS.md`, paso 12: una línea que remite al § 49. Verificar: `git diff` de `docs/MEJORAS.md` es esa
  línea
- [x] 1.4 Commit y push de la rama con 1.1 a 1.3. Verificar: el commit es anterior al primero que toca
  `pipeline_competencia02/`, `experimentos/`, `scripts/`, `catalogo/` o `pruebas/`, y está en `origin`

## 2. Código del paso 1: tiempo (sin VM)

- [x] 2.1 `experimentos/tr01_tiempo.py --fraccion F`: pisa el muestreo de la receta de la carpeta (f y peso 1/f) solo
  para el reloj, escribe en el resumen la receta medida y los tres estadísticos de t₁₇ (media, mediana, máximo); sin
  la opción, el resumen es el de siempre. Verificar: prueba con datos sintéticos (con `--fraccion 0.1` las filas por
  semilla son las de f = 0,1; sin ella, iguales a hoy). Nota de la revisión: `t17_s` va también sin la opción (el
  punto 6 lo informa para M25), y con ella el `protocolo` nombra el § 49, MB01
- [x] 2.2 `catalogo.py`: `CATALOGOS["cf01_m25_c10"]` (deriva de `cf01_m25`, `fraccion` 0,1, binario, `semillas`
  20261244–20261303, evaluador MB01) y `catalogo/estrategias_cf01_m25_c10.json` derivado. Verificar: pruebas del
  catálogo (valida; 60 semillas sin ninguna de 20261124–20261208 ni 20261224–20261243; `muestreo_continua` f = 0,1 y
  peso 10; hiperparámetros, rondas y variables iguales a los de `cf01_m25`; los catálogos versionados siguen validando
  con sus huellas)
- [x] 2.3 `scripts/mb01_vm.sh tiempo` (cadena de 2020, 202001 con plazo 0, carpeta hasta 202006 con
  `cf01_m25_t10_rj` derivado con 10 semillas sin commitear, `tr01_tiempo` dos veces: M25 y `--fraccion 0.10`;
  `resultados/mb01_tiempo_m25.json` y `_c10.json`, copia en `gs://…/mb01/`). Verificar: `bash -n`; encabezado «no
  correr antes de la revisión»

## 3. Código del paso 2: pools, ruido y regla (sin VM)

- [x] 3.1 `experimentos/mb01_baratos.py` modo `nulo`: solo los pools de `cf01_m25` (sha256 contra el manifiesto de cada
  carpeta, train del pliegue, semillas del protocolo); σ_d, σ_S5 y R_d(8) de los cinco pliegues con 1.000 sorteos
  (semilla 20261207), los controles `m25_igual_a_re01_n8` y `fila0_igual`, y la guía del § 49 punto 15 recalculada;
  `resultados/mb01_nulo.json` sin ninguna métrica de `cf01_m25_c10`. Verificar: pruebas con puntajes sintéticos
  (sorteo reproducible; el control falla si cambia un puntaje de M25; el modo no lee la carpeta de la receta nueva)
- [x] 3.2 Modo `evaluar`: se niega sin `resultados/mb01_nulo.json` o sin `resultados/mb01_tiempo_c10.json`
  commiteados; Δ̄_d, S̄5, veto, C1 y C2 (60 semillas, grilla de E01, τ = 0,008582, corte 2,325 %), la decisión, los
  descriptivos del punto 14 y los controles del punto 12 (`nulo_escrito`, `n_prima_escrito`, `muestras_distintas`,
  `mismos_clientes`, semillas sin cruce con el pool de M25); `resultados/mb01_baratos.json`. Verificar: pruebas con
  puntajes sintéticos (efecto conocido recuperado; S̄5 ≥ 0 con un pliegue que veta → no se adopta y nombra el
  pliegue; C1 o C2 que fallan → no se adopta y dice cuál; semilla del pool de M25 en la receta → error)
- [x] 3.3 `scripts/mb01_vm.sh` acciones `pool <meses…>` (cadena desde el crudo con las clases de 201907 y 201910,
  `fabrica --catalogo cf01_m25_c10 --objetivo binary --meses <train de d>` a `gs://…/mb01/pliegues/<d>/cf01_m25_c10/`;
  se niega si la carpeta del bucket no está vacía), `nulo` y `evaluar` (bajan solo para leer `r02/pliegues` y
  `tm01/pliegues/201910`). Verificar: `bash -n`
- [x] 3.4 `scripts/verificar_mb01.py`: las constantes del § 49 contra el código (semillas de los dos pools, sorteo,
  fórmula de N′ y mínimo, τ, corte, pliegues, nombres, regla). Verificar: sale con 0 y entra en las pruebas; falla si se
  cambia una constante del código

## 4. Revisión antes de cualquier VM

- [x] 4.1 Revisión independiente del código de los grupos 2 y 3 (`/code-review`), correcciones, push y PR abierto como
  borrador. Verificar: GitHub Actions en verde en el último commit; ninguna VM del cambio creada antes (`docs/nube.md`
  y las horas de creación)

## 5. Paso 1 en la VM: tiempo y N′

- [x] 5.1 **[VM]** `mb01_vm.sh tiempo` en una VM nueva. Escribir en el § 50 f₁₇, t₁₇ (media, mediana, máximo), pico de
  memoria, T_antes, T_después, plazo, N de M25 de la sesión y **N′**; traer los dos JSON. Verificar: el commit con N′
  es anterior a fabricar ningún pool; si el N de M25 de la sesión no es 8, **se para y se informa** a Agustina antes
  del grupo 6; si **N′ ≤ 8**, «no se adopta» en el § 50, la Sección 6 y el paso 12 de `docs/MEJORAS.md`, y se salta al
  grupo 9 (los grupos 6 a 8 se tachan con la nota)

  Hecho el 8-dic (`dmeyf-vm-mb01-tiempo`, 01:01–01:40 UTC, ≈ 0,65 VM-hora): N de M25 = 8, **N′ = 18** (§ 50). Cuatro
  controles de ≈ 10 min, sin incidentes; VM borrada.
## 6. Paso 2 en la VM: pools y regla

- [x] 6.1 **[VM]** `mb01_vm.sh nulo`. Escribir en el § 50 σ_d, σ_S5, R_d(8), los controles y la guía del punto 15
  recalculada; traer `resultados/mb01_nulo.json`. Verificar: commit y push **anteriores a puntuar ningún modelo de
  `cf01_m25_c10`**; `m25_igual_a_re01_n8` y `fila0_igual` verdaderos
  Hecho el 8-dic (`dmeyf-vm-mb01-nulo`, 01:45–02:14 UTC, ≈ 0,5 VM-hora): σ_S5 = 8,20 M, controles verdaderos
  (§ 50). Tres controles de ≈ 10 min, sin incidentes; VM borrada.
- [x] 6.2 **[VM]** `mb01_vm.sh pool` en dos VMs nuevas (201906 201907 201908 en una; 201909 201910 en otra), carpetas
  del bucket vacías. Verificar: 60 modelos por pliegue con su manifiesto en `gs://…/mb01/pliegues/<d>/cf01_m25_c10/`;
  VM-hora acumulada del cambio por debajo de 6 (si no, se para y se informa)
  Hecho el 8-dic (`dmeyf-vm-mb01-a` 201906–201908 y `dmeyf-vm-mb01-b` 201909–201910, 02:19–02:58 UTC): 60 modelos por
  pliegue con su manifiesto; ≈ 2,8 VM-hora acumuladas al terminar los pools (< 6; 3,15 con evaluar). Controles de ≈ 10 min sin incidentes.
- [x] 6.3 **[VM]** `mb01_vm.sh evaluar`. Escribir en el § 50 la tabla por pliegue (Δ̄_d, σ_d), S̄5 ± 2·σ_S5, C1 y C2 de
  las dos recetas, la decisión y los descriptivos; fila nueva en una Sección 6 de `docs/MEJORAS.md` («regla de no
  pierde a igual tiempo», no sumable) y el resultado en el paso 12; `resultados/mb01_baratos.json`;
  `verificar_mb01.py` extendido con las cifras del § 50. Verificar: controles verdaderos; la regla aplicada es la del
  § 49 sin cambios (`git log -p` del § 49 después de 1.4 no toca los puntos 10 a 13). Si **no se adopta**, los grupos
  7 y 8 se tachan con la nota y se sigue en el grupo 9
  Hecho el 8-dic en `dmeyf-vm-mb01-a` (03:07–03:27 UTC): S̄5 = +17,13 M, ningún pliegue veta, C1 pasa, **C2 falla →
  no se adopta** (§ 50, Sección 6 y paso 12 de `docs/MEJORAS.md`). § 49 sin cambios después de 1.4. Los grupos 7 y 8
  se tachan.

## 7. Adopción (solo si 6.3 dice «se adopta»)

- [x] ~~7.1 `catalogo.py`: `cf01_m25_c10_t10` (deriva de `cf01_m25_t10`, `fraccion` 0,1, binario con 20 semillas 20261124–20261143 o N′ si N′ > 20; multiclase de `cf01_m25_t10` con sus archivos y sha256; corte del binario heredado 2,325 %; `validacion` que nombra MB01) y `cf01_m25_c10_t10_rj` (reajuste recomendado con sustituta, plazo 780 s, sin `rodante`, N′ leído de `resultados/mb01_tiempo_c10.json`); acciones `estatico`, `equivalencia`, `control` y `ensayo` de `mb01_vm.sh`; `experimentos/tr01_ensayo.py` contra las ganancias guardadas de la `v7`. Revisión independiente (`/code-review`) y GitHub Actions en verde antes de 7.2. Verificar: pruebas del catálogo (valida; multiclase igual a `cf01_m25_t10`; semillas del reajuste = las primeras N′ de la sustituta; `cf01_m25_t10_rj` sigue validando con su huella)~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~7.2 **[VM]** `mb01_vm.sh estatico` en una VM nueva y carpeta vacía (baja `cf01_m25_t10`, fabrica `cf01_m25_c10_t10` con `--subir`). Verificar: el binario entrenado con 201903–201910; el multiclase reanudado con los sha256 de `cf01_m25_t10`; `catalogo bajar --catalogo cf01_m25_c10_t10` en otra máquina comprueba las huellas~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~7.3 `catalogo derivar --catalogo cf01_m25_c10_t10_rj --semillas N′` versionado. Verificar: commit anterior a 7.4–7.6~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~7.4 **[VM]** `mb01_vm.sh equivalencia`: reentrenamiento de 201912 contra las primeras N′ del binario de `cf01_m25_c10_t10`, dos veces el mismo mes, 3 contra N′. Verificar: mismos sha256 (§ 50); si no, la mayor diferencia de puntaje escrita y no se sigue hasta entender por qué~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~7.5 **[VM]** `mb01_vm.sh control`: `scripts/control_de_tiempo.py --catalogo cf01_m25_c10_t10_rj --limite 900` en 202001 y 202006. Verificar: el mes más largo con el reentrenamiento disponible tarda menos de 900 s; lo que sobra y 202009 extrapolado en `docs/tiempos.md` y el § 50; si no pasa, no se adopta y se escribe por qué~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~7.6 **[VM]** `mb01_vm.sh ensayo`: 202001–202006 con `cf01_m25_c10_t10_rj` en un entorno de ensayo; de qué estrategia salió cada mes; comparación descriptiva de 202001–202004 contra la `v7` en el § 50 con su salvedad. Verificar: seis meses completados y salidas válidas (`scripts/verificar_salida.py`); ningún catálogo cambió después (`git log` de `catalogo/estrategias_cf01_m25_c10_t10*.json`)~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~7.7 `catalogo.ACTIVO = "cf01_m25_c10_t10_rj"`, los `estado` de los catálogos, el mapa de `CLAUDE.md`, `README.md` y `docs/fabrica.md`; paso 12 y Sección 6 de `docs/MEJORAS.md` con «adoptado» y lo que queda sin medir. Verificar: una carpeta nueva sin catálogo queda con el activo; una preparada con `cf01_m25_t10_rj` sigue igual (pruebas `TestActivo`)~~
  **No se hace:** MB01 no se adopta (6.3, § 50).

## 8. Versión de la clase (solo si se adoptó)

- [x] ~~8.1 `scripts/vm_clase.sh` con `cf01_m25_c10_t10_rj` y `docs/OPERACION.md` § Versión de la clase (qué cambia, por qué y cómo volver a la `v7`). Verificar: `bash -n`; el texto nombra el catálogo y la etiqueta nueva~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~8.2 PR revisado y mergeado (revisión independiente del PR antes del merge, GitHub Actions en verde). Etiqueta nueva (`clase-cf01-m25-v8`, salvo que Agustina elija otro nombre) sobre el merge, y la `v7` borrada en GitHub y en la notebook. Verificar: `git ls-remote --tags origin 'clase-*'` muestra solo la `v8`~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~8.3 Exportar `produccion` (`registro exportar --entorno produccion`) a la notebook y copiar `gs://…/entornos/produccion/` y el reporte público a `gs://…/archivo/produccion-v7/`, **antes de vaciar**. Verificar: mismos nombres y tamaños que el original y las seis `output/churn_2020xx.csv`~~
  **No se hace:** MB01 no se adopta (6.3, § 50).
- [x] ~~8.4 **[VM]** Vaciar `produccion` (esquema, carpeta del bucket, reporte), rehacerla desde la etiqueta (202001–202006) y comprobar la restauración. Verificar: seis meses completados, de qué estrategia salió cada mes, «carpeta y base coinciden»; lo hecho, con horas, en `docs/OPERACION.md`. La VM de la clase (`vm_clase.sh`) se crea solo si Agustina lo pide~~
  **No se hace:** MB01 no se adopta (6.3, § 50).

## 9. Cierre

- [x] 9.1 `docs/nube.md`: cada VM del cambio (horas y gasto estimado) y el total contra los topes de 6 y 12 VM-hora.
  Verificar: la suma de las filas es el total escrito
  Cuatro filas de MB01 en `docs/nube.md` (0,65 + 0,5 + 2,0 ≈ 3,15 VM-hora, ≈ US$ 1,7) y el total del cambio.
- [x] 9.2 Si no se adoptó, quitar la delta de `corrida-mensual` del cambio (design, decisión 9) y anotarlo acá. Después,
  `openspec validate modelos-mas-baratos --strict` y la suite completa. Verificar: las dos salidas
  Delta de `corrida-mensual` quitada el 8-dic (no se adoptó); queda la de `medicion-de-mejoras`.
- [x] 9.3 Revisión independiente del PR antes del merge (`/code-review`), correcciones, GitHub Actions en verde, merge.
  Verificar: PR mergeado; si no se adoptó, la etiqueta `clase-cf01-m25-v7` no se movió

## Workflow follow-up

- Archivar el cambio (`/opsx:archive`) con las deltas que hayan quedado sincronizadas a `openspec/specs/`.
- Borrar el worktree y la rama, local y remota, después del merge; borrar las VMs que hayan quedado.
- Si se mide `cf01_m25_b305`, va encima de la receta que deje este cambio y con su propio protocolo (paso 12).
