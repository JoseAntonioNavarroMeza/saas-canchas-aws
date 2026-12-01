"""Pruebas automáticas que cubren la parte de aplicación de P01–P04 y RBAC."""
from datetime import datetime, timedelta, timezone


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def manana(h=18, dur=60):
    base = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=h, minute=0, second=0, microsecond=0)
    return iso(base), iso(base + timedelta(minutes=dur))


def espacios_de(api):
    return api.get("/api/espacios").get_json()


def crear_reserva_a(api_factory):
    cap = api_factory()
    cap.login("captura@larecaida.mx")
    esp = espacios_de(cap)[0]
    ini, fin = manana()
    r = cap.post("/api/reservas", {"espacio_id": esp["id"], "cliente": "Equipo Los Tigres", "fecha_hora": ini, "fecha_hora_fin": fin})
    assert r.status_code == 201, r.get_json()
    return cap, esp, r.get_json()


def test_health(api_factory):
    r = api_factory().get("/health")
    assert r.status_code == 200 and r.get_json() == {"status": "ok"}


def test_seed_canchas_por_org(api_factory):
    a = api_factory(); a.login("lector@larecaida.mx")
    b = api_factory(); b.login("lector@lachuteria.mx")
    assert len(espacios_de(a)) == 2
    assert len(espacios_de(b)) == 1


def test_p01_capturista_crea_y_bitacora(api_factory):
    cap, esp, res = crear_reserva_a(api_factory)
    hist = cap.get(f"/api/espacios/{esp['id']}/historial").get_json()
    assert hist[0]["accion"] == "CREADA"
    assert hist[0]["reserva_id"] == res["id"]
    assert hist[0]["org_id"].startswith("org#")
    assert hist[0]["sk"].startswith(f"{esp['id']}#")


def test_p02_lector_consulta_pero_no_modifica(api_factory):
    _cap, _esp, res = crear_reserva_a(api_factory)
    lec = api_factory(); lec.login("lector@larecaida.mx")
    assert lec.get(f"/api/reservas/{res['id']}").status_code == 200
    r = lec.put(f"/api/reservas/{res['id']}", {"cliente": "Hackeado"})
    assert r.status_code == 403
    assert lec.delete(f"/api/reservas/{res['id']}").status_code == 403
    assert lec.get(f"/api/reservas/{res['id']}").get_json()["cliente"] == "Equipo Los Tigres"


def test_p03_org_b_no_ve_ni_modifica_a(api_factory):
    _cap, esp, res = crear_reserva_a(api_factory)
    for email in ("captura@lachuteria.mx", "admin@lachuteria.mx", "lector@lachuteria.mx"):
        b = api_factory(); b.login(email)
        assert b.get(f"/api/reservas/{res['id']}").status_code == 404
        assert b.get(f"/api/espacios/{esp['id']}/historial").status_code == 404
        assert all(r["id"] != res["id"] for r in b.get("/api/reservas").get_json())
    bcap = api_factory(); bcap.login("captura@lachuteria.mx")
    assert bcap.put(f"/api/reservas/{res['id']}", {"cliente": "Robo"}).status_code == 404
    assert bcap.delete(f"/api/reservas/{res['id']}").status_code == 404
    # Tampoco puede reservar una cancha de A
    ini, fin = manana(20)
    r = bcap.post("/api/reservas", {"espacio_id": esp["id"], "cliente": "Intruso", "fecha_hora": ini, "fecha_hora_fin": fin})
    assert r.status_code == 404


def test_p04_sin_sesion(api_factory):
    anon = api_factory()
    for url in ("/api/reservas", "/api/espacios", "/api/auth/me", "/api/miembros"):
        assert anon.get(url).status_code == 401
    assert anon.post("/api/reservas", {}).status_code == 401


def test_p04_entrada_invalida_no_se_guarda(api_factory):
    cap = api_factory(); cap.login("captura@larecaida.mx")
    esp = espacios_de(cap)[0]
    pasado = iso(datetime.now(timezone.utc) - timedelta(days=1))
    casos = [
        {"espacio_id": esp["id"], "cliente": "X Team", "fecha_hora": pasado, "fecha_hora_fin": manana()[1]},
        {"espacio_id": esp["id"], "cliente": "", "fecha_hora": manana()[0], "fecha_hora_fin": manana()[1]},
        {"espacio_id": "1 OR 1=1", "cliente": "A", "fecha_hora": "mañana", "fecha_hora_fin": "x"},
        {"espacio_id": esp["id"], "cliente": "Robert'); DROP TABLE reservas;--", "fecha_hora": manana()[0], "fecha_hora_fin": manana()[1]},
        {"espacio_id": esp["id"], "cliente": "Largo", "fecha_hora": manana(10, 0)[0], "fecha_hora_fin": manana(10, 600)[1]},
    ]
    for body in casos:
        r = cap.post("/api/reservas", body)
        assert r.status_code == 400, (body, r.get_json())
        assert "detalles" in r.get_json()
    assert cap.get("/api/reservas").get_json() == []


