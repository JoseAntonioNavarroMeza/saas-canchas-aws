from flask import Blueprint, g, jsonify, request

from ..auth import current_org_id, error, roles_required
from ..extensions import db
from ..models import Membresia, Usuario
from ..validators import ValidationError, validar_miembro

bp = Blueprint("miembros", __name__, url_prefix="/api/miembros")


def _dict(m):
    return {"usuario_id": m.usuario.id, "email": m.usuario.email, "nombre": m.usuario.nombre,
            "rol": m.rol, "activo": m.usuario.activo}


def _membresia_de_mi_org(usuario_id):
    return db.session.execute(
        db.select(Membresia).where(Membresia.usuario_id == usuario_id, Membresia.org_id == current_org_id())
    ).scalar_one_or_none()


@bp.get("")
@roles_required("administrador")
def listar():
    rows = db.session.execute(
        db.select(Membresia).where(Membresia.org_id == current_org_id()).order_by(Membresia.rol)
    ).scalars()
    return jsonify([_dict(m) for m in rows])


@bp.post("")
@roles_required("administrador")
def crear():
    try:
        data = validar_miembro(request.get_json(silent=True))
    except ValidationError as e:
        return error(400, "Entrada inválida", detalles=e.errores)
    if db.session.execute(db.select(Usuario.id).filter_by(email=data["email"])).first():
        return error(409, "El email ya está registrado")
    u = Usuario(email=data["email"], nombre=data["nombre"])
    u.set_password(data["password"])
    db.session.add(u)
    db.session.flush()
    m = Membresia(usuario_id=u.id, org_id=current_org_id(), rol=data["rol"])
    db.session.add(m)
    db.session.commit()
    return jsonify(_dict(m)), 201


@bp.patch("/<int:usuario_id>")
@roles_required("administrador")
def cambiar_rol(usuario_id):
    m = _membresia_de_mi_org(usuario_id)
    if not m:
        return error(404, "Miembro no encontrado")
    try:
        data = validar_miembro(request.get_json(silent=True), parcial=True)
    except ValidationError as e:
        return error(400, "Entrada inválida", detalles=e.errores)
    if m.usuario_id == g.user.id and data.get("rol") != "administrador":
        return error(409, "No puedes quitarte tu propio rol de administrador")
    m.rol = data["rol"]
    db.session.commit()
    return jsonify(_dict(m))


@bp.delete("/<int:usuario_id>")
@roles_required("administrador")
def desactivar(usuario_id):
    m = _membresia_de_mi_org(usuario_id)
    if not m:
        return error(404, "Miembro no encontrado")
    if m.usuario_id == g.user.id:
        return error(409, "No puedes desactivarte a ti mismo")
    m.usuario.activo = False
    db.session.commit()
    return jsonify(_dict(m))
