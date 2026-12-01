-- Ejecutar como app_migrator DESPUÉS de crear las tablas.
-- app_runtime solo opera datos (DML); no puede crear ni borrar tablas.
GRANT SELECT, INSERT, UPDATE ON organizaciones, usuarios, membresias, espacios, reservas TO app_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_runtime;
-- Sin DELETE en reservas: las cancelaciones son lógicas (estado = 'cancelada').
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO app_runtime;
