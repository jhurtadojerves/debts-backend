# Backend — Plan de implementación

## Tech stack

- Python 3.12
- FastAPI
- SQLAlchemy 2.0 (async + asyncpg)
- Alembic (migraciones)
- uv (manejo de dependencias)
- PostgreSQL 16
- Docker

## Estructura de carpetas

```
backend/
├── pyproject.toml
├── uv.lock
├── .env.example
├── .env
├── Dockerfile
├── alembic.ini
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       ├── 0001_create_users.py
│       ├── 0002_create_debts.py
│       ├── 0003_create_notifications.py
│       └── 0004_create_triangulations.py
├── app/
│   ├── main.py
│   ├── core/
│   │   ├── config.py        # Settings con pydantic-settings
│   │   ├── database.py      # Async engine + get_db dependency
│   │   ├── security.py      # JWT + bcrypt
│   │   └── dependencies.py  # get_current_user
│   ├── models/
│   │   ├── base.py          # TimestampMixin + UUIDMixin
│   │   ├── user.py
│   │   ├── debt.py
│   │   ├── notification.py
│   │   └── triangulation.py
│   ├── schemas/             # Pydantic v2
│   │   ├── auth.py
│   │   ├── user.py
│   │   ├── debt.py
│   │   ├── notification.py
│   │   └── triangulation.py
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── debt_service.py
│   │   ├── notification_service.py
│   │   └── triangulation_service.py
│   └── routers/
│       ├── auth.py
│       ├── users.py
│       ├── debts.py
│       ├── notifications.py
│       └── triangulations.py
└── tests/
    ├── conftest.py
    ├── test_auth.py
    ├── test_debts.py
    ├── test_notifications.py
    └── test_triangulations.py
```

## Modelos de datos

### `users`
| Columna | Tipo | Restricciones |
|---|---|---|
| id | UUID | PK |
| email | VARCHAR(254) | UNIQUE NOT NULL |
| full_name | VARCHAR(200) | NOT NULL |
| hashed_password | VARCHAR(128) | NOT NULL |
| is_active | BOOLEAN | NOT NULL DEFAULT TRUE |
| created_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |
| updated_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |

### `debts`
| Columna | Tipo | Restricciones |
|---|---|---|
| id | UUID | PK |
| created_by_id | UUID | FK users.id NOT NULL |
| counterparty_email | VARCHAR(254) | NOT NULL |
| counterparty_id | UUID | FK users.id NULL — se rellena si el email existe |
| direction | VARCHAR(20) | NOT NULL ENUM('i_owe', 'they_owe_me') |
| amount | NUMERIC(14,2) | NOT NULL CHECK > 0 |
| currency | CHAR(3) | NOT NULL DEFAULT 'MXN' |
| description | TEXT | NOT NULL |
| status | VARCHAR(20) | NOT NULL DEFAULT 'pending' ENUM('pending','confirmed','settled') |
| confirmed_at | TIMESTAMPTZ | NULL |
| created_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |
| updated_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |

### `notifications`
| Columna | Tipo | Restricciones |
|---|---|---|
| id | UUID | PK |
| recipient_id | UUID | FK users.id NOT NULL |
| notification_type | VARCHAR(40) | NOT NULL ENUM('debt_created','debt_confirmed','triangulation_proposed','triangulation_vote','triangulation_settled') |
| title | VARCHAR(255) | NOT NULL |
| message | TEXT | NOT NULL |
| related_debt_id | UUID | FK debts.id NULL ON DELETE SET NULL |
| related_triangulation_id | UUID | FK triangulations.id NULL ON DELETE SET NULL |
| is_read | BOOLEAN | NOT NULL DEFAULT FALSE |
| read_at | TIMESTAMPTZ | NULL |
| created_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |

### `triangulations`
| Columna | Tipo | Restricciones |
|---|---|---|
| id | UUID | PK |
| proposed_by_id | UUID | FK users.id NOT NULL |
| status | VARCHAR(20) | NOT NULL DEFAULT 'pending' ENUM('pending','agreed','rejected','settled') |
| net_settlement | JSONB | NULL — resultado calculado al acordar |
| proposed_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |
| settled_at | TIMESTAMPTZ | NULL |
| created_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |
| updated_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |

