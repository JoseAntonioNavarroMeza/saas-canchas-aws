# Informe técnico — SaaS de Reserva de Canchas y validador PaaS en AWS

Práctica integradora "Implementación de un SaaS seguro y una aplicación PaaS en AWS".

| Dato | Valor |
|---|---|
| Aplicación A (SaaS) | Reserva de canchas multi-tenant, Flask + PostgreSQL (RDS) + DynamoDB |
| Organizaciones | **La Recaida** (Cancha 1 y Cancha 2, Fut 7) · **La Chuteria** (Cancha Única, Fut 5) |
| Aplicación B (PaaS) | Validador de contraseñas en AWS Elastic Beanstalk (v1.0 → v2.0 → v1.0) |
| Región | `us-east-2` |
| Plan | AWS Free Plan — anotar créditos disponibles antes de aprovisionar: `____` |
| Repositorio | https://github.com/JoseAntonioNavarroMeza/saas-canchas-aws |

Documentos relacionados: [ficha del proyecto](ficha-proyecto.md), [guía de despliegue](despliegue.md), [fichas de investigación](fichas-investigacion.md), [matriz de pruebas P01–P11](matriz-pruebas.md).

---

## 1. Diagrama de arquitectura

```mermaid
flowchart LR
    U[Usuario<br/>navegador] -->|HTTPS| DNS[DNS<br/>dxxxx.cloudfront.net<br/>o CNAME/ALIAS Route 53]
    DNS --> CF[Amazon CloudFront<br/>Redirect HTTP→HTTPS]

    subgraph AWS["AWS · us-east-2"]
        CF -->|"/*  · firma SigV4 (OAC)"| S3[(S3 privado<br/>saas-canchas-frontend<br/>Block Public Access · SSE-S3)]
        CF -->|"/api/*  · HTTPS, sin caché"| EIP[Elastic IP<br/>api.dominio]

        subgraph VPC["VPC"]
            subgraph SGAPP["sg-ec2-app: 443/80 · 22 solo IP admin"]
                EIP --> NGX[EC2 Amazon Linux 2023<br/>nginx TLS + limit_req]
                NGX -->|127.0.0.1:8000| GU[gunicorn + Flask<br/>usuario saasapp]
            end
            subgraph SGRDS["sg-rds: 5432 solo desde sg-ec2-app"]
                RDS[(RDS PostgreSQL 18.3<br/>privado · cifrado KMS<br/>rds.force_ssl=1)]
            end
            GU -->|"TLS verify-full<br/>cuenta app_runtime"| RDS
        end

        GU -->|"rol IAM de instancia<br/>PutItem + Query"| DDB[(DynamoDB<br/>BitacoraReservas<br/>PK org#id · SSE · PITR)]
        CT[CloudTrail<br/>historial de eventos] -.audita.-> VPC
    end

    subgraph EB["Elastic Beanstalk (Actividad B, independiente)"]
        EBENV[Entorno instancia única<br/>Python 3 AL2023<br/>nginx → gunicorn<br/>/health]
    end
    U -->|HTTP restringido a IP / HTTPS| EBENV
```

Versión en texto (por si el visor no muestra Mermaid):

```
Usuario ──HTTPS──> CloudFront ──┬── /*      ──OAC (SigV4)──> S3 privado (frontend/)
                                └── /api/*  ──HTTPS──> Elastic IP ─> EC2 [nginx TLS → gunicorn → Flask]
                                                                        ├─TLS verify-full──> RDS PostgreSQL (privado, sg-rds)
                                                                        └─rol IAM──────────> DynamoDB BitacoraReservas
CloudTrail ── registra cambios de configuración (SG, RDS, IAM, CloudFront…)
Elastic Beanstalk ── validador de contraseñas (EC2 + SG + S3 de versiones creados por EB)
```

