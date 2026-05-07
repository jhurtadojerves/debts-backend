from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, debts, notifications, triangulations, users

app = FastAPI(title="Debts API", version="1.0.0")


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/v1/users", tags=["users"])
app.include_router(debts.router, prefix="/api/v1/debts", tags=["debts"])
app.include_router(notifications.router, prefix="/api/v1/notifications", tags=["notifications"])
app.include_router(triangulations.router, prefix="/api/v1/triangulations", tags=["triangulations"])
