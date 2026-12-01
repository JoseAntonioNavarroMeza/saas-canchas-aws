from flask import Blueprint, jsonify, request

from ..auth import current_org_id, error, login_required, roles_required
from ..bitacora import historial_espacio
from ..extensions import db
from ..models import Espacio
from ..validators import ValidationError, validar_espacio

bp = Blueprint("espacios", __name__, url_prefix="/api/espacios")


def get_espacio_de_mi_org(espacio_id):
    """Busca el espacio filtrando por la organización de la sesión (aislamiento)."""
    return db.session.execute(
        db.select(Espacio).where(Espacio.id == espacio_id, Espacio.org_id == current_org_id())
    ).scalar_one_or_none()


@bp.get("")
@login_required
def listar():
    rows = db.session.execute(
        db.select(Espacio).where(Espacio.org_id == current_org_id()).order_by(Espacio.nombre)
    ).scalars()
    return jsonify([e.to_dict() for e in rows])


@bp.post("")
@roles_required("administrador")
def crear():
    try:
        data = validar_espacio(request.get_json(silent=True))
    except ValidationError as e:
        return error(400, "Entrada inválida", detalles=e.errores)
    e = Espacio(org_id=current_org_id(), **data)
    db.session.add(e)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return error(409, "Ya existe un espacio con ese nombre")
    return jsonify(e.to_dict()), 201


@bp.get("/<int:espacio_id>")
@login_required
def detalle(espacio_id):
    e = get_espacio_de_mi_org(espacio_id)
    if not e:
        return error(404, "Espacio no encontrado")
    return jsonify(e.to_dict())


@bp.get("/<int:espacio_id>/historial")
@login_required
def historial(espacio_id):
    # 1) Verifica en PostgreSQL que el espacio sea de mi organización.
    if not get_espacio_de_mi_org(espacio_id):
        return error(404, "Espacio no encontrado")
    # 2) La PK de DynamoDB se construye con el org_id de la SESIÓN, no del cliente.
    eventos = historial_espacio(current_org_id(), espacio_id)
    return jsonify(eventos)
