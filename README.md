# dmeyf-pipeline

Pipeline mensual de churn de la **Segunda Competencia de DMEyF 2026** (comisión lunes: Martín, Agustina y Luis).
Recibe el CSV crudo de un mes, sin targets, y produce `output/churn_<yyyymm>.csv`
(`numero_de_cliente,probabilidad,enviar`) más un reporte acumulativo, en menos de 15 minutos por mes. Lo puede operar
cualquiera de los tres, solo, desde su cuenta de Google.

- **Qué corre:** dos estrategias, binario (recomendada, la salida oficial, `probabilidad` = P(BAJA+1 ∪ BAJA+2) con el
  catálogo de la clase; con otro catálogo, lo que diga su campo `score`) y multiclase (alternativa, P(BAJA+2)), cada una un ensamble de semillas cortado en una fracción de los clientes
  elegida con 2019. **Catálogo predeterminado desde el 7-dic: `cf01_m25_t10_rj`** (abajo, «Reentrenamiento como
  recomendación»): la recomendación es el binario reentrenado en cada corrida con todos los meses con clase madura, y
  si no termina, el binario estático `cf01_m25_t10`; un mes tarda 430–590 s en la VM (`docs/tiempos.md`). Del 6 al
  7-dic el predeterminado fue `cf01_m25` (la receta de `cf01` entrenada con todas las bajas y el 25 % de CONTINUA con
  peso 4, cortes 2,325 % y 3,525 %, 116–130 s por mes), que fue el de la clase en la etiqueta `clase-cf01-m25-v6`
  (cambio `clase-con-cf01-m25`); hasta la `v5` la clase usaba `cf01` (`docs/tiempos.md`, `docs/calidad.md`).
- **Cómo:** una función por etapa que un ejecutor corre en orden y registra en Postgres (Cloud SQL) si la carpeta
  nombra un esquema; sin base corre igual (registro en archivos). Un solo tablero: pestañas Corridas, Negocio, Modelo y
  datos, Operación y Avisos, con filtros; en Modelo y datos, la grilla variable × mes de rotas, cambio de régimen y
  PSI desde 2019, los ceros y faltantes del dataset entero y la deriva de las variables más importantes. Las cifras
  por mes salen de la carpeta de ejecución; lo que pasa en vivo,
  del registro ([docs/reporte.md](docs/reporte.md)). Su copia sin conexión es `registro/reporte_seguimiento.html`, la
  misma página con los datos del mes adentro. Recorrido del código: [docs/LECTURA.md](docs/LECTURA.md). Si algo falla:
  [docs/OPERACION.md](docs/OPERACION.md).
- **Tablero:** https://dmeyf-tablero-411419693023.northamerica-northeast2.run.app (público, solo lectura; un
  selector por entorno). La copia sin conexión de cada entorno queda en el bucket público
  (`…/dmeyf-reporte-proj-uba-261012163242176/<esquema>/index.html`) y en la carpeta de ejecución.
- Consigna: [docs/CONSIGNA.md](docs/CONSIGNA.md). Plan: OpenSpec (`openspec list`). Decisiones con su fuente en `docs/`.
- **Catálogo predeterminado: `cf01_m25_t10_rj`** desde el 7-dic (`catalogo.ACTIVO`, cambio `todos-los-meses`) para
  las carpetas de ejecución **nuevas**. Por qué: la decisión de Agustina del 7-dic (usar todos los datos posibles), con
  la receta de `cf01_m25` (con cinco pliegues ningún brazo la mejora), 8 semillas fijadas por el tiempo, el mes más largo
  del ensayo en 591,7 s de 900 (en `produccion` con la `v7`, 596,0 s) y el ensayo 202001–202006 completo (`docs/PLAN_PRUEBAS.md` § 47–48). No tiene validación
  propia en 2019: es una decisión, no una mejora medida. `python -m pipeline_competencia02.catalogo bajar` (sin
  `--catalogo`) baja sus modelos, que son los de `cf01_m25_t10`. Volver atrás: revertir el commit que cambió `ACTIVO`,
  o correr con `DMEYF_REAJUSTE_PLAZO_S=0` (sale el estático).
- **Del 6 al 7-dic: `cf01_m25`** (cambio `activar-cf01-m25`). Por qué: con la regla de cuatro pliegues de 2019 le ganó a `cf01` por +36,34 M en la suma de
  los cuatro meses de validación (201906 a 201909), pool de 60 semillas contra pool de 60, con los cuatro pliegues a
  favor (`docs/PLAN_PRUEBAS.md` § 36 y § 40), y pasó el control de tiempo y el ensayo 202001–202006 sin comparar
  ganancias en 2020 (`docs/tiempos.md`). Se usa tal como lo fabricó `muestreo-de-continua`
  (`catalogo/estrategias_cf01_m25.json`; su texto de estado todavía dice «BRAZO DE M01» porque otros catálogos fijan
  su sha256). Hay que bajar sus modelos una vez: `python -m pipeline_competencia02.catalogo bajar` (sin
  `--catalogo`, baja el predeterminado). Las carpetas ya preparadas no se migran: cada una sigue con el catálogo
  copiado en su `modelos/estrategias.json` (y su tratamiento, que es `ninguno` si el catálogo no lo declara); `cf01`
  y los demás siguen disponibles con `--catalogo`. Volver atrás es revertir el commit que cambió `ACTIVO`.
