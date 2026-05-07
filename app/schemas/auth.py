from pydantic import BaseModel, EmailStr


class RegisterInput(BaseModel):
    email: EmailStr
    full_name: str
    password: str


class LoginInput(BaseModel):
    email: EmailStr
    password: str


class RefreshInput(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
