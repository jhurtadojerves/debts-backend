import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr


class UserPublic(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str

    model_config = {"from_attributes": True}


class UserMe(UserPublic):
    is_active: bool
    created_at: datetime


class UpdateMeInput(BaseModel):
    full_name: str | None = None
