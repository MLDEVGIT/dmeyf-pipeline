# Proposal

## Why

El catálogo predeterminado de la corrida es `cf01` (`catalogo.ACTIVO`). R01 y R02 midieron, con la regla de cuatro
pliegues, que la misma receta entrenada con todas las bajas y el 25 % de CONTINUA con peso 4 (`cf01_m25`) rinde más:
+36,34 M en la suma de los cuatro meses de validación (201906 a 201909), pool de 60 semillas contra pool de 60, con
los cuatro pliegues a favor (+6,72 a +12,38 M) y σ_S = 4,93 M (`docs/PLAN_PRUEBAS.md` § 36 y § 40). R02 midió además
que ninguno de los otros brazos que pasaron R01 (`p05`, `b305`) suma encima de él. Es la mejora más grande y mejor
respaldada que tiene el equipo, y hoy no está en lo que se entrega.

El catálogo `cf01_m25` ya existe completo (binario y multiclase, 20 semillas cada uno, cortes derivados, modelos
publicados con su sha256): lo fabricó `muestreo-de-continua`. Lo que falta para usarlo no es entrenar sino
**comprobar que corre como catálogo de la corrida** (tiempo y ensayo) y **activarlo**.

## What Changes

- **Control de tiempo** de la corrida mensual con `cf01_m25` en 202001 y 202006 (el mes más largo), contra el límite
  de 900 s, con `scripts/control_de_tiempo.py`. Se escribe cuánto sobra en `docs/tiempos.md`.
- **Ensayo 202001–202006** con `cf01_m25` en carpetas nuevas: los seis meses completos, con todas las verificaciones
  de la salida. El ensayo comprueba que corre; **no compara ganancias contra `cf01` ni elige nada** (2020 no se usa
  para elegir).
- **Activación:** `catalogo.ACTIVO` pasa de `cf01` a `cf01_m25`, **solo si** el control de tiempo y el ensayo pasan.
  Vale para las carpetas de ejecución nuevas; las existentes conservan el catálogo con el que se prepararon. `cf01`
  no se borra ni cambia: se sigue pudiendo pedir con `--catalogo cf01`.
- **Documentación:** `README.md`, `docs/INTEGRACION.md`, `docs/fabrica.md`, `docs/MEJORAS.md` (cierra la tarea 8.2 de
  `remedicion-sobre-m25` y la 8.3 de `regla-de-mejora-con-pliegues`), `docs/tiempos.md`, `docs/nube.md` y el mapa de
  `CLAUDE.md` nombran `cf01_m25` como el catálogo de la corrida y dicen por qué.
- **No entra:** entrenar modelos nuevos; cambiar cortes; el reajuste mensual con la receta de M25 (`cf01_rj` sigue
  derivando de `cf01`); la búsqueda de hiperparámetros (su referencia pasa a ser `cf01_m25`, en su propio cambio); la
  etiqueta de versión de la clase (se decide con el equipo al cerrar).

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `corrida-mensual`: se agrega el requisito de qué respalda al catálogo predeterminado (la regla de pliegues, el
  control de tiempo y el ensayo) y de que cambiarlo no altera las carpetas de ejecución ya preparadas.

## Impact

- Código: `pipeline_competencia02/catalogo.py` (`ACTIVO` y los textos de estado), un script de VM nuevo para el
  control de tiempo y el ensayo, y las pruebas que hoy suponen `cf01` como predeterminado.
- Datos y modelos: ninguno nuevo. Los 40 modelos de `cf01_m25` ya están en el bucket y se verifican contra el
  manifiesto versionado.
- Cómputo: una VM `n2-highmem-8`, ≈ 2 h (dos controles de tiempo y un ensayo de seis meses).
- Equipo: quien prepare una carpeta nueva sin `--catalogo` obtiene `cf01_m25`. Martín y José tienen que bajar esos
  modelos (`python -m pipeline_competencia02.catalogo bajar`).
