from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Recipient
from app.schemas import RecipientCreate, RecipientRead

router = APIRouter(prefix="/recipients", tags=["recipients"])


@router.post("", response_model=RecipientRead, status_code=status.HTTP_201_CREATED)
def create_recipient(payload: RecipientCreate, db: Annotated[Session, Depends(get_db)]) -> Recipient:
    data = payload.model_dump()
    data["accepted_categories"] = [category.value for category in payload.accepted_categories]
    recipient = Recipient(**data)
    db.add(recipient)
    db.commit()
    return recipient


@router.get("", response_model=list[RecipientRead])
def list_recipients(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Recipient]:
    # Ordered by id so that paging is stable: without it, pages could repeat or skip rows.
    return list(db.scalars(select(Recipient).order_by(Recipient.id).limit(limit).offset(offset)))


@router.get("/{recipient_id}", response_model=RecipientRead)
def get_recipient(recipient_id: int, db: Annotated[Session, Depends(get_db)]) -> Recipient:
    recipient = db.get(Recipient, recipient_id)
    if recipient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipient not found")
    return recipient
