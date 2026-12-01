-- Esquema relacional (equivalente a `flask init-db`). Ejecutar como app_migrator.
CREATE TABLE IF NOT EXISTS organizaciones (
  id SERIAL PRIMARY KEY,
  nombre VARCHAR(100) NOT NULL UNIQUE,
  slug VARCHAR(50) NOT NULL UNIQUE,
  creado_en TIMESTAMP NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS usuarios (
  id SERIAL PRIMARY KEY,
  email VARCHAR(120) NOT NULL UNIQUE,
  nombre VARCHAR(100) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  activo BOOLEAN NOT NULL DEFAULT TRUE,
  creado_en TIMESTAMP NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS membresias (
  id SERIAL PRIMARY KEY,
  usuario_id INTEGER NOT NULL UNIQUE REFERENCES usuarios(id) ON DELETE CASCADE,
  org_id INTEGER NOT NULL REFERENCES organizaciones(id) ON DELETE CASCADE,
  rol VARCHAR(20) NOT NULL CONSTRAINT ck_membresia_rol CHECK (rol IN ('administrador','capturista','lector'))
);
CREATE INDEX IF NOT EXISTS ix_membresias_org_id ON membresias(org_id);

-- Tabla 1
CREATE TABLE IF NOT EXISTS espacios (
  id SERIAL PRIMARY KEY,
  org_id INTEGER NOT NULL REFERENCES organizaciones(id) ON DELETE CASCADE,
  nombre VARCHAR(100) NOT NULL,
  capacidad INTEGER NOT NULL CONSTRAINT ck_espacio_capacidad CHECK (capacidad > 0),
  activo BOOLEAN NOT NULL DEFAULT TRUE,
  CONSTRAINT uq_espacio_org_nombre UNIQUE (org_id, nombre)
);
CREATE INDEX IF NOT EXISTS ix_espacios_org_id ON espacios(org_id);

-- Tabla 2 (relacionada con espacios)
CREATE TABLE IF NOT EXISTS reservas (
  id SERIAL PRIMARY KEY,
  org_id INTEGER NOT NULL REFERENCES organizaciones(id) ON DELETE CASCADE,
  espacio_id INTEGER NOT NULL REFERENCES espacios(id) ON DELETE CASCADE,
  fecha_hora TIMESTAMP NOT NULL,
  fecha_hora_fin TIMESTAMP NOT NULL,
  cliente VARCHAR(100) NOT NULL,
  estado VARCHAR(20) NOT NULL DEFAULT 'activa',
  creado_por INTEGER NOT NULL REFERENCES usuarios(id),
  creado_en TIMESTAMP NOT NULL DEFAULT now(),
  actualizado_en TIMESTAMP NOT NULL DEFAULT now(),
  CONSTRAINT ck_reserva_rango CHECK (fecha_hora_fin > fecha_hora),
  CONSTRAINT ck_reserva_estado CHECK (estado IN ('activa','cancelada'))
);
CREATE INDEX IF NOT EXISTS ix_reservas_org_id ON reservas(org_id);
CREATE INDEX IF NOT EXISTS ix_reservas_espacio_id ON reservas(espacio_id);
