import json
import logging
import sys
import time
import uuid

from flask import Flask, g, jsonify, request
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from .auth import error, load_current_user
from .bitacora import init_bitacora
from .config import Config
from .extensions import db, limiter

MUTATING = {"POST", "PUT", "PATCH", "DELETE"}


class JsonFormatter(logging.Formatter):
    """Una línea JSON por evento. Nunca registra cuerpos, contraseñas ni cookies."""

    CAMPOS = ("request_id", "method", "path", "status", "duration_ms", "user_id", "org_id", "ip", "evento")

    def format(self, record):
        data = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname, "msg": record.getMessage()}
        for k in self.CAMPOS:
            if hasattr(record, k):
                data[k] = getattr(record, k)
        if record.exc_info:
            data["exc"] = self.formatException(record.exc_info).splitlines()[-1]
        return json.dumps(data, ensure_ascii=False)


def _setup_logging(app):
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    app.logger.handlers = [handler]
    app.logger.setLevel(logging.INFO)
    app.logger.propagate = False


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)
    # Confía en 1 proxy (nginx) para X-Forwarded-For / X-Forwarded-Proto.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    _setup_logging(app)
    db.init_app(app)
    limiter.init_app(app)
    init_bitacora(app)
    if app.config["CORS_ORIGINS"]:
        CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}}, supports_credentials=True,
             allow_headers=["Content-Type", "X-Requested-With", "X-Request-ID"], expose_headers=["X-Request-ID"])

    @app.before_request
    def _antes():
        g.t0 = time.perf_counter()
        rid = request.headers.get("X-Request-ID", "")
        g.request_id = rid if (0 < len(rid) <= 64 and rid.replace("-", "").isalnum()) else uuid.uuid4().hex
        load_current_user()
        # Defensa CSRF: las peticiones que modifican exigen un encabezado personalizado,
        # que un formulario de otro sitio no puede enviar sin pasar por CORS.
        if request.method in MUTATING and request.path.startswith("/api/"):
            if request.headers.get("X-Requested-With") != "fetch":
                return error(400, "Falta encabezado X-Requested-With: fetch")

    @app.after_request
    def _despues(resp):
        resp.headers["X-Request-ID"] = g.get("request_id", "")
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        if request.is_secure:
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        user = g.get("user")
        app.logger.info(
            "request",
            extra={
                "request_id": g.get("request_id"),
                "method": request.method,
                "path": request.path,  # sin query string: evita filtrar datos
                "status": resp.status_code,
                "duration_ms": round((time.perf_counter() - g.get("t0", time.perf_counter())) * 1000, 1),
                "user_id": user.id if user else None,
                "org_id": g.membresia.org_id if user else None,
                "ip": request.remote_addr,
            },
        )
        return resp

    @app.get("/health")
    @limiter.exempt
    def health():
        # No revela versión, BD ni configuración.
        return jsonify({"status": "ok"}), 200

    from .routes import auth_routes, espacios, miembros, reservas

    for m in (auth_routes, espacios, reservas, miembros):
        app.register_blueprint(m.bp)

    @app.errorhandler(404)
    def _404(_e):
        return error(404, "No encontrado")

    @app.errorhandler(405)
    def _405(_e):
        return error(405, "Método no permitido")

    @app.errorhandler(413)
    def _413(_e):
        return error(413, "Petición demasiado grande")

    @app.errorhandler(429)
    def _429(_e):
        return error(429, "Demasiadas solicitudes, intenta más tarde")

    @app.errorhandler(500)
    def _500(_e):
        return error(500, "Error interno")

    from .cli import register_cli

    register_cli(app)
    return app
