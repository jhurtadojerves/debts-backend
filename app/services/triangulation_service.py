import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException, status

from app.models.debt import Debt
from app.models.triangulation import Triangulation, TriangulationVote
from app.models.user import User
from app.repositories.notification_repository import NotificationRepository
from app.repositories.triangulation_repository import TriangulationRepository
from app.schemas.debt import DebtSchema
from app.schemas.triangulation import (
    NetSettlementItem,
    PaginatedTriangulations,
    TriangulationSchema,
    VoteSchema,
)
from app.schemas.user import UserPublic


def _debt_to_schema(debt: Debt, current_user_id: uuid.UUID) -> DebtSchema:
    can_confirm = (
        debt.status == "pending"
        and debt.counterparty_id == current_user_id
        and debt.created_by_id != current_user_id
    )
    return DebtSchema(
        id=debt.id,
        created_by=debt.created_by,
        counterparty_email=debt.counterparty_email,
        counterparty=debt.counterparty,
        direction=debt.direction,
        amount=debt.amount,
        currency=debt.currency,
        description=debt.description,
        status=debt.status,
        confirmed_at=debt.confirmed_at,
        can_confirm=can_confirm,
        created_at=debt.created_at,
        updated_at=debt.updated_at,
    )


def _to_schema(t: Triangulation, current_user_id: uuid.UUID) -> TriangulationSchema:
    net = None
    if t.net_settlement:
        net = [NetSettlementItem(**item) for item in t.net_settlement]
    return TriangulationSchema(
        id=t.id,
        proposed_by=t.proposed_by,
        status=t.status,
        debts=[_debt_to_schema(d, current_user_id) for d in t.debts],
        votes=[VoteSchema(voter=v.voter, vote=v.vote, voted_at=v.voted_at) for v in t.votes],
        net_settlement=net,
        proposed_at=t.proposed_at,
        settled_at=t.settled_at,
        created_at=t.created_at,
    )


def _participants(debts: list[Debt]) -> set[uuid.UUID]:
    ids: set[uuid.UUID] = set()
    for d in debts:
        ids.add(d.created_by_id)
        if d.counterparty_id:
            ids.add(d.counterparty_id)
    return ids


def _creditor_of(d: Debt) -> uuid.UUID:
    return d.created_by_id if d.direction == "they_owe_me" else d.counterparty_id  # type: ignore[return-value]


def _debtor_of(d: Debt) -> uuid.UUID:
    return d.created_by_id if d.direction == "i_owe" else d.counterparty_id  # type: ignore[return-value]


def _compute_net_settlement(debts: list[Debt], users: dict[uuid.UUID, User]) -> list[dict]:
    flows: dict[tuple[uuid.UUID, uuid.UUID], Decimal] = {}
    for d in debts:
        debtor_id = _debtor_of(d)
        creditor_id = _creditor_of(d)
        key = (debtor_id, creditor_id)
        flows[key] = flows.get(key, Decimal("0")) + Decimal(str(d.amount))

    balance: dict[uuid.UUID, Decimal] = {}
    for (frm, to), amt in flows.items():
        balance[frm] = balance.get(frm, Decimal("0")) - amt
        balance[to] = balance.get(to, Decimal("0")) + amt

    debtors = [(uid, -bal) for uid, bal in balance.items() if bal < 0]
    creditors = [(uid, bal) for uid, bal in balance.items() if bal > 0]
    result = []
    i, j = 0, 0
    while i < len(debtors) and j < len(creditors):
        d_id, d_amt = debtors[i]
        c_id, c_amt = creditors[j]
        transfer = min(d_amt, c_amt)
        result.append({
            "from_user": UserPublic.model_validate(users[d_id]).model_dump(mode="json"),
            "to_user": UserPublic.model_validate(users[c_id]).model_dump(mode="json"),
            "amount": str(transfer),
            "currency": debts[0].currency,
        })
        debtors[i] = (d_id, d_amt - transfer)
        creditors[j] = (c_id, c_amt - transfer)
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1
    return result


