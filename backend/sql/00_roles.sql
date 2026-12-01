-- Ejecutar UNA vez como el usuario maestro de RDS (postgres) conectado a la BD `canchas`.
-- Separa cuentas: app_migrator (dueño del esquema, migraciones) y app_runtime (la app, sin CREATE).
-- Cambia las contraseñas al ejecutarlo; NO las subas al repo.
CREATE ROLE app_migrator LOGIN PASSWORD 'CAMBIAR_MIGRATOR';
CREATE ROLE app_runtime  LOGIN PASSWORD 'CAMBIAR_RUNTIME';

REVOKE ALL ON DATABASE canchas FROM PUBLIC;
GRANT CONNECT ON DATABASE canchas TO app_migrator, app_runtime;

-- Nadie más que el migrador crea objetos en public
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO app_migrator;
GRANT USAGE ON SCHEMA public TO app_runtime;
ALTER SCHEMA public OWNER TO app_migrator;
