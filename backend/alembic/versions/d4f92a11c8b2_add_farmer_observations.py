"""add_farmer_observations

Revision ID: d4f92a11c8b2
Revises: ac4eec925d5a
Create Date: 2026-12-04 08:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d4f92a11c8b2"
down_revision: Union[str, Sequence[str], None] = "ac4eec925d5a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create farmer_observations table for field reports and assumption corrections."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "farmer_observations" not in inspector.get_table_names():
        op.create_table(
            "farmer_observations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("field_id", sa.Integer(), nullable=False),
            sa.Column("observation_type", sa.String(length=48), nullable=False),
            sa.Column("observed_value", sa.Float(), nullable=True),
            sa.Column("observed_text", sa.Text(), nullable=True),
            sa.Column("unit", sa.String(length=32), nullable=True),
            sa.Column("payload_json", sa.Text(), nullable=True),
            sa.Column("source_label", sa.String(length=128), nullable=True),
            sa.Column("information_type", sa.String(length=32), nullable=True),
            sa.Column("recorded_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["field_id"], ["fields.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_farmer_observations_id", "farmer_observations", ["id"], unique=False)
        op.create_index("ix_farmer_observations_user_id", "farmer_observations", ["user_id"], unique=False)
        op.create_index("ix_farmer_observations_field_id", "farmer_observations", ["field_id"], unique=False)
        op.create_index("ix_farmer_observations_observation_type", "farmer_observations", ["observation_type"], unique=False)
        op.create_index("ix_farmer_observations_recorded_at", "farmer_observations", ["recorded_at"], unique=False)


def downgrade() -> None:
    """Drop farmer_observations table."""
    op.drop_index("ix_farmer_observations_recorded_at", table_name="farmer_observations")
    op.drop_index("ix_farmer_observations_observation_type", table_name="farmer_observations")
    op.drop_index("ix_farmer_observations_field_id", table_name="farmer_observations")
    op.drop_index("ix_farmer_observations_user_id", table_name="farmer_observations")
    op.drop_index("ix_farmer_observations_id", table_name="farmer_observations")
    op.drop_table("farmer_observations")