- **Variables que llegan rotas** (todas en cero): las detecta la etapa `calidad` (`calidad.py`, `docs/calidad.md`).
  - **E06** (`docs/PLAN_PRUEBAS.md` § 19–20, `main`) simuló en 2019 advertir, faltantes y último valor con
    `ce02_b20m10` fijo, sin reentrenar: ninguno cumplió su criterio (último valor perdió más de 2 BAJA+2 en dos
    escenarios) y se conservó advertir. Su detector `cero_anomalo` (`tratamiento.py`) queda como antecedente, con su
    experimento, sus pruebas y sus resultados; no corre en el circuito, para no tener dos detectores.
  - **C02** (§ 23–24, `esqueleto-del-pipeline`) es posterior, con otro diseño (modelos reentrenados con cada
    tratamiento) y otro criterio (suma de la ganancia sobre los casos inyectados): eligió **último valor**, y `cf01`
    se entrenó con él. Con `cf01`, las variables rotas toman el último valor sano del cliente antes de lags y deltas;
    la historia guarda el dato crudo. La justificación estadística del umbral de 4 de 5 semillas de C02 está
    corregida en el § 23 (la regla y los resultados no cambian).

## Cómo funciona

```mermaid
flowchart TB
    crudo[("📦 dataset del curso<br/>201901–202108")]

    subgraph UNA["🏭 Una vez, fuera del tiempo mensual"]
        direction LR
        fab["⚙️ fábrica<br/><i>entrenamiento.fabrica</i><br/>solo con 2019"] --> cat[("🧠 catálogo cf01<br/>20 + 20 modelos con sha256<br/>gs://…/catalogo/cf01")]
        cat --> prep["📁 preparar_ejecucion<br/>historia 2019 · catálogo verificado<br/>entorno.json · esquema del registro"]
    end
    crudo --> fab

    entrada(["📄 input/AAAAMM.csv<br/>el mes crudo, sin clase"])
    prep -. "carpeta lista" .-> entrada
    entrada --> adm{"🚦 admisión<br/>¿ya completado?<br/>¿un mes previo sin completar?<br/>¿otra corrida en curso?"}
    adm -- "no pasa · código 4" --> rech["⛔ rechazada<br/>no toca nada"]

    subgraph MES["⏱️ Cada mes: límite 15 min · 110–138 s en la VM"]
        direction TB
        subgraph E1["1 · Entrada"]
            direction LR
            recepcion["📥 recepción"] --> validacion["✅ validación<br/>columnas · clientes repetidos"] --> perfil["📊 perfil"] --> calidad["🩺 calidad<br/>variables rotas"]
        end
        subgraph E2["2 · Variables"]
            direction LR
            features["🧮 features<br/>lags y deltas · rota → último valor"] --> verif["🔍 verificar_features<br/>mismas que el catálogo"]
        end
        subgraph E3["3 · Modelos"]
            direction LR
            inferencia["🤖 inferencia<br/>40 modelos"] --> estrategias["🎯 estrategias<br/>binario 2,40 % · multiclase 2,575 %"]
        end
        subgraph E4["4 · Salida"]
            direction LR
            escritura["✍️ escritura"] --> publicacion["🚀 publicación<br/>en dos pasos: todo o nada"]
        end
        subgraph E5["5 · Después de publicar"]
            direction LR
            rdatos["💾 respaldo_datos"] --> agreg["📈 agregados_y_reporte"] --> resp["☁️ respaldo"]
        end
        calidad --> features
        verif --> inferencia
        estrategias --> escritura
        publicacion --> rdatos
    end
    adm -- "pasa" --> recepcion

    salida[("🏁 output/churn_AAAAMM.csv<br/>numero_de_cliente · probabilidad · enviar")]
    publicacion ==> salida
    reint["🔁 reintento de un mes ya publicado:<br/>retoma acá sin volver a puntuar"] -.-> rdatos

    base[("🐘 Cloud SQL · registro<br/>corrida · etapa · evento · publicación")]
    tablero["🖥️ tablero<br/>Cloud Run · público"]
    bucket[("🪣 bucket de datos<br/>historia · salidas · exportación")]
    reporte["📰 reporte por mes<br/>index.html por entorno · también sin conexión"]

    MES -. "cada etapa: estado, duración, filas, eventos" .-> base
    base == "LISTEN/NOTIFY → eventos en vivo" ==> tablero
    rdatos -.-> bucket
    resp -.-> bucket
    resp -.-> reporte
    reporte == "cifras por mes" ==> tablero

    classDef una fill:#ede9fe,stroke:#7c3aed,color:#1f2937
    classDef ent fill:#dbeafe,stroke:#2563eb,color:#1f2937
    classDef var fill:#e0e7ff,stroke:#4f46e5,color:#1f2937
    classDef mod fill:#ffedd5,stroke:#ea580c,color:#1f2937
    classDef sal fill:#dcfce7,stroke:#16a34a,color:#1f2937
    classDef post fill:#f1f5f9,stroke:#64748b,color:#1f2937
    classDef infra fill:#fef9c3,stroke:#ca8a04,color:#1f2937
    classDef alto fill:#fee2e2,stroke:#dc2626,color:#1f2937
    classDef fin fill:#bbf7d0,stroke:#15803d,color:#14532d,stroke-width:3px
    class fab,cat,prep,crudo una
    class recepcion,validacion,perfil,calidad ent
    class features,verif var
    class inferencia,estrategias mod
    class escritura,publicacion sal
    class rdatos,agreg,resp,reint post
    class base,tablero,bucket,reporte infra
    class adm,entrada infra
    class rech alto
    class salida fin
```

