-- P07 / DAC: concesión y revocación sobre una tabla de prueba.
-- Paso 1 (como app_migrator, dueño de la tabla):
CREATE TABLE IF NOT EXISTS prueba_dac (id SERIAL PRIMARY KEY, nota TEXT);
INSERT INTO prueba_dac (nota) VALUES ('registro de prueba DAC');
GRANT SELECT ON prueba_dac TO app_runtime;

-- Paso 2 (como app_runtime):  SELECT * FROM prueba_dac;        -> funciona
-- Paso 3 (como app_migrator): REVOKE SELECT ON prueba_dac FROM app_runtime;
-- Paso 4 (como app_runtime):  SELECT * FROM prueba_dac;        -> ERROR: permission denied for table prueba_dac
-- Paso 5 (como app_runtime):  CREATE TABLE intruso (id int);   -> ERROR: permission denied for schema public
-- Paso 6 TLS (como app_runtime): SELECT ssl, version, cipher FROM pg_stat_ssl WHERE pid = pg_backend_pid();
