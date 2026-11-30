-- Tablas de lectura (diseño, decisión 6): lo que lee el tablero y el reporte. Se regeneran desde el registro y los
-- archivos publicados: la etapa agregados_y_reporte recalcula las filas del mes M y del mes M−2 (cuando madura su
-- clase) con INSERT … ON CONFLICT DO UPDATE sobre claves naturales; `reconstruir` las vacía y las rehace completas.

CREATE TABLE dim_mes (
    mes          integer PRIMARY KEY,
    clientes     integer NOT NULL,
    corrida_id   bigint REFERENCES corrida (id),
    degradado    boolean NOT NULL DEFAULT false,
    actualizado  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE dim_estrategia (
    estrategia   text PRIMARY KEY,
    rol          text NOT NULL,
    objetivo     text NOT NULL,
    score        text NOT NULL,
    semillas     integer NOT NULL,
    corte        double precision NOT NULL,
    fuente_corte text
);

CREATE TABLE dim_variable (
    variable     text PRIMARY KEY
);

CREATE TABLE dim_etapa (
    etapa        text PRIMARY KEY,
    orden        integer NOT NULL
);

-- Una fila por estrategia y mes: lo que se sabe al puntuar (envíos, distribución) y, cuando madura la clase (dos
-- meses después), las métricas realizadas. Foto acumulativa: nace `pendiente` y pasa a `realizado`.
CREATE TABLE h_estrategia_mes (
    mes                     integer NOT NULL,
    estrategia              text NOT NULL,
    envios                  integer NOT NULL,
    fraccion                double precision NOT NULL,
    probabilidad_minima     double precision,
    p50                     double precision,
    p99                     double precision,
    media                   double precision,
    saturados               integer,
    estado_clase            text NOT NULL CHECK (estado_clase IN ('pendiente', 'realizado')),
    ganancia                double precision,
    auc_baja2               double precision,
    baja2_enviados          integer,
    baja1_enviados          integer,
    precision_corte         double precision,
    captura_baja2           double precision,
    lift                    double precision,
    ganancia_maxima         double precision,
    envios_ganancia_maxima  integer,
    tasa_baja2              double precision,
    actualizado             timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (mes, estrategia)
);

-- Curva de ganancia realizada por cantidad de envíos (cuando madura la clase).
CREATE TABLE h_curva_ganancia (
    mes          integer NOT NULL,
    estrategia   text NOT NULL,
    envios       integer NOT NULL,
    ganancia     double precision NOT NULL,
    PRIMARY KEY (mes, estrategia, envios)
);

CREATE TABLE h_calidad (
    mes             integer NOT NULL,
    variable        text NOT NULL,
    prop_ceros      double precision,
    prop_faltantes  double precision,
    psi             double precision,
    decision        text NOT NULL,
    PRIMARY KEY (mes, variable)
);

CREATE TABLE h_etapa_corrida (
    corrida_id       bigint NOT NULL REFERENCES corrida (id),
    etapa            text NOT NULL,
    mes              integer,
    estado           text NOT NULL,
    duracion_s       double precision,
    filas            bigint,
    pico_memoria_mb  integer,
    PRIMARY KEY (corrida_id, etapa)
);

-- Coincidencia entre las dos estrategias del mes (pares de estrategias × mes).
CREATE TABLE h_coincidencia (
    mes                   integer NOT NULL,
    par                   text NOT NULL,
    interseccion          integer,
    jaccard               double precision,
    correlacion_rangos    double precision,
    PRIMARY KEY (mes, par)
);

CREATE TABLE h_incidente (
    mes        integer NOT NULL,
    regla      text NOT NULL,
    nivel      text NOT NULL,
    cantidad   integer NOT NULL,
    PRIMARY KEY (mes, regla)
);
