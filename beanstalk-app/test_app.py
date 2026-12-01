"""Pruebas rápidas: python -m pytest -q  (o python test_app.py)"""
from application import APP_VERSION, application

c = application.test_client()


def post(pw):
    return c.post("/", data={"password": pw})


def test_version_visible():
    r = c.get("/")
    assert r.status_code == 200 and APP_VERSION.encode() in r.data


def test_vacio_error_controlado():
    for pw in ["", "   "]:
        r = post(pw)
        assert r.status_code == 400 and "vacía".encode() in r.data


def test_corta_invalida():
    assert "no válida".encode() in post("abc1").data


def test_sin_numero_invalida():
    assert "no válida".encode() in post("abcdefghij").data


def test_valida_segun_version():
    body = post("abcdefg1!" if APP_VERSION == "v2.0" else "abcdefg1").data
    assert "Contraseña válida".encode() in body


def test_v2_exige_especial():
    if APP_VERSION == "v2.0":
        assert "no válida".encode() in post("abcdefg1").data


def test_health_sin_config():
    r = c.get("/health")
    assert r.status_code == 200 and r.get_json() == {"status": "ok"}
    assert b"v1" not in r.data and b"v2" not in r.data


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
