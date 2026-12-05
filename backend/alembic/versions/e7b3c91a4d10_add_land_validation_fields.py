"""add_land_validation_fields

Revision ID: e7b3c91a4d10
Revises: d4f92a11c8b2
Create Date: 2026-12-04 10:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e7b3c91a4d10"
down_revision: Union[str, Sequence[str], None] = "d4f92a11c8b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add land suitability validation columns on fields and field_validations table."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    field_cols = {c["name"] for c in inspector.get_columns("fields")}
    with op.batch_alter_table("fields") as batch_op:
        if "land_validation_status" not in field_cols:
            batch_op.add_column(sa.Column("land_validation_status", sa.String(length=32), nullable=True, server_default="UNCERTAIN"))
        if "land_validation_confidence" not in field_cols:
            batch_op.add_column(sa.Column("land_validation_confidence", sa.String(length=24), nullable=True, server_default="LOW"))
        if "land_validation_score" not in field_cols:
            batch_op.add_column(sa.Column("land_validation_score", sa.Float(), nullable=True))
        if "land_validated_at" not in field_cols:
            batch_op.add_column(sa.Column("land_validated_at", sa.DateTime(), nullable=True))
        if "land_validation_summary" not in field_cols:
            batch_op.add_column(sa.Column("land_validation_summary", sa.Text(), nullable=True))
        if "land_validation_sources_json" not in field_cols:
            batch_op.add_column(sa.Column("land_validation_sources_json", sa.Text(), nullable=True))

    if "field_validations" not in inspector.get_table_names():
        op.create_table(
            "field_validations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("field_id", sa.Integer(), nullable=True),
            sa.Column("boundary_wkt", sa.Text(), nullable=True),
            sa.Column("centroid_lat", sa.Float(), nullable=False),
            sa.Column("centroid_lon", sa.Float(), nullable=False),
            sa.Column("area_m2", sa.Float(), nullable=True),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("confidence", sa.String(length=24), nullable=True),
            sa.Column("suitability_score", sa.Float(), nullable=True),
            sa.Column("building_count", sa.Integer(), nullable=True),
            sa.Column("minor_farm_structures_count", sa.Integer(), nullable=True),
            sa.Column("building_coverage_pct", sa.Float(), nullable=True),
            sa.Column("built_up_pct", sa.Float(), nullable=True),
            sa.Column("cropland_pct", sa.Float(), nullable=True),
            sa.Column("vegetation_pct", sa.Float(), nullable=True),
            sa.Column("water_pct", sa.Float(), nullable=True),
            sa.Column("mean_ndvi", sa.Float(), nullable=True),
            sa.Column("mean_ndbi", sa.Float(), nullable=True),
            sa.Column("cloud_cover_pct", sa.Float(), nullable=True),
            sa.Column("image_acquisition_date", sa.String(length=64), nullable=True),
            sa.Column("footprint_source", sa.String(length=128), nullable=True),
            sa.Column("footprint_source_date", sa.String(length=64), nullable=True),
            sa.Column("sources_json", sa.Text(), nullable=True),
            sa.Column("missing_sources_json", sa.Text(), nullable=True),
            sa.Column("farmer_message", sa.Text(), nullable=True),
            sa.Column("farmer_message_ta", sa.Text(), nullable=True),
            sa.Column("validated_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["field_id"], ["fields.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_field_validations_id", "field_validations", ["id"], unique=False)
        op.create_index("ix_field_validations_user_id", "field_validations", ["user_id"], unique=False)
        op.create_index("ix_field_validations_field_id", "field_validations", ["field_id"], unique=False)
        op.create_index("ix_field_validations_status", "field_validations", ["status"], unique=False)
        op.create_index("ix_field_validations_validated_at", "field_validations", ["validated_at"], unique=False)


def downgrade() -> None:
    """Drop field_validations audit table and field suitability columns."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "field_validations" in inspector.get_table_names():
        op.drop_table("field_validations")
    with op.batch_alter_table("fields") as batch_op:
        for col in (
            "land_validation_sources_json",
            "land_validation_summary",
            "land_validated_at",
            "land_validation_score",
            "land_validation_confidence",
            "land_validation_status",
        ):
            batch_op.drop_column(col)
