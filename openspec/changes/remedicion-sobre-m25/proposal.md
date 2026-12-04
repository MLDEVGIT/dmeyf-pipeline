# Proposal

## Why

R01 (`docs/PLAN_PRUEBAS.md` § 35 y § 36) puntuó nueve brazos contra `cf01` y cinco cumplieron la regla: `cf01_m25`
(S = +41,75 M), `cf01_b305` (+20,99 M), `cf01_p05` (+19,59 M), `cf01_p03` (+14,39 M) y `cf01_i2` (+12,07 M). El § 35,
punto 6, dejó escrito qué se hace en ese caso: se toma el de mayor S como referencia nueva y los demás se vuelven a
medir encima, contra un pool de referencia nuevo. Los cinco se midieron de a uno contra `cf01` y con las mismas 20
semillas: sus ganancias no se pueden sumar, y el ruido del pool de `cf01` no incluye el sorteo de filas de M25.

## What Changes

- **Protocolo R02** en `docs/PLAN_PRUEBAS.md` § 39, commiteado antes que el código: referencia `cf01_m25` con un pool
  de 60 semillas propio (que ahora incluye el ruido del sorteo de filas de CONTINUA, porque cada modelo sortea las
  suyas con su semilla), fila 0 con las 20 semillas de `cf01_m25`, los mismos cuatro pliegues, la misma banda y K = 2.
- **Fila 0b y semillas nuevas** (enmienda de la revisión): las 20 semillas del catálogo de `cf01_m25` son el ensamble
  elegido por ser el mejor de nueve, así que la fila 0 pasa a leerse como el efecto de esa selección, y los brazos se
  fabrican con 20 semillas que nada usó (20261224–20261243). `cf01_m25_s2` es la referencia con esas semillas: el
  control nulo de los brazos y el par de su lectura descriptiva.
- **Dos brazos**, declarados antes de fabricar: `cf01_m25_p05` (M25 y BAJA+1 a peso 0,5) y `cf01_m25_b305` (M25 y
  BAJA+3 a peso 0,5). `cf01_p03` y `cf01_i2` no se vuelven a medir (lectura de sensibilidad a la banda del § 36,
  posterior al resultado: se dice así). Un tercer brazo, `cf01_m25_p05_b305`, se fabrica **solo si los dos mejoran**,
  como segundo paso declarado, contra el mismo pool.
- **Lectura descriptiva**: `cf01` (20 semillas) contra el pool de M25, para releer el efecto de M25 con un ruido que
  incluye su sorteo de filas.
- **La medición acepta otra referencia**: `experimentos/r01_pliegues.py --referencia cf01_m25` de punta a punta, y
  `scripts/r01_vm.sh` con la referencia, el nombre del experimento y la carpeta del bucket por variable de entorno
  (sin ellas, R01 queda igual: mismas rutas y mismos archivos). `scripts/r02_vm.sh` fija las de R02.
- **Controles nuevos de la medición**: el ruido nulo recalculado en la etapa 2 tiene que ser el de la etapa 1
  escrita; los catálogos ya puntuados en R01 tienen que dar la misma métrica; las muestras de filas de los modelos
  fabricados tienen que ser distintas entre semillas.
- **Fuera de este cambio (tareas sin tildar):** crear VMs, entrenar y calcular cualquier ganancia. Adoptar un catálogo
  (fabricarlo entero, cortes, tiempo y ensayo) es otro cambio.

## Capabilities

### New Capabilities

- `medicion-de-mejoras`: la capacidad la crea el cambio `regla-de-mejora-con-pliegues` (todavía sin archivar); este
  cambio le agrega requisitos: referencia que cambia cuando se adopta un brazo, brazos condicionados a otros, catálogos
  puntuados solo como descripción y los controles entre etapas y entre mediciones.

### Modified Capabilities

- Ninguna de `openspec/specs/`. `fabrica-de-modelos` no cambia de requisitos: la huella de la muestra de filas es un
  dato más del informe de la fábrica.

## Impact

- Código nuevo: `scripts/r02_vm.sh`, catálogos `catalogo/estrategias_cf01_m25_s2.json`,
  `estrategias_cf01_m25_p05.json`, `estrategias_cf01_m25_b305.json` y `estrategias_cf01_m25_p05_b305.json` (sin
  sha256 en el binario: no hay modelos), `pruebas/test_r02.py`.
- Código tocado: `evaluacion/pliegues.py` (`SEMILLAS_NUEVAS`), `pipeline_competencia02/catalogo.py` (cuatro catálogos
  derivados de `cf01_m25` con otras semillas, `tiene_publicados`, `copiar_de_pliegue`),
  `entrenamiento/fabrica.py` (huella de las filas de cada muestra en el informe), `experimentos/r01_pliegues.py`
  (referencia, descriptivos, brazo condicionado, controles), `scripts/r01_vm.sh`, pruebas.
- Docs: `docs/PLAN_PRUEBAS.md` § 39, `docs/MEJORAS.md` (Sección 3, por medir).
- Otras ramas sin mergear tocan los mismos dos archivos (`agustina/variables-de-tendencia-y-evento` y
  `agustina/reajuste-mensual`): design, decisión 8.
- Depende del PR #40 (etapa 2 de R01: `resultados/r01_pliegues.json` con los nueve brazos), que ya está en `main`: la
  rama se actualiza antes de correr y la medición lo comprueba al empezar.
- La corrida mensual, el catálogo de la clase (`cf01`) y los modelos publicados no cambian.
- Cómputo posterior (no en este cambio): ≈ 10 horas de `n2-highmem-8` (≈ 12 con el segundo paso); design, decisión 9.
