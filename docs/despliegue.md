# Despliegue en AWS (paso a paso)

Región sugerida: `us-east-2`. Sustituye `ACCOUNT_ID`, dominios e IDs. **No subas secretos al repo.**

## 0. Antes de aprovisionar
Anota plan (Free Plan), región, créditos disponibles y recursos que vas a crear (lo pide la práctica).

## 1. Red
- VPC por defecto sirve. Crea 3 security groups:
  - `sg-ec2-app`: entrada 443 (y 80 para redirección) desde `0.0.0.0/0` o solo desde el prefix list de CloudFront (`com.amazonaws.global.cloudfront.origin-facing`); 22 **solo desde tu IP** (`x.x.x.x/32`), o mejor usa SSM Session Manager y no abras 22.
  - `sg-rds`: entrada 5432 **solo desde `sg-ec2-app`** (y opcionalmente desde tu IP para administración, P06).
  - Salida por defecto.

## 2. RDS PostgreSQL
1. Crear base de datos → PostgreSQL 18.3, plantilla *Free tier*, `db.t4g.micro`.
2. Identificador `saas-canchas-db`, usuario maestro `postgres`, contraseña fuerte (guárdala fuera del repo).
3. **Public access: No**. Security group `sg-rds`. **Encryption at rest: habilitado** (KMS por defecto).
4. Nombre de BD inicial: `canchas`.
5. Parameter group personalizado con `rds.force_ssl = 1` y asígnalo (reinicia la instancia).
6. Desde la EC2 (ya con `postgresql16`):
   ```bash
   PGSSLMODE=verify-full PGSSLROOTCERT=/opt/saas-canchas/certs/global-bundle.pem \
     psql -h saas-canchas-db.xxxx.us-east-2.rds.amazonaws.com -U postgres -d canchas -f backend/sql/00_roles.sql
   ```
   (edita las contraseñas dentro del archivo antes, o ejecútalo línea por línea con `\password`).

## 3. DynamoDB
```bash
aws dynamodb create-table --cli-input-json file://deploy/dynamodb-table.json
```
Cifrado en reposo con clave administrada por AWS (por defecto). Activa *Point-in-time recovery* para respaldos.

## 4. Rol IAM de la EC2
1. IAM → Roles → *EC2* → crea `saas-canchas-ec2-role`.
2. Política en línea con `deploy/iam/ec2-app-role-dynamodb.json` (solo `PutItem` y `Query` sobre la tabla).
3. Agrega `AmazonSSMManagedInstanceCore` si usarás Session Manager.
4. Asocia el rol a la instancia (perfil de instancia). La app usa esas credenciales temporales: **no hay access keys en el servidor.**

## 5. EC2 (backend)
1. Lanza Amazon Linux 2023, `t3.micro`/`t2.micro`, SG `sg-ec2-app`, rol `saas-canchas-ec2-role`. Asocia una Elastic IP.
2. Conéctate y ejecuta `sudo bash deploy/ec2/setup.sh` (o sigue sus pasos a mano).
3. Edita `/etc/saas-canchas/app.env` (`SECRET_KEY` aleatoria: `python3 -c "import secrets;print(secrets.token_hex(32))"`, URLs de BD, `SESSION_COOKIE_SECURE=true`).
4. Crea el esquema y los datos semilla con el **usuario migrador**:
   ```bash
   cd /opt/saas-canchas/backend
   sudo -u saasapp bash -c 'set -a; source /etc/saas-canchas/app.env; set +a;
     DATABASE_URL=$MIGRATION_DATABASE_URL /opt/saas-canchas/venv/bin/flask --app wsgi init-db'
   psql ... -U app_migrator -d canchas -f backend/sql/02_grants_runtime.sql
   sudo -u saasapp bash -c 'set -a; source /etc/saas-canchas/app.env; set +a;
     DATABASE_URL=$MIGRATION_DATABASE_URL SEED_PASSWORD="UnaClaveDemo123" /opt/saas-canchas/venv/bin/flask --app wsgi seed'
   ```
5. HTTPS en la EC2: apunta un nombre DNS (p. ej. `api.tudominio.com`, o un nombre gratuito tipo DuckDNS/nip.io) a la Elastic IP y ejecuta `sudo dnf install -y certbot python3-certbot-nginx && sudo certbot --nginx -d api.tudominio.com`. Ajusta `server_name` en `nginx-saas-canchas.conf`.
6. `sudo systemctl enable --now saas-canchas nginx` y verifica `curl https://api.tudominio.com/health`.
7. Registros: `journalctl -u saas-canchas -f` (una línea JSON por petición con `request_id`).

## 6. S3 + CloudFront (frontend)
1. Bucket `saas-canchas-frontend-ACCOUNT_ID`: **Block all public access = ON**, cifrado SSE-S3 (por defecto), sin website hosting.
2. Sube `frontend/`: `aws s3 sync frontend/ s3://saas-canchas-frontend-ACCOUNT_ID/`.
3. CloudFront → crear distribución:
   - Origen 1: el bucket S3 con **Origin access control (OAC)** nuevo. Copia la política que te propone CloudFront (equivale a `deploy/iam/s3-bucket-policy-oac.json`) en el bucket.
   - *Viewer protocol policy*: **Redirect HTTP to HTTPS**. Default root object: `index.html`.
   - Origen 2: `api.tudominio.com` (HTTPS only). Comportamiento `/api/*` → origen 2, métodos `GET, HEAD, OPTIONS, PUT, POST, PATCH, DELETE`, *Cache policy* `CachingDisabled`, *Origin request policy* `AllViewerExceptHostHeader` (reenvía cookies y encabezados).
   - Comportamiento `/health` igual que `/api/*` (opcional).
4. Con este esquema `frontend/js/config.js` se queda con `API_BASE = ""`.
5. P05: `curl -I https://dxxxx.cloudfront.net/index.html` → 200; `curl -I https://saas-canchas-frontend-ACCOUNT_ID.s3.amazonaws.com/index.html` → 403.

## 7. DNS
Sin dominio propio: usa `dxxxx.cloudfront.net` y documenta cómo sería el registro (CNAME/ALIAS en Route 53 hacia la distribución, y `A` hacia la Elastic IP para `api`). Con dominio: crea los registros y un certificado ACM en `us-east-2` para CloudFront.

## 8. Auditoría
- CloudTrail → *Event history*: muestra cambios de configuración (p. ej. `AuthorizeSecurityGroupIngress`, `ModifyDBInstance`). Úsalo para P10.
- Logs de la app en `journalctl`; opcional enviarlos a CloudWatch Logs con el agente.

## 9. Respaldo y recuperación (P11)
- RDS: snapshot manual → *Restore snapshot* a una instancia temporal `saas-canchas-restore` → compara `SELECT * FROM reservas WHERE id = N;` contra el original → elimina la temporal.
- DynamoDB: PITR → restaurar a tabla `BitacoraReservas-restore` → compara un ítem → elimina.

## 10. Cierre
Elimina: distribución CloudFront, bucket, EC2 + Elastic IP, RDS + snapshots, tabla DynamoDB, entorno Beanstalk (y su bucket `elasticbeanstalk-*`), roles IAM. Captura la factura/consumo final.
