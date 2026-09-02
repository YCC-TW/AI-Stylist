"""Create clothing item tables.

Revision ID: a17672abb3b8
Revises: 
Create Date: 2026-09-01 19:09:26.794146
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "a17672abb3b8"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "clothing_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column(
            "category",
            sa.Enum(
                "top",
                "bottom",
                "dress",
                "outerwear",
                "footwear",
                "accessory",
                name="clothing_category",
                native_enum=False,
                create_constraint=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("subcategory", sa.String(length=100), nullable=True),
        sa.Column(
            "primary_color",
            sa.Enum(
                "black",
                "white",
                "gray",
                "beige",
                "brown",
                "navy",
                "blue",
                "green",
                "red",
                "orange",
                "yellow",
                "purple",
                "pink",
                "multicolor",
                name="clothing_primary_color",
                native_enum=False,
                create_constraint=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "secondary_color",
            sa.Enum(
                "black",
                "white",
                "gray",
                "beige",
                "brown",
                "navy",
                "blue",
                "green",
                "red",
                "orange",
                "yellow",
                "purple",
                "pink",
                "multicolor",
                name="clothing_secondary_color",
                native_enum=False,
                create_constraint=False,
                length=20,
            ),
            nullable=True,
        ),
        sa.Column("formality_level", sa.SmallInteger(), nullable=False),
        sa.Column("image_path", sa.String(length=500), nullable=False),
        sa.Column("image_original_name", sa.String(length=255), nullable=False),
        sa.Column("image_mime_type", sa.String(length=100), nullable=False),
        sa.Column("image_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "formality_level BETWEEN 1 AND 5",
            name="ck_clothing_items_formality_level",
        ),
        sa.CheckConstraint(
            "image_size_bytes > 0",
            name="ck_clothing_items_image_size_bytes_positive",
        ),
        sa.CheckConstraint(
            "category IN ('top', 'bottom', 'dress', 'outerwear', "
            "'footwear', 'accessory')",
            name="ck_clothing_items_category",
        ),
        sa.CheckConstraint(
            "primary_color IN ('black', 'white', 'gray', 'beige', 'brown', "
            "'navy', 'blue', 'green', 'red', 'orange', 'yellow', 'purple', "
            "'pink', 'multicolor')",
            name="ck_clothing_items_primary_color",
        ),
        sa.CheckConstraint(
            "secondary_color IS NULL OR secondary_color IN ('black', "
            "'white', 'gray', 'beige', 'brown', 'navy', 'blue', 'green', "
            "'red', 'orange', 'yellow', 'purple', 'pink', 'multicolor')",
            name="ck_clothing_items_secondary_color",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("image_path"),
    )
    op.create_index(
        op.f("ix_clothing_items_category"),
        "clothing_items",
        ["category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_clothing_items_formality_level"),
        "clothing_items",
        ["formality_level"],
        unique=False,
    )
    op.create_index(
        op.f("ix_clothing_items_primary_color"),
        "clothing_items",
        ["primary_color"],
        unique=False,
    )
    op.create_table(
        "clothing_item_occasions",
        sa.Column("clothing_item_id", sa.Integer(), nullable=False),
        sa.Column(
            "occasion",
            sa.Enum(
                "casual",
                "school",
                "work",
                "interview",
                "date",
                "dinner",
                "formal_event",
                "exercise",
                name="clothing_occasion",
                native_enum=False,
                create_constraint=False,
                length=30,
            ),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clothing_item_id"],
            ["clothing_items.id"],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "occasion IN ('casual', 'school', 'work', 'interview', 'date', "
            "'dinner', 'formal_event', 'exercise')",
            name="ck_clothing_item_occasions_occasion",
        ),
        sa.PrimaryKeyConstraint("clothing_item_id", "occasion"),
    )
    op.create_table(
        "clothing_item_seasons",
        sa.Column("clothing_item_id", sa.Integer(), nullable=False),
        sa.Column(
            "season",
            sa.Enum(
                "spring",
                "summer",
                "fall",
                "winter",
                name="clothing_season",
                native_enum=False,
                create_constraint=False,
                length=10,
            ),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clothing_item_id"],
            ["clothing_items.id"],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "season IN ('spring', 'summer', 'fall', 'winter')",
            name="ck_clothing_item_seasons_season",
        ),
        sa.PrimaryKeyConstraint("clothing_item_id", "season"),
    )


def downgrade() -> None:
    op.drop_table("clothing_item_seasons")
    op.drop_table("clothing_item_occasions")
    op.drop_index(
        op.f("ix_clothing_items_primary_color"),
        table_name="clothing_items",
    )
    op.drop_index(
        op.f("ix_clothing_items_formality_level"),
        table_name="clothing_items",
    )
    op.drop_index(
        op.f("ix_clothing_items_category"),
        table_name="clothing_items",
    )
    op.drop_table("clothing_items")
