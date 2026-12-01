"""Modelo relacional (PostgreSQL en RDS).

Todas las tablas de negocio llevan org_id: el servidor SIEMPRE filtra por la
organización de la sesión, nunca por un org_id enviado por el cliente.
"""
from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

ROLES = ("administrador", "capturista", "lector")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Organizacion(db.Model):
    __tablename__ = "organizaciones"
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False, unique=True)
    slug = db.Column(db.String(50), nullable=False, unique=True)
    creado_en = db.Column(db.DateTime, nullable=False, default=utcnow)


class Usuario(db.Model):
    __tablename__ = "usuarios"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False, unique=True)
    nombre = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    activo = db.Column(db.Boolean, nullable=False, default=True)
    creado_en = db.Column(db.DateTime, nullable=False, default=utcnow)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)


class Membresia(db.Model):
    """Relaciona usuario <-> organización con un rol (RBAC)."""

    __tablename__ = "membresias"
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False, unique=True)
    org_id = db.Column(db.Integer, db.ForeignKey("organizaciones.id", ondelete="CASCADE"), nullable=False, index=True)
    rol = db.Column(db.String(20), nullable=False)

    usuario = db.relationship("Usuario", backref=db.backref("membresia", uselist=False))
    organizacion = db.relationship("Organizacion")

    __table_args__ = (db.CheckConstraint("rol IN ('administrador','capturista','lector')", name="ck_membresia_rol"),)


class Espacio(db.Model):
    """Tabla 1: espacios (canchas) de cada organización."""

    __tablename__ = "espacios"
    id = db.Column(db.Integer, primary_key=True)
    org_id = db.Column(db.Integer, db.ForeignKey("organizaciones.id", ondelete="CASCADE"), nullable=False, index=True)
    nombre = db.Column(db.String(100), nullable=False)
    capacidad = db.Column(db.Integer, nullable=False)
    activo = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        db.UniqueConstraint("org_id", "nombre", name="uq_espacio_org_nombre"),
        db.CheckConstraint("capacidad > 0", name="ck_espacio_capacidad"),
    )

    def to_dict(self):
        return {"id": self.id, "nombre": self.nombre, "capacidad": self.capacidad, "activo": self.activo}


class Reserva(db.Model):
    """Tabla 2: reservas, relacionada con espacios (FK compuesta implícita vía org_id)."""

    __tablename__ = "reservas"
    id = db.Column(db.Integer, primary_key=True)
    org_id = db.Column(db.Integer, db.ForeignKey("organizaciones.id", ondelete="CASCADE"), nullable=False, index=True)
    espacio_id = db.Column(db.Integer, db.ForeignKey("espacios.id", ondelete="CASCADE"), nullable=False, index=True)
    fecha_hora = db.Column(db.DateTime, nullable=False)  # inicio (UTC)
    fecha_hora_fin = db.Column(db.DateTime, nullable=False)  # fin (UTC)
    cliente = db.Column(db.String(100), nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="activa")
    creado_por = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)
    creado_en = db.Column(db.DateTime, nullable=False, default=utcnow)
    actualizado_en = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    espacio = db.relationship("Espacio")

    __table_args__ = (
        db.CheckConstraint("fecha_hora_fin > fecha_hora", name="ck_reserva_rango"),
        db.CheckConstraint("estado IN ('activa','cancelada')", name="ck_reserva_estado"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "espacio_id": self.espacio_id,
            "espacio": self.espacio.nombre if self.espacio else None,
            "fecha_hora": _iso(self.fecha_hora),
            "fecha_hora_fin": _iso(self.fecha_hora_fin),
            "cliente": self.cliente,
            "estado": self.estado,
            "creado_por": self.creado_por,
        }


def _iso(dt):
    return dt.replace(microsecond=0).isoformat() + "Z" if dt else None
