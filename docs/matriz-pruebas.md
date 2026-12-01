# Matriz de pruebas P01–P11

Llena "Resultado obtenido" y "Evidencia" (captura, comando, `request_id`) durante la demostración.
Las pruebas de aplicación P01–P04 también están automatizadas en `backend/tests/test_casos.py`.

| ID | Identidad | Recurso / acción | Resultado esperado | Resultado obtenido | Evidencia |
|---|---|---|---|---|---|
| P01 | captura@larecaida.mx | `POST /api/reservas` en Cancha 1 | 201; fila en `reservas` con `org_id` de La Recaida; ítem `CREADA` en `BitacoraReservas` con PK `org#1` | | |
| P02 | lector@larecaida.mx | `GET /api/reservas/<id>` y `PUT /api/reservas/<id>` | GET 200; PUT **403**; la reserva conserva sus valores | | |
| P03 | captura@lachuteria.mx / admin@lachuteria.mx | `GET`, `PUT`, `DELETE /api/reservas/<id de A>` y `GET /api/espacios/<id de A>/historial` | **404** en todos (convención: no se revela la existencia) | | |
| P04a | sin sesión | `GET /api/reservas` | **401** | | |
| P04b | captura@larecaida.mx | `POST /api/reservas` con fecha pasada / traslape / cliente vacío | **400** (o **409** traslape) con detalle; nada se guarda | | |
| P05 | anónimo | `index.html` por CloudFront y directo a S3 | CloudFront 200 HTTPS; S3 **403 AccessDenied** | | |
| P06 | EC2 (autorizado) y otra IP | `psql "sslmode=verify-full ..."` | EC2 conecta con TLS (`pg_stat_ssl.ssl = t`); otro origen: timeout | | |
| P07 | app_runtime | `backend/sql/03_prueba_dac_p07.sql` | SELECT ok tras GRANT; denegado tras REVOKE; `CREATE TABLE` denegado | | |
| P08 | rol EC2 | `aws dynamodb query ...` y `aws dynamodb delete-item ...` | Query ok; DeleteItem **AccessDeniedException** | | |
| P09 | consola EB | v1 → v2 → v1 | Cada versión verificada, entorno *Ok*, tiempo de recuperación medido | | |
| P10 | — | Petición web (`request_id` en `journalctl`) y cambio en SG | Línea JSON con el `request_id`; evento en CloudTrail | | |
| P11 | — | Restaurar snapshot RDS / PITR DynamoDB | Registro restaurado igual al original | | |

## Comandos útiles

```bash
# P08, desde la EC2 (usa el rol de instancia)
aws dynamodb query --table-name BitacoraReservas \
  --key-condition-expression "org_id = :o AND begins_with(sk, :e)" \
  --expression-attribute-values '{":o":{"S":"org#1"},":e":{"S":"1#"}}'
aws dynamodb delete-item --table-name BitacoraReservas \
  --key '{"org_id":{"S":"org#1"},"sk":{"S":"1#2026-01-01T00:00:00.000000Z"}}'   # -> AccessDenied

# P10: buscar una petición por su id
journalctl -u saas-canchas | grep <request_id>
```

## Disponibilidad (garantía de servicio)
```bash
ok=0; for i in $(seq 1 60); do c=$(curl -s -o /dev/null -w '%{http_code}' https://TU-DOMINIO/health); [ "$c" = 200 ] && ok=$((ok+1)); sleep 1; done; echo "disponibilidad: $((ok*100/60))%"
```
