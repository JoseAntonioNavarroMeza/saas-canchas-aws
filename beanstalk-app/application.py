"""Validador de contraseñas - Actividad B (PaaS en AWS Elastic Beanstalk).

Elastic Beanstalk (plataforma Python) busca por defecto un objeto WSGI
llamado `application` en el archivo `application.py`.
"""
import re

from flask import Flask, render_template_string, request

APP_VERSION = "v2.0"

# Reglas activas en esta versión: (descripción, función de validación)
RULES = [
    ("Al menos 8 caracteres", lambda p: len(p) >= 8),
    ("Al menos 1 número", lambda p: re.search(r"\d", p) is not None),
    ("Al menos 1 carácter especial (!@#$%)", lambda p: re.search(r"[!@#$%]", p) is not None),
]

MAX_LEN = 128  # evita entradas enormes

application = Flask(__name__)
application.config["MAX_CONTENT_LENGTH"] = 16 * 1024  # 16 KB por petición

PAGE = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Validador de contraseñas {{ version }}</title>
  <style>
    :root { --ok:#1a7f37; --bad:#c62828; --fg:#1f2328; --muted:#59636e; --bg:#f6f8fa; }
    * { box-sizing: border-box; }
    body { margin:0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
           background: var(--bg); color: var(--fg); }
    main { max-width: 480px; margin: 48px auto; padding: 0 16px; }
    .card { background:#fff; border:1px solid #d0d7de; border-radius:12px; padding:24px; }
    h1 { font-size:1.4rem; margin:0 0 4px; }
    .version { display:inline-block; font-size:.85rem; font-weight:600; padding:2px 10px;
               border-radius:999px; background:#0969da; color:#fff; }
    p.sub { color: var(--muted); margin: 8px 0 20px; }
    label { font-weight:600; display:block; margin-bottom:6px; }
    input[type=password] { width:100%; padding:10px 12px; font-size:1rem;
           border:1px solid #d0d7de; border-radius:8px; }
    button { margin-top:12px; width:100%; padding:10px; font-size:1rem; border:0;
             border-radius:8px; background:#1f883d; color:#fff; cursor:pointer; }
    .msg { margin-top:18px; padding:12px; border-radius:8px; font-weight:600; }
    .msg.ok { background:#dafbe1; color: var(--ok); }
    .msg.bad { background:#ffebe9; color: var(--bad); }
    ul { padding-left: 0; list-style: none; margin: 12px 0 0; }
    li { padding: 4px 0; }
    li.ok::before { content:"✔ "; color: var(--ok); }
    li.bad::before { content:"✘ "; color: var(--bad); }
    footer { text-align:center; color: var(--muted); font-size:.8rem; margin-top:16px; }
  </style>
</head>
<body>
<main>
  <div class="card">
    <h1>Validador de contraseñas</h1>
    <span class="version" id="app-version">{{ version }}</span>
    <p class="sub">Escribe una contraseña para revisar si cumple las reglas.</p>

    <form method="post" action="/" autocomplete="off">
      <label for="password">Contraseña</label>
      <input type="password" id="password" name="password" maxlength="{{ max_len }}">
      <button type="submit">Validar</button>
    </form>

    {% if error %}
      <div class="msg bad">{{ error }}</div>
    {% elif results is not none %}
      <div class="msg {{ 'ok' if valid else 'bad' }}">
        {{ 'Contraseña válida' if valid else 'Contraseña no válida' }}
      </div>
      <ul>
        {% for desc, ok in results %}
          <li class="{{ 'ok' if ok else 'bad' }}">{{ desc }}</li>
        {% endfor %}
      </ul>
    {% else %}
      <ul>
        {% for desc, _ in rules %}<li>• {{ desc }}</li>{% endfor %}
      </ul>
    {% endif %}
  </div>
  <footer>Versión de la aplicación: {{ version }}</footer>
</main>
</body>
</html>"""


def validate(password):
    """Regresa (es_valida, [(regla, cumple), ...])."""
    results = [(desc, bool(check(password))) for desc, check in RULES]
    return all(ok for _, ok in results), results


def render(error=None, results=None, valid=False, status=200):
    html = render_template_string(
        PAGE, version=APP_VERSION, rules=RULES, max_len=MAX_LEN,
        error=error, results=results, valid=valid,
    )
    return html, status


@application.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return render()

    password = request.form.get("password", "")
    if not password or not password.strip():
        return render(error="Error: la contraseña no puede estar vacía.", status=400)
    if len(password) > MAX_LEN:
        return render(error=f"Error: máximo {MAX_LEN} caracteres.", status=400)

    valid, results = validate(password)
    # Nunca se guarda ni se registra la contraseña.
    return render(results=results, valid=valid)


@application.route("/health")
def health():
    # Solo confirma que el servicio vive; no expone versión, rutas ni configuración.
    return {"status": "ok"}, 200


@application.errorhandler(404)
def not_found(_e):
    return render(error="Error: ruta no encontrada.", status=404)


@application.errorhandler(405)
def not_allowed(_e):
    return render(error="Error: método no permitido.", status=405)


@application.errorhandler(413)
def too_large(_e):
    return render(error="Error: la petición es demasiado grande.", status=413)


@application.errorhandler(500)
def server_error(_e):
    return render(error="Error interno. Intenta de nuevo.", status=500)


@application.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers.pop("Server", None)
    return resp


if __name__ == "__main__":
    # Solo para pruebas locales: python application.py
    application.run(host="127.0.0.1", port=5000, debug=False)
