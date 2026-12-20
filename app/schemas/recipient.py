from pydantic import Field, field_validator

from app.core.enums import FoodCategory
from app.schemas.organization import OrganizationBase, OrganizationRead


class RecipientBase(OrganizationBase):
    """Fields shared by input and output. Input-only rules live on RecipientCreate."""

    capacity_lbs: float | None = None
    accepted_categories: list[FoodCategory]


class RecipientCreate(RecipientBase):
    capacity_lbs: float | None = Field(default=None, gt=0)
    accepted_categories: list[FoodCategory] = Field(min_length=1)

    @field_validator("accepted_categories")
    @classmethod
    def drop_duplicates(cls, value: list[FoodCategory]) -> list[FoodCategory]:
        return list(dict.fromkeys(value))  # keeps the first occurrence, preserves order


class RecipientRead(RecipientBase, OrganizationRead):
    pass
