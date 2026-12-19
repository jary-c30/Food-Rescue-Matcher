from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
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


@router.get("/{donor_id}", response_model=DonorRead)
def get_donor(donor_id: int, db: Annotated[Session, Depends(get_db)]) -> Donor:
    donor = db.get(Donor, donor_id)
    if donor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Donor not found")
    return donor
