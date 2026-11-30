# Registro de corridas

El estado de cada corrida vive en Postgres: Cloud SQL (`dmeyf-registro`, base `dmeyf`) o el Postgres local de
`docker-compose.yml` (pruebas y plan B). Un esquema por entorno (`produccion`, `ensayo`, `medicion_<n>`,
`pruebas_<usuario>`), con las tablas de `pipeline_competencia02/migraciones/` (diseño, decisión 5). El código está en
`registro.py` (conexión, migraciones, exportación, `estado`, `liberar`) y `registro_corrida.py` (lo que escribe una
corrida).

## Qué se agrega y qué se actualiza

Solo se agregan filas. Lo único que se actualiza es el estado, el fin, el latido y el código de salida de `corrida`, el
estado, el fin, las filas, el pico de memoria, el error y la traza de `etapa`, y el estado de `publicacion`. Los eventos
nunca se borran ni se reescriben, tampoco al reintentar un mes: el reintento es otra fila de `corrida`.

## Tablas

| Tabla | Una fila por | Columnas | De qué archivo venía |
| --- | --- | --- | --- |
| `corrida` | intento | `id`, `tipo` (mensual, fabrica, medicion, prueba), `mes`, `estado`, `quien`, `maquina`, `pid`, `proceso_creado`, `commit_git`, `cambios_sin_commit`, `huella_catalogo`, `huella_config`, `huella_entrada`, `version_python`, `paquetes`, `inicio`, `latido`, `fin`, `motivo`, `codigo_salida` | `registro/ejecuciones.jsonl` (un intento por línea); el estado del mes de `registro/meses/<mes>.json` se deriva de acá (completado = hay una corrida `completada`) |
| `etapa` | etapa de una corrida | `corrida_id`, `orden`, `nombre`, `estado` (en_curso, completada, fallida, omitida), `inicio`, `fin`, `filas`, `pico_memoria_mb`, `error`, `traza` | los tiempos de `reporte.json` |
| `evento` | registro de log | `corrida_id`, `etapa`, `hora`, `nivel` (info, aviso, error), `regla`, `mensaje`, `datos` | `registro/log_<ejecución>.txt` (que se sigue escribiendo igual) |
| `control_calidad` | variable × mes | `corrida_id`, `mes`, `variable`, `prop_ceros`, `prop_faltantes`, `psi`, `decision` | el perfil de columnas de `reporte.json` |
| `envios` | estrategia × mes | `corrida_id`, `mes`, `estrategia`, `rol`, `cantidad`, `corte`, `probabilidad_minima` | los envíos de `reporte.json` |
| `publicacion` | publicación de un mes | `corrida_id`, `mes`, `estado` (publicando, publicado), `sha256_salida`, `sha256_historia`, `sha256_decisiones`, `creada`, `publicada` | `integridad` de `reporte.json` |
| `medicion_eventual` | medición de un mes reservado | `corrida_id`, `mes`, `motivo`, `quien`, `hora` | — |
| `migracion_aplicada` | migración aplicada al esquema | `nombre`, `aplicada` | — |

Restricción: a lo sumo una corrida mensual `en_curso` por mes en cada esquema (índice único parcial
`corrida_una_en_curso_por_mes`). Es el candado del mes.

## Estados de una corrida

```
en_curso ──► completada            terminó, o recuperó un mes ya publicado e íntegro
         ├─► fallida                una etapa falló; no se publicó nada (o la base se cortó después de publicar)
         ├─► interrumpida           su proceso murió (misma máquina) o dejó de latir más de 120 s (otra máquina)
         └─► reemplazada            alguien la liberó a mano (`liberar`, con motivo); ya no puede publicar
rechazada                           no se procesó: mes completado, mes previo sin completar, otra corrida en curso,
                                    carpeta de otro entorno
```

## Cómo escribe una corrida (`mensual`)

1. Se conecta (si no puede: código 5, sin tocar nada) y comprueba que el esquema tenga las migraciones del código y
   que el último mes publicado de la base coincida, en mes y sha256, con el de la carpeta.
2. Abre su fila de `corrida` (`en_curso`); antes marca `interrumpida` cualquier corrida en curso del mes que ya no
   corre. Si otra está viva, la nueva queda `rechazada` (código 4). Un hilo aparte actualiza el latido cada 10 s.
3. Cada etapa escribe su fila al empezar y la completa al terminar; los logs van a `evento` por una cola, desde otro
   hilo (la inferencia informa un evento por bloque de clientes sin esperar a la base).
4. Publicación en dos pasos: anota los sha256 en `publicacion` con estado `publicando` (en la misma sentencia confirma
   que sigue siendo la vigente; si no, código 6 y no publica), mueve los archivos y marca `publicado`.
5. Cierra la corrida con su estado y su código de salida.

Si el proceso muere después de mover los archivos, el reintento encuentra `publicando`, compara los archivos con esos
sha256 y, si coinciden, completa el mes sin recalcular; si no, los aparta en `diagnosticos/<mes>.cuarentena-*` y
recalcula.

## Comandos

```bash
python -m pipeline_competencia02.registro migrar   --entorno ensayo     # aplica las migraciones que falten (exporta antes)
python -m pipeline_competencia02.registro version  --entorno ensayo
python -m pipeline_competencia02.registro estado   --entorno ensayo     # mes por mes, sin el tablero
python -m pipeline_competencia02.registro liberar  --entorno ensayo --mes 202003 --motivo "inferencia colgada"
python -m pipeline_competencia02.registro exportar --entorno ensayo     # COPY de cada tabla a CSV
python -m pipeline_competencia02.registro ping
```

**Con registro, la base decide** (tarea 5.8, decisión del 30-nov). El mes completado, los meses previos sin
completar (`registro_corrida.meses_completados` y `meses_con_intentos`), la corrida en curso (el índice único de
`corrida`, que reemplaza al candado), la retrospectiva y los chequeos de `correr_meses`, `probar_reintentos.py` y
`comparar_secuencias.py` salen de la base. Los archivos del registro (`registro/meses/`, `ejecuciones.jsonl`, el
candado y `reporte_acumulado.csv`) se siguen escribiendo, pero no deciden nada: son el registro del modo sin base
(Windows, `correr_meses` sin `--registro`, donde sí deciden) y el insumo del reporte guardado
`reporte_seguimiento.html`, que se abre sin conexión. Si la carpeta y la base no coinciden, gana la base
(`pruebas/test_estado_en_la_base.py`). No se borraron porque eso rompía esas dos cosas, que llegaron con el PR #13.
