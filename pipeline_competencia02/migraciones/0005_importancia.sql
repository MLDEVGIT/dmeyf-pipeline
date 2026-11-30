-- Variables más importantes de cada estrategia, una vez por catálogo (vista Modelos del tablero). La clave es la huella
-- del catálogo (dim_mes.catalogo_sha256): dos carpetas con el mismo catálogo comparten filas, y un mes procesado con
-- otro catálogo trae las suyas. `ganancia_lgbm` es la importancia de LightGBM por gain (cuánto bajó la pérdida en los
-- cortes que usan la variable), promediada entre las semillas del ensamble; `proporcion` = esa cifra / la suma de
-- todas las variables. Solo las 20 primeras.
CREATE TABLE h_importancia (
    catalogo_sha256  text NOT NULL,
    catalogo         text,
    estrategia       text NOT NULL,
    puesto           integer NOT NULL,
    variable         text NOT NULL,
    ganancia_lgbm    double precision NOT NULL,
    proporcion       double precision NOT NULL,
    semillas         integer NOT NULL,
    PRIMARY KEY (catalogo_sha256, estrategia, puesto)
);
