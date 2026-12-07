# Tasks

Rama `agustina/todos-los-meses`, PR a `main`. Paso 11 de `docs/MEJORAS.md` § Orden planeado. Decisión de Agustina del
7-dic (`docs/CONSIGNA.md`). Orden obligatorio: **protocolo commiteado → código revisado → VM → resultado commiteado →
siguiente paso**. Nada de 2020 se usa para elegir; 202007 en adelante no se toca. Las tareas **[VM]** corren en
`n2-highmem-8` nuevas (STANDARD, a lo sumo 4 a la vez, borradas al terminar, anotadas en `docs/nube.md`; tope 16
VM-hora) y las lanza quien orquesta, nunca antes de la revisión del código que usan. Las pruebas
(`python -m unittest discover -s pruebas -t .`) pasan antes de cada commit.

## 1. Protocolo (antes del código que mide)

- [x] 1.1 `docs/PLAN_PRUEBAS.md` § 47 «Todos los meses (protocolo, escrito antes de calcular)»: TM01, W01 y TR01, con
  regla, umbral condicional, familia, potencia, controles, costo y limitaciones; nota fechada en § 1 (tabla de meses y
  párrafo), § 2 y la fila F01 del § 4, sin reescribir las secciones viejas. Verificar: el commit es anterior al primero
  que toca `evaluacion/`, `experimentos/`, `entrenamiento/`, `pipeline_competencia02/` o `scripts/`
- [x] 1.2 La decisión del 7-dic en `docs/CONSIGNA.md` (§ Observación de clase y R1), el párrafo «Meses» de `CLAUDE.md`,
  el paso 11 y la Sección 5 («por medir») de `docs/MEJORAS.md`
- [x] 1.3 `proposal.md`, `design.md` (decisiones 1 a 17) y deltas de `medicion-de-mejoras`, `fabrica-de-modelos`,
  `corrida-mensual`, `historia-y-features`, `ensayo-y-meses-reservados` y `reporte-de-seguimiento`. Verificar:
  `openspec validate todos-los-meses --strict`
- [x] 1.4 Decidir las preguntas abiertas de `design.md` que afectan a la etapa 2 de TM01 (qué hace el reentrenamiento
  si gana `rango_bz`; corte heredado o derivado) y escribir la respuesta en el design y en el § 47 antes de la tarea 4.1

## 2. Quinto pliegue y TM01 en código (sin VM; datos sintéticos y la muestra chica)

- [x] 2.1 `experimentos/tc05_target_201910.py` (clase de 201910 con la regla versión 2, presencia en 201911 y 201912,
  archivo aparte `RUTAS.target_2019_oct`); `particiones.rutas_target` y `leer_target` la leen solo de ahí (sin el
  archivo, en dos archivos o con filas repetidas: error). Verificar: pruebas como las de 201907; el sha256 del target
  versión 2 no cambia
  Hecho: `particiones.MESES_APARTE` (201907 y 201910); `tc04` quedó como `escribir_clase(mes, …)`; `tc01_target_2019` se niega a etiquetar 201907 y 201910
- [x] 2.2 `evaluacion/particiones.py` sin `EVALUACION_FINAL` y `evaluacion/pliegues.py` con `VALIDACION` de cinco
  pliegues; `comprobar_ventana` acepta 201910 con 201903–201908 y rechaza 201911 en adelante; el candado de A01
  (`comprobar_par`) no cambia. Verificar: `pruebas/test_pliegues.py` (quinto pliegue, 201911 rechazado, un train con
  201909 para validar 201910 rechazado); las pruebas que exigían 201910 bloqueado se cambian por las nuevas, con un
  comentario que cite el § 47
  Hecho: `pliegues.CUATRO_PLIEGUES` conserva los cuatro de antes del 7-dic para R01/R02/H01/EP01/S01/A01 (se reproducen igual); `EVALUACION_FINAL` → `NO_LEIDO_ANTES_DEL_7DIC` en los resúmenes viejos
