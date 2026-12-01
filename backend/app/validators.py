"""Validación del lado servidor. Toda entrada se valida aquí antes de tocar la BD."""
import re
from datetime import datetime, timedelta, timezone

from flask import current_app


class ValidationError(Exception):
    def __init__(self, errores):
        super().__init__("Entrada inválida")
        self.errores = errores


EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,100}\.[A-Za-z]{2,}$")
TEXTO_RE = re.compile(r"^[\wÁÉÍÓÚÜÑáéíóúüñ .,'\-]+$")


def parse_datetime_utc(valor, campo):
    if not isinstance(valor, str) or not valor.strip():
        raise ValidationError({campo: "Requerido en formato ISO-8601"})
    s = valor.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        raise ValidationError({campo: "Formato de fecha inválido (ISO-8601)"})
    if dt.tzinfo is None:
        raise ValidationError({campo: "Incluye zona horaria (ej. 2026-12-05T18:00:00-06:00 o ...Z)"})
    return dt.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)


def validar_reserva(data, parcial=False):
    if not isinstance(data, dict):
        raise ValidationError({"body": "Se esperaba un objeto JSON"})
    errores, limpio = {}, {}
    cfg = current_app.config
    ahora = datetime.now(timezone.utc).replace(tzinfo=None)

    if not parcial or "espacio_id" in data:
        esp = data.get("espacio_id")
        if not isinstance(esp, int) or isinstance(esp, bool) or esp <= 0:
            errores["espacio_id"] = "Debe ser un entero positivo"
        else:
            limpio["espacio_id"] = esp

    if not parcial or "cliente" in data:
        cli = data.get("cliente")
        if not isinstance(cli, str) or not (2 <= len(cli.strip()) <= 100) or not TEXTO_RE.match(cli.strip()):
            errores["cliente"] = "Texto de 2 a 100 caracteres (letras, números, espacios, . , ' -)"
        else:
            limpio["cliente"] = cli.strip()

    if not parcial or "fecha_hora" in data or "fecha_hora_fin" in data:
        for campo in ("fecha_hora", "fecha_hora_fin"):
            try:
                limpio[campo] = parse_datetime_utc(data.get(campo), campo)
            except ValidationError as e:
                errores.update(e.errores)
        if "fecha_hora" in limpio and "fecha_hora_fin" in limpio:
            ini, fin = limpio["fecha_hora"], limpio["fecha_hora_fin"]
            if ini <= ahora:
                errores["fecha_hora"] = "No se permiten fechas pasadas"
            elif ini > ahora + timedelta(days=cfg["RESERVA_MAX_DIAS_ADELANTE"]):
                errores["fecha_hora"] = f"Máximo {cfg['RESERVA_MAX_DIAS_ADELANTE']} días de anticipación"
            dur = (fin - ini).total_seconds() / 60
            if fin <= ini:
                errores["fecha_hora_fin"] = "Debe ser posterior al inicio"
            elif not (cfg["RESERVA_MIN_MINUTOS"] <= dur <= cfg["RESERVA_MAX_MINUTOS"]):
                errores["fecha_hora_fin"] = (
                    f"Duración entre {cfg['RESERVA_MIN_MINUTOS']} y {cfg['RESERVA_MAX_MINUTOS']} minutos"
                )

    desconocidos = set(data) - {"espacio_id", "cliente", "fecha_hora", "fecha_hora_fin"}
    if desconocidos:
        errores["campos_no_permitidos"] = sorted(desconocidos)

    if errores:
        raise ValidationError(errores)
    return limpio


def validar_miembro(data, parcial=False):
    from .models import ROLES

    if not isinstance(data, dict):
        raise ValidationError({"body": "Se esperaba un objeto JSON"})
    errores, limpio = {}, {}
    if not parcial:
        email = data.get("email")
        if not isinstance(email, str) or not EMAIL_RE.match(email.strip()):
            errores["email"] = "Email inválido"
        else:
            limpio["email"] = email.strip().lower()
        nombre = data.get("nombre")
        if not isinstance(nombre, str) or not (2 <= len(nombre.strip()) <= 100) or not TEXTO_RE.match(nombre.strip()):
            errores["nombre"] = "Nombre de 2 a 100 caracteres"
        else:
            limpio["nombre"] = nombre.strip()
        pwd = data.get("password")
        if not isinstance(pwd, str) or len(pwd) < 10 or not re.search(r"\d", pwd) or not re.search(r"[A-Za-z]", pwd):
            errores["password"] = "Mínimo 10 caracteres con letras y números"
        else:
            limpio["password"] = pwd
    if not parcial or "rol" in data:
        rol = data.get("rol")
        if rol not in ROLES:
            errores["rol"] = f"Debe ser uno de {list(ROLES)}"
        else:
            limpio["rol"] = rol
    if errores:
        raise ValidationError(errores)
    return limpio


def validar_espacio(data):
    if not isinstance(data, dict):
        raise ValidationError({"body": "Se esperaba un objeto JSON"})
    errores, limpio = {}, {}
    nombre = data.get("nombre")
    if not isinstance(nombre, str) or not (2 <= len(nombre.strip()) <= 100) or not TEXTO_RE.match(nombre.strip()):
        errores["nombre"] = "Nombre de 2 a 100 caracteres"
    else:
        limpio["nombre"] = nombre.strip()
    cap = data.get("capacidad")
    if not isinstance(cap, int) or isinstance(cap, bool) or not (1 <= cap <= 100):
        errores["capacidad"] = "Entero entre 1 y 100"
    else:
        limpio["capacidad"] = cap
    if errores:
        raise ValidationError(errores)
    return limpio
