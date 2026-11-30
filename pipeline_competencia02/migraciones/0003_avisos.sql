-- Avisos para el tablero en vivo (diseño, decisión 11): cada fila que se escribe en corrida, etapa o evento emite un
-- NOTIFY en el canal `registro`, dentro de la misma transacción (si se deshace, el aviso no sale). El aviso lleva solo
-- el esquema, la tabla y el identificador (Postgres limita su tamaño): el tablero lee la fila.

CREATE FUNCTION avisar_registro() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_notify('registro', json_build_object('esquema', TG_TABLE_SCHEMA, 'tabla', TG_TABLE_NAME,
                                                    'id', NEW.id, 'corrida_id',
                                                    CASE WHEN TG_TABLE_NAME = 'corrida' THEN NEW.id
                                                         ELSE (to_jsonb(NEW) ->> 'corrida_id')::bigint END)::text);
    RETURN NEW;
END $$;

CREATE TRIGGER corrida_avisa AFTER INSERT OR UPDATE ON corrida FOR EACH ROW EXECUTE FUNCTION avisar_registro();
CREATE TRIGGER etapa_avisa AFTER INSERT OR UPDATE ON etapa FOR EACH ROW EXECUTE FUNCTION avisar_registro();
CREATE TRIGGER evento_avisa AFTER INSERT ON evento FOR EACH ROW EXECUTE FUNCTION avisar_registro();
