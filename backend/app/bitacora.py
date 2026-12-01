"""Bitácora de reservas en DynamoDB.

Tabla: BitacoraReservas
  PK (partition key) = org_id        -> "org#<id>"
  SK (sort key)      = espacio_id#timestamp -> "<espacio_id>#<ISO-8601 UTC>"

Consulta que resuelve: "historial de eventos de un espacio dentro de MI organización",
  Query(org_id = :org AND begins_with(sk, "<espacio_id>#"))

La clave SIEMPRE se arma en el servidor con la organización de la sesión.
El rol IAM de la app solo necesita dynamodb:PutItem y dynamodb:Query sobre esta tabla.
"""
import threading
from datetime import datetime, timezone

from flask import current_app


def org_pk(org_id: int) -> str:
    return f"org#{int(org_id)}"


def make_sk(espacio_id: int, ts: datetime | None = None) -> str:
    ts = ts or datetime.now(timezone.utc)
    return f"{int(espacio_id)}#{ts.strftime('%Y-%m-%dT%H:%M:%S.%fZ')}"


class MemoryBitacora:
    """Backend en memoria para desarrollo local y pruebas (mismo contrato que DynamoDB)."""

    def __init__(self):
        self._items = []
        self._lock = threading.Lock()

    def put(self, item):
        with self._lock:
            self._items.append(dict(item))

    def query(self, pk, sk_prefix, limit=50):
        with self._lock:
            rows = [i for i in self._items if i["org_id"] == pk and i["sk"].startswith(sk_prefix)]
        return sorted(rows, key=lambda r: r["sk"], reverse=True)[:limit]


class DynamoBitacora:
    def __init__(self, table_name, region):
        import boto3

        self._table = boto3.resource("dynamodb", region_name=region).Table(table_name)

    def put(self, item):
        self._table.put_item(Item=item)

    def query(self, pk, sk_prefix, limit=50):
        from boto3.dynamodb.conditions import Key

        resp = self._table.query(
            KeyConditionExpression=Key("org_id").eq(pk) & Key("sk").begins_with(sk_prefix),
            ScanIndexForward=False,
            Limit=limit,
        )
        return resp.get("Items", [])


def init_bitacora(app):
    if app.config["BITACORA_BACKEND"] == "dynamodb":
        app.extensions["bitacora"] = DynamoBitacora(app.config["DYNAMODB_TABLE"], app.config["AWS_REGION"])
    else:
        app.extensions["bitacora"] = MemoryBitacora()


def _backend():
    return current_app.extensions["bitacora"]


def registrar_evento(org_id, espacio_id, accion, usuario, reserva, request_id=None):
    """accion: CREADA | MODIFICADA | CANCELADA"""
    item = {
        "org_id": org_pk(org_id),
        "sk": make_sk(espacio_id),
        "accion": accion,
        "reserva_id": int(reserva.id),
        "espacio_id": int(espacio_id),
        "usuario_id": int(usuario.id),
        "usuario_email": usuario.email,
        "cliente": reserva.cliente,
        "fecha_hora": reserva.fecha_hora.isoformat() + "Z",
        "fecha_hora_fin": reserva.fecha_hora_fin.isoformat() + "Z",
    }
    if request_id:
        item["request_id"] = request_id
    _backend().put(item)
    return item


def historial_espacio(org_id, espacio_id, limit=50):
    return _backend().query(org_pk(org_id), f"{int(espacio_id)}#", limit=limit)
