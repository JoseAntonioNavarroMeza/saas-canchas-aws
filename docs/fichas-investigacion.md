# Fichas de investigación de seguridad

Cada ficha sigue el formato que pide la práctica: **concepto, fuente, riesgo, control elegido y evidencia**. La evidencia enlaza con la [matriz P01–P11](matriz-pruebas.md) y con el código del repositorio.

Índice

- **3.1 Garantía de servicios web**: [A1 API REST](#a1-api-rest) · [A2 SOAP](#a2-soap-y-contrato-wsdl) · [A3 Webhooks](#a3-webhooks) · [A4 Ejemplo real: webhooks de GitHub](#a4-ejemplo-real-1-firma-de-webhooks-de-github) · [A5 Ejemplo real: CloudFront OAC](#a5-ejemplo-real-2-cloudfront--s3-con-origin-access-control) · [A6 Implementación evaluable](#a6-implementación-evaluable-https-límite-registro-disponibilidad-y-recuperación) · [Comparación REST / SOAP / webhooks](#comparación-rest--soap--webhooks)
- **3.2 Seguridad de bases de datos**: [B1 SQL injection](#b1-manipulación-de-consultas-sql) · [B2 Exposición de PostgreSQL](#b2-exposición-de-postgresql-y-cuentas-privilegiadas) · [B3 Intercepción y datos almacenados](#b3-intercepción-o-exposición-de-datos-almacenados) · [B4 Lectura cruzada en DynamoDB](#b4-lectura-cruzada-o-permisos-excesivos-en-dynamodb) · [B5 Pérdida de datos](#b5-pérdida-de-datos-o-respaldos-expuestos)
- **3.3 Controles de acceso**: [C1 MAC / SELinux](#c1-mac--control-de-acceso-obligatorio-selinux) · [C2 DAC / GRANT](#c2-dac--control-de-acceso-discrecional-grant-y-revoke) · [C3 RBAC](#c3-rbac--control-de-acceso-basado-en-roles) · [C4 Pregunta de debate](#c4-por-qué-un-administrador-no-debe-ver-los-datos-de-otra-organización)

---

## 3.1 Garantía de servicios web

En esta práctica, **garantía de servicio** significa que el servicio es accesible solo para usuarios autorizados, responde de forma predecible, deja rastro para diagnosticar y se puede recuperar. Se evalúa en cuatro ejes: disponibilidad, seguridad, observabilidad y recuperación.

### A1. API REST

| Campo | Contenido |
|---|---|
| **Concepto** | REST expone recursos por URL y usa los verbos HTTP (GET, POST, PUT, DELETE). No define seguridad propia: se apoya en HTTPS para el transporte y en la aplicación para autenticar, autorizar cada recurso, validar entradas y responder errores de forma uniforme. |
| **Fuente** | OWASP API Security Top 10 (2023), https://owasp.org/API-Security/editions/2023/en/0x11-t10/ · OWASP REST Security Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html · RFC 9110 (semántica HTTP y códigos de estado). |
| **Riesgo** | API1 *Broken Object Level Authorization* (pedir `/api/reservas/7` de otra organización), autenticación débil o fuerza bruta, datos sin validar que llegan a la BD, errores que filtran trazas o versiones, tráfico en claro. |
| **Control elegido** | **HTTPS**: CloudFront redirige HTTP→HTTPS; nginx en EC2 con TLS 1.2/1.3 y HSTS. **Autenticación**: sesión con cookie `HttpOnly`/`Secure`, contraseñas con hash, login limitado a 10/min. **Autorización por recurso**: cada consulta filtra por `org_id` de la sesión (`get_reserva_de_mi_org`) y cada operación de escritura pasa por `roles_required`. **Validación**: `validators.py` (tipos, longitud, caracteres permitidos, fechas futuras, duración, traslape, campos desconocidos, cuerpo ≤ 16 KB). **Errores**: JSON `{"error","detalles","request_id"}` con 400/401/403/404/409/429/500, sin trazas. |
| **Evidencia** | P01 (petición válida 201), P02 (403 al lector), P03 (404 entre organizaciones), P04 (401 sin sesión y 400 con entrada inválida). Código: `backend/app/auth.py`, `backend/app/routes/reservas.py`, `backend/app/validators.py`. Pruebas automáticas: `backend/tests/test_casos.py`. |

### A2. SOAP y contrato WSDL

| Campo | Contenido |
|---|---|
| **Concepto** | SOAP intercambia mensajes XML con estructura fija (Envelope, Header, Body). El **WSDL** es el contrato legible por máquina que define operaciones, mensajes, tipos (XSD), enlace y dirección del servicio. La seguridad puede ir en el **transporte** (HTTPS/TLS mutuo) o en el **mensaje** con WS-Security (firma XML, cifrado XML, tokens de usuario o SAML, marca de tiempo). |
| **Fuente** | W3C, *SOAP Version 1.2*, https://www.w3.org/TR/soap12/ · W3C, *WSDL 2.0*, https://www.w3.org/TR/wsdl20/ · OASIS, *Web Services Security (WS-Security) 1.1.1*. · OWASP Web Service Security Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html |
| **Riesgo** | XML External Entities (XXE), bombas XML (*billion laughs*), mensajes que no cumplen el esquema, reenvío de mensajes firmados (*replay*), firma que cubre solo una parte del mensaje (*XML signature wrapping*). |
| **Cómo cambiaría el proyecto si usara SOAP** | Supongamos que una liga deportiva externa reservara canchas por SOAP. (1) **Contrato**: publicaríamos un WSDL con la operación `CrearReserva(espacioId:int, cliente:string[2..100], inicio:dateTime, fin:dateTime)`; los tipos y restricciones del XSD sustituirían parte de lo que hoy hace `validar_reserva`, y el servidor rechazaría con un *SOAP Fault* todo mensaje que no valide contra el esquema **antes** de ejecutar lógica. (2) **Parser**: XML con DTD y entidades externas deshabilitadas y límites de tamaño y profundidad. (3) **Seguridad**: si el mensaje pasa por intermediarios, WS-Security con firma del Body + `Timestamp` y verificación del certificado del cliente; si es punto a punto, TLS mutuo. (4) **Autorización**: igual que hoy, la organización saldría de la identidad autenticada (certificado o token), nunca de un campo del mensaje. (5) Las reglas de negocio (traslape, fechas futuras) seguirían en el servidor; el WSDL no las puede expresar. |
| **Evidencia** | Análisis documentado (el proyecto no expone SOAP). |

### A3. Webhooks

| Campo | Contenido |
|---|---|
| **Concepto** | Un webhook es una petición HTTP POST que un tercero envía a nuestro servicio cuando ocurre un evento. Como el emisor llama a una URL pública, hay que comprobar que el mensaje **viene de quien dice** (firma HMAC con secreto compartido) y que **procesarlo dos veces no duplica la operación** (los proveedores reintentan si no reciben 2xx a tiempo). |
| **Fuente** | GitHub Docs, *Validating webhook deliveries*, https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries · GitHub Docs, *Best practices for using webhooks*, https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks · Stripe Docs, *Webhooks* (firma con marca de tiempo y tolerancia contra *replay*). |
| **Riesgo** | Eventos falsificados (alguien crea reservas enviando POST a la URL), *replay* de un mensaje legítimo capturado, reserva duplicada por reintento del proveedor, procesamiento lento que provoca más reintentos. |
| **Control propuesto para el proyecto** | Caso: una pasarela de pagos avisa "anticipo pagado" para confirmar una reserva. (1) Ruta `POST /webhooks/pagos` **sin sesión**, exenta del encabezado CSRF, pero con su propio límite de solicitudes. (2) Leer el **cuerpo crudo** y calcular `HMAC-SHA256(secreto, cuerpo)`; comparar con el encabezado de firma usando `hmac.compare_digest` (tiempo constante). Rechazar con 401 si no coincide. El secreto vive en `app.env`, nunca en el repo. (3) Si el proveedor firma también una marca de tiempo, rechazar mensajes con más de 5 min de antigüedad. (4) **Idempotencia**: guardar el `delivery_id` del evento en una tabla `webhook_eventos(delivery_id PRIMARY KEY, recibido_en)`; si el `INSERT` falla por clave duplicada, responder 200 sin volver a procesar. En DynamoDB el equivalente es `PutItem` con `ConditionExpression: attribute_not_exists(pk)`. (5) Responder 2xx rápido y procesar en segundo plano. (6) La organización se deduce de la reserva referida, validando que exista. |
| **Evidencia** | Análisis documentado y pseudocódigo (abajo). No forma parte de P01–P11. |

```python
import hashlib, hmac
from flask import request, abort

@bp.post("/webhooks/pagos")
def webhook_pagos():
    firma = request.headers.get("X-Signature-256", "")
    esperada = "sha256=" + hmac.new(SECRETO.encode(), request.get_data(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(firma, esperada):
        abort(401)
    evento = request.get_json()
    try:
        db.session.add(WebhookEvento(delivery_id=evento["id"]))   # PK única
        db.session.commit()
    except IntegrityError:                                          # entrega repetida
        db.session.rollback()
        return "", 200
    confirmar_anticipo(evento)                                      # una sola vez
    return "", 200
```

### A4. Ejemplo real 1: firma de webhooks de GitHub

| Campo | Contenido |
|---|---|
| **Concepto** | Al configurar un webhook en GitHub se define un *secret*. GitHub calcula un HMAC-SHA256 del cuerpo con ese secreto y lo envía en `X-Hub-Signature-256: sha256=<hex>`. Cada entrega lleva además un identificador único en `X-GitHub-Delivery`. |
| **Fuente** | https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries · https://docs.github.com/en/webhooks/webhook-events-and-payloads (encabezados de entrega). |
| **Qué protege** | Autenticidad e integridad: un tercero sin el secreto no puede generar una firma válida, y cualquier cambio en el cuerpo invalida la firma. GitHub recomienda comparar en tiempo constante. **No** protege contra *replay* por sí solo: para eso sirve guardar `X-GitHub-Delivery`. |
| **Riesgo que mitiga** | Que cualquiera dispare un despliegue o una acción enviando un JSON a la URL pública. |
| **Evidencia que lo verificaría** | En *Settings → Webhooks → Recent Deliveries* se ven los encabezados y el código de respuesta. Prueba: el receptor responde 200 a la entrega real y 401 a la misma petición con un byte del cuerpo alterado (o reenviada con `curl` sin firma). *Redeliver* debe responder 200 sin repetir la acción. |
| **Aplicable a nuestro proyecto** | El patrón completo de A3: HMAC sobre el cuerpo crudo, comparación en tiempo constante, secreto fuera del repo, `delivery_id` como clave de idempotencia. |

### A5. Ejemplo real 2: CloudFront → S3 con Origin Access Control

| Campo | Contenido |
|---|---|
| **Concepto** | Con OAC, CloudFront firma cada petición al bucket con **AWS SigV4** usando el principal de servicio `cloudfront.amazonaws.com`. La política del bucket solo permite `s3:GetObject` a ese principal y con la condición `AWS:SourceArn` = ARN de **nuestra** distribución. Con Block Public Access activado, nadie más puede leer los objetos. |
| **Fuente** | AWS Docs, *Restricting access to an Amazon S3 origin*, https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html · AWS Docs, *Blocking public access to your Amazon S3 storage*, https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html |
| **Qué protege** | Que el contenido solo se entregue por CloudFront (HTTPS, caché, futuras reglas WAF) y no directamente desde S3. La condición `SourceArn` impide que **otra** distribución de CloudFront (de otra cuenta) use nuestro bucket como origen (*confused deputy*). OAC reemplaza a OAI y soporta SSE-KMS y todas las regiones. |
| **Riesgo que mitiga** | Bucket público por error, salto de los controles del CDN, fuga de archivos. |
| **Evidencia que lo verificaría** | P05: `curl -I https://dxxxx.cloudfront.net/index.html` → `200` por HTTPS; `curl -I https://saas-canchas-frontend-ACCOUNT_ID.s3.amazonaws.com/index.html` → `403 AccessDenied`. Captura de la política del bucket y de "Block all public access: On". |
| **Aplicable a nuestro proyecto** | Ya implementado: `deploy/iam/s3-bucket-policy-oac.json` y `docs/despliegue.md` §6. |

### A6. Implementación evaluable: HTTPS, límite, registro, disponibilidad y recuperación

| Campo | Contenido |
|---|---|
| **Concepto** | Controles operativos que hacen al servicio confiable: cifrado en todas las rutas, protección contra abuso, trazabilidad por petición, un indicador medible de disponibilidad y un tiempo de recuperación medido. |
| **Fuente** | OWASP Logging Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html · OWASP API4:2023 *Unrestricted Resource Consumption* · Google SRE Book, cap. 4 *Service Level Objectives*, https://sre.google/sre-book/service-level-objectives/ · AWS Elastic Beanstalk, *Deploying applications*, https://docs.aws.amazon.com/elasticbeanstalk/latest/dg/using-features.deploy-existing-version.html |
| **Riesgo** | Tráfico en claro, fuerza bruta o saturación, incidentes imposibles de rastrear, registros que filtran secretos, no saber cuánto tarda la recuperación. |
| **Control elegido** | **HTTPS en ambas rutas**: estáticos por CloudFront y `/api/*` hasta EC2 con TLS (Let's Encrypt). **Límite de solicitudes**: Flask-Limiter (login 10/min, API 120/min) y nginx `limit_req` 10 r/s con ráfaga de 20; respuesta 429 controlada. **Registro**: una línea JSON por petición con `request_id`, método, ruta sin query, estado, duración, usuario, org e IP; nunca cuerpos, contraseñas ni cookies. El `request_id` se devuelve en `X-Request-ID` y en cada error. **Disponibilidad**: % de 200 en `/health` en 60 comprobaciones. **Recuperación**: segundos desde *Deploy v1.0* hasta ver "v1.0" y `/health` 200. |
| **Evidencia** | Captura de `curl -I http://…` → 301 a https en ambas rutas; ráfaga de 12 logins → 429; P10 (`journalctl -u saas-canchas \| grep <request_id>`); resultado del script de disponibilidad e indicador de recuperación en [informe-tecnico.md §6.1 y §7](informe-tecnico.md). |
| **Laboratorio vs producción** | La medición de 60 s desde un solo punto no es un SLA. Un compromiso de producción (p. ej. 99.9 % mensual) se mide continuamente desde varias ubicaciones, excluye mantenimientos pactados, tiene consecuencias contractuales y exige redundancia (Multi-AZ, balanceador, varias instancias) que el laboratorio no tiene. |

### Comparación REST / SOAP / webhooks

| Aspecto | REST (nuestra API) | SOAP | Webhook |
|---|---|---|---|
| Quién inicia | Cliente → nuestro servidor | Cliente → servidor | Tercero → nuestro servidor |
| Contrato | Informal (documentación, opcional OpenAPI) | Formal y obligatorio (WSDL + XSD) | Definido por el proveedor (JSON y encabezados) |
| Validación | Código del servidor (`validators.py`) | Esquema XSD + código | Firma HMAC + esquema + código |
| Seguridad típica | TLS + sesión/token + autorización por recurso | TLS y/o WS-Security en el mensaje | TLS + HMAC + marca de tiempo |
| Duplicados | Cliente decide si reintenta; POST no idempotente | Igual | Reintentos frecuentes: idempotencia obligatoria |

---

## 3.2 Seguridad de bases de datos

PostgreSQL (relacional) aplica esquema, relaciones y restricciones (`CHECK`, `UNIQUE`, `FOREIGN KEY`). DynamoDB (no relacional, clave-valor) se diseña a partir de la consulta: `BitacoraReservas` usa PK `org#<id>` y SK `<espacio_id>#<timestamp>` para responder "historial de una cancha en mi organización".

### B1. Manipulación de consultas SQL

| Campo | Contenido |
|---|---|
| **Concepto** | La inyección SQL ocurre cuando datos del usuario se concatenan en el texto de una consulta y cambian su estructura. Una consulta parametrizada envía la sentencia y los valores por separado, así que el valor nunca se interpreta como SQL. |
| **Fuente** | OWASP SQL Injection Prevention Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html · CWE-89. |
| **Riesgo** | `cliente = "x'); DROP TABLE reservas;--"` o `espacio_id = "1 OR 1=1"` para leer o borrar datos de otras organizaciones. |
| **Control elegido** | Todas las consultas usan SQLAlchemy con expresiones (`db.select(Reserva).where(Reserva.id == reserva_id, Reserva.org_id == current_org_id())`), que se envían como parámetros enlazados; no hay SQL concatenado. Además, validación del servidor: `espacio_id` debe ser `int`, `cliente` solo admite letras, números, espacios y `. , ' -`, y se rechazan campos desconocidos. Restricciones `CHECK` en la BD como última barrera. La cuenta `app_runtime` no tiene DDL ni DELETE, así que ni una inyección exitosa podría borrar tablas. |
| **Evidencia** | Fragmento de `backend/app/routes/reservas.py` (`get_reserva_de_mi_org`). Caso P04b ampliado: `POST /api/reservas` con `"cliente": "x'); DROP TABLE reservas;--"` → **400** (`cliente` inválido) y `SELECT count(*) FROM reservas` sin cambios. |

### B2. Exposición de PostgreSQL y cuentas privilegiadas

| Campo | Contenido |
|---|---|
| **Concepto** | Una BD alcanzable desde Internet o usada con la cuenta maestra amplía el daño de cualquier fallo. Se separan red (quién puede conectarse) y privilegios (qué puede hacer cada cuenta). |
| **Fuente** | AWS Docs, *Controlling access with security groups* (RDS), https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.RDSSecurityGroups.html · PostgreSQL Docs, *GRANT*, https://www.postgresql.org/docs/current/sql-grant.html y *REVOKE*, https://www.postgresql.org/docs/current/sql-revoke.html · CIS PostgreSQL Benchmark. |
| **Riesgo** | Fuerza bruta contra el puerto 5432, uso de `postgres` desde la app, app comprometida que crea o borra tablas. |
| **Control elegido** | RDS con *Public access = No*; `sg-rds` acepta 5432 solo desde `sg-ec2-app`. Tres cuentas: `postgres` (maestra, solo administración), `app_migrator` (dueño del esquema, migraciones), `app_runtime` (la app). `REVOKE CREATE ON SCHEMA public FROM PUBLIC`; `app_runtime` solo tiene `SELECT, INSERT, UPDATE` en las tablas y `USAGE, SELECT` en secuencias. Sin `DELETE` en reservas (cancelación lógica). |
| **Evidencia** | P06 (conexión desde EC2 sí, desde otra IP *timeout*); P07 paso 5 (`CREATE TABLE intruso` → `permission denied for schema public`). Archivos `backend/sql/00_roles.sql`, `02_grants_runtime.sql`. Captura del SG y de "Publicly accessible: No". |

### B3. Intercepción o exposición de datos almacenados

| Campo | Contenido |
|---|---|
| **Concepto** | **En tránsito**: TLS cifra la conexión y, con verificación del certificado, garantiza que hablamos con el servidor real. **En reposo**: el almacenamiento, los respaldos y las réplicas se cifran con KMS. |
| **Fuente** | AWS Docs, *Using SSL/TLS with a PostgreSQL DB instance* (`rds.force_ssl`), https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html · PostgreSQL Docs, *libpq SSL support* (`sslmode=verify-full`), https://www.postgresql.org/docs/current/libpq-ssl.html · AWS Docs, *DynamoDB encryption at rest*, https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/EncryptionAtRest.html |
| **Riesgo** | Captura de credenciales o datos en la red, suplantación del servidor de BD (`sslmode=require` cifra pero no verifica identidad), lectura de un volumen o snapshot sin cifrar. |
| **Control elegido** | Parameter group con **`rds.force_ssl = 1`**: el servidor rechaza conexiones sin TLS. Cliente con `sslmode=verify-full` y `sslrootcert=global-bundle.pem` (CA de RDS). RDS creado con *Encryption* (KMS `aws/rds`), lo que cifra también snapshots y respaldos. DynamoDB con `SSESpecification` (siempre activo; clave de AWS). EBS de la EC2 cifrado. |
| **Evidencia** | P06/P07 paso 6: `SELECT ssl, version, cipher FROM pg_stat_ssl WHERE pid = pg_backend_pid();` → `t | TLSv1.3 | …`. Intento con `sslmode=disable` → `FATAL: no pg_hba.conf entry … no encryption`. Capturas: RDS "Encryption: Enabled", DynamoDB "Encryption: Owned by Amazon DynamoDB / AWS managed". |

### B4. Lectura cruzada o permisos excesivos en DynamoDB

| Campo | Contenido |
|---|---|
| **Concepto** | En DynamoDB el acceso se controla con IAM sobre acciones y recursos, y el aislamiento multi-tenant se logra con el diseño de la clave: cada organización vive en su propia partición. |
| **Fuente** | AWS Docs, *Identity-based policies for DynamoDB*, https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/using-identity-based-policies.html · AWS SaaS Lens, *Tenant isolation*, https://docs.aws.amazon.com/wellarchitected/latest/saas-lens/tenant-isolation.html · AWS Docs, *Using IAM policy conditions for fine-grained access control* (`dynamodb:LeadingKeys`). |
| **Riesgo** | Que el cliente envíe `org_id` y lea la bitácora de otra organización; que el rol de la app pueda hacer `Scan`, `DeleteItem` o `DeleteTable`. |
| **Control elegido** | (1) **Clave por organización**: PK = `org#<id>` construida en el servidor (`bitacora.org_pk(current_org_id())`); el cliente solo manda `espacio_id`, que además se verifica en PostgreSQL contra su organización. (2) **Autorización previa**: `/api/espacios/<id>/historial` responde 404 si la cancha no es de la org. (3) **IAM mínimo privilegio**: el rol de instancia solo tiene `dynamodb:PutItem` y `dynamodb:Query` sobre `BitacoraReservas`. (4) Credenciales temporales del rol, sin access keys en disco. Mejora posible: condición `dynamodb:LeadingKeys` si cada organización tuviera su propio rol. |
| **Evidencia** | P01 (ítem creado con PK `org#1`), P03 (historial de A pedido por B → 404), P08 (`query` permitido, `delete-item` → `AccessDeniedException`). Política `deploy/iam/ec2-app-role-dynamodb.json`. |

### B5. Pérdida de datos o respaldos expuestos

| Campo | Contenido |
|---|---|
| **Concepto** | Un respaldo solo sirve si existe, es privado y se ha probado restaurarlo. Restaurar en un entorno temporal permite verificar sin tocar producción. |
| **Fuente** | AWS Docs, *Backing up and restoring an Amazon RDS DB instance*, https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_CommonTasks.BackupRestore.html · AWS Docs, *Point-in-time recovery for DynamoDB*, https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/PointInTimeRecovery.html · NIST SP 800-34 Rev. 1 (planes de contingencia). |
| **Riesgo** | Borrado accidental, corrupción, snapshot compartido públicamente, respaldo en el mismo bucket que sirve CloudFront. |
| **Control elegido** | Respaldos automáticos de RDS + snapshot manual cifrado y **no compartido**. PITR en DynamoDB. Si se exporta (`pg_dump` / *Export to S3*), va a un bucket **separado** y privado. Procedimiento de restauración a instancia/tabla temporal, comparación y eliminación ([informe §5](informe-tecnico.md#5-respaldo-y-procedimiento-de-recuperación)). |
| **Evidencia** | P11: consulta del registro en original y en `saas-canchas-restore` con los mismos valores; ítem de `BitacoraReservas-restore` igual al original; captura del snapshot con "Shared: No". |

---

## 3.3 Controles de acceso

### C1. MAC — control de acceso obligatorio (SELinux)

| Campo | Contenido |
|---|---|
| **Concepto** | En MAC una **política central** del sistema decide el acceso y el dueño del recurso no puede cambiarla. SELinux etiqueta cada proceso con un *dominio* (p. ej. `httpd_t`) y cada archivo con un *tipo* (p. ej. `httpd_sys_content_t`, `user_home_t`, `shadow_t`). La política solo permite las combinaciones dominio→tipo explícitamente autorizadas. Se evalúa **después** de los permisos Unix: aunque `chmod 777` permita leer, SELinux puede negar. |
| **Fuente** | Red Hat, *Using SELinux* (RHEL 9), https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/index · NIST SP 800-162 / CSRC Glossary, *Mandatory Access Control*, https://csrc.nist.gov/glossary/term/mandatory_access_control · Amazon Linux 2023, *SELinux*, https://docs.aws.amazon.com/linux/al2023/ug/selinux-modes.html |
| **Riesgo** | Un servicio web comprometido (p. ej. path traversal en nginx) lee archivos fuera de su ámbito: `/etc/shadow`, llaves en `/home`, o `/etc/saas-canchas/app.env`. |
| **Cómo impediría la lectura** | Ejemplo: `chmod 644 /home/admin/notas.txt` (cualquiera puede leer según DAC). nginx corre en el dominio `httpd_t`. El archivo tiene tipo `user_home_t`. La política *targeted* no incluye `allow httpd_t user_home_t:file read`, así que el kernel niega con `EACCES` y registra un AVC en `/var/log/audit/audit.log`: `avc: denied { read } for comm="nginx" name="notas.txt" scontext=system_u:system_r:httpd_t:s0 tcontext=unconfined_u:object_r:user_home_t:s0 tclass=file`. Ni el dueño del archivo ni root (sin cambiar la política) lo autorizan con `chmod`. Para permitirlo legítimamente se reetiqueta (`semanage fcontext -a -t httpd_sys_content_t '/srv/www(/.*)?'` + `restorecon -Rv /srv/www`) o se activa un booleano (`setsebool -P httpd_read_user_content on`). El booleano `httpd_can_network_connect` controla si nginx puede hacer `proxy_pass` a gunicorn. |
| **Control en el proyecto** | Amazon Linux 2023 trae SELinux en modo *permissive* por defecto (registra pero no bloquea). Se documenta cómo pasarlo a *enforcing* (`setenforce 1`, `SELINUX=enforcing` en `/etc/selinux/config`) y que habría que habilitar `httpd_can_network_connect`. Como capa equivalente se usa el *sandbox* de systemd (`ProtectSystem=strict`, `ProtectHome=true`, `NoNewPrivileges`), que también impone restricciones que el proceso no puede quitarse. |
| **Evidencia** | Análisis documentado (permitido por la práctica). Opcional en la EC2: `getenforce`, `ls -Z /etc/shadow`, `ps -eZ \| grep nginx` y el AVC de `ausearch -m avc -ts recent` tras intentar servir un archivo de `/home`. |

### C2. DAC — control de acceso discrecional (GRANT y REVOKE)

| Campo | Contenido |
|---|---|
| **Concepto** | En DAC el **dueño** del recurso decide a quién concede acceso, dentro de las reglas del sistema. En PostgreSQL el dueño de una tabla usa `GRANT` para dar privilegios (`SELECT`, `INSERT`, …) a otros roles y `REVOKE` para quitarlos. Los permisos Unix (`chmod`, `chown`) son otro ejemplo de DAC. |
| **Fuente** | PostgreSQL Docs, *Privileges*, https://www.postgresql.org/docs/current/ddl-priv.html · *GRANT* y *REVOKE* (enlaces en B2) · CSRC Glossary, *Discretionary Access Control*, https://csrc.nist.gov/glossary/term/discretionary_access_control |
| **Riesgo** | Concesiones excesivas que nadie revoca (p. ej. `GRANT ALL … TO PUBLIC`), privilegios heredados por defecto en `public`. |
| **Control elegido** | `app_migrator` es dueño de las tablas y concede a `app_runtime` solo lo necesario. Demostración con la tabla `prueba_dac`: `GRANT SELECT` → `app_runtime` lee; `REVOKE SELECT` → `permission denied for table prueba_dac`. |
| **Evidencia** | P07 con `backend/sql/03_prueba_dac_p07.sql`; capturas de `\dp prueba_dac` antes y después (columna *Access privileges* muestra `app_runtime=r/app_migrator` y luego vacío). |

### C3. RBAC — control de acceso basado en roles

| Campo | Contenido |
|---|---|
| **Concepto** | Los permisos se asignan a **roles** definidos por función y los usuarios reciben el rol que les corresponde; cambiar los permisos de un usuario es cambiar su rol, no editar permisos uno por uno. |
| **Fuente** | NIST, *Role Based Access Control*, https://csrc.nist.gov/projects/role-based-access-control · Sandhu, Ferraiolo, Kuhn, *The NIST Model for Role-Based Access Control* (2000) · OWASP Authorization Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html |
| **Riesgo** | Un lector que modifica reservas, un capturista que se da permisos de administrador, comprobaciones solo en la interfaz. |
| **Control elegido** | Tres roles en `membresias.rol` (con `CHECK`): **administrador** (miembros, roles, canchas, consulta), **capturista** (crea, modifica y cancela reservas), **lector** (solo consulta). El decorador `roles_required(...)` se evalúa en el **servidor** en cada petición; el rol se lee de la BD, no de la cookie, así que un cambio de rol surte efecto de inmediato. La interfaz oculta botones según el rol, pero la API rechaza igual. |
| **Evidencia** | P02: `lector@larecaida.mx` hace `GET /api/reservas/<id>` → 200 y `PUT /api/reservas/<id>` → **403** `{"error":"Tu rol no permite esta operación","rol":"lector"}`; un segundo GET muestra los mismos valores. Matriz de roles en [informe §4](informe-tecnico.md#4-matriz-de-roles). |

### C4. ¿Por qué un administrador no debe ver los datos de otra organización?

Porque **rol** y **alcance** son dimensiones distintas. "Administrador" describe *qué puede hacer* dentro de un ámbito; la organización define *sobre qué datos*. El administrador de La Chuteria es administrador **de La Chuteria**: sus datos de negocio, clientes y horarios de La Recaida no le pertenecen, y verlos violaría la confidencialidad que el SaaS promete a cada cliente (y el principio de mínimo privilegio). En un SaaS el "dueño" del sistema es el proveedor, no ningún tenant.

El aislamiento se aplica en cuatro capas que no dependen entre sí:

| Capa | Identidad | Cómo impide el acceso cruzado |
|---|---|---|
| **Rol de aplicación (RBAC)** | Usuario + rol | Define operaciones (gestionar miembros, crear reservas). No contiene la organización, por lo que por sí solo **no** basta. |
| **Ámbito de organización** | Membresía del usuario autenticado | El servidor obtiene `org_id` de la membresía y lo agrega a cada `WHERE` y a la PK de DynamoDB. Un recurso de otra org responde 404. Ningún rol puede pasar un `org_id` distinto. |
| **Privilegios SQL (DAC)** | `app_runtime` | La cuenta de BD es compartida por todas las organizaciones, así que **no** separa tenants: limita *qué* puede hacer la app (sin DDL, sin DELETE). Por eso el filtro por org debe estar en la app. (Una mejora sería *Row Level Security* con `org_id` en una variable de sesión.) |
| **Permisos IAM (infraestructura)** | Rol de la EC2 | Limita las acciones sobre AWS (solo PutItem/Query en una tabla). Los usuarios de la app **no** tienen identidad IAM; el administrador de la org no puede tocar RDS, S3 ni DynamoDB directamente. Solo el operador de la cuenta AWS tiene esos permisos, y quedan auditados en CloudTrail. |

Conclusión para el debate: un fallo o exceso en una capa no debe abrir las demás. Si solo se confiara en el rol, cualquier administrador vería todo; si solo se confiara en la BD, como la cuenta es compartida, tampoco habría separación. El ámbito de organización aplicado en el servidor es el control que realmente separa tenants, y SQL e IAM limitan el daño si la aplicación falla. Evidencia: P03 (B → A = 404, incluido el administrador de B).