**Flujo principal.** El navegador carga `index.html`, CSS y JS desde CloudFront (origen S3 vía OAC). El JS llama a `/api/*` en el mismo dominio; CloudFront reenvía al origen EC2 por HTTPS con cookies. Flask autentica la sesión, obtiene la organización desde la membresía del usuario, valida la entrada, guarda en PostgreSQL y registra el evento en DynamoDB con una clave que arma el servidor (`org#<id>`).

---

## 2. Inventario de recursos AWS

Llenar la columna "Identificador real" al aprovisionar. Todos los recursos llevan la etiqueta `proyecto=saas-canchas` para localizarlos al cierre.

| # | Servicio | Recurso | Nombre / identificador sugerido | Identificador real | Configuración clave |
|---|---|---|---|---|---|
| 1 | VPC | VPC por defecto + subredes | `default` | | Sin cambios |
| 2 | EC2 | Security group de la app | `sg-ec2-app` | | 443 y 80 desde Internet (o prefix list de CloudFront); 22 solo desde `IP_ADMIN/32` o cerrado con SSM |
| 3 | EC2 | Security group de BD | `sg-rds` | | 5432 solo desde `sg-ec2-app` (+ IP admin opcional para P06) |
| 4 | EC2 | Instancia backend | `saas-canchas-api` (t3.micro, AL2023) | | Rol `saas-canchas-ec2-role`, IMDSv2, volumen EBS cifrado |
| 5 | EC2 | Elastic IP | `eip-saas-canchas` | | Asociada a la instancia; destino del registro `api` |
| 6 | IAM | Rol de instancia | `saas-canchas-ec2-role` | | Política en línea `deploy/iam/ec2-app-role-dynamodb.json` (+ `AmazonSSMManagedInstanceCore` opcional) |
| 7 | RDS | Instancia PostgreSQL 18.3 | `saas-canchas-db` (db.t4g.micro) | | Public access **No**, cifrado KMS, BD `canchas`, respaldos automáticos 1–7 días |
| 8 | RDS | Parameter group | `saas-canchas-pg16` | | `rds.force_ssl = 1` |
| 9 | RDS | Snapshot manual | `saas-canchas-snap-p11` | | Privado (no compartido) |
| 10 | DynamoDB | Tabla | `BitacoraReservas` | | PK `org_id` (S), SK `sk` (S), on-demand, SSE, PITR activado |
| 11 | S3 | Bucket frontend | `saas-canchas-frontend-ACCOUNT_ID` | | Block Public Access ON, SSE-S3, política solo para la distribución (OAC) |
| 12 | S3 | Bucket de respaldos (si se usa) | `saas-canchas-backup-ACCOUNT_ID` | | Separado del frontend, Block Public Access ON, sin política para CloudFront |
| 13 | CloudFront | Distribución | `dxxxxxxxx.cloudfront.net` | | OAC hacia S3; `/api/*` → origen EC2 HTTPS, CachingDisabled; Redirect HTTP→HTTPS |
| 14 | CloudFront | Origin Access Control | `oac-saas-canchas` | | Firma SigV4 "Always" |
| 15 | DNS | Registros | `app.dominio` (CNAME/ALIAS → CloudFront), `api.dominio` (A → Elastic IP) | | Sin dominio: se usan los nombres de AWS y se documenta el registro |
| 16 | ACM / Let's Encrypt | Certificados | CloudFront: certificado por defecto o ACM `us-east-2`; EC2: Let's Encrypt | | TLS 1.2+ |
| 17 | CloudTrail | Event history | (activo por defecto, 90 días) | | Evidencia P10 |
| 18 | Elastic Beanstalk | Aplicación + entorno | `validador-pwd` / `validador-pwd-env` | | Instancia única, Python 3 AL2023, health check `/health` |
| 19 | Elastic Beanstalk (auto) | EC2, SG, Elastic IP, bucket `elasticbeanstalk-us-east-2-ACCOUNT_ID`, CloudWatch alarms, stack CloudFormation | creados por EB | | Se eliminan al terminar el entorno (el bucket se borra a mano) |

---

