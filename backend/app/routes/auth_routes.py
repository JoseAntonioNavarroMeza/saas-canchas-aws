from flask import Blueprint, current_app, g, jsonify, request, session

from ..auth import error, login_required
from ..extensions import db, limiter
from ..models import Usuario

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _login_limit():
    return current_app.config["RATELIMIT_LOGIN"]


@bp.post("/login")
@limiter.limit(_login_limit)
def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    pwd = data.get("password")
    if not isinstance(email, str) or not isinstance(pwd, str) or not email or not pwd:
        return error(400, "Email y contraseña requeridos")
    user = db.session.execute(db.select(Usuario).filter_by(email=email.strip().lower())).scalar_one_or_none()
    # Mismo mensaje para usuario inexistente o contraseña incorrecta (no revela cuentas).
    if not user or not user.activo or not user.check_password(pwd) or not user.membresia:
        current_app.logger.info("login_fallido", extra={"evento": "login_fallido"})
        return error(401, "Credenciales inválidas")
    session.clear()
    session.permanent = True
    session["uid"] = user.id
    g.user, g.membresia = user, user.membresia
    return jsonify(_perfil(user))


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@bp.get("/me")
@login_required
def me():
    return jsonify(_perfil(g.user))


def _perfil(user):
    m = user.membresia
    return {
        "id": user.id,
        "email": user.email,
        "nombre": user.nombre,
        "rol": m.rol,
        "organizacion": {"id": m.organizacion.id, "nombre": m.organizacion.nombre, "slug": m.organizacion.slug},
    }
