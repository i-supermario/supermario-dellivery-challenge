"""brand settings in the database (replaces brands.yaml)

Revision ID: 7c1e4b2a9d10
Revises: 502cfdc59b7b
Create Date: 2026-12-26 12:00:00

"""
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = '7c1e4b2a9d10'
down_revision: str | Sequence[str] | None = '502cfdc59b7b'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The brands that were in brands.yaml, so behaviour does not change on deploy.
SEED = [
    {"brand": "Wakefit", "tone": "formal", "allowed_actions": None},
    {"brand": "Lenskart Lite", "tone": "formal", "allowed_actions": None},
    {"brand": "Bombay Shaving Co", "tone": "friendly", "allowed_actions": None},
    {"brand": "Sugar Cosmetics", "tone": None, "allowed_actions": ["reattempt", "address", "rto"]},
]


def upgrade() -> None:
    table = op.create_table(
        'brand_settings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('brand', sa.String(length=100), nullable=False),
        sa.Column('tone', sa.String(length=20), nullable=True),
        sa.Column('allowed_actions', sa.JSON(), nullable=True),
        sa.Column('languages', sa.JSON(), nullable=True),
        sa.Column('updated_by', sa.String(length=100), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('brand'),
    )
    now = datetime.now(UTC).replace(tzinfo=None)
    op.bulk_insert(table, [{**row, "languages": None, "updated_by": "migration", "updated_at": now} for row in SEED])


def downgrade() -> None:
    op.drop_table('brand_settings')
