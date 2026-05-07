# Feature: Autenticación

Autenticación basada en JWT con access token (corta duración) y refresh token (larga duración).

## Endpoints

Base path: `/api/v1/auth`

---

### `POST /register`

Registra un nuevo usuario y devuelve tokens.

Al registrarse, se hace backfill automático: cualquier deuda existente que referencie el email del nuevo usuario obtiene su `counterparty_id` actualizado.

**Request**
```json
{
  "email": "ana@example.com",
  "full_name": "Ana López",
  "password": "secreto123"
}
```

**Response `201`**
```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer"
}
```

**Errores**
| Status | Detalle |
|---|---|
| 409 | `Email already registered` |

---

### `POST /login`

Autentica un usuario existente.

**Request**
```json
{
  "email": "ana@example.com",
  "password": "secreto123"
}
```

**Response `200`**
```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer"
}
```

**Errores**
| Status | Detalle |
|---|---|
| 401 | `Incorrect email or password` |
| 403 | `Inactive user` |

---

### `POST /refresh`

Rota los tokens usando el refresh token actual.

**Request**
```json
{
  "refresh_token": "<jwt>"
}
```

**Response `200`** — misma forma que login.

**Errores**
| Status | Detalle |
|---|---|
| 401 | `Invalid refresh token` |
| 401 | `User not found` |

---

## Tokens

| Token | Expiración (default) | Claim `type` |
|---|---|---|
| access | 15 minutos | `access` |
| refresh | 7 días | `refresh` |

Los valores se configuran en `.env` con `ACCESS_TOKEN_EXPIRE_MINUTES` y `REFRESH_TOKEN_EXPIRE_DAYS`.

Algoritmo: HS256. Clave: `SECRET_KEY` en `.env`.

## Backfill al registrarse

```
UPDATE debts SET counterparty_id = :new_user_id
WHERE counterparty_email = :email AND counterparty_id IS NULL
```

Esto conecta retroactivamente deudas ya registradas con el nuevo usuario, habilitando notificaciones y confirmaciones.