## 3. Decisiones de seguridad

| Área | Decisión | Por qué | Dónde está |
|---|---|---|---|
| Transporte cliente | CloudFront con *Redirect HTTP to HTTPS*; la API en EC2 también con TLS (Let's Encrypt), HSTS cuando la petición es segura | La práctica exige HTTPS en frontend **y** API, incluso si van por rutas distintas | `despliegue.md` §5–6, `nginx-saas-canchas.conf`, `backend/app/__init__.py` |
| Origen estático | S3 privado con Block Public Access + OAC; la política del bucket solo permite `s3:GetObject` al principal `cloudfront.amazonaws.com` con `AWS:SourceArn` de **esta** distribución | Nadie puede leer el bucket anónimamente ni desde otra distribución | `deploy/iam/s3-bucket-policy-oac.json` |
| Cifrado en reposo | S3 SSE-S3, RDS con KMS, DynamoDB SSE (clave de AWS), EBS cifrado | Protege datos si se accede al medio físico o a un snapshot | `despliegue.md`, `deploy/dynamodb-table.json` |
| Red | RDS sin acceso público; `sg-rds` solo acepta 5432 desde `sg-ec2-app`. SSH solo desde la IP del administrador (o cerrado usando Session Manager) | Reduce la superficie de ataque; la BD no es alcanzable desde Internet | `despliegue.md` §1 |
| Transporte a BD | `sslmode=verify-full` con el bundle de CA de RDS + `rds.force_ssl=1` | Evita intercepción y suplantación del servidor de BD; el servidor rechaza conexiones sin TLS | `.env.example`, `despliegue.md` §2 |
| Cuentas de BD | `app_migrator` (dueño del esquema) vs `app_runtime` (solo DML, sin `CREATE`, sin `DELETE` en reservas) | Mínimo privilegio: si la app se compromete, no puede alterar el esquema | `backend/sql/00_roles.sql`, `02_grants_runtime.sql` |
| IAM | Rol de instancia con solo `dynamodb:PutItem` y `dynamodb:Query` sobre `BitacoraReservas`; sin access keys en el servidor | Credenciales temporales rotadas por AWS; `DeleteItem`, `Scan`, etc. quedan denegados | `deploy/iam/ec2-app-role-dynamodb.json` |
| Multi-tenant | La organización **nunca** viene del cliente: se lee de la membresía del usuario autenticado y se aplica en cada `WHERE org_id = …` y en la PK de DynamoDB | Evita IDOR y lectura cruzada entre organizaciones | `backend/app/auth.py`, `routes/*.py` (`get_*_de_mi_org`), `bitacora.py` |
| Autenticación | Sesión por cookie `HttpOnly`, `Secure`, `SameSite=Lax`, 8 h; contraseñas con hash de Werkzeug (scrypt/PBKDF2) | Cookie inaccesible a JS y solo por HTTPS | `config.py`, `models.py` |
| CSRF | Peticiones que modifican exigen `X-Requested-With: fetch` | Un formulario de otro sitio no puede enviar ese encabezado sin pasar CORS | `backend/app/__init__.py` |
| Validación | Servidor valida tipos, longitud, caracteres, fechas futuras, duración 30–240 min, traslapes, campos desconocidos; cuerpo máx. 16 KB | Las reglas no dependen del navegador | `backend/app/validators.py`, `routes/reservas.py` |
| Errores | JSON controlado `{"error", "detalles", "request_id"}`; 401/403/404/409/429/500 sin trazas ni versiones | No filtra información interna | `auth.error`, manejadores en `__init__.py` |
| Límite de solicitudes | Flask-Limiter: login 10/min, API 120/min por IP; nginx `limit_req` 10 r/s burst 20 | Frena fuerza bruta y abuso | `config.py`, `nginx-saas-canchas.conf` |
| Registro | Una línea JSON por petición: `request_id`, método, ruta (sin query), estado, duración, usuario, org, IP. Nunca cuerpos, contraseñas ni cookies | Trazabilidad sin exponer secretos (P10) | `backend/app/__init__.py` |
| Servicio Linux | Usuario `saasapp` sin shell ni sudo; systemd con `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp`; gunicorn solo en `127.0.0.1` | Si el proceso se compromete, no puede escalar ni escribir fuera de su carpeta | `deploy/ec2/saas-canchas.service`, `setup.sh` |
| Secretos | Variables en `/etc/saas-canchas/app.env` (640, root:saasapp); nada en el repo | Configuración reproducible sin secretos | `.env.example`, `.gitignore` |
| Frontend | CSP, sin `innerHTML` con datos del usuario | Mitiga XSS | `frontend/` |
| Elastic Beanstalk | `/health` no revela versión ni configuración; la contraseña de prueba no se guarda ni se registra; entorno restringido a la IP del evaluador o con HTTPS | Ver §6 | `beanstalk-app/` |

**Limitación conocida.** Detrás de CloudFront + nginx, `ProxyFix(x_for=1)` toma la última IP de `X-Forwarded-For`, que es la del nodo de CloudFront y no la del cliente. El límite por IP de Flask queda agregado por nodo de borde. Para producción se ajustaría `x_for=2` (confiando en CloudFront) o se usaría AWS WAF con reglas de tasa en la distribución.

---

## 4. Matriz de roles

La organización se obtiene en el servidor de la membresía del usuario autenticado. Convención de respuestas: **401** sin sesión, **403** rol sin permiso, **404** recurso de otra organización (no se revela que existe).

| Operación (API) | Administrador | Capturista | Lector |
|---|:-:|:-:|:-:|
| Ver canchas de su org (`GET /api/espacios`) | ✅ | ✅ | ✅ |
| Ver reservas de su org (`GET /api/reservas[/<id>]`) | ✅ | ✅ | ✅ |
| Ver historial de una cancha (DynamoDB, `GET /api/espacios/<id>/historial`) | ✅ | ✅ | ✅ |
| Crear reserva (`POST /api/reservas`) | ❌ 403 | ✅ | ❌ 403 |
| Modificar reserva (`PUT /api/reservas/<id>`) | ❌ 403 | ✅ | ❌ 403 |
| Cancelar reserva (baja lógica, `DELETE /api/reservas/<id>`) | ❌ 403 | ✅ | ❌ 403 |
| Crear cancha (`POST /api/espacios`) | ✅ | ❌ 403 | ❌ 403 |
| Listar / agregar miembros (`GET`, `POST /api/miembros`) | ✅ | ❌ 403 | ❌ 403 |
| Cambiar rol / dar de baja miembro (`PATCH`, `DELETE /api/miembros/<id>`) | ✅ | ❌ 403 | ❌ 403 |
| Cualquier recurso de **otra** organización | ❌ 404 | ❌ 404 | ❌ 404 |

Usuarios de prueba:

| Org | Administrador | Capturista | Lector |
|---|---|---|---|
| La Recaida | admin@larecaida.mx | captura@larecaida.mx | lector@larecaida.mx |
| La Chuteria | admin@lachuteria.mx | captura@lachuteria.mx | lector@lachuteria.mx |

Los permisos se aplican en tres capas independientes (ver ficha C4 en [fichas-investigacion.md](fichas-investigacion.md)):

| Capa | Quién es la identidad | Qué limita |
|---|---|---|
| Aplicación (RBAC + alcance de org) | Usuario de la app y su membresía | Qué operaciones y de qué organización |
| PostgreSQL (DAC con GRANT) | `app_runtime` | Qué tablas y verbos SQL (sin DDL, sin DELETE en reservas) |
| AWS IAM | Rol `saas-canchas-ec2-role` | Qué acciones de DynamoDB (solo PutItem y Query en una tabla) |

---

## 5. Respaldo y procedimiento de recuperación

### 5.1 Qué se respalda

| Dato | Mecanismo | Retención | Privacidad |
|---|---|---|---|
| PostgreSQL (organizaciones, usuarios, membresías, canchas, reservas) | Respaldos automáticos de RDS (PITR) + snapshot manual antes de la demo | 1–7 días automáticos; manual hasta borrarlo | Snapshot cifrado con la misma clave KMS, **no compartido** ni público |
| DynamoDB `BitacoraReservas` | Point-in-time recovery (PITR) | 35 días | Restaura a tabla nueva en la misma cuenta, cifrada |
| Frontend estático | El repo Git es la fuente; opcional versionado del bucket | — | Bucket privado |
| Configuración | Repo (sin secretos) + `app.env` fuera del repo | — | `app.env` con permisos 640 |
| Exportación opcional | `pg_dump` o *Export to S3* de DynamoDB al bucket **separado** `saas-canchas-backup-*` | — | Bucket distinto al de CloudFront, sin política para CloudFront |

### 5.2 Recuperación de una muestra (P11)

**PostgreSQL**

1. Anotar el registro de muestra en la instancia original:
   ```sql
   SELECT id, org_id, espacio_id, cliente, fecha_hora, fecha_hora_fin, estado, creado_por
   FROM reservas WHERE id = <N>;
   ```
2. RDS → Snapshots → `saas-canchas-snap-p11` → **Restore snapshot** → identificador `saas-canchas-restore`, misma VPC, `sg-rds`, **Public access No**, mismo parameter group (`rds.force_ssl=1`).
   (Alternativa: *Restore to point in time* desde los respaldos automáticos.)
3. Desde la EC2, conectar con TLS al endpoint temporal y repetir la consulta del paso 1.
4. Comparar campo por campo. Opcional: `diff <(psql … original) <(psql … restore)`.
5. Medir y anotar el tiempo de restauración (inicio → instancia *Available*).
6. **Eliminar** `saas-canchas-restore` sin snapshot final.

**DynamoDB**

1. Anotar un ítem original:
   ```bash
   aws dynamodb get-item --table-name BitacoraReservas \
     --key '{"org_id":{"S":"org#1"},"sk":{"S":"<sk>"}}'
   ```
2. DynamoDB → `BitacoraReservas` → Backups → **Restore to point-in-time** → tabla `BitacoraReservas-restore`.
3. Repetir el `get-item` contra `BitacoraReservas-restore` y comparar.
4. Eliminar `BitacoraReservas-restore`.

**Objetivos de laboratorio** (no son compromiso de producción): RPO ≤ 5 min (PITR), RTO = tiempo medido en el paso 5 (típicamente 10–20 min para RDS micro).

---

## 6. Comparación EC2 (SaaS) vs Elastic Beanstalk (validador)

| Tarea | EC2 — lo configuré a mano | Elastic Beanstalk — lo hizo el servicio |
|---|---|---|
| Aprovisionar cómputo | Lancé la instancia, elegí AMI (AL2023), tipo, subred, Elastic IP | Creó la instancia, el grupo de Auto Scaling (1 instancia) y la Elastic IP a partir de la plataforma "Python 3 AL2023" |
| Red | Creé `sg-ec2-app` y sus reglas (443/80, SSH a mi IP) | Creó un security group propio con 80 abierto |
| Identidad | Creé el rol IAM y su política mínima | Usó/creó `aws-elasticbeanstalk-ec2-role` y el rol de servicio |
| Sistema operativo y runtime | `dnf install python3.12 nginx postgresql16`, venv, `pip install` | La plataforma ya trae Python, nginx y gunicorn; instala `requirements.txt` sola |
| Usuario de ejecución | Creé `saasapp` sin shell ni sudo | Ejecuta la app como `webapp` (no root) |
| Servicio | Escribí la unidad systemd con *hardening* | Arranca el proceso según el `Procfile` |
| Proxy inverso y TLS | Configuré nginx, `limit_req`, certificado con certbot | nginx preconfigurado (`ProxyServer: nginx` en `.ebextensions`); HTTPS requiere configuración adicional |
| Publicación | `git pull` + reinicio de systemd | Subo un `.zip` como *application version* y EB lo despliega |
| Versionado y rollback | Manual (checkout de una etiqueta y reinicio) | Historial de versiones en S3; rollback = *Deploy* de `v1.0` desde la consola |
| Salud | Revisé `/health` con `curl` | Health check en `/health` (`.ebextensions/01-app.config`), estado Ok/Warning/Severe en la consola |
| Registros | `journalctl -u saas-canchas` | *Request logs* (últimas 100 líneas / completos) desde la consola |
| Monitoreo | Ninguno por defecto | Métricas y alarmas de CloudWatch básicas |
| Infraestructura como código | Pasos de `despliegue.md` y `setup.sh` | Un stack de CloudFormation generado por EB |
| Eliminación | Borrar cada recurso por separado | *Terminate environment* borra el stack; el bucket `elasticbeanstalk-*` se borra a mano |

**Conclusión.** En EC2 controlo y respondo por cada capa (SO, parches, servicio, proxy, TLS, permisos). Beanstalk elimina ese trabajo y añade versionado y rollback de un clic, a cambio de menos control fino y de recursos creados automáticamente que hay que identificar y retirar al cierre.

### 6.1 Medición de recuperación de v1 (P09)

| Paso | Hora inicio | Hora fin (entorno Ok + `/health` 200 + etiqueta v1.0) | Duración |
|---|---|---|---|
| Despliegue inicial v1.0 | | | |
| Publicación v2.0 | | | |
| Restauración v1.0 | | | **___ s** |

Comando para medirlo desde la terminal mientras se hace el *Deploy* de v1.0:

```bash
URL=http://validador-pwd-env.eba-xxxx.us-east-2.elasticbeanstalk.com
t0=$(date +%s); until curl -s $URL/ | grep -q 'v1.0'; do sleep 2; done; echo "recuperación: $(( $(date +%s) - t0 )) s"
```

---

## 7. Garantía de servicio: indicador de disponibilidad

Indicador de laboratorio: porcentaje de respuestas 200 de `/health` en 60 comprobaciones de 1 s.

```bash
ok=0; for i in $(seq 1 60); do
  c=$(curl -s -o /dev/null -w '%{http_code}' https://TU-DOMINIO/health); [ "$c" = 200 ] && ok=$((ok+1)); sleep 1
done; echo "disponibilidad: $((ok*100/60))%"
```

| Medición | SaaS (CloudFront → EC2) | Validador (Beanstalk) |
|---|---|---|
| Disponibilidad en 60 s | ___ % | ___ % |
| Durante la restauración de v1 | — | ___ % |

**Diferencia con un compromiso de producción.** Esta medición es una muestra de un minuto desde un solo punto. Un SLA de producción (por ejemplo 99.9 % mensual ≈ 43 min de caída al mes) se mide de forma continua, desde varias regiones, con definición formal de "caído", ventanas de mantenimiento excluidas, penalizaciones contractuales y una arquitectura que lo soporte (varias zonas de disponibilidad, balanceador, RDS Multi-AZ). Una sola instancia EC2 o un entorno de instancia única no puede comprometer ese nivel.

---

## 8. Cierre y consumo

Al terminar la revisión eliminar, en este orden, y capturar evidencia:

1. Entorno Elastic Beanstalk (*Terminate*) y bucket `elasticbeanstalk-us-east-2-ACCOUNT_ID`.
2. Distribución CloudFront (deshabilitar → eliminar) y OAC.
3. Buckets S3 (vaciar → eliminar).
4. EC2 y **liberar** la Elastic IP.
5. RDS (sin snapshot final), snapshots manuales y parameter group.
6. Tabla DynamoDB (y tablas `-restore` si quedaron).
7. Roles y políticas IAM del proyecto; security groups.
8. Captura de *Billing → Bills* / *Free Tier usage* al final.
