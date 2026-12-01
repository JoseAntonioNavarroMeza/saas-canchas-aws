# Matriz de pruebas P01–P11

Para cada prueba se registra **identidad, recurso, resultado esperado, resultado obtenido y evidencia**, como pide la práctica. Llena "Resultado obtenido" y "Evidencia" durante la demostración (captura, comando y `request_id`).

Convención de respuestas de la API: **401** sin sesión · **403** el rol no permite la operación · **404** recurso de otra organización (no se revela que existe) · **400/409** entrada inválida o traslape.

Las pruebas de aplicación P01–P04 también están automatizadas en `backend/tests/test_casos.py` (`pytest`).

Variables usadas en los comandos:

```bash
API=https://TU-DOMINIO            # dominio de CloudFront (frontend + /api/*)
H='-H X-Requested-With:fetch -H Content-Type:application/json'
login(){ curl -s -c "$1.txt" $H -d "{\"email\":\"$1\",\"password\":\"$PASS\"}" $API/api/auth/login; }
```

## Resumen

| ID | Identidad | Recurso / acción | Resultado esperado | Resultado obtenido | Evidencia |
|---|---|---|---|---|---|
| P01 | captura@larecaida.mx | `POST /api/reservas` (Cancha 1) | 201; fila en `reservas` con org de La Recaida; ítem `CREADA` en DynamoDB con PK `org#1` | | |
| P02 | lector@larecaida.mx | `GET` y `PUT /api/reservas/<id>` | GET 200; PUT **403**; la reserva conserva sus valores | | |
| P03 | admin@lachuteria.mx y captura@lachuteria.mx | `GET`/`PUT`/`DELETE` reserva de A e historial de cancha de A | **404** en todas | | |
| P04 | sin sesión / captura@larecaida.mx | Ruta protegida sin cookie; `POST` con entrada inválida | **401**; **400** controlado y nada se guarda | | |
| P05 | anónimo | `index.html` por CloudFront y directo a S3 | CloudFront **200** HTTPS; S3 **403** | | |
| P06 | EC2 (autorizado) / otra IP | Conexión `psql` a RDS | EC2 con TLS verificado; otra IP sin conexión | | |
| P07 | app_migrator / app_runtime | `prueba_dac`: GRANT → REVOKE; `CREATE TABLE` | SELECT ok → denegado; CREATE denegado | | |
| P08 | rol de instancia EC2 | DynamoDB `Query` y `DeleteItem` | Query ok; DeleteItem **AccessDenied** | | |
| P09 | consola Elastic Beanstalk | v1.0 → v2.0 → v1.0 | Cada versión verificada; entorno Ok; tiempo de recuperación medido | | |
| P10 | usuario web / operador AWS | Petición con `request_id`; cambio en un SG | Línea en log de la app; evento en CloudTrail | | |
| P11 | operador AWS | Restaurar snapshot RDS / PITR DynamoDB | Registro restaurado igual al original | | |

---

## Detalle por prueba

### P01 — Capturista de A crea un registro válido

| Campo | Valor |
|---|---|
| Identidad | `captura@larecaida.mx` (capturista, La Recaida) |
| Recurso | `POST /api/reservas` → tabla `reservas` (PostgreSQL) y `BitacoraReservas` (DynamoDB) |
| Pasos | `login captura@larecaida.mx` · `curl -b captura@larecaida.mx.txt $H -d '{"espacio_id":1,"cliente":"Los Tigres","fecha_hora":"2026-12-10T18:00:00-06:00","fecha_hora_fin":"2026-12-10T19:00:00-06:00"}' $API/api/reservas` · en RDS: `SELECT id, org_id, espacio_id, cliente, estado FROM reservas ORDER BY id DESC LIMIT 1;` · en DynamoDB: query de P08 con `org#1` y prefijo `1#` |
| Resultado esperado | 201 con la reserva; `org_id` = id de La Recaida; ítem con `accion = CREADA`, `reserva_id` igual y mismo `request_id` |
| Resultado obtenido | |
| Evidencia | Captura de respuesta (anotar `request_id`: `____`), fila SQL e ítem DynamoDB |

### P02 — Lector de A consulta e intenta modificar