- [x] 2.3 `experimentos/r01_pliegues.py` (o un `experimentos/tm01_pliegues.py` que lo reuse): cinco pliegues; reuso de
  los cuatro viejos con el control `cuatro_pliegues_iguales` contra `r02_pliegues.json`, `h01_busqueda.json` y
  `ep01_podio.json`; σ_S5, σ_fuera3 y R_201910 del mismo sorteo; umbral condicional U por brazo y error de familia
  condicional en el modo `nulo`; condición 3 sobre 201908–201910 para los de `DE_BUSQUEDA`; S40_5 para `rango_bz`;
  error si un brazo no tiene el pliegue de 201910. Verificar: pruebas con puntajes sintéticos (efecto conocido
  recuperado, nulo dentro de ±2·σ_S5, U = 2·σ_S5 − S4, el modo `nulo` no escribe medias de brazos)
  Hecho: `experimentos/tm01_pliegues.py` (etapa 1 sin `--brazos` → `tm01_etapa1.json`, sin métricas de brazos; etapa 2 → `tm01_pliegues.json`, se niega sin la etapa 1 escrita)
- [x] 2.4 W01: `experimentos/w01_ventanas.py` (tres ventanas que terminan en 201908, validadas en 201910, con las
  semillas de la fila 0b; candado propio: la ventana termina en d − 2 y empieza en 201903 o después; solo lectura
  descriptiva). Verificar: pruebas con puntajes sintéticos y el candado
  Hecho: `r01_pliegues.puntajes` acepta el candado (`ventana=`)
- [x] 2.5 `scripts/tm01_vm.sh` (acciones `referencia-201910`, `nulo`, `brazos <catálogo>`, `ventanas`, `evaluar`;
  carpetas `gs://…/tm01/…`; encabezado «no correr antes de la revisión») y `scripts/verificar_tm01.py` (banda, K,
  semillas, pliegues, brazos y lo que no se vuelve a juzgar, del § 47 contra el código). Verificar: `bash -n`, el
  verificador sale con 0 y entra en las pruebas
  Hecho: también la acción `rodante` (RE01); el verificador revisa además W01, RE01 y TR01

## 3. Revisión antes de la VM de TM01

- [x] 3.1 Revisión del código de los grupos 2 (`/code-review`), correcciones, rama pusheada y PR abierto. Verificar:
  pruebas en verde en GitHub Actions; ninguna tarea del grupo 4 se lanzó antes
  Hecho, con su historia: el código lo revisaron el orquestador y un agente independiente antes de crear ninguna VM (hallazgos corregidos en `76f519c`, 10:52 hora local); la casilla se tildó en `f9385fc` (10:56), unos minutos después de lanzar las VMs de TM01 (≈ 10:53). PR #54

## 4. TM01 y W01 en la VM

- [x] 4.1 **[VM]** Etapa 1 (`tm01_vm.sh referencia-201910` y `nulo`): clase de 201910, pool y catálogo de `cf01_m25` en
  201903–201908, ruido de cinco pliegues. Escribir en el § 48 σ_201910, σ_S5, σ_fuera3, R_201910, la fila 0, U por
  brazo, el error de familia condicional y la potencia; `resultados/tm01_etapa1.json`. Verificar: commit **anterior a
  puntuar ningún brazo** en 201910; `nulo_igual_a_la_etapa_1` y `cuatro_pliegues_iguales` verdaderos
  Hecho (`7f94705`, § 48): σ_201910 = 2,74 M, σ_S5 = 5,52 M, σ_fuera3 = 4,65 M, R_201910 = 279,59 M, U por brazo y error de familia, commiteados antes de puntuar ningún brazo; controles verdaderos