def test_p04_traslape(api_factory):
    cap, esp, _res = crear_reserva_a(api_factory)
    ini = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=18, minute=30, second=0, microsecond=0)
    r = cap.post("/api/reservas", {"espacio_id": esp["id"], "cliente": "Otro equipo", "fecha_hora": iso(ini), "fecha_hora_fin": iso(ini + timedelta(hours=1))})
    assert r.status_code == 409
    assert len(cap.get("/api/reservas").get_json()) == 1


def test_cancelar_libera_horario(api_factory):
    cap, esp, res = crear_reserva_a(api_factory)
    assert cap.delete(f"/api/reservas/{res['id']}").get_json()["estado"] == "cancelada"
    ini, fin = manana()
    r = cap.post("/api/reservas", {"espacio_id": esp["id"], "cliente": "Nuevo", "fecha_hora": ini, "fecha_hora_fin": fin})
    assert r.status_code == 201
    acciones = [e["accion"] for e in cap.get(f"/api/espacios/{esp['id']}/historial").get_json()]
    assert acciones.count("CANCELADA") == 1 and acciones.count("CREADA") == 2


def test_rbac_admin_miembros(api_factory):
    adm = api_factory(); adm.login("admin@larecaida.mx")
    miembros = adm.get("/api/miembros").get_json()
    assert {m["rol"] for m in miembros} == {"administrador", "capturista", "lector"}
    r = adm.post("/api/miembros", {"email": "nuevo@larecaida.mx", "nombre": "Nuevo", "password": "Segura12345", "rol": "lector"})
    assert r.status_code == 201
    uid = r.get_json()["usuario_id"]
    assert adm.patch(f"/api/miembros/{uid}", {"rol": "capturista"}).get_json()["rol"] == "capturista"
    # admin de A no puede tocar miembros de B
    badm = api_factory(); badm.login("admin@lachuteria.mx")
    bmiembros = badm.get("/api/miembros").get_json()
    assert all(m["email"].endswith("@lachuteria.mx") for m in bmiembros)
    assert badm.patch(f"/api/miembros/{uid}", {"rol": "administrador"}).status_code == 404
    # capturista y lector no gestionan miembros
    for email in ("captura@larecaida.mx", "lector@larecaida.mx"):
        x = api_factory(); x.login(email)
        assert x.get("/api/miembros").status_code == 403


def test_admin_no_captura_reservas(api_factory):
    adm = api_factory(); adm.login("admin@larecaida.mx")
    ini, fin = manana()
    r = adm.post("/api/reservas", {"espacio_id": espacios_de(adm)[0]["id"], "cliente": "X", "fecha_hora": ini, "fecha_hora_fin": fin})
    assert r.status_code == 403


def test_csrf_header_requerido(api_factory):
    c = api_factory().c
    r = c.post("/api/auth/login", json={"email": "lector@larecaida.mx", "password": "Demo12345"})
    assert r.status_code == 400


def test_login_incorrecto(api_factory):
    r = api_factory().post("/api/auth/login", {"email": "lector@larecaida.mx", "password": "mal"})
    assert r.status_code == 401


def test_request_id_header(api_factory):
    r = api_factory().get("/health")
    assert len(r.headers["X-Request-ID"]) >= 16


def test_rate_limit_login():
    from app import create_app
    from app.config import TestConfig
    from app.extensions import db

    class C(TestConfig):
        RATELIMIT_LOGIN = "3 per minute"

    app = create_app(C)
    with app.app_context():
        db.create_all()
        c = app.test_client()
        codes = [c.post("/api/auth/login", json={"email": "x@y.mx", "password": "a"},
                        headers={"X-Requested-With": "fetch"}).status_code for _ in range(5)]
        db.drop_all()
    assert codes == [401, 401, 401, 429, 429]
