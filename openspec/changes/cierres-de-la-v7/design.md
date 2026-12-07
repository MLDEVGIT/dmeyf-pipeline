# Design

## Context

Lo que ya existe y este cambio lee (comprobado al proponerlo, solo lectura):

- **Registros de cada mes.** `mensual` escribe `registro/log_<mes>_<marca>_<pid>.txt` con una línea
  `[<etapa>] completada en <s> s` por etapa, y la carpeta de la ejecución se respalda en el bucket. Están los de
  `produccion` con la `v6` (`gs://agustinarazanov_buckito2026/archivo/produccion-v6/registro/`, `cf01_m25`, sin los
  gráficos de calidad) y con la `v7` (`gs://…/entornos/produccion/registro/`, `cf01_m25_t10_rj`, con los gráficos).
  En 202001: `agregados_y_reporte` 1,26 s (`v6`) y 1,367 s (`v7`).
- **Lo que no tiene la duración de esa etapa:** `h_etapa_corrida` (la exportación de la `v6` en
  `~/datos/archivo/produccion-v6-2026-12-07/` tiene todas las etapas menos `agregados_y_reporte`, porque es la etapa
  que escribe los agregados) y `reporte.json` (su `tiempos` termina en `total_hasta_publicacion_s`).
- **Jaccard con la sustituta.** `diagnosticos/<mes>/reporte.json` → `salida_de.coincidencia_con_la_sustituta.jaccard`,
  en los seis meses de `produccion` `v7`. En 202006: 0,708033 (§ 48: 0,708). El reentrenamiento es determinista
  (TR01 c: mismos sha256 en VMs distintas) y `produccion` `v7` corrió el mismo catálogo, los mismos meses y el mismo
  commit de la receta que el ensayo.
- **El bucket de modelos es privado.** La política de `gs://agustinarazanov_buckito2026` no tiene `allUsers` ni
  `allAuthenticatedUsers`; lo leen los roles del proyecto (propietario, editor, lector) y las cuentas con
  `storage.objectAdmin`. `catalogo bajar` usa `gcloud storage` con la cuenta activa de quien lo corre.
- **La muestra chica** (`~/datos/dmeyf-muestra`, `scripts/muestra_chica.py`): 201901–202004, ensayo 202001–202003. Su
  `config.toml` no fija `modelos`, así que usa `<muestra>/pipeline_competencia02/modelos/` (la ruta por omisión
  cuelga de `datos`; corregido al aplicar: antes decía la carpeta del repo), que no tenía `cf01_m25_t10`.

## Goals / Non-Goals

**Goals:**

- Cada cifra que se escribe sale de un archivo que el cambio deja en `resultados/` con su fuente (ruta del bucket y
  sha256 del objeto leído), y un script la vuelve a leer.
- El punto 2 se hace como lo haría otro integrante: comandos copiados del README, sin atajos.

**Non-Goals:**

- Medir de nuevo el tiempo del tablero con `control_de_tiempo.py`, ni volver a correr el ensayo.
- Hacer público el bucket o cambiar dónde viven los modelos.
- Que la duración de `agregados_y_reporte` quede en la base (pediría escribir la base después de la etapa que la
  escribe; los registros ya la tienen).

## Decisions

1. **El tiempo del tablero sale de los registros, no de `control_de_tiempo.py`.** Los doce registros (seis meses ×
   `v6` y `v7`) dan la duración de la etapa en las mismas condiciones de la clase (`n2-highmem-8`, `produccion`, con
   Cloud SQL). Se informa por mes: `v6`, `v7`, la diferencia y lo que sobra de 900 s según la pared del mes de la
   `v7` (`docs/OPERACION.md`). *Alternativa descartada:* correr `control_de_tiempo.py --catalogo cf01_m25` con el
   código de antes y de después en una VM: cuesta una VM para una etapa de ≈ 1 s, y su número no es el de
   `produccion`. *Salvedad que se escribe:* entre la `v6` y la `v7` cambió también el catálogo (más estrategias en el
   reporte), así que la diferencia es una cota del costo del tablero, no su costo aislado.

2. **El Jaccard se copia de `produccion` `v7`; el ensayo no se rehace.** Si los seis valores coinciden con el § 48
   (con las cifras que el § 48 escribe), los tres que venían del registro no versionado quedan confirmados por una
   fuente guardada. Si alguno difiere, no se elige cuál vale: se escriben los dos y se anota como hallazgo sobre el
   determinismo entre la VM del ensayo y la de `produccion`. *Alternativa descartada:* volver a correr el ensayo
   (≈ 1,3 VM-hora) para una serie descriptiva que no decide nada.