- [x] 4.2 **[VM]** Etapa 2 y W01 (hasta 3 VMs: `brazos` de `cf01_m25_s2`, `cf01_m25_b305`, `cf01_m25_hr`,
  `cf01_m25_hb` y `cf01_m25_z`; `ventanas`; `evaluar`): § 48 con la tabla de cinco pliegues, la lectura de cuatro al
  lado, las condiciones por brazo, las filas 0 y 0b, W01 y los cortes MVE por pliegue (descriptivos); fila de cada
  brazo en la Sección 5 de `docs/MEJORAS.md`; `resultados/tm01_pliegues.json` y `w01_ventanas.json`
  Hecho (`652be77`, § 48 y Sección 5 de MEJORAS): ningún brazo mejora; lectura pareada contra la fila 0b y S40_5 de `rango_bz` agregadas después; W01 sin riesgo. **No se escribieron** los cortes MVE por pliegue (descriptivos): quedan sin hacer
- [x] 4.3 **La receta elegida** (`cf01_m25` o el brazo adoptable de mayor S5) y, si es otra, su corte derivado, escritos
  en el § 48 y commiteados. Verificar: el commit es anterior a cualquier corrida de la fábrica del grupo 5
  Hecho (`652be77`): ningún brazo adoptable; la receta es la de `cf01_m25`, commiteada antes de la fábrica de 5.3 (`775aaf4`)

- [x] 4.4 RE01 en código (`experimentos/re01_rodante.py`, sobre los pools de `cf01_m25` de los pliegues; sin fabricar) y
  en `reajuste`/inferencia la opción del catálogo de promediar los modelos de este mes con los de los dos meses
  anteriores completos en la carpeta (apagada por defecto; el reporte dice de qué meses son). Verificar: pruebas con
  datos sintéticos; sin la opción, salidas idénticas
  Hecho: `re01_rodante.py` con las **mismas** N semillas en los tres pliegues (decisión (a), design 23); opción `rodante` (1 o 2) de la estrategia de reajuste, `reajuste.anteriores`; `salida_de.rodante`
- [x] 4.5 **[VM]** RE01 (§ 47) en la VM de la etapa 2, después de que esté el pool de 201910. Escribir el resultado en el
  § 48 y, si rodante entra, prender la opción en `cf01_m25_t10_rj` antes de TR01. Verificar: `resultados/re01_rodante.json`
  Hecho (`2d53298`, § 48): con N = 6, S3 = +1,26 M, σ_S3 = 7,00 M: no entra, la opción `rodante` queda apagada. Con N = 8 (descriptivo, `resultados/re01_rodante_n8.json`, VM `dmeyf-vm-re01`): S3 = −0,20 M, σ_S3 = 6,37 M, tampoco entraría

## 5. Catálogo estático con toda la clase de 2019

- [x] 5.1 `catalogo.py`: `cf01_m25_t10` (la receta elegida, ventana publicada 201903–201910, mismas semillas, cortes
  heredados con `heredado_de`, `estado` que dice que no tiene validación propia, de qué medición sale y la evidencia
  de W01); la fábrica entrena y sube con la ventana que declara el catálogo; `adaptar_a_meses` sin cambios. Verificar:
  pruebas del catálogo (valida; cortes y receta iguales a los de `cf01_m25`; los catálogos versionados siguen
  validando con las mismas huellas)
  Hecho (`f6766db`): `catalogo/estrategias_cf01_m25_t10.json` derivado con la receta de `cf01_m25` y `meses_train` 201903–201910
- [x] 5.2 `docs/fabrica.md`: tabla «Roles de los meses» con 201910 como pliegue y train (nota fechada), el catálogo
  `cf01_m25_t10` y de dónde sale cada campo. Verificar: cada campo tiene su fuente escrita
  Hecho: nota fechada con la tabla de roles desde el 7-dic y la sección «Toda la clase de 2019 y el reentrenamiento como recomendación»
