"""Comandos de administración:
  flask --app wsgi init-db   -> crea el esquema (usa MIGRATION_DATABASE_URL si existe)
  flask --app wsgi seed      -> crea las 2 organizaciones, canchas y usuarios demo
"""
import os

import click
from sqlalchemy import create_engine

from .extensions import db
from .models import Espacio, Membresia, Organizacion, Usuario

SEED = {
    "la-recaida": {
        "nombre": "La Recaida",
        "canchas": [("Cancha 1 - Fut 7", 14), ("Cancha 2 - Fut 7", 14)],
        "usuarios": [
            ("admin@larecaida.mx", "Admin La Recaida", "administrador"),
            ("captura@larecaida.mx", "Capturista La Recaida", "capturista"),
            ("lector@larecaida.mx", "Lector La Recaida", "lector"),
        ],
    },
    "la-chuteria": {
        "nombre": "La Chuteria",
        "canchas": [("Cancha Única - Fut 5", 10)],
        "usuarios": [
            ("admin@lachuteria.mx", "Admin La Chuteria", "administrador"),
            ("captura@lachuteria.mx", "Capturista La Chuteria", "capturista"),
            ("lector@lachuteria.mx", "Lector La Chuteria", "lector"),
        ],
    },
}


def seed_data(password):
    for slug, org in SEED.items():
        o = db.session.execute(db.select(Organizacion).filter_by(slug=slug)).scalar_one_or_none()
        if not o:
            o = Organizacion(nombre=org["nombre"], slug=slug)
            db.session.add(o)
            db.session.flush()
        for nombre, cap in org["canchas"]:
            if not db.session.execute(db.select(Espacio).filter_by(org_id=o.id, nombre=nombre)).scalar_one_or_none():
                db.session.add(Espacio(org_id=o.id, nombre=nombre, capacidad=cap))
        for email, nombre, rol in org["usuarios"]:
            if db.session.execute(db.select(Usuario).filter_by(email=email)).scalar_one_or_none():
                continue
            u = Usuario(email=email, nombre=nombre)
            u.set_password(password)
            db.session.add(u)
            db.session.flush()
            db.session.add(Membresia(usuario_id=u.id, org_id=o.id, rol=rol))
    db.session.commit()


def register_cli(app):
    @app.cli.command("init-db")
    def init_db():
        """Crea las tablas con el usuario de migraciones (dueño del esquema)."""
        url = app.config.get("MIGRATION_DATABASE_URL")
        engine = create_engine(url) if url else db.engine
        db.metadata.create_all(engine)
        click.echo("Esquema creado.")

    @app.cli.command("seed")
    @click.option("--password", envvar="SEED_PASSWORD", help="Contraseña para los usuarios demo (o SEED_PASSWORD).")
    def seed(password):
        """Crea La Recaida (2 canchas) y La Chuteria (1 cancha) con un usuario por rol."""
        if not password:
            raise click.UsageError("Define SEED_PASSWORD o --password (no se guarda en el repo).")
        seed_data(password)
        click.echo("Datos semilla listos.")
        for org in SEED.values():
            for email, _n, rol in org["usuarios"]:
                click.echo(f"  {org['nombre']:<12} {rol:<14} {email}")