El estado de un mes (con registro, lo decide la base; sin base, `registro/meses/`):

```mermaid
stateDiagram-v2
    direction LR
    [*] --> rechazado : no pasa la admisión · código 4
    [*] --> en_curso : admitido
    en_curso --> publicado : publicación
    publicado --> completado : respaldo, agregados y reporte · código 0
    en_curso --> fallido : falla antes de publicar · código 2
    publicado --> fallido : falla o muere después de publicar
    fallido --> en_curso : reintento · recalcula, o recupera lo publicado sin volver a puntuar
    completado --> [*]
```

Detalle de cada etapa (qué lee, qué escribe, si se puede repetir): [docs/LECTURA.md](docs/LECTURA.md).

## 1. Acceso (una vez por persona)

La administradora del proyecto corre `bash scripts/acceso.sh <email> <usuario>` (VMs, IAP, bucket, Cloud SQL y el
esquema `pruebas_<usuario>`; [docs/nube.md](docs/nube.md)). Cada integrante, en su notebook:

```bash
gcloud auth login
gcloud auth application-default login       # el conector de Cloud SQL usa estas credenciales
gcloud config set project proj-uba-261012163242176
```

## 2. Puesta en marcha local (notebook)

Python 3.12. En la Mac, LightGBM necesita además `brew install libomp`.

```bash
python3.12 -m venv .venv                                  # Windows: py -3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp config.ejemplo.toml config.toml                        # y editar `datos`
.venv/bin/python -m pipeline_competencia02.config         # qué rutas resolvió y si existen
docker compose up -d                                      # Postgres local para las pruebas del registro
.venv/bin/python -m unittest discover -s pruebas -t .
.venv/bin/python -m pipeline_competencia02.registro ping  # conexión a Cloud SQL con tu identidad
```

