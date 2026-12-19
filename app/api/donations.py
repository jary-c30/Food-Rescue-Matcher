from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import DonationStatus
from app.models import Donation, Donor
from app.schemas import DonationCreate, DonationRead, DonationStatusUpdate
from app.services.donation_status import can_transition

router = APIRouter(prefix="/donations", tags=["donations"])


@router.post("", response_model=DonationRead, status_code=status.HTTP_201_CREATED)
def create_donation(payload: DonationCreate, db: Annotated[Session, Depends(get_db)]) -> Donation:
    # Check first so the client gets a clear 404 instead of a raw foreign-key error.
    if db.get(Donor, payload.donor_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Donor not found")
    donation = Donation(**payload.model_dump())
    db.add(donation)
    db.commit()
    return donation


@router.get("", response_model=list[DonationRead])
def list_donations(
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[DonationStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Donation]:
    query = select(Donation).order_by(Donation.id).limit(limit).offset(offset)
    if status_filter is not None:
        query = query.where(Donation.status == status_filter)
    return list(db.scalars(query))


@router.get("/{donation_id}", response_model=DonationRead)
def get_donation(donation_id: int, db: Annotated[Session, Depends(get_db)]) -> Donation:
    donation = db.get(Donation, donation_id)
    if donation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Donation not found")
    return donation


@router.patch("/{donation_id}/status", response_model=DonationRead)
def update_donation_status(
    donation_id: int, payload: DonationStatusUpdate, db: Annotated[Session, Depends(get_db)]
) -> Donation:
    donation = db.get(Donation, donation_id)
    if donation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Donation not found")
    if not can_transition(donation.status, payload.status):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot change status from '{donation.status.value}' to '{payload.status.value}'",
        )
    donation.status = payload.status
    db.commit()
    return donation
