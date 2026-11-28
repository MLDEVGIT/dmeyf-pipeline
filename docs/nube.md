# Nube: crédito, gasto y acceso

Proyecto `proj-uba-261012163242176`, región `northamerica-northeast2` (Toronto), bucket de datos
`gs://agustinarazanov_buckito2026/`. Lo que se crea y por qué está en el diseño del cambio `esqueleto-del-pipeline`
(decisiones 2, 5, 11 y 12).

## Crédito

| | |
| --- | --- |
| Saldo | **US$ 256** al 23-nov-2026 (crédito del período de prueba, cuenta de Agustina) |
| Vencimiento | **10-ene-2027**. Con él se van la base, el tablero y los enlaces: antes de esa fecha se bajan el bucket de datos, la última exportación de la base y el reporte (tarea 2.9) |
| Regla | El gasto de cómputo dentro del crédito no se consulta; se anota en la tabla de abajo |

## Estimación (28-nov-2026)

Precios de lista aproximados de la región, sin descuentos por uso sostenido; se corrigen con la primera factura.

| Qué | Cómo se usa | Precio aproximado | Hasta el 10-ene |
| --- | --- | --- | --- |
| Cloud SQL para PostgreSQL, instancia chica (núcleo compartido, 10 GB SSD, copias automáticas) | siempre encendida desde que se crea (≈ 1,5 meses) | US$ 12–15 por mes | US$ 20–25 |
| VM `n2-highmem-8` a pedido (STANDARD) | se crea, se usa y se borra | ≈ US$ 0,55 por hora | ver abajo |
| Fábrica: catálogos de 5 + 5, 20 + 20 y 20 + 10 semillas desde cero | 20 binarios (130–200 s cada uno) y 20 multiclase (330–600 s) medidos con 8 hilos en la notebook de Martín (`PLAN_PRUEBAS.md`), más la historia y el target: ≈ 4 h de VM | | US$ 2–3 |
| Experimento de tratamiento (7.4) y reentrenamiento del catálogo congelado (7.7) | modelos reentrenados con el tratamiento en tres tamaños, más un catálogo completo: ≈ 15 h de VM | | US$ 8–10 |
| Ensayos y mediciones (secuencias de 6 meses, tiempos, plan B, recorrido de cada integrante, ensayo general) | ≈ 1 h por secuencia; unas 30 secuencias | | US$ 15–20 |
| Discos de las VMs (100 GB SSD mientras existen) y VM de la clase apagada unos días | | US$ 0,20 por día por disco | US$ 5 |
| Cloud Run (tablero) | escala a cero; una instancia siempre encendida el día de la clase | | US$ 2–5 |
| Bucket (historia, catálogos, exportaciones, reporte; unos pocos GB) | | US$ 0,02 por GB y mes | < US$ 1 |
| **Total estimado** | | | **US$ 55–70**, un cuarto del crédito |

El margen cubre repetir la fábrica entera dos o tres veces. La alerta de presupuesto (2.9) avisa al 50 % y al 80 %.

## Gasto real

Una fila por tanda: qué se corrió, cuánto duró y el gasto que muestra la facturación del proyecto al día siguiente.

| Fecha | Tanda | Recursos | Horas | Gasto (US$) | Saldo después (US$) | Quién |
| --- | --- | --- | --- | --- | --- | --- |
| 28-nov-2026 | Base del registro: API de Cloud SQL habilitada e instancia `dmeyf-registro` creada (tarea 2.2) | Cloud SQL POSTGRES_17, `db-f1-micro`, 10 GB SSD, `northamerica-northeast2-c`; base `dmeyf` | siempre encendida desde el 28-nov | se anota al día siguiente | | Agustina |

## Recursos y acceso

Lo que existe en el proyecto `proj-uba-261012163242176` (región `northamerica-northeast2`) y quién puede qué.

| Recurso | Qué es | Lo crea |
| --- | --- | --- |
| `dmeyf-registro` | Cloud SQL POSTGRES_17, `db-f1-micro`, base `dmeyf`; solo por el conector, con identidad de Google | `bash scripts/nube_crear.sh` (una vez, la administradora) |
| `dmeyf-vm@…` | cuenta de servicio de las VMs: bucket de datos, conexión a la base y logs; nada más (no crea ni borra recursos) | `scripts/nube_crear.sh` |
| VMs `n2-highmem-8` | se crean, se usan y se borran; corren con `dmeyf-vm` | `bash scripts/vm.sh crear <nombre>` |
| `gs://agustinarazanov_buckito2026/` | catálogos (`catalogo/<nombre>/`), historia, salidas y exportaciones | ya existía |

**Base: tres roles y un esquema por entorno** (`pipeline_competencia02/acceso.py`, decisión 12 del diseño):

| Rol | Quién | Puede |
| --- | --- | --- |
| `operador` | la cuenta `dmeyf-vm` | escribir los entornos compartidos (`produccion`, `ensayo`, `medicion_<n>`): son esquemas suyos |
| `lector` | cada integrante | leer los entornos compartidos; escribe solo en su `pruebas_<usuario>` |
| `tablero` | la cuenta del tablero (Cloud Run) | leer solo las tablas que muestra el tablero (se le dan con las tablas de lectura) |

`produccion` se escribe solo desde una VM. `registro.py` escribe con el rol dueño del esquema (`SET ROLE operador`),
así las tablas quedan de `operador` y `lector` las lee, incluidas las de migraciones futuras.

**Dar acceso a un integrante** (la administradora, una vez por persona):

```bash
bash scripts/acceso.sh <email> <usuario>     # proyecto: VMs, IAP, bucket, Cloud SQL; base: lector y pruebas_<usuario>
```

Y el integrante, en su notebook: `gcloud auth login` y `gcloud auth application-default login` (el conector de
Cloud SQL usa estas últimas). Comprobación: `python -m pipeline_competencia02.registro ping`.

Preparar los entornos compartidos y la cuenta de las VMs (hecho el 28-nov):

```bash
python -m pipeline_competencia02.acceso entorno produccion ensayo
python -m pipeline_competencia02.acceso vm dmeyf-vm@proj-uba-261012163242176.iam
```
