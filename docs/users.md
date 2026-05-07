# Feature: Usuarios

Gestión del perfil del usuario autenticado.

## Modelo

| Campo | Tipo | Descripción |
|---|---|---|
| `id` | UUID | PK |
| `email` | string | Único, inmutable tras el registro |
| `full_name` | string | Nombre visible |
| `hashed_password` | string | bcrypt, nunca expuesto en respuestas |
| `is_active` | bool | `true` por defecto |
| `created_at` | datetime | |
| `updated_at` | datetime | |

## Endpoints

Base path: `/api/v1/users` — todos requieren `Authorization: Bearer <token>`

---

### `GET /me`

Devuelve el perfil del usuario autenticado.

**Response `200`**
```json
{
  "id": "uuid",
  "email": "ana@example.com",
  "full_name": "Ana López",
  "is_active": true,
  "created_at": "2026-05-06T10:00:00Z"
}
```

---

### `PATCH /me`

Actualiza el perfil. Solo `full_name` es editable (el email no cambia tras el registro).

**Request**
```json
{ "full_name": "Ana L. Gómez" }
```

Todos los campos son opcionales; los omitidos no se modifican.

**Response `200`** — mismo schema que `GET /me`

---

## Schema público (`UserPublic`)

Usado como campo embebido en respuestas de deudas, triangulaciones y votos:

```json
{
  "id": "uuid",
  "email": "ana@example.com",
  "full_name": "Ana López"
}
```
