-- El catálogo con que se puntuó cada mes (vista Modelos del tablero: un cambio de catálogo se ve mes a mes).
ALTER TABLE dim_mes ADD COLUMN catalogo text;
ALTER TABLE dim_mes ADD COLUMN catalogo_sha256 text;
