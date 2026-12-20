"""add food categories

Revision ID: e048b50cec78
Revises: 1ca72526aa63
Create Date: 2026-12-19 21:40:30.775462

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'e048b50cec78'
down_revision: str | Sequence[str] | None = '1ca72526aa63'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Spelled out (not imported from the app) so this migration never changes if the app's list does.
CATEGORIES = "'bread', 'produce', 'dairy', 'prepared', 'packaged'"


def upgrade() -> None:
    """Upgrade schema."""
    # Existing donations have no category, so they start as 'packaged'. The temporary
    # server_default fills them in; it is dropped right after so new rows must choose one.
    op.add_column(
        'donations',
        sa.Column('food_category', sa.String(length=20), server_default='packaged', nullable=False),
    )
    op.alter_column('donations', 'food_category', server_default=None)
    op.create_check_constraint('foodcategory', 'donations', f'food_category IN ({CATEGORIES})')

    # Existing recipients were never restricted, so they keep accepting everything.
    op.add_column(
        'recipients',
        sa.Column(
            'accepted_categories',
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text(f'ARRAY[{CATEGORIES}]::text[]'),
            nullable=False,
        ),
    )
    op.alter_column('recipients', 'accepted_categories', server_default=None)
    op.create_check_constraint(
        'recipient_has_categories', 'recipients', 'cardinality(accepted_categories) > 0'
    )
    op.create_check_constraint(
        'recipient_valid_categories',
        'recipients',
        f'accepted_categories <@ ARRAY[{CATEGORIES}]::text[]',
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('recipient_valid_categories', 'recipients', type_='check')
    op.drop_constraint('recipient_has_categories', 'recipients', type_='check')
    op.drop_column('recipients', 'accepted_categories')
    op.drop_constraint('foodcategory', 'donations', type_='check')
    op.drop_column('donations', 'food_category')