- [x] 5.3 **[VM]** `python -m entrenamiento.fabrica --catalogo cf01_m25_t10 --hilos 8 --subir` (20 binarios y 20
  multiclase); sha256 en el catálogo versionado. Verificar: `catalogo bajar --catalogo cf01_m25_t10` en otra máquina
  comprueba las huellas; el manifiesto dice 201903–201910
  Hecho (`775aaf4`): 40 modelos en `dmeyf-vm-tm01-e1` (2.305 s), subidos a `gs://…/catalogo/cf01_m25_t10/`; el manifiesto versionado es el de la fábrica, con 201903–201910 y el sha256 de cada modelo; TR01 los bajó y verificó en otra VM

## 6. Reentrenamiento como recomendación (código; sin VM)

- [x] 6.1 `catalogo.validar`: reajuste recomendado solo con `sustituta` estática, primera alternativa, misma receta y
  primeras semillas; `max_meses` puede ser `null`; `catalogo derivar --catalogo cf01_m25_t10_rj [--semillas N]
  [--plazo S]`. Verificar: pruebas (valida; sin sustituta, sustituta que no es la primera alternativa, receta distinta
  y semillas que no son las primeras: error que nombra el campo; `cf01_rj` sigue validando con su huella)
  Hecho: `validar_sustituta` (también: otra alternativa además de la sustituta, sin pesos/BAJA+3/variables propias); N de `--semillas` o de `resultados/tr01_tiempo.json`
- [x] 6.2 `reajuste.py`: ventana 201903…M−2 sin tope; muestreo y pesos de la receta con las mismas funciones que la
  fábrica (`dataset_binado` con todas las filas, `filas_y_pesos`, `subset`); `meses_a_guardar` desde el primer mes de
  la receta. Verificar: ventanas de 201910, 202001 y 202009; con datos sintéticos, el reajuste de la ventana de un
  pliegue da los mismos modelos que la fábrica con `--meses` (sha256)
  Hecho: `reajuste.datos_de_la_semilla` y `un_modelo` (los usan también TR01 (a) y (c))
- [x] 6.3 `etapas/estrategias.py` y la escritura: la salida es la del reajuste disponible o la de la sustituta;
  `salida_de` y el motivo en `reporte.json`. Verificar: con `cf01_m25_t10_rj` en datos sintéticos, disponible → salida
  del reajuste; plazo 0, falla del hijo y falta de un mes → salida byte a byte igual a la de `cf01_m25_t10`; un
  reintento no cambia de opinión; con `cf01_rj` la salida sigue igual a la de `cf01`
  Hecho: `etapas/inferencia.con_sustituta`; la sustituta es la recomendada del mes con `sustituye_a` (design 18)
- [x] 6.4 `preparar_ejecucion`: variables desde 201903 hasta el mes anterior al primero. Verificar: carpeta con primer
  mes 202001 y `cf01_m25_t10_rj` tiene 201903–201912; guardadas iguales a recalculadas
  Hecho por `reajuste.meses_a_guardar` sin tope
- [x] 6.5 Reporte y tablero: origen de la salida por mes, marca en la serie de la recomendación, también en la copia
  guardada. Verificar: pruebas en Python y en Node; abrir el reporte guardado de la muestra chica en el navegador
  Hecho sobre `produccion`: la copia guardada del reporte (`gs://dmeyf-reporte-…/produccion/index.html`, la `v7`) trae `salida_de` = reajuste en los seis meses y el código de la banda «Salida de la sustituta» y de la columna Salida; lo mismo en vivo (`/api/reporte`). Comprobado en el contenido de la página, no abierta a mano en la muestra chica (que no tiene los modelos de `cf01_m25_t10`). Las pruebas en Python y en Node (`pruebas/test_todos_los_meses.py`, tablero con Node) pasan
