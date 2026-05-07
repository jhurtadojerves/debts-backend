import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.debt import DebtSchema
from app.schemas.user import UserPublic


class ProposeTriangulationInput(BaseModel):
    debt_ids: list[uuid.UUID]

    def model_post_init(self, _: object) -> None:
        if len(self.debt_ids) != 3:
            raise ValueError("exactly 3 debt_ids required")


class VoteInput(BaseModel):
    vote: str

    def model_post_init(self, _: object) -> None:
        if self.vote not in ("agree", "reject"):
            raise ValueError("vote must be 'agree' or 'reject'")


class VoteSchema(BaseModel):
    voter: UserPublic
    vote: str
    voted_at: datetime

    model_config = {"from_attributes": True}


class NetSettlementItem(BaseModel):
    from_user: UserPublic
    to_user: UserPublic
    amount: str
    currency: str


class TriangulationSchema(BaseModel):
    id: uuid.UUID
    proposed_by: UserPublic
    status: str
    debts: list[DebtSchema]
    votes: list[VoteSchema]
    net_settlement: list[NetSettlementItem] | None
    proposed_at: datetime
    settled_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedTriangulations(BaseModel):
    items: list[TriangulationSchema]
    total: int
    page: int
    page_size: int
