# Proposal

## Why

El activo y la versión de la clase, `cf01_m25_t10_rj` (`clase-cf01-m25-v7`), reentrena el binario en cada corrida con
201903…M−2 y **8 semillas**, las que entran en el plazo con la receta de `cf01_m25` (TR01 (a), `docs/PLAN_PRUEBAS.md`
§ 48). Lo que ese reentrenamiento paga es la cantidad de semillas: con 8, ≈ 1,4 M por mes por debajo de los ensambles
de 20 (RE01 con N = 8). Una semilla con CONTINUA al 10 % (f = 0,10, peso 10) tarda ≈ 0,60 de una con f = 0,25 (M01,
§ 26), así que en el mismo plazo entrarían ≈ 14. Es el paso 12 de `docs/MEJORAS.md` § Orden planeado (decisión de la
exploración del 7-dic): techo esperado ≈ +0,9 a +1,0 M por mes, que la regla de mejora de cinco pliegues vería ≈ 7–8 %
de las veces. Por eso se mide con una regla de **no pierde** justificada por el tiempo, escrita antes de medir.

## What Changes

- **Protocolo MB01** en `docs/PLAN_PRUEBAS.md` § 49, commiteado y pusheado **antes de cualquier código o VM**: una sola
  palanca (f = 0,10 con peso 10; todo lo demás, la receta de `cf01_m25`), los nombres de catálogo, las semillas, la
  semilla de los sorteos, el tope de VM-hora y la regla.
- **Paso 1, solo reloj:** la ventana sintética de 17 meses de TR01 (a) con las dos recetas en la misma VM; **N′** con la
  fórmula de TR01 (0,90, plazo, mínimo 5, máximo 30), escrito y commiteado antes de puntuar ningún pliegue. Si N′ ≤ 8,
  el cambio termina sin fabricar nada más.
- **Paso 2:** pools de 60 semillas de la receta nueva (`cf01_m25_c10`, solo el binario, semillas 20261244–20261303) en
  los cinco pliegues; los pools de M25 de R02 y TM01 se reusan comprobados por sha256. 1.000 sorteos de nuevo(N′) contra
  M25(8). **Se adopta solo si** la suma media en los cinco pliegues es ≥ 0, ningún pliegue pierde más de 2 desvíos del
  ruido nulo de 8 contra 8, y pasa el control del corte (transferencia como en M01 y el corte heredado de 2,325 %, con
  el margen τ = 0,858 %). Si no, «no se adopta» queda escrito y el cambio termina.
- **Si se adopta:** sustituta estática `cf01_m25_c10_t10` (binario de la receta nueva con 201903–201910; el multiclase
  es el de `cf01_m25_t10`), `cf01_m25_c10_t10_rj` con N′ como activo, equivalencias por sha256, control de tiempo en
  202001 y 202006, ensayo 202001–202006 descriptivo y la versión de la clase `clase-cf01-m25-v8` con `produccion`
  rehecha (exportada y archivada antes de vaciarla).
- **Tope de costo:** 6 VM-hora para medir y 12 en total, a lo sumo 4 VMs `n2-highmem-8` STANDARD a la vez; si se fuera a
  pasar, se para y se informa.
- **No entra:** `max_bin`, lectura más rápida de variables u otro ahorro (cada uno, si se propone, medido aparte),
  cambiar hiperparámetros, el multiclase, la ventana, el corte o `cf01_m25_b305` (que, si se mide, va encima de este).

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `medicion-de-mejoras`: una receta más barata se juzga a igual tiempo, con un ensamble del tamaño que fija el tiempo
  contra el de la corrida vigente, una regla de no pierde escrita antes y un control del corte heredado.
- `corrida-mensual`: «Catálogo predeterminado respaldado» admite una receta que solo cambia el muestreo para entrar más **(Quitada el 8-dic: MB01 no se adoptó, tarea 9.2.)**
  modelos en el mismo plazo y cumplió esa regla. Esta delta se conserva solo si la receta se adopta; si no, se quita
  del cambio antes de archivarlo (`design.md`, decisión 9).

## Impact

- **Documentos:** `docs/PLAN_PRUEBAS.md` § 49 (protocolo) y § 50 (resultados); `docs/MEJORAS.md` (paso 12 y una
  Sección 6); `docs/nube.md`; si se adopta, `docs/tiempos.md`, `docs/fabrica.md`, `docs/OPERACION.md`, `README.md` y
  `CLAUDE.md`.
- **Código** (después del protocolo; lista exacta en `design.md`, decisión 10): `catalogo.py` (los tres catálogos y,
  si se adopta, `ACTIVO`), `experimentos/tr01_tiempo.py` (`--fraccion`), un experimento nuevo `experimentos/mb01_baratos.py`,
  `scripts/mb01_vm.sh`, `scripts/verificar_mb01.py` y sus pruebas. `reajuste.py` no cambia: ya entrena con el muestreo
  de la receta de la sustituta.
- **Nube:** VMs a pedido dentro del tope; modelos en `gs://agustinarazanov_buckito2026/mb01/` y, si se adopta,
  `gs://…/catalogo/cf01_m25_c10_t10/`. Las carpetas de R02 y TM01 solo se leen.
- **Clase:** solo si se adopta, `v8` y `produccion` rehecha; si no, la `v7` sigue siendo la etiqueta.