3. **Un script de solo lectura arma el resumen.** `scripts/leer_cierres_v7.py` (nombre a confirmar al escribirlo) lee
   los registros y los `reporte.json` con `gcloud storage cat`, escribe `resultados/cierres_v7.json` (por mes:
   duraciones de `agregados_y_reporte` `v6` y `v7`, Jaccard `v7`, la cifra del § 48 y si coinciden; y la fuente de
   cada número) y no escribe nada en el bucket ni en la base. Su prueba usa textos de registro y reportes de ejemplo
   (sin red). *Por qué un script y no copiar a mano:* la regla de lo repetido va a scripts, y el examen pregunta de
   dónde sale cada número.

4. **La corrida sobre la muestra se hace en la Mac, con los comandos del README copiados tal cual.** Orden: (a)
   `catalogo bajar` del catálogo activo; (b) `preparar_ejecucion` de una carpeta nueva; (c) los meses del ensayo de la
   muestra (202001–202003) con el reentrenamiento encendido; (d) otra carpeta nueva y los mismos meses con
   `DMEYF_REAJUSTE_PLAZO_S=0`. En la muestra (5 % de clientes) la ventana es chica y el reentrenamiento debería
   terminar; si sale la sustituta, el reporte dice el motivo y eso también cumple el escenario. Cada comando que no
   corre tal cual se anota con el error y el arreglo. Las carpetas quedan fuera del repo y el registro es el de
   pruebas de la notebook (nunca `produccion`).

5. **El acceso al bucket se documenta por rol, sin nombres.** Se comprueba (solo lectura, con `gcloud`) qué rol da
   lectura del bucket a cada integrante. En el README se escribe el requisito (un rol de lectura del proyecto o del
   bucket, que da la administradora) sin direcciones de correo: el repo es público. Si a un integrante le falta, se
   lo dice a Agustina y ella decide si dárselo; este cambio no toca la política de IAM.

6. **El error sin acceso tiene que ser claro.** Hoy `catalogo bajar` sin acceso termina con la excepción de
   `subprocess` al copiar los manifiestos (antes de bajar ningún modelo, lo que ya cumple «antes de escribir ningún
   modelo»), pero sin decir qué pedir. Si al revisarlo el mensaje no alcanza, se agrega uno que diga que falta acceso
   de lectura al bucket y remita al README, con una prueba que simula el fallo de `gcloud`. Es el único cambio de
   código previsto, y no cambia la salida de ningún mes.

7. **Las decisiones de la exploración van a `docs/MEJORAS.md` § Orden planeado como paso 12**, con fecha y razones:
   `modelos-mas-baratos` siguiente (su protocolo, con la regla de «no pierde», se escribe y commitea en ese cambio
   antes de cualquier código o VM); `cf01_m25_b305` postergado y, si se mide, encima de él; el especialista de
   segmento con segunda etapa y los modelos por profundidad de historia, descartados (validación anidada en el
   tiempo, selección con canaritos dentro de cada pliegue, el reentrenamiento no entrena `variables` propias, S01
   −70,39 M sin historia, EP01 sin ganancia de las combinaciones por rangos, y código difícil de explicar en el
   examen).

## Risks / Trade-offs

- [Los registros de la `v6` o de la `v7` están incompletos para algún mes] → se informa ese mes como «sin registro»
  y se usa la pared del mes; no se estima.
- [El Jaccard de `produccion` difiere del § 48] → hallazgo escrito (decisión 2); no cambia ninguna decisión, porque
  la serie es descriptiva.
- [La muestra no tiene meses suficientes para la ventana del reentrenamiento (201903…M−2)] → la muestra tiene
  201901–202004, que cubre 202001–202003; si `preparar_ejecucion` pide más, se escribe y se ajusta el README o la
  muestra, no el pipeline.
- [Bajar el catálogo en la Mac tarda mucho] → `bajar` ya trae solo las carpetas del manifiesto (lección de
  `activar-cf01-m25`); se anota el tiempo.
- [Correr en la Mac cambia el registro de pruebas de la notebook] → es el entorno `pruebas_<usuario>`, que existe para
  esto; `produccion` no se toca.
