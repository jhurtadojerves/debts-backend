# Backend — Documentación de features

API REST construida con FastAPI + SQLAlchemy async + PostgreSQL.

Base URL: `http://localhost:8000/api/v1`

Swagger UI interactivo: `http://localhost:8000/docs`

## Features

| Feature | Descripción | Doc |
|---|---|---|
| Autenticación | Registro, login y refresh con JWT | [auth.md](auth.md) |
| Usuarios | Perfil del usuario autenticado | [users.md](users.md) |
| Deudas | Registro, confirmación y liquidación de deudas | [debts.md](debts.md) |
| Notificaciones | Notificaciones in-app por eventos | [notifications.md](notifications.md) |
| Triangulación | Simplificación de ciclos de deuda entre 3 usuarios | [triangulations.md](triangulations.md) |

## Autenticación

Todos los endpoints excepto `/auth/register`, `/auth/login` y `/auth/refresh` requieren:

```
Authorization: Bearer <access_token>
```

## Paginación

Los endpoints de listado comparten el mismo esquema:

**Query params**: `page` (default 1), `page_size` (default 20, máx 100)

**Response**:
```json
{
  "items": [...],
  "total": 42,
  "page": 1,
  "page_size": 20
}
```

## Errores comunes

| Status | Significado |
|---|---|
| 401 | Token ausente, inválido o expirado |
| 403 | Autenticado pero sin permiso sobre el recurso |
| 404 | Recurso no encontrado (o no visible para el usuario) |
| 409 | Conflicto de estado (ej. deuda ya confirmada) |
| 422 | Error de validación en el body |
