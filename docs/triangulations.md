# Feature: Triangulación de deudas

Mecanismo para simplificar ciclos de deudas entre tres usuarios. Si A le debe a B, B le debe a C, y C le debe a A, se puede proponer triangular las tres deudas para calcular un net settlement con menos transferencias.

## Requisitos para triangular

1. Las tres deudas deben estar en estado `confirmed`
2. Las tres contrapartes deben ser usuarios registrados (`counterparty_id` no nulo en las tres)
3. Las deudas deben formar un **ciclo dirigido**: el acreedor de la deuda N debe ser el deudor de la deuda N+1 (mod 3)
4. El proponente debe ser participante en al menos una de las tres deudas

## Flujo

```
proponer → votar (todos) → acordado o rechazado
```

- En cuanto cualquier participante vota `reject`: la triangulación pasa a `rejected` inmediatamente (las deudas no cambian)
- Cuando todos los participantes votan `agree`: se calcula el net settlement, la triangulación pasa a `agreed` y las tres deudas a `settled`
- Cada participante puede votar una sola vez

## Modelo

### `triangulations`

| Campo | Tipo | Descripción |
|---|---|---|
| `id` | UUID | PK |
| `proposed_by_id` | UUID | Usuario que propuso |
| `status` | enum | `pending` → `agreed` \| `rejected` |
| `net_settlement` | JSON \| null | Lista de transferencias simplificadas |
| `proposed_at` | datetime | Cuándo se propuso |
| `settled_at` | datetime \| null | Cuándo se acordó |

### `triangulation_debts`

Tabla M2M que enlaza una triangulación con sus 3 deudas.

### `triangulation_votes`

| Campo | Tipo | Descripción |
|---|---|---|
| `triangulation_id` | UUID | FK |
| `voter_id` | UUID | FK al usuario |
| `vote` | `agree` \| `reject` | |
| `voted_at` | datetime | |

Restricción: `UNIQUE(triangulation_id, voter_id)` — un voto por persona.

## Endpoints

Base path: `/api/v1/triangulations` — todos requieren `Authorization: Bearer <token>`

---

### `GET /`

Lista las triangulaciones en las que el usuario es participante (como creador o contraparte en alguna de las deudas incluidas).

**Query params**: `page`, `page_size` (mismos que debts)

**Response `200`** — `PaginatedTriangulations`

---

### `POST /`

Propone una nueva triangulación.

**Request**
```json
{
  "debt_ids": ["uuid-1", "uuid-2", "uuid-3"]
}
```

**Validaciones**
- Exactamente 3 IDs
- Las 3 deudas deben existir y estar `confirmed`
- Las 3 deben tener `counterparty_id` (usuarios registrados)
- El proponente debe participar en al menos una
- Deben formar un ciclo: `creditor(debt[0]) == debtor(debt[1])`, `creditor(debt[1]) == debtor(debt[2])`, `creditor(debt[2]) == debtor(debt[0])`

**Response `201`** — `TriangulationSchema`

**Efectos secundarios**
- Notificación `triangulation_proposed` a todos los participantes excepto el proponente.

**Errores**
| Status | Detalle |
|---|---|
| 400 | `Need exactly 3 valid debts` |
| 400 | `Debt {id} must be confirmed before triangulation` |
| 400 | `Debt {id} counterparty is not a registered user` |
| 400 | `Debts do not form a valid directed cycle` |
| 403 | `Not a participant in any debt` |

---

### `GET /{triangulation_id}`

Devuelve el detalle de una triangulación.

Solo accesible si el usuario es participante.

**Response `200`** — `TriangulationSchema`

**Errores**
| Status | Detalle |
|---|---|
| 403 | `Not a participant` |
| 404 | `Triangulation not found` |

---

### `POST /{triangulation_id}/vote`

Emite el voto del usuario autenticado.

**Request**
```json
{ "vote": "agree" }
```
o
```json
{ "vote": "reject" }
```

**Reglas**
- La triangulación debe estar en `pending`
- El usuario debe ser participante
- Solo un voto por usuario

**Response `200`** — `TriangulationSchema` con el estado actualizado

**Efectos secundarios según resultado**

| Resultado | Qué pasa |
|---|---|
| No todos han votado aún | Notificación `triangulation_vote` a los que faltan |
| Todos votaron `agree` | `status → agreed`, deudas → `settled`, `net_settlement` calculado, notificación `triangulation_settled` a todos |
| Alguno votó `reject` | `status → rejected`, notificación `triangulation_vote` a todos |

**Errores**
| Status | Detalle |
|---|---|
| 403 | `Not a participant` |
| 404 | `Triangulation not found` |
| 409 | `Voting is closed` |
| 409 | `Already voted` |

---

## Schema de respuesta (`TriangulationSchema`)

```json
{
  "id": "uuid",
  "proposed_by": { "id": "uuid", "email": "...", "full_name": "..." },
  "status": "pending",
  "debts": [ ...DebtSchema ],
  "votes": [
    { "voter": { "id": "uuid", "email": "...", "full_name": "..." }, "vote": "agree", "voted_at": "..." }
  ],
  "net_settlement": null,
  "proposed_at": "2026-05-06T10:00:00Z",
  "settled_at": null,
  "created_at": "2026-05-06T10:00:00Z"
}
```

### Campo `net_settlement` (cuando `status == "agreed"`)

```json
[
  {
    "from_user": { "id": "uuid", "email": "...", "full_name": "..." },
    "to_user":   { "id": "uuid", "email": "...", "full_name": "..." },
    "amount": "20.00",
    "currency": "MXN"
  }
]
```

## Algoritmo de net settlement

Se usa un algoritmo greedy de balance neto:

1. Calcular el flujo neto de cada usuario: suma de lo que debe menos suma de lo que le deben
2. Separar en deudores (balance negativo) y acreedores (balance positivo)
3. Emparejarlos greedily hasta cancelar todos los balances

**Ejemplo:**
- A debe a B $100, B debe a C $150, C debe a A $80
- Balance neto: A = -20, B = -50, C = +70
- Net settlement: A→C $20, B→C $50 (2 transferencias en lugar de 3)