- [x] 6.6 Documentación: `README.md` (qué es la recomendación, la sustituta, `DMEYF_REAJUSTE_PLAZO_S=0` para la salida
  estática en cualquier máquina, qué pasa en una notebook), `docs/INTEGRACION.md`, `docs/OPERACION.md`. Verificar: los
  comandos escritos corren tal cual sobre la muestra chica
  Sigue abierta: los comandos del README corrieron tal cual en la VM (`produccion`, `vm_clase`), pero no sobre la muestra chica, que no tiene los modelos de `cf01_m25_t10`
  Cerrada el 7-dic en `cierres-de-la-v7` (tareas 2.4–2.6): el README no tenía los comandos de la muestra; se agregó el
  bloque «El catálogo activo sobre la muestra» (preparar_insumos hasta 202003, rutas de carpetas, insumos y modelos,
  sin comentarios para zsh) y corrió tal cual desde carpetas nuevas: con reentrenamiento los tres meses salen del
  reajuste (8 semillas, 69–76 s) y con `DMEYF_REAJUSTE_PLAZO_S=0` de la sustituta, igual en sha256 a `cf01_m25_t10`

## 7. Revisión antes de la VM de TR01

- [x] 7.1 Revisión del código de los grupos 5 y 6 (`/code-review`), correcciones y push. Verificar: pruebas en verde en
  GitHub Actions; ninguna tarea del grupo 8 se lanzó antes
  Hecho: la primera revisión independiente cubrió los grupos 5 y 6 antes de cualquier VM del grupo 8; la revisión previa al merge encontró después la caída de `correr_meses` al imprimir un mes de la sustituta (corregida antes del ensayo, `0c7c029`) y la guarda de la tarea 1.4 en TM01 (sin efecto: ningún brazo mejoró)

## 8. TR01 en la VM: equivalencias, tiempo y ensayo (en ese orden)

- [x] 8.1 **[VM]** (c) Equivalencias (`scripts/tr01_vm.sh equivalencia`): reajuste de 201910 y 201909 contra los
  pliegues, de 201912 contra `cf01_m25_t10`, dos veces el mismo mes, 3 contra N semillas. Verificar: mismos sha256, o la
  mayor diferencia de puntaje escrita en `docs/INTEGRACION.md` y en el § 48, y no se sigue hasta entender por qué
  Hecho (§ 48): 201910, 201909 y 201912 con los mismos sha256 (diferencia 0,0); determinista (dos veces y 3 contra 10)
- [x] 8.2 **[VM]** (a) Tiempo con la ventana sintética del tamaño de la de 202009 (`tr01_vm.sh tiempo`): f₁₇, t₁₇,
  pico de memoria, N con la fórmula del § 47. Escribir N en `docs/tiempos.md` y el § 48 y derivar
  `cf01_m25_t10_rj` con N. Si N < 5, el reentrenamiento no es la recomendación y el grupo 9 adopta `cf01_m25_t10`.
  Verificar: commit **anterior al ensayo**
  Hecho (§ 48, commit `c85f570` antes del ensayo): f₁₇ = 69,6 s, t₁₇ = 60,1 s, pico 25,0 GB, **N = 8**; catálogo derivado con 8
- [x] 8.3 **[VM]** `scripts/control_de_tiempo.py --catalogo cf01_m25_t10_rj --limite 900` en 202001 y 202006.
  Verificar: el mes más largo con el reajuste disponible tarda menos de 900 s; cuánto sobra escrito en
  `docs/tiempos.md`
  Hecho (§ 48, `docs/tiempos.md`): 202001 en 426,7 s (sobran 473,3 s) y 202006 en 590,5 s (sobran 309,5 s); 202009 extrapolado ≈ 689 s
- [x] 8.4 **[VM]** (b) Ensayo 202001–202006 con `cf01_m25_t10_rj` en un entorno de ensayo: verificaciones de la salida,
  de qué estrategia salió cada mes, y la comparación descriptiva de 202001–202004 (reajuste, sustituta, `cf01_m25`)
  escrita en el § 48 con sus salvedades. Verificar: seis meses completados; ninguna receta, N, corte ni ventana cambió
  después de verlo (`git log` de los catálogos)
  Hecho (§ 48): seis meses completos, `salida_de` = reajuste los seis, mes más largo 591,7 s; comparación descriptiva escrita con su salvedad; ningún catálogo cambió después (último commit `c85f570`)

