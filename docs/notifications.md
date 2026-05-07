# Feature: Notificaciones

Notificaciones in-app generadas automáticamente por acciones sobre deudas y triangulaciones. Solo el destinatario puede verlas.

## Modelo

| Campo | Tipo | Descripción |
|---|---|---|
| `id` | UUID | PK |
| `recipient_id` | UUID | Usuario destinatario |
| `notification_type` | string | Tipo de evento (ver tabla abajo) |
| `title` | string | Título corto |
| `message` | string | Texto descriptivo |
| `related_debt_id` | UUID \| null | Deuda relacionada |
| `related_triangulation_id` | UUID \| null | Triangulación relacionada |
| `is_read` | bool | `false` por defecto |
| `read_at` | datetime \| null | Cuándo fue leída |

### Tipos de notificación

| `notification_type` | Cuándo se genera |
|---|---|
| `debt_created` | Alguien registra una deuda que te involucra |
| `debt_confirmed` | La contraparte confirma tu deuda |
| `triangulation_proposed` | Alguien propone una triangulación en la que participas |
| `triangulation_vote` | Un participante votó (se notifica a los que aún no votaron) |
| `triangulation_settled` | Todos acordaron y las deudas fueron liquidadas |

## Endpoints

Base path: `/api/v1/notifications` — todos requieren `Authorization: Bearer <token>`

---

### `GET /`

Lista las notificaciones del usuario autenticado, ordenadas de más reciente a más antigua.

**Query params**

| Param | Tipo | Descripción |
|---|---|---|
| `is_read` | bool \| null | Filtrar por leídas/no leídas |
| `page` | int (≥1, default 1) | Página |
| `page_size` | int (1–100, default 20) | Tamaño de página |

**Response `200`**
```json
{
  "items": [ ...NotificationSchema ],
  "total": 5,
  "page": 1,
  "page_size": 20
}
```

---

### `GET /unread-count`

Devuelve el número de notificaciones no leídas. Diseñado para polling periódico desde el header del frontend.

**Response `200`**
```json
{ "unread_count": 3 }
```

---

### `POST /{notification_id}/read`

Marca una notificación individual como leída.

**Response `200`** — `NotificationSchema` con `is_read: true` y `read_at` poblado.

**Errores**
| Status | Detalle |
|---|---|
| 404 | Notificación no existe o no pertenece al usuario |

---

### `POST /read-all`

Marca todas las notificaciones no leídas del usuario como leídas.

**Response `200`**
```json
{ "updated": 3 }
```

---

## Schema de respuesta (`NotificationSchema`)

```json
{
  "id": "uuid",
  "notification_type": "debt_created",
  "title": "Nueva deuda registrada",
  "message": "Ana López registró que le debes 500 MXN.",
  "related_debt_id": "uuid",
  "related_triangulation_id": null,
  "is_read": false,
  "read_at": null,
  "created_at": "2026-05-06T10:00:00Z"
}
```

## Cómo se generan (interno)

Todas las notificaciones se crean a través de `notification_service.send(...)`, que simplemente inserta un registro en la tabla. No hay lógica de envío externo en esta versión — solo in-app.

La función acepta parámetros keyword-only para evitar errores de orden:

```python
await notification_service.send(
    db,
    recipient_id=user.id,
    notification_type="debt_created",
    title="...",
    message="...",
    related_debt_id=debt.id,       # opcional
    related_triangulation_id=None, # opcional
)
```
