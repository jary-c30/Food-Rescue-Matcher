from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Donor
from app.schemas import DonorCreate, DonorRead

router = APIRouter(prefix="/donors", tags=["donors"])


@router.post("", response_model=DonorRead, status_code=status.HTTP_201_CREATED)
def create_donor(payload: DonorCreate, db: Annotated[Session, Depends(get_db)]) -> Donor:
    donor = Donor(**payload.model_dump())
    db.add(donor)
    db.commit()
    return donor
