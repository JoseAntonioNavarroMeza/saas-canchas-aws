# Ficha del proyecto

**Problema.** Los complejos deportivos pequeños apartan canchas por WhatsApp o libreta, lo que causa empalmes de horario y no deja historial de quién reservó o canceló. Se propone un SaaS donde cada complejo administra sus canchas y reservas desde la misma URL, sin ver los datos de los demás.

**Organizaciones de prueba.**
- La Recaida: 2 canchas de Fut 7.
- La Chuteria: 1 cancha de Fut 5.

**Roles.**
- Administrador: gestiona miembros y roles de su organización, da de alta canchas y consulta reservas e historial.
- Capturista: crea, modifica y cancela reservas de su organización.
- Lector: consulta canchas, reservas e historial de su organización.

**Flujo principal.** El capturista inicia sesión → elige cancha, cliente y horario → el servidor valida (fecha futura, duración 30–240 min, sin traslape) → guarda en PostgreSQL → registra el evento en DynamoDB → cualquier miembro de la org consulta la reserva y el historial de la cancha.

**Modelo relacional (PostgreSQL).** `organizaciones 1─N espacios 1─N reservas`; `usuarios 1─1 membresias N─1 organizaciones` (rol). Esquema en `backend/sql/01_schema.sql`.

**DynamoDB.** Tabla `BitacoraReservas`.
- PK `org_id` = `org#<id>`; SK `espacio_id#timestamp` = `<espacio_id>#<ISO UTC>`.
- Consulta que resuelve: "historial de eventos de una cancha dentro de mi organización, del más reciente al más antiguo" → `Query(org_id = :org AND begins_with(sk, "<espacio_id>#"))`.
- Atributos: `accion` (CREADA/MODIFICADA/CANCELADA), `reserva_id`, `usuario_id`, `usuario_email`, `cliente`, `fecha_hora`, `fecha_hora_fin`, `request_id`.
- La PK se arma en el servidor con la organización de la sesión, así que un usuario no puede pedir la partición de otra organización.