En **Windows** (PowerShell; Python 3.12 del instalador de python.org, `py`). `requirements.lock` es sólo para Linux
(huellas de manylinux): en Windows se instala desde `requirements.txt`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item config.ejemplo.toml config.toml                        # y editar `datos`
.\.venv\Scripts\python.exe -m pipeline_competencia02.config     # qué rutas resolvió y si existen
docker compose up -d                                             # opcional (Docker Desktop): sin Postgres, las pruebas del registro se saltean
$env:PYTHONUTF8 = "1"                                            # salida en UTF-8 en la consola
.\.venv\Scripts\python.exe -m unittest discover -s pruebas -t .
gcloud auth login; gcloud auth application-default login         # Google Cloud SDK para Windows
.\.venv\Scripts\python.exe -m pipeline_competencia02.registro ping
```

Los scripts `scripts/*.sh` (VM, acceso, nube, tablero) son de bash: desde Windows se corren con Git Bash o WSL
(`bash scripts/vm.sh crear dmeyf-vm-<nombre>`). El código Python llama a `gcloud` por su ruta (`config.gcloud()`), así
que `catalogo bajar` y el respaldo funcionan también con el `gcloud.cmd` de Windows. En el reporte, la memoria de
Windows es el pico de working set y de commit privado; en Linux y macOS esos picos figuran como no disponibles y se
muestra la memoria residente.

Los datos **no** se versionan: el crudo del curso se baja de
`https://storage.googleapis.com/open-courses/dmeyf2026-9c6f/competencia_02_crudo.csv.gz` a la carpeta `datos` de
`config.toml`. Para probar todo en la notebook con el mismo código hay una muestra del 5 % de los clientes
(`scripts/muestra_chica.py`, `DMEYF_CONFIG=<muestra>/config.toml`).

**El catálogo activo sobre la muestra.** Desde la raíz del repo, con el `.venv` activado (`source .venv/bin/activate`,
así `python` es el del `.venv`); sirve igual en bash y en zsh (el bloque no tiene comentarios). La muestra tiene
201901–202004 y su ensayo es 202001–202003. Sus carpetas de ejecución, sus insumos y los modelos que baja `catalogo
bajar` quedan en `<muestra>/pipeline_competencia02/` (`python -m pipeline_competencia02.config` lo muestra), fuera del
repo. Sin `--registro` ni `--respaldo`, no toca la base ni el bucket (salvo la lectura de `catalogo bajar`, que pide el
acceso de «4. Catálogo»). Cada `--nombre` tiene que ser nuevo. Las dos primeras líneas de `python` se corren una vez
(`muestra_chica.py` necesita el crudo completo en `datos`; `02_convertir_parquet.py` arma la historia de 2019 de la
muestra); `catalogo bajar` trae el catálogo activo, `cf01_m25_t10_rj` (171 MB, ≈ 40 s en la Mac); `preparar_insumos`
va hasta 202003 y no hasta 202006, porque la muestra termina en 202004. La segunda carpeta corre sin el
reentrenamiento: su salida es la de la sustituta, igual byte a byte a la de una carpeta con `--catalogo cf01_m25_t10`.

```bash
python scripts/muestra_chica.py --destino ~/datos/dmeyf-muestra
export DMEYF_CONFIG=~/datos/dmeyf-muestra/config.toml
python entrenamiento/legado/02_convertir_parquet.py
M=~/datos/dmeyf-muestra/pipeline_competencia02
python -m pipeline_competencia02.catalogo bajar
python -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202003
python -m pipeline_competencia02.preparar_ejecucion --nombre muestra_rj --hasta 201912
for m in 202001 202002 202003; do
  python -m pipeline_competencia02.mensual --ejecucion $M/entornos/muestra_rj --mes $m \
      --copiar-desde $M/insumos/competencia_02_${m}_crudo.csv
done
python -m pipeline_competencia02.preparar_ejecucion --nombre muestra_sin_rj --hasta 201912
for m in 202001 202002 202003; do
  DMEYF_REAJUSTE_PLAZO_S=0 python -m pipeline_competencia02.mensual --ejecucion $M/entornos/muestra_sin_rj --mes $m \
      --copiar-desde $M/insumos/competencia_02_${m}_crudo.csv
done
```

En la muestra la ventana es chica y el reentrenamiento termina (en la Mac, 62–76 s con 8 semillas; el mes entero,
72–88 s «desde la entrada», en dos corridas): `salida_de.origen` es «reajuste». Con `DMEYF_REAJUSTE_PLAZO_S=0` es
«sustituta», con el motivo «plazo en 0: el reajuste no se intenta» (`diagnosticos/<mes>/reporte.json`; 7-dic, cambio
`cierres-de-la-v7`).

## 3. En la nube: la VM de trabajo

```bash
bash scripts/vm.sh crear dmeyf-vm-1        # n2-highmem-8; instala Python, dependencias, el crudo y Postgres local; corre las pruebas
bash scripts/vm.sh entrar dmeyf-vm-1       # ssh por IAP; entra en /srv/dmeyf-pipeline con el .venv activado
bash scripts/vm.sh borrar dmeyf-vm-1       # al terminar (las VMs se crean y se borran; el estado vive en la base y el bucket)
```

La base del registro (`bash scripts/nube_crear.sh`) y el tablero (`bash scripts/tablero_desplegar.sh`) ya están
creados; los dos scripts son idempotentes.

**La VM de la clase** se arma **el 9-dic**, desde la notebook de la administradora, y queda apagada (no borrada): la
clase no depende de que GitHub y PyPI respondan esa mañana.

```bash
bash scripts/vm_clase.sh dmeyf-clase clase-cf01-m25-v7  # etiqueta, catálogo cf01_m25_t10_rj, produccion comparado con su base,
                                                        # sin GitHub ni PyPI, un mes de prueba contra el Postgres local,
                                                        # y la apaga
gcloud compute instances start dmeyf-clase --zone=northamerica-northeast2-c --project=proj-uba-261012163242176  # el 10-dic
bash scripts/vm.sh entrar dmeyf-clase
```

**Cada mes de la clase, en un comando** desde la notebook (prende la VM si está apagada, descomprime un `.gz`, sube el
archivo, corre `mensual` y muestra el código y el origen de la predicción; antes del primer mes, una vez, `reajuste
variables`: [docs/OPERACION.md](docs/OPERACION.md) § Día de la clase):

```bash
bash scripts/subir_mes.sh ~/Downloads/202007.csv produccion          # el mes sale del nombre del archivo
bash scripts/subir_mes.sh ~/Downloads/otro_nombre.csv 202007 produccion
```

Sin el entorno va a `medicion_1` (VM `dmeyf-medicion`, la prueba aislada): a `produccion` sólo se escribe nombrándolo.

## 4. Catálogo

Los modelos están en `gs://agustinarazanov_buckito2026/catalogo/<nombre>/` y sus sha256 en `catalogo/estrategias_<nombre>.json`:

```bash
python -m pipeline_competencia02.catalogo bajar                       # el predeterminado (cf01_m25_t10_rj: los modelos de cf01_m25_t10), al RUTAS.modelos de config.toml, verificando cada sha256
python -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25   # el de la clase hasta la v6
python -m pipeline_competencia02.catalogo bajar --catalogo cf01       # el de la clase hasta la v5
```

**Acceso que hace falta para `catalogo bajar`.** El bucket es privado (no lo lee `allUsers`): `bajar` usa `gcloud
storage` con la cuenta activa de quien lo corre (`gcloud auth login`, «1. Acceso»), que necesita lectura de los objetos
del bucket. La tienen los roles del proyecto propietario, editor y lector (`roles/owner`, `roles/editor`,
`roles/viewer`) y quien tenga `roles/storage.objectAdmin` sobre el bucket, que es lo que da `scripts/acceso.sh` (para
solo leer alcanza `roles/storage.objectViewer`). Lo da la administradora del proyecto, que es su propietaria; ninguna
credencial entra al repo. Sin acceso, el comando termina con un error que lo dice, antes de bajar ningún modelo.

Para rehacerlos desde el crudo (determinista: da los mismos archivos): `bash scripts/cadena_desde_crudo.sh cf01` en la VM
([docs/fabrica.md](docs/fabrica.md)).

`cf01_rj` es `cf01` (los mismos modelos y huellas: `catalogo bajar --catalogo cf01_rj` baja los de `cf01`) más una
alternativa que **se reentrena en cada corrida** (abajo, «Reajuste mensual»). La clase usa `cf01_m25` hasta la `v6`; con la `v7`, el predeterminado.

## 5. Procesar meses

En la VM se trabaja en **entornos compartidos**: un esquema del registro de la cuenta de la VM (`operador`), que la
administradora crea una vez desde su notebook. La VM no puede crear esquemas (decisión 12 del diseño); los
`pruebas_<usuario>` son de cada integrante y se usan desde su notebook (Windows, abajo).

```bash
# una vez por entorno, la administradora desde su notebook: el esquema, de `operador`
python -m pipeline_competencia02.acceso entorno ensayo_agus

# en la VM, una vez: la historia de 2019 en parquet (≈ 5 min) y las migraciones del esquema (el entorno aparece solo
# en el tablero: lee todos los esquemas)
python entrenamiento/legado/02_convertir_parquet.py
python -m pipeline_competencia02.registro migrar --entorno ensayo_agus

# carpeta de ejecución (fuera del tiempo mensual): catálogo verificado, historia 201901..hasta, esquema del registro y respaldo
python -m pipeline_competencia02.preparar_ejecucion --nombre ensayo_agus --hasta 201912 \
    --catalogo /srv/datos/pipeline_competencia02/modelos/estrategias_cf01.json \
    --registro ensayo_agus --respaldo gs://agustinarazanov_buckito2026 \
    --reporte-publico gs://dmeyf-reporte-proj-uba-261012163242176

# un mes: input/<yyyymm>.csv -> output/churn_<yyyymm>.csv (los archivos de cada mes, con preparar_insumos)
python -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006     # -> /srv/datos/pipeline_competencia02/insumos/
python -m pipeline_competencia02.mensual --ejecucion /srv/datos/pipeline_competencia02/entornos/ensayo_agus \
    --mes 202001 --copiar-desde /srv/datos/pipeline_competencia02/insumos/competencia_02_202001_crudo.csv

python -m pipeline_competencia02.registro estado --entorno ensayo_agus       # cada mes, sin el tablero
python -m pipeline_competencia02.reporte_html --ejecucion /srv/datos/pipeline_competencia02/entornos/ensayo_agus  # reporte guardado
python -m pipeline_competencia02.mensual --ejecucion /srv/datos/pipeline_competencia02/entornos/ensayo_agus --solo-reporte  # rehace CSV y HTML
python -m pipeline_competencia02.tablero --reportes gs://dmeyf-reporte-proj-uba-261012163242176   # tablero local en http://localhost:8080 (ssh -L 8080:localhost:8080)

# ensayo de varios meses en una carpeta nueva (un proceso por mes): otro entorno, porque cada carpeta va con su esquema
# (antes, como arriba: `acceso entorno secuencia_agus` la administradora y `registro migrar --entorno secuencia_agus` en la VM)
python -m pipeline_competencia02.correr_meses --nueva secuencia_agus --desde 202001 --hasta 202006 --reintento-en 202003 \
    --catalogo /srv/datos/pipeline_competencia02/modelos/estrategias_cf01.json --registro secuencia_agus
```

En Windows, los mismos comandos con `.\.venv\Scripts\python.exe` y el acento grave (`` ` ``) para seguir la línea:

```powershell
.\.venv\Scripts\python.exe -m pipeline_competencia02.catalogo bajar                     # cf01_m25_t10_rj; requiere acceso al bucket
.\.venv\Scripts\python.exe -m pipeline_competencia02.preparar_ejecucion --nombre ensayo_martin --hasta 201912 `
    --registro pruebas_martin                                    # --catalogo cf01_m25_t10_rj es el predeterminado
.\.venv\Scripts\python.exe -m pipeline_competencia02.registro migrar --entorno pruebas_martin
.\.venv\Scripts\python.exe -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006
.\.venv\Scripts\python.exe -m pipeline_competencia02.mensual --ejecucion ejecuciones\entornos\ensayo_martin `
    --mes 202001 --copiar-desde <ruta>\202001.csv
.\.venv\Scripts\python.exe -m pipeline_competencia02.correr_meses --nueva ensayo_local --desde 202001 --hasta 202006 `
    --reintento-en 202003                                        # sin --registro: registro sólo en archivos
$env:DMEYF_HILOS = "4"                                           # opcional: hilos de la corrida (por defecto, todos)
```

**Copia sin conexión del tablero** (el reporte guardado; `docs/PLAN_PRUEBAS.md` § 21–22): la misma página del
tablero con las vistas de meses, sin Corridas ni Avisos. Se genera sola al publicar cada mes y al completarlo, en
`<ejecución>/registro/reporte_seguimiento.html`. A mano:

```powershell
.\.venv\Scripts\python.exe -m pipeline_competencia02.reporte_html --ejecucion ejecuciones\entornos\ensayo_martin --abrir
.\.venv\Scripts\python.exe -m pipeline_competencia02.mensual --ejecucion ejecuciones\entornos\ensayo_martin --solo-reporte   # CSV + HTML
```

### Reajuste mensual (catálogo `cf01_rj`)

Con `--catalogo cf01_rj` la corrida tiene una tercera estrategia, `reajuste_cf01`: el binario de `cf01` (mismos
hiperparámetros y rondas, sin búsqueda) **reentrenado cada mes** con los últimos meses que ya tienen clase (de 201903 a
M−2 mientras son cinco o menos; después, los últimos cinco), con pocas semillas. Es una **alternativa**: la salida
`churn_<mes>.csv` es siempre la de la recomendada estática, idéntica byte a byte con `cf01` y con `cf01_rj`.

```bash
python -m pipeline_competencia02.catalogo bajar --catalogo cf01_rj      # los modelos de cf01
python -m pipeline_competencia02.preparar_ejecucion --nombre ensayo_rj --hasta 201912 --catalogo cf01_rj \
    --registro ensayo_rj                # además de lo de siempre, calcula features/ de los seis meses anteriores
python -m pipeline_competencia02.mensual --ejecucion <carpeta> --mes 202001 --copiar-desde <csv>   # igual que siempre
```

- La etapa `reajuste` (entre `verificar_features` e `inferencia`) lanza el entrenamiento en **otro proceso con un
  plazo**: segundos desde el inicio del comando, el de la receta del catálogo (`plazo_s`). Si no terminó, lo corta; si
  falló (memoria, falta un archivo de `features/`), lo anota. En los dos casos la estrategia queda **no disponible**
  ese mes (aviso `reajuste_no_disponible`, sin puntajes ni envíos de esa alternativa) y la corrida termina con las
  demás. Todo o nada: con menos semillas que las de la receta no se usa ningún modelo.
- El plazo que se aplica es `min(plazo_s, 900 − lo que tardan las etapas siguientes − 120)`. Lo que tardan las
  etapas siguientes se mide en la propia carpeta (los meses ya completados; el primer mes usa 100 s). No se lanza si
  lo que queda no alcanza para lo fijo más una semilla, ni si el hijo de un intento anterior sigue vivo.
- `DMEYF_REAJUSTE_PLAZO_S` pisa el plazo (menor que 900): `0` = no intentar el reajuste.
- **En una máquina más lenta que la VM** (una notebook) el plazo está calculado con los tiempos de la VM: el primer
  mes puede pasarse de los 900 s aunque el reajuste se corte a tiempo, y con los datos completos el reajuste tampoco
  entra en la memoria. La forma de **garantizar el límite** ahí es `DMEYF_REAJUSTE_PLAZO_S=0`: la corrida es la de
  `cf01`, con la misma salida y la estrategia «no disponible».
- Quedan en la carpeta `features/<mes>.parquet` (las variables de cada mes, que lee el reajuste de los meses siguientes)
  y `modelos_reajuste/<mes>/` (los modelos del mes y `reajuste.json`: ventana, filas, semillas, sha256 y segundos, o
  el motivo si no estuvo). Un reintento del mes usa lo guardado y no vuelve a entrenar. `features/` no va al respaldo:
  en una carpeta restaurada se rehace con `python -m pipeline_competencia02.reajuste variables --ejecucion <carpeta>`.
- El reporte y el tablero muestran, por mes, con qué meses se entrenó, cuántas semillas y cuánto tardó, o «no
  disponible» con el motivo (pestaña Operación). Detalle en [docs/INTEGRACION.md](docs/INTEGRACION.md) § Reajuste mensual.

### Reentrenamiento como recomendación (catálogo `cf01_m25_t10_rj`, cambio `todos-los-meses`)

**Es el predeterminado desde el 7-dic** (pasó TR01: `docs/PLAN_PRUEBAS.md` § 48; tarea 9.1 del cambio). Con él
(o `--catalogo cf01_m25_t10_rj`) la recomendación del mes es el binario de `cf01_m25_t10` (la receta de `cf01_m25`
entrenada con toda la clase de 2019, 201903–201910) **reentrenado en la corrida** con todos los meses con clase madura,
201903…M−2 (para 202001, 9 meses; para 202009, 17), con las primeras N semillas, N fijada por el tiempo. Si el
reentrenamiento no termina dentro del plazo, falla o le faltan las variables de un mes, la salida es la de la
**sustituta**: el binario estático de `cf01_m25_t10`, idéntica byte a byte a la de una carpeta con `cf01_m25_t10`.

```bash
python -m pipeline_competencia02.catalogo bajar --catalogo cf01_m25_t10_rj     # los modelos de cf01_m25_t10
python -m pipeline_competencia02.preparar_ejecucion --nombre ensayo_t10 --hasta 201912 --catalogo cf01_m25_t10_rj
#   además de lo de siempre, calcula features/ de 201903 a 201912 (fuera del límite de tiempo)
python -m pipeline_competencia02.mensual --ejecucion <carpeta> --mes 202001 --copiar-desde <csv>   # igual que siempre
DMEYF_REAJUSTE_PLAZO_S=0 python -m pipeline_competencia02.mensual --ejecucion <carpeta> --mes 202001 --copiar-desde <csv>
#   sin intentar el reentrenamiento: la salida es la de la sustituta, en cualquier máquina
```

- **De dónde salió la salida**: `diagnosticos/<mes>/reporte.json` → `salida_de` (`origen` «reajuste» o «sustituta»,
  el motivo, la ventana, las semillas, el tiempo y la coincidencia con la sustituta); la columna `salida_de` de
  `registro/reporte_acumulado.csv`; y el tablero (pestaña Negocio: «Salida de la sustituta» y un anillo en la serie de
  la recomendada; pestaña Operación: la tabla de las estrategias que se entrenan en la corrida, con la columna Salida).
- **En una notebook** (16 GB) la ventana de 10 a 17 meses no entra en la memoria ni en el plazo: sale la sustituta,
  con el motivo. Para que la salida no dependa de la máquina, `DMEYF_REAJUSTE_PLAZO_S=0`. En la VM de la clase
  (`n2-highmem-8`, 64 GB), la recomendación es el reentrenamiento.
- **Mismo entorno, mismas entradas → mismos sha256** (modelos reentrenados y salida). Entre máquinas distintas solo
  la salida de la sustituta es idéntica byte a byte.
- Lo demás (plazo, todo o nada, reintento que usa lo guardado, `features/` y `modelos_reajuste/`) es como en `cf01_rj`,
  arriba. Detalle en [docs/INTEGRACION.md](docs/INTEGRACION.md) § Reentrenamiento como recomendación.

Códigos de salida de `mensual`: 0 completado (o recuperado), 2 fallido, 4 rechazado, 5 base inalcanzable, 6 corrida
reemplazada ([docs/OPERACION.md](docs/OPERACION.md)). Los meses desde 202007 están reservados: el generador de
archivos solo los acepta en una medición eventual declarada (`preparar_insumos --medicion N --motivo …`).

## 6. Si algo falla

[docs/OPERACION.md](docs/OPERACION.md): síntoma, código y estado → causa → comando; plan B con la base local de la VM
y restauración desde el bucket (`python -m pipeline_competencia02.respaldo restaurar …`).

## Uso: insumos, verificaciones y experimentos

```powershell
# 1. (fuera del tiempo mensual) cortar el crudo en un CSV por mes
python -m pipeline_competencia02.preparar_insumos --desde 202001 --hasta 202006

# 2. verificar una salida (independiente del pipeline)
python scripts/verificar_salida.py ejecuciones/entornos/vivo_X/output/churn_202001.csv --entrada <ruta>/202001.csv

# pruebas
python -m unittest discover -s pruebas -t . -v

# experimentos (sólo 2019; octubre bloqueado)
python -m experimentos.e01_binario_vs_multiclase --semillas 5 --rondas 300
python -m experimentos.e02_peso_baja1 --e01 ejecuciones/e01/<marca>
python -m experimentos.t01_tiempo_inferencia --e01 ejecuciones/e01/<marca>
python -m experimentos.tc01_target_2019                                       # target 2019 versión 2 (no sobrescribe)
python -m experimentos.tc01_target_corregido --e01 ejecuciones/e01/<marca>    # reentrena con target v2 y compara
python scripts/comparar_secuencias.py --anterior <carpeta> --nueva <carpeta> --salida <json>
python -m experimentos.ce01_estabilidad_corte --e01 ejecuciones/e01/<marca> --tc01 ejecuciones/tc01/<marca>   # estabilidad del corte
python -m experimentos.ce02_composicion                                       # semillas y ensambles (antes de entrenar)
python -m experimentos.ce02_entrenar --tc01 ejecuciones/tc01/<marca>          # 15 semillas nuevas por objetivo
python -m experimentos.ce02_analisis --ce02 ejecuciones/ce02/<marca>          # 5/10/20, composición, reducción de BAJA+2, tiempos
python -m experimentos.e06_columnas_anomalas [--trabajo ejecuciones/e06/<marca>] # E06, 2019 (antecedente; horas; reanudable)
python -m experimentos.c02_tratamiento --hilos 8                              # C02, 2019 (reentrena 5 semillas por tratamiento; VM)
python -m experimentos.cf01_cortes --hilos 8                                  # cortes de cf01 (no sobrescribe el catálogo sin --actualizar)
```

El pipeline anterior de un solo modelo se retiró al partir la corrida en etapas (tarea 4.7):
lo que seguía valiendo (validación, perfil, candado, publicación) vive en `pipeline_competencia02/etapas/` y
`estado_mes.py`.

## Estructura

| Ruta | Qué es |
|---|---|
| `pipeline_competencia02/` | La corrida mensual: `mensual.py` (admisión y lista de etapas), `etapas/` (una función por etapa), `ejecutor.py`, `registro.py` y `registro_corrida.py` (Postgres), `agregados.py`, `reporte_html.py` (los datos del reporte de seguimiento guardado) y `tablero/` (el servidor del tablero en vivo y la página), `calidad.py` y `features.py` (variables rotas y su tratamiento), `tratamiento.py` (detector y tratamientos de E06, antecedente fuera del circuito), `respaldo.py`, `preparar_ejecucion.py`, `correr_meses.py`, `catalogo.py`. |
| `catalogo/` | Índice versionado de estrategias: modelos con sha256, corte, significado del score y los 760 predictores con su tipo. |
| `pipeline_competencia02/config.py` | Resolución de rutas desde `config.toml` / variables de entorno. |
| `scripts/` | `verificar_salida.py` (chequeo independiente de un `churn_<yyyymm>.csv`), `verificar_scores.py` (scores contra los modelos originales) `probar_reintentos.py` (fallas y reintentos) y `analizar_columnas_en_cero.py` (diagnóstico de 202006). |
| `evaluacion/` | Ganancia (premio bruto, costo, neta; `docs/GANANCIA.md`), curvas, corte por fracción con arrepentimiento mínimo, **definición única del target** (`target.py`), y particiones temporales que **bloquean por código** la lectura de etiquetas fuera de lo permitido. |
| `experimentos/` | Pruebas incrementales del `docs/PLAN_PRUEBAS.md`: `e01_binario_vs_multiclase.py`, `e02_peso_baja1.py`, `t01_tiempo_inferencia.py`, `tc01_target_2019.py`, `tc01_target_corregido.py`, `ce01_estabilidad_corte.py`, `ce02_composicion.py`, `ce02_entrenar.py`, `ce02_analisis.py`, `ca01_separar_efectos.py`, `e06_columnas_anomalas.py` (E06), `c02_tratamiento.py` (C02), `cf01_cortes.py`. Salidas completas en `ejecuciones/` (no versionado). |
| `resultados/` | Resúmenes versionados de cada experimento, sin datos por cliente (`e02_peso_baja1.json`, `i01_ensayo_202001.json`, `i02_secuencia_202001_202006.json`, `i02_columnas_en_cero_202006.json`, `i03_correccion_target_retrospectivo.json`, `tc01_target_2019_v2.json`, `tc01_target_corregido.json`, `i04_secuencia_tc01_202001_202006.json`, `i05_comparacion_secuencias_e01_tc01.json`, `ce01_estabilidad_corte.json`, `ce02_composicion.json`, `ce02_ensambles_20.json`, `i06_secuencia_ce02_202001_202006.json`, `i07_comparacion_secuencias_tc01_ce02.json`, `ca01_separacion_efectos.json`, `ca01_tiempos_catalogos_202001.json`, `ca01_verificacion_scores.json`, `ca02_corte_multiclase_10.json`, `i08_secuencia_ce02_b20m10_202001_202006.json`, `i09_comparacion_secuencias_ce02_b20m10.json`, `ca02_identidad_con_ce02.json`, `ca02_verificacion_scores.json`, `e06_deteccion.json`, `e06_simulacion_2019.json`, `i10_secuencia_reporte_202001_202006.json`; y de la rama del esqueleto: `c01_calidad_2019.json`, `c02_tratamiento.json`, `cf01_cortes.json`, `t02_tiempos_vm_202001.json`, `i08_secuencia_tc01_fabricado_202001_202006.json`, `i09_ensayo_cf01_202001_202006.json`, entre otros). Dos resúmenes distintos comparten el prefijo `i08`/`i09` (uno de cada rama): se distinguen por el nombre completo. Figuras en `docs/figuras/`. |
| `pruebas/` | Pruebas unitarias de `evaluacion/` y del pipeline mensual (`python -m unittest discover -s pruebas -t .`). |
| `entrenamiento/` | `fabrica.py` (los catálogos desde el crudo) y `legado/` (historia, target y features de 2019). |
| `referencia/01_filas_por_mes.csv` | Conteo de filas por mes de 2019 (sin datos de clientes), usado por `preparar_insumos`. |
| `docs/` | Consigna, lectura del código, operación, registro, reporte, fábrica, tiempos, pruebas, nube, plan de pruebas y antecedentes. |

## Forma de trabajo

Plan en OpenSpec (`openspec/`, `openspec list`): cada cambio se trabaja en una rama con el nombre de
quien la trabaja y el del cambio (por ejemplo `agustina/modelo-de-respaldo`, `martin/integracion-gcp`), que se sube a GitHub recién cuando hace falta ahí (una VM, las pruebas, otro integrante)
y entra a `main` con un PR al cerrarlo; las pruebas tienen que
pasar antes de cada commit y corren en cada PR. Nada de commits directos a `main`.

Las decisiones de modelo, hiperparámetros y corte se toman **sólo con datos de 201901–201912** (consigna, R1); los
meses 202001–202006 son ensayos operativos, no se usan para decidir. Cada decisión se registra con su fuente en
`docs/`. El repo es **público**: nada del dataset, ni modelos, ni credenciales, ni `config.toml`. Las reglas completas
están en `CLAUDE.md`.

## Procedencia

El código viene del trabajo de Martín en `C:\dev\DMEyF` (sin licencia de terceros
involucrada). Detalle por archivo, con sha256 del original: [docs/PROCEDENCIA.md](docs/PROCEDENCIA.md).