| Campo | Valor |
|---|---|
| Identidad | `lector@larecaida.mx` (lector, La Recaida) |
| Recurso | `GET` y `PUT /api/reservas/<id de P01>` |
| Pasos | `GET` → anotar valores · `PUT` con `{"cliente":"Cambio"}` · repetir `GET` |
| Resultado esperado | GET 200; PUT **403** `{"error":"Tu rol no permite esta operación","rol":"lector"}`; segundo GET idéntico al primero |
| Resultado obtenido | |
| Evidencia | Capturas de las tres respuestas; en la interfaz, el lector no ve botones de edición |

### P03 — Usuario de B intenta acceder a A

| Campo | Valor |
|---|---|
| Identidad | `admin@lachuteria.mx` y `captura@lachuteria.mx` (La Chuteria) |
| Recurso | `GET`, `PUT`, `DELETE /api/reservas/<id de A>` y `GET /api/espacios/1/historial` |
| Resultado esperado | **404** en todas (convención: no se revela la existencia); `GET /api/reservas` de B no incluye reservas de A |
| Resultado obtenido | |
| Evidencia | Capturas; dos sesiones en navegadores distintos mostrando datos diferentes con la misma URL |

### P04 — Sin sesión y entrada inválida

| Campo | Valor |
|---|---|
| Identidad | (a) sin cookie · (b) `captura@larecaida.mx` |
| Recurso | (a) `GET /api/reservas` · (b) `POST /api/reservas` con: fecha pasada; fin antes que inicio; `cliente: ""`; `cliente: "x'); DROP TABLE reservas;--"`; `espacio_id: "1 OR 1=1"`; horario traslapado con P01 |
| Resultado esperado | (a) **401** · (b) **400** con `detalles` por campo (traslape **409**); `SELECT count(*) FROM reservas` sin cambios |
| Resultado obtenido | |
| Evidencia | Respuestas JSON y conteo antes/después |

### P05 — Archivo estático por CloudFront y directo a S3

| Campo | Valor |
|---|---|
| Identidad | Anónimo |
| Recurso | `index.html` |
| Pasos | `curl -I https://dxxxx.cloudfront.net/index.html` · `curl -I http://dxxxx.cloudfront.net/index.html` · `curl -I https://saas-canchas-frontend-ACCOUNT_ID.s3.amazonaws.com/index.html` |
| Resultado esperado | HTTPS 200 (`x-cache` de CloudFront); HTTP 301 → https; S3 **403 AccessDenied** |
| Resultado obtenido | |
| Evidencia | Salida de `curl`; captura de *Block all public access: On*, cifrado y política OAC del bucket |

### P06 — Conexión a PostgreSQL autorizada y no autorizada

| Campo | Valor |
|---|---|
| Identidad | `app_runtime` desde la EC2 · cualquier cuenta desde otra IP |
| Recurso | RDS `saas-canchas-db:5432` |
| Pasos | En EC2: `psql "host=… dbname=canchas user=app_runtime sslmode=verify-full sslrootcert=/opt/saas-canchas/certs/global-bundle.pem" -c "SELECT ssl, version, cipher FROM pg_stat_ssl WHERE pid = pg_backend_pid();"` · repetir con `sslmode=disable` · desde laptop/CloudShell: `psql "host=… sslmode=verify-full …"` |
| Resultado esperado | EC2: `ssl = t`, TLSv1.2/1.3. Sin TLS: rechazado por `rds.force_ssl`. Otra IP: *timeout* (no hay ruta ni regla en `sg-rds`) |
| Resultado obtenido | |
| Evidencia | Salidas; captura de `sg-rds`, "Publicly accessible: No", "Encryption: Enabled" y parameter group con `rds.force_ssl = 1` |

### P07 — GRANT / REVOKE y privilegio de creación

| Campo | Valor |
|---|---|
| Identidad | `app_migrator` (dueño) y `app_runtime` (ejecución) |
| Recurso | Tabla `prueba_dac` y esquema `public` |
| Pasos | Script `backend/sql/03_prueba_dac_p07.sql` pasos 1–6 |
| Resultado esperado | SELECT funciona tras GRANT; tras REVOKE `permission denied for table prueba_dac`; `CREATE TABLE intruso` → `permission denied for schema public` |
| Resultado obtenido | |
| Evidencia | Salidas y `\dp prueba_dac` antes y después |

