"""Autenticación por sesión + autorización RBAC con alcance de organización."""
from functools import wraps

from flask import g, jsonify, session

from .extensions import db
from .models import Membresia, Usuario


def error(status, mensaje, **extra):
    body = {"error": mensaje, **extra}
    req_id = getattr(g, "request_id", None)
    if req_id:
        body["request_id"] = req_id
    return jsonify(body), status


def load_current_user():
    """Carga usuario y membresía desde la BD a partir del id en la sesión.

    La organización y el rol NO se guardan en la cookie: se consultan en cada
    petición para que un cambio de rol o una baja surtan efecto de inmediato.
    """
    g.user = None
    g.membresia = None
    uid = session.get("uid")
    if not uid:
        return
    user = db.session.get(Usuario, uid)
    if not user or not user.activo or not user.membresia:
        session.clear()
        return
    g.user = user
    g.membresia = user.membresia


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if g.get("user") is None:
            return error(401, "Sesión requerida")
        return fn(*a, **kw)

    return wrapper


def roles_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if g.get("user") is None:
                return error(401, "Sesión requerida")
            if g.membresia.rol not in roles:
                return error(403, "Tu rol no permite esta operación", rol=g.membresia.rol)
            return fn(*a, **kw)

        return wrapper

    return deco


def current_org_id() -> int:
    return g.membresia.org_id