## 9. Adopción

- [x] 9.1 `catalogo.ACTIVO = "cf01_m25_t10_rj"` (o `cf01_m25_t10` si N < 5 o si 8.3 o 8.4 no pasan, con el motivo);
  `CATALOGOS[...]["estado"]`; el mapa de `CLAUDE.md`; `README.md`. Verificar: una carpeta nueva sin catálogo queda con
  el activo; una preparada con `cf01_m25` sigue igual («Cambio de predeterminado sin efecto hacia atrás»)
  Hecho: `ACTIVO = "cf01_m25_t10_rj"`, estados de `cf01_m25`, `cf01_m25_t10` y `cf01_m25_t10_rj`, `CLAUDE.md` y `README.md`; pruebas `TestActivo` (carpeta nueva con el activo, la preparada con `cf01_m25` igual) y `test_activar` con `activo="cf01_m25"`
- [x] 9.2 `docs/MEJORAS.md`: resultado del paso 11 y Sección 5 cerrada (veredictos, adoptado, sumable); «Decisión de
  adopción» con lo que queda escrito sin medir (sin validación propia del estático, costo de semillas, tiempo de
  202007–202009 extrapolado)
  Hecho: paso 11 con el resultado y la decisión de adopción; Sección 5 cerrada con TM01, RE01 y W01

## 10. Versión de la clase (con `graficos-de-calidad`)

- [x] 10.1 Coordinar con `graficos-de-calidad` (su tarea 4.1): la etiqueta `clase-cf01-m25-v7` se crea **una sola vez**,
  sobre el commit de `main` que tiene los dos cambios; `scripts/vm_clase.sh` con el catálogo activo; `docs/OPERACION.md`
  § Versión de la clase. Si uno de los dos no está en `main`, lo decide el equipo (design, pregunta abierta). Verificar:
  `git ls-remote --tags origin 'clase-*'` muestra solo la `v7`
  Hecho (con la 4.1 de `graficos-de-calidad`): `clase-cf01-m25-v7` una sola vez sobre `c354f59`, con los dos cambios en `main`; `vm_clase.sh` con `cf01_m25_t10_rj` (desde el PR #54); `docs/OPERACION.md` § Versión de la clase; queda solo la `v7`
- [x] 10.2 **[VM]** `produccion` rehecha una sola vez desde la `v7` con el catálogo activo (tarea 4.4 de
  `graficos-de-calidad`, con el procedimiento de `docs/OPERACION.md`): seis meses completados, restauración contra el
  registro, de qué estrategia salió cada mes. Verificar: carpeta y registro coinciden
  Hecho (4.4 de `graficos-de-calidad`): seis meses completados con la salida del reentrenamiento (`salida_de.origen` = reajuste, 8 semillas, ventanas hasta 201911…202004), 433,3 a 596,0 s; restauración «carpeta y base coinciden»

## 11. Cierre

- [x] 11.1 `docs/nube.md` con cada VM de los grupos 4, 5, 8 y 10 (horas y gasto estimado); total contra el tope de 16
  VM-hora
  Hecho: filas y total, ≈ 10,9 VM-hora de 16 con la VM de RE01 con N = 8 (≈ US$ 6,0; horarios aproximados, de los registros de creación y borrado); más `dmeyf-produccion-v7` (grupo 10), ≈ 1,3 h: ≈ 12,2 VM-hora en total, dentro del tope
- [x] 11.2 `openspec validate todos-los-meses --strict`, PR mergeado y archivo del cambio (`/opsx:archive`)
  Hecho: `validate --strict` pasa, PR #54 mergeado (`c354f59`) y el cambio archivado en la rama `agustina/archivar-v7`
- [ ] 11.3 Borrar el worktree y la rama, local y remota, después del merge; borrar las VMs que hayan quedado
  Las VMs del cambio están borradas (`dmeyf-produccion-v7` la última). El worktree y la rama de `todos-los-meses` se borran: se hace después del merge de este PR
