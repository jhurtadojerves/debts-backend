# Feature: Deudas

Gestión de deudas entre usuarios. Cada deuda tiene una dirección que indica quién debe a quién desde la perspectiva del creador.

## Modelo

| Campo | Tipo | Descripción |
|---|---|---|
| `id` | UUID | PK |
| `created_by_id` | UUID | Usuario que registró la deuda |
| `counterparty_email` | string | Email de la otra parte (siempre guardado) |
| `counterparty_id` | UUID \| null | FK al usuario contraparte si está registrado |
| `direction` | enum | `i_owe` o `they_owe_me` |
| `amount` | decimal | Monto positivo (hasta 14 dígitos, 2 decimales) |
| `currency` | string | Código ISO 4217, default `MXN` |
| `description` | text | Descripción de la deuda |
| `status` | enum | `pending` → `confirmed` → `settled` |
| `confirmed_at` | datetime \| null | Cuándo la contraparte confirmó |

### Dirección

- `i_owe` — el creador le debe a la contraparte
- `they_owe_me` — la contraparte le debe al creador

### Estado

```
pending → confirmed → settled
```

- `pending`: recién creada, esperando confirmación de la contraparte
- `confirmed`: la contraparte la confirmó
- `settled`: liquidada (cualquiera de los dos puede marcarla así), o bien resuelta por triangulación

## Privacidad

Un usuario solo puede ver deudas donde sea creador **o** contraparte registrada:

```sql
WHERE created_by_id = :me OR counterparty_id = :me
```

## Endpoints

Base path: `/api/v1/debts` — todos requieren `Authorization: Bearer <token>`

---

### `GET /`

Lista las deudas accesibles para el usuario autenticado.

**Query params**

| Param | Tipo | Descripción |
|---|---|---|
| `direction` | `i_owe` \| `they_owe_me` | Filtrar por dirección |
| `status` | `pending` \| `confirmed` \| `settled` | Filtrar por estado |
| `page` | int (≥1, default 1) | Página |
| `page_size` | int (1–100, default 20) | Tamaño de página |

**Response `200`**
```json
{
  "items": [ ...DebtSchema ],
  "total": 42,
  "page": 1,
  "page_size": 20
}
```

---

### `POST /`

Crea una nueva deuda.

**Request**
```json
{
  "counterparty_email": "bob@example.com",
  "direction": "i_owe",
  "amount": "500.00",
  "currency": "MXN",
  "description": "Cena del viernes"
}
```

**Response `201`** — `DebtSchema`

**Efectos secundarios**
- Si `counterparty_email` pertenece a un usuario registrado: se asigna `counterparty_id` y se envía una notificación `debt_created` a esa persona.

**Errores**
| Status | Detalle |
|---|---|
| 422 | `amount` ≤ 0 |

---

### `GET /{debt_id}`

Devuelve una deuda por ID.

Solo accesible si el usuario es creador o contraparte.

**Response `200`** — `DebtSchema`

**Errores**
| Status | Detalle |
|---|---|
| 404 | `Debt not found` |

---

### `POST /{debt_id}/confirm`

La contraparte confirma que la deuda es correcta.

**Reglas**
- Solo puede confirmarla el usuario cuyo `id == counterparty_id`
- La deuda debe estar en estado `pending`

**Response `200`** — `DebtSchema` con `status: "confirmed"`

**Efectos secundarios**
- Notificación `debt_confirmed` al creador.

**Errores**
| Status | Detalle |
|---|---|
| 403 | `Not your debt to confirm` |
| 404 | `Debt not found` |
| 409 | `Debt is not pending` |

---

### `PATCH /{debt_id}/settle`

Marca la deuda como liquidada. Puede hacerlo cualquiera de los dos participantes.

**Response `200`** — `DebtSchema` con `status: "settled"`

**Errores**
| Status | Detalle |
|---|---|
| 403 | `Not a participant` |
| 404 | `Debt not found` |
| 409 | `Already settled` |

---

## Schema de respuesta (`DebtSchema`)

```json
{
  "id": "uuid",
  "created_by": { "id": "uuid", "email": "...", "full_name": "..." },
  "counterparty_email": "bob@example.com",
  "counterparty": { "id": "uuid", "email": "...", "full_name": "..." } | null,
  "direction": "i_owe",
  "amount": "500.00",
  "currency": "MXN",
  "description": "Cena del viernes",
  "status": "pending",
  "confirmed_at": null,
  "can_confirm": false,
  "created_at": "2026-05-06T10:00:00Z",
  "updated_at": "2026-05-06T10:00:00Z"
}
```

### Campo `can_confirm`

Computado por el backend. Es `true` cuando:
- `status == "pending"`
- El usuario autenticado es la contraparte (`counterparty_id == current_user.id`)
- El usuario autenticado no es también el creador

El frontend puede usarlo directamente para mostrar u ocultar el botón de confirmar.