class TriangulationService:
    def __init__(self, tri_repo: TriangulationRepository, notif_repo: NotificationRepository) -> None:
        self.tri_repo = tri_repo
        self.notif_repo = notif_repo

    async def get_triangulations(
        self, current_user: User, *, page: int = 1, page_size: int = 20
    ) -> PaginatedTriangulations:
        rows, total = await self.tri_repo.get_for_user(current_user.id, page=page, page_size=page_size)
        return PaginatedTriangulations(
            items=[_to_schema(t, current_user.id) for t in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_triangulation(
        self, triangulation_id: uuid.UUID, current_user: User
    ) -> TriangulationSchema:
        t = await self.tri_repo.get_with_relations(triangulation_id)
        if not t:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Triangulation not found")
        if current_user.id not in _participants(t.debts):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant")
        return _to_schema(t, current_user.id)

    async def propose(
        self, current_user: User, debt_ids: list[uuid.UUID]
    ) -> TriangulationSchema:
        from app.repositories.debt_repository import DebtRepository

        debt_repo = DebtRepository(self.tri_repo.db)
        debts = await debt_repo.get_many_by_ids(debt_ids)

        if len(debts) != 3:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Need exactly 3 valid debts")

        for d in debts:
            if d.status != "confirmed":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Debt {d.id} must be confirmed before triangulation")
            if not d.counterparty_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Debt {d.id} counterparty is not a registered user")

        participants = _participants(list(debts))
        if current_user.id not in participants:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant in any debt")

        for i in range(3):
            if _creditor_of(debts[i]) != _debtor_of(debts[(i + 1) % 3]):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Debts do not form a valid directed cycle")

        t = Triangulation(
            proposed_by_id=current_user.id,
            status="pending",
            proposed_at=datetime.now(UTC),
        )
        await self.tri_repo.save(t)

        for d in debts:
            self.tri_repo.add_debt_link(t.id, d.id)

        for uid in participants:
            if uid != current_user.id:
                self.notif_repo.create(
                    recipient_id=uid,
                    notification_type="triangulation_proposed",
                    title="Triangulation proposed",
                    message=f"{current_user.full_name} proposed a triangulation for 3 debts. Review and vote.",
                    related_triangulation_id=t.id,
                )

        await self.tri_repo.commit()
        return _to_schema(await self.tri_repo.reload(t.id), current_user.id)

    async def vote(
        self, triangulation_id: uuid.UUID, current_user: User, vote_value: str
    ) -> TriangulationSchema:
        t = await self.tri_repo.get_with_relations(triangulation_id)
        if not t:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Triangulation not found")
        if t.status != "pending":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Voting is closed")

        participants = _participants(t.debts)
        if current_user.id not in participants:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant")

        if any(v.voter_id == current_user.id for v in t.votes):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already voted")

        new_vote = TriangulationVote(
            triangulation_id=t.id,
            voter_id=current_user.id,
            vote=vote_value,
            voted_at=datetime.now(UTC),
        )
        self.tri_repo.add_vote(new_vote)
        await self.tri_repo.flush()

        all_votes = list(t.votes) + [new_vote]

        if any(v.vote == "reject" for v in all_votes):
            t.status = "rejected"
            for uid in participants:
                self.notif_repo.create(
                    recipient_id=uid,
                    notification_type="triangulation_vote",
                    title="Triangulation rejected",
                    message="A participant rejected the triangulation proposal.",
                    related_triangulation_id=t.id,
                )
        elif len(all_votes) == len(participants):
            users_map = {u.id: u for d in t.debts for u in [d.created_by, d.counterparty] if u}
            t.net_settlement = _compute_net_settlement(list(t.debts), users_map)
            t.status = "agreed"
            t.settled_at = datetime.now(UTC)
            for d in t.debts:
                d.status = "settled"
            for uid in participants:
                self.notif_repo.create(
                    recipient_id=uid,
                    notification_type="triangulation_settled",
                    title="Triangulation agreed",
                    message="All participants agreed. Debts have been settled with the calculated net settlement.",
                    related_triangulation_id=t.id,
                )
        else:
            voted_ids = {v.voter_id for v in all_votes}
            for uid in participants - voted_ids:
                self.notif_repo.create(
                    recipient_id=uid,
                    notification_type="triangulation_vote",
                    title="Vote received",
                    message=f"{current_user.full_name} voted on the triangulation. Your vote is pending.",
                    related_triangulation_id=t.id,
                )

        await self.tri_repo.commit()
        return _to_schema(await self.tri_repo.reload(triangulation_id), current_user.id)
