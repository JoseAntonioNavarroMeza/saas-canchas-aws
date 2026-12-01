# SaaS de Reserva de Canchas en AWS

Aplicación web multi-tenant para apartar canchas. Dos organizaciones usan **la misma URL** y cada una ve solo sus datos:

| Organización | Canchas |
|---|---|
| **La Recaida** | Cancha 1 - Fut 7, Cancha 2 - Fut 7 |
| **La Chuteria** | Cancha Única - Fut 5 |

Práctica integradora "SaaS seguro y aplicación PaaS en AWS".

## Arquitectura

```
Usuario ──HTTPS──> CloudFront ──┬── /*      ──OAC──> S3 privado (frontend/)
                                └── /api/*  ──HTTPS──> EC2 (nginx → gunicorn → Flask)
                                                         ├──TLS verify-full──> RDS PostgreSQL (privado)
                                                         └──IAM role──────────> DynamoDB BitacoraReservas
```

- **Frontend** (`frontend/`): HTML/CSS/JS estático, se sube a S3 y se sirve por CloudFront con OAC.
- **Backend** (`backend/`): Flask + API REST en EC2. Sesión por cookie `HttpOnly`/`Secure`.
- **PostgreSQL (RDS)**: `organizaciones`, `usuarios`, `membresias`, `espacios`, `reservas`.
- **DynamoDB**: `BitacoraReservas` (PK `org_id`, SK `espacio_id#timestamp`), registra quién creó, modificó o canceló.
- **Elastic Beanstalk** (`beanstalk-app/`): app independiente del validador de contraseñas (Actividad B).

Recomendado: una sola distribución CloudFront con dos comportamientos (`/api/*` → origen EC2 por HTTPS, sin caché y reenviando cookies; `/*` → S3 con OAC). Así frontend y API comparten dominio y HTTPS. Si publicas la API en otro dominio, pon su URL en `frontend/js/config.js`, configura `CORS_ORIGINS` y usa `SESSION_COOKIE_SAMESITE=None`.

## Roles (RBAC)

| Operación | administrador | capturista | lector |
|---|:-:|:-:|:-:|
| Ver canchas, reservas e historial de su org | ✅ | ✅ | ✅ |
| Crear / modificar / cancelar reservas | ❌ 403 | ✅ | ❌ 403 |
| Crear canchas | ✅ | ❌ 403 | ❌ 403 |
| Gestionar miembros y roles | ✅ | ❌ 403 | ❌ 403 |
| Cualquier dato de **otra** organización | ❌ 404 | ❌ 404 | ❌ 404 |

**Convención:** un recurso de otra organización responde **404** (no se revela que existe). Una operación que el rol no permite responde **403**. Sin sesión, **401**.

La organización **nunca** viene del cliente: se obtiene de la membresía del usuario autenticado en cada petición y se aplica en cada consulta (`WHERE org_id = :org_de_la_sesion`) y al construir la clave de DynamoDB.

## API

| Método | Ruta | Rol |
|---|---|---|
| GET | `/health` | público (200 `{"status":"ok"}`) |
| POST | `/api/auth/login` · `/api/auth/logout` | público |
| GET | `/api/auth/me` | sesión |
| GET | `/api/espacios` · `/api/espacios/<id>` | todos |
| POST | `/api/espacios` | administrador |
| GET | `/api/espacios/<id>/historial` | todos (DynamoDB) |
| GET | `/api/reservas[?espacio_id=&estado=]` · `/api/reservas/<id>` | todos |
| POST · PUT · DELETE | `/api/reservas` · `/api/reservas/<id>` | capturista |
| GET · POST | `/api/miembros` | administrador |
| PATCH · DELETE | `/api/miembros/<usuario_id>` | administrador |

Las peticiones que modifican (POST/PUT/PATCH/DELETE) requieren el encabezado `X-Requested-With: fetch` (defensa CSRF).

Fechas en ISO-8601 con zona horaria (`2026-12-05T18:00:00-06:00` o `...Z`). Ejemplo:

```bash
curl -c c.txt -H 'X-Requested-With: fetch' -H 'Content-Type: application/json' \
  -d '{"email":"captura@larecaida.mx","password":"..."}' https://TU-DOMINIO/api/auth/login
curl -b c.txt -H 'X-Requested-With: fetch' -H 'Content-Type: application/json' \
  -d '{"espacio_id":1,"cliente":"Los Tigres","fecha_hora":"2026-12-05T18:00:00-06:00","fecha_hora_fin":"2026-12-05T19:00:00-06:00"}' \
  https://TU-DOMINIO/api/reservas
```

## Controles de seguridad implementados

| Control | Dónde |
|---|---|
| Aislamiento por organización | `backend/app/routes/*.py` (`get_*_de_mi_org`), `backend/app/bitacora.py` |
| RBAC | `backend/app/auth.py` (`roles_required`) |
| Validación del lado servidor (fechas pasadas, traslapes, duración, texto) | `backend/app/validators.py`, `routes/reservas.py` (`hay_traslape`) |
| Consultas parametrizadas (SQLAlchemy, sin SQL concatenado) | todo `routes/` |
| Contraseñas con hash (PBKDF2/scrypt de Werkzeug) | `models.py` |
| Límite de solicitudes (login 10/min, API 120/min) + nginx `limit_req` | `config.py`, `deploy/ec2/nginx-saas-canchas.conf` |
| Registro JSON por petición: `request_id`, método, ruta, estado, duración, usuario, org (sin cuerpos ni secretos) | `backend/app/__init__.py` |
| Cabeceras de seguridad, HSTS, CSP en el frontend, sin `innerHTML` con datos | `__init__.py`, `frontend/` |
| Cuentas SQL separadas (migrador vs ejecución sin CREATE) | `backend/sql/` |
| TLS verificado hacia RDS (`sslmode=verify-full`) | `.env.example` |
| IAM mínimo privilegio para DynamoDB (`PutItem`, `Query`) | `deploy/iam/ec2-app-role-dynamodb.json` |
| S3 privado accesible solo por CloudFront (OAC) | `deploy/iam/s3-bucket-policy-oac.json` |

## Correr en local

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python run_local.py          # http://127.0.0.1:5000  (SQLite + bitácora en memoria)
pytest                       # 16 pruebas: P01–P04, RBAC, rate limit, DynamoDB (moto)
```

Usuarios demo (contraseña local `Demo12345`; en AWS usa la que pongas en `SEED_PASSWORD`):

| Org | administrador | capturista | lector |
|---|---|---|---|
| La Recaida | admin@larecaida.mx | captura@larecaida.mx | lector@larecaida.mx |
| La Chuteria | admin@lachuteria.mx | captura@lachuteria.mx | lector@lachuteria.mx |

## Despliegue en AWS

Guía paso a paso en [`docs/despliegue.md`](docs/despliegue.md). Matriz de pruebas en [`docs/matriz-pruebas.md`](docs/matriz-pruebas.md).

## Estructura

```
backend/        Flask (app/, tests/, sql/, wsgi.py, run_local.py)
frontend/       Estáticos para S3 + CloudFront
deploy/         systemd, nginx, setup EC2, políticas IAM/S3, tabla DynamoDB
docs/           Despliegue, matriz de pruebas, ficha del proyecto
beanstalk-app/  Actividad B (validador de contraseñas en Elastic Beanstalk)
```
