from flask import Blueprint, current_app, g, jsonify, request

from ..auth import current_org_id, error, login_required, roles_required
from ..bitacora import registrar_evento
from ..extensions import db
from ..models import Reserva
from ..validators import ValidationError, validar_reserva
from .espacios import get_espacio_de_mi_org

bp = Blueprint("reservas", __name__, url_prefix="/api/reservas")

ESCRITURA = ("capturista",)  # matriz de roles: solo el capturista crea/modifica/cancela


def get_reserva_de_mi_org(reserva_id):
    return db.session.execute(
        db.select(Reserva).where(Reserva.id == reserva_id, Reserva.org_id == current_org_id())
    ).scalar_one_or_none()


def hay_traslape(espacio_id, ini, fin, excluir_id=None):
    q = db.select(Reserva.id).where(
        Reserva.org_id == current_org_id(),
        Reserva.espacio_id == espacio_id,
        Reserva.estado == "activa",
        Reserva.fecha_hora < fin,
        Reserva.fecha_hora_fin > ini,
    )
    if excluir_id:
        q = q.where(Reserva.id != excluir_id)
    return db.session.execute(q.limit(1)).first() is not None


def _bitacora(accion, reserva):
    try:
        registrar_evento(current_org_id(), reserva.espacio_id, accion, g.user, reserva, g.get("request_id"))
    except Exception:
        # La reserva ya quedó en PostgreSQL; se registra el fallo para diagnóstico.
        current_app.logger.exception("bitacora_fallo", extra={"evento": "bitacora_fallo"})


@bp.get("")
@login_required
def listar():
    q = db.select(Reserva).where(Reserva.org_id == current_org_id())
    espacio_id = request.args.get("espacio_id", type=int)
    if espacio_id:
        q = q.where(Reserva.espacio_id == espacio_id)
    estado = request.args.get("estado")
    if estado in ("activa", "cancelada"):
        q = q.where(Reserva.estado == estado)
    rows = db.session.execute(q.order_by(Reserva.fecha_hora).limit(500)).scalars()
    return jsonify([r.to_dict() for r in rows])


@bp.get("/<int:reserva_id>")
@login_required
def detalle(reserva_id):
    r = get_reserva_de_mi_org(reserva_id)
    if not r:
        return error(404, "Reserva no encontrada")
    return jsonify(r.to_dict())


@bp.post("")
@roles_required(*ESCRITURA)
def crear():
    try:
        data = validar_reserva(request.get_json(silent=True))
    except ValidationError as e:
        return error(400, "Entrada inválida", detalles=e.errores)
    if not get_espacio_de_mi_org(data["espacio_id"]):
        return error(404, "Espacio no encontrado")
    if hay_traslape(data["espacio_id"], data["fecha_hora"], data["fecha_hora_fin"]):
        return error(409, "El horario se traslapa con otra reserva activa")
    r = Reserva(org_id=current_org_id(), creado_por=g.user.id, **data)
    db.session.add(r)
    db.session.commit()
    _bitacora("CREADA", r)
    return jsonify(r.to_dict()), 201


@bp.put("/<int:reserva_id>")
@roles_required(*ESCRITURA)
def actualizar(reserva_id):
    r = get_reserva_de_mi_org(reserva_id)
    if not r:
        return error(404, "Reserva no encontrada")
    if r.estado != "activa":
        return error(409, "La reserva está cancelada")
    try:
        data = validar_reserva(request.get_json(silent=True), parcial=True)
    except ValidationError as e:
        return error(400, "Entrada inválida", detalles=e.errores)
    if "espacio_id" in data and not get_espacio_de_mi_org(data["espacio_id"]):
        return error(404, "Espacio no encontrado")
    nuevo = {
        "espacio_id": data.get("espacio_id", r.espacio_id),
        "fecha_hora": data.get("fecha_hora", r.fecha_hora),
        "fecha_hora_fin": data.get("fecha_hora_fin", r.fecha_hora_fin),
    }
    if hay_traslape(nuevo["espacio_id"], nuevo["fecha_hora"], nuevo["fecha_hora_fin"], excluir_id=r.id):
        return error(409, "El horario se traslapa con otra reserva activa")
    for k, v in data.items():
        setattr(r, k, v)
    db.session.commit()
    _bitacora("MODIFICADA", r)
    return jsonify(r.to_dict())


@bp.delete("/<int:reserva_id>")
@roles_required(*ESCRITURA)
def cancelar(reserva_id):
    """Baja lógica: la reserva pasa a 'cancelada' y se registra en la bitácora."""
    r = get_reserva_de_mi_org(reserva_id)
    if not r:
        return error(404, "Reserva no encontrada")
    if r.estado == "cancelada":
        return error(409, "La reserva ya estaba cancelada")
    r.estado = "cancelada"
    db.session.commit()
    _bitacora("CANCELADA", r)
    return jsonify(r.to_dict())