### `triangulation_debts` (M2M)
| Columna | Tipo |
|---|---|
| triangulation_id | UUID FK |
| debt_id | UUID FK |

### `triangulation_votes`
| Columna | Tipo | Restricciones |
|---|---|---|
| id | UUID | PK |
| triangulation_id | UUID | FK NOT NULL |
| voter_id | UUID | FK users.id NOT NULL |
| vote | VARCHAR(10) | ENUM('agree','reject') |
| voted_at | TIMESTAMPTZ | NOT NULL DEFAULT now() |
| UNIQUE | (triangulation_id, voter_id) | |

## Endpoints (`/api/v1`)

### Auth
| Método | Path | Auth | Body |
|---|---|---|---|
| POST | `/auth/register` | No | `{email, full_name, password}` |
| POST | `/auth/login` | No | `{email, password}` |
| POST | `/auth/refresh` | No | `{refresh_token}` |

### Users
| Método | Path | Auth |
|---|---|---|
| GET | `/users/me` | Sí |
| PATCH | `/users/me` | Sí |

### Debts
| Método | Path | Auth | Notas |
|---|---|---|---|
| GET | `/debts` | Sí | Filtros: direction, status, page |
| POST | `/debts` | Sí | Crea deuda |
| GET | `/debts/{id}` | Sí | Solo si eres creador o contraparte |
| POST | `/debts/{id}/confirm` | Sí | Solo la contraparte |
| PATCH | `/debts/{id}/settle` | Sí | Cualquiera de los dos |

### Notifications
| Método | Path |
|---|---|
| GET | `/notifications` |
| GET | `/notifications/unread-count` |
| POST | `/notifications/{id}/read` |
| POST | `/notifications/read-all` |

### Triangulations
| Método | Path | Notas |
|---|---|---|
| GET | `/triangulations` | Las mías |
| POST | `/triangulations` | `{debt_ids: [3 UUIDs]}` |
| GET | `/triangulations/{id}` | |
| POST | `/triangulations/{id}/vote` | `{vote: "agree"\|"reject"}` |

## Lógica de negocio importante

### Privacidad de deudas
```python
WHERE created_by_id = current_user.id OR counterparty_id = current_user.id
```

### Al crear una deuda
1. Buscar `counterparty_email` en users
2. Si existe: poblar `counterparty_id` y enviar notificación `debt_created`

### Al registrarse un usuario
Hacer backfill: `UPDATE debts SET counterparty_id = user.id WHERE counterparty_email = user.email`
Luego enviar notificaciones pendientes.

### Triangulación
1. Validar que los 3 debts forman un ciclo dirigido (A→B, B→C, C→A)
2. Todos deben estar en status `confirmed`
3. Al votar: si todos votan `agree` → calcular net settlement, marcar debts como `settled`

### Net settlement (ejemplo)
- A debe a B $100, B debe a C $150, C debe a A $80
- Resultado: A→B $20, B→C $50 (2 transferencias en lugar de 3)

## Dependencias (`pyproject.toml`)

```toml
[project]
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "sqlalchemy[asyncio]>=2.0",
    "asyncpg>=0.29",
    "alembic>=1.13",
    "pydantic>=2.7",
    "pydantic-settings>=2.3",
    "passlib[bcrypt]>=1.7",
    "python-jose[cryptography]>=3.3",
    "python-multipart>=0.0.9",
]

[dependency-groups]
dev = [
    "pytest>=8",
    "pytest-asyncio>=0.23",
    "httpx>=0.27",
    "ruff>=0.4",
    "mypy>=1.10",
]
```

## Dockerfile

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen

COPY . .

EXPOSE 8000
```

## Orden de implementación

1. `pyproject.toml` + `.env.example`
2. `app/core/config.py`
3. `app/core/database.py`
4. `app/models/base.py` → `user.py` → `debt.py` → `notification.py` → `triangulation.py`
5. `app/models/__init__.py` (importa todos para Alembic)
6. `alembic/env.py` (configurar async)
7. Correr migraciones
8. `app/core/security.py` + `app/core/dependencies.py`
9. `app/schemas/`
10. `app/services/` (auth → notification → debt → triangulation)
11. `app/routers/`
12. `app/main.py`
13. `Dockerfile`