### P08 — Permisos de DynamoDB del rol de ejecución

| Campo | Valor |
|---|---|
| Identidad | Rol `saas-canchas-ec2-role` (desde la EC2, sin access keys) |
| Recurso | Tabla `BitacoraReservas` |
| Pasos | Ver comandos abajo |
| Resultado esperado | `query` devuelve los eventos de `org#1`; `delete-item` → **AccessDeniedException** (no está en la política) |
| Resultado obtenido | |
| Evidencia | Salidas; captura de la política en línea del rol |

```bash
aws sts get-caller-identity          # muestra el rol asumido
aws dynamodb query --table-name BitacoraReservas \
  --key-condition-expression "org_id = :o AND begins_with(sk, :e)" \
  --expression-attribute-values '{":o":{"S":"org#1"},":e":{"S":"1#"}}'
aws dynamodb delete-item --table-name BitacoraReservas \
  --key '{"org_id":{"S":"org#1"},"sk":{"S":"1#2026-01-01T00:00:00.000000Z"}}'   # -> AccessDenied
```

### P09 — Elastic Beanstalk v1 → v2 → v1

| Campo | Valor |
|---|---|
| Identidad | Operador en la consola de Elastic Beanstalk |
| Recurso | Entorno `validador-pwd-env` |
| Caso de prueba fijo | Contraseña `abcdefg1` |
| Resultado esperado | v1.0: etiqueta "v1.0", `abcdefg1` **aceptada**. v2.0: etiqueta "v2.0", `abcdefg1` **rechazada** (falta especial). v1.0 restaurada: "v1.0" y `abcdefg1` aceptada otra vez. Estado *Ok* y `/health` 200 en cada paso |
| Tiempo de recuperación | `____ s` (script en informe técnico §6.1) |
| Resultado obtenido | |
| Evidencia | Capturas de *Application versions*, *Events*, estado del entorno, fragmento de *Request logs* y resultados antes/después |

### P10 — Rastrear solicitud web y cambio de configuración

| Campo | Valor |
|---|---|
| Identidad | Usuario web (cualquier petición) · operador AWS |
| Recurso | Log de la aplicación · CloudTrail *Event history* |
| Pasos | `curl -si $API/api/auth/me -H 'X-Request-ID: demo-p10-001'` → en EC2 `journalctl -u saas-canchas \| grep demo-p10-001` · agregar y quitar una regla en `sg-ec2-app` → CloudTrail filtrar por *Event name* `AuthorizeSecurityGroupIngress` |
| Resultado esperado | Línea JSON con `request_id`, método, ruta, estado, duración (sin cuerpo ni cookies); evento en CloudTrail con usuario, hora, IP origen y parámetros |
| Resultado obtenido | |
| Evidencia | Capturas del log y del evento de CloudTrail |

### P11 — Recuperar registro desde respaldo

| Campo | Valor |
|---|---|
| Identidad | Operador AWS |
| Recurso | Snapshot `saas-canchas-snap-p11` → instancia temporal `saas-canchas-restore`; PITR → `BitacoraReservas-restore` |
| Pasos | Procedimiento del informe técnico §5.2 |
| Resultado esperado | `SELECT … FROM reservas WHERE id = <N>` idéntico en original y restaurada; ítem DynamoDB idéntico; recursos temporales eliminados |
| Tiempo de restauración | `____ min` |
| Resultado obtenido | |
| Evidencia | Ambas consultas lado a lado; captura del snapshot privado; captura de la eliminación |

---

## Disponibilidad (garantía de servicio)

```bash
ok=0; for i in $(seq 1 60); do c=$(curl -s -o /dev/null -w '%{http_code}' $API/health); [ "$c" = 200 ] && ok=$((ok+1)); sleep 1; done; echo "disponibilidad: $((ok*100/60))%"
```

| Medición | Resultado |
|---|---|
| SaaS `/health` (60 s) | ___ % |
| Beanstalk `/health` (60 s) | ___ % |
| Límite de solicitudes: 12 logins en 1 min | intento 11 → 429 ☐ |

## Selección del docente en vivo

| Tipo | Prueba elegida | Resultado |
|---|---|---|
| Operación permitida | | |
| Operación denegada | | |
| Publicación / recuperación en Beanstalk | | |
