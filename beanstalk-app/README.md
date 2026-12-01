# Validador de contraseñas (Actividad B, Elastic Beanstalk)

App Flask mínima para practicar despliegue, actualización y rollback en AWS Elastic Beanstalk.

| Versión | Reglas | Etiqueta visible |
|---|---|---|
| `v1.0` (tag git `beanstalk-v1.0`) | ≥ 8 caracteres, al menos 1 número | v1.0 |
| `v2.0` (tag git `beanstalk-v2.0`) | lo anterior + al menos 1 especial `!@#$%` | v2.0 |

Rutas: `/` (formulario, GET/POST) y `/health` (responde `{"status":"ok"}` con 200, sin revelar versión ni configuración).
Una contraseña vacía regresa 400 con mensaje controlado. La contraseña nunca se guarda ni se registra.

## Probar localmente
```bash
pip install -r requirements.txt
python test_app.py          # pruebas
python application.py       # http://127.0.0.1:5000
```

## Generar el .zip para Beanstalk
Los archivos deben quedar en la raíz del zip (no dentro de una carpeta):
```bash
git checkout beanstalk-v1.0
cd beanstalk-app
zip -r ../validador-v1.0.zip application.py requirements.txt Procfile .ebextensions
```
Repite con `beanstalk-v2.0` para `validador-v2.0.zip`.

## Pasos en la consola de AWS
1. Elastic Beanstalk → Create application → plataforma **Python 3.x (Amazon Linux 2023)**.
2. Application code → Upload your code → `validador-v1.0.zip`, version label `v1.0`. Crear entorno. Evidencia: URL mostrando "v1.0" y `/health`.
3. Environment → **Upload and deploy** → `validador-v2.0.zip`, label `v2.0`. Evidencia: etiqueta "v2.0" y `abcdefg1` ahora rechazada por falta de especial.
4. Application versions → selecciona `v1.0` → **Deploy** (rollback). Evidencia: vuelve a mostrar "v1.0".

El archivo `.ebextensions/01-app.config` configura `/health` como URL de health check.
