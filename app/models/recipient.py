from sqlalchemy import CheckConstraint, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.enums import FoodCategory
from app.models.mixins import OrganizationMixin

_ALL_CATEGORIES_SQL = ", ".join(f"'{c.value}'" for c in FoodCategory)


class Recipient(OrganizationMixin, Base):
    __tablename__ = "recipients"
    # A Postgres array cannot hold a Python enum with a CHECK per element, so the
    # database enforces "not empty" and "only known categories" with these two rules.
    __table_args__ = (
        CheckConstraint("cardinality(accepted_categories) > 0", name="recipient_has_categories"),
        CheckConstraint(
            f"accepted_categories <@ ARRAY[{_ALL_CATEGORIES_SQL}]::text[]",
            name="recipient_valid_categories",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    capacity_lbs: Mapped[float | None] = mapped_column()
    # Category values as plain strings, e.g. ["bread", "produce"].
    accepted_categories: Mapped[list[str]] = mapped_column(ARRAY(Text))
