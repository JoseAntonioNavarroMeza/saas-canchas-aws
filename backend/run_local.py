"""Desarrollo local: SQLite + bitácora en memoria + frontend servido en /.

  pip install -r requirements.txt
  python run_local.py         -> http://127.0.0.1:5000  (usuarios demo, contraseña Demo12345)
"""
import os

from flask import send_from_directory

os.environ.setdefault("BITACORA_BACKEND", "memory")
os.environ.setdefault("DATABASE_URL", "sqlite:///canchas-dev.db")

from app import create_app  # noqa: E402
from app.cli import seed_data  # noqa: E402
from app.extensions import db  # noqa: E402

FRONT = os.path.join(os.path.dirname(__file__), "..", "frontend")
app = create_app()


@app.get("/")
@app.get("/<path:p>")
def front(p="index.html"):
    return send_from_directory(FRONT, p)


with app.app_context():
    db.create_all()
    seed_data(os.environ.get("SEED_PASSWORD", "Demo12345"))

if __name__ == "__main__":
    app.run(debug=False, port=5000)
