"""Add the single-user preference profile.

Revision ID: b28413d91c72
Revises: a17672abb3b8
"""
from alembic import op
import sqlalchemy as sa

revision = "b28413d91c72"
down_revision = "a17672abb3b8"
branch_labels = None
depends_on = None

# Freeze migration vocabulary independently of future application enum changes.
COLORS = ("black", "white", "gray", "beige", "brown", "navy", "blue",
          "green", "red", "orange", "yellow", "purple", "pink", "multicolor")
OCCASIONS = ("casual", "school", "work", "interview", "date", "dinner",
             "formal_event", "exercise")


def upgrade() -> None:
    op.create_table(
        "user_profiles",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("hair_color", sa.String(100), nullable=True),
        sa.Column("eye_color", sa.String(100), nullable=True),
        sa.Column("style_preferences", sa.Text(), nullable=True),
        sa.Column("design_preferences", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_user_profiles_singleton"),
        sa.PrimaryKeyConstraint("id"),
    )
    for table, key, vocabulary, length in (
        ("user_profile_preferred_colors", "color", COLORS, 20),
        ("user_profile_disliked_colors", "color", COLORS, 20),
        ("user_profile_common_occasions", "occasion", OCCASIONS, 30),
    ):
        allowed = ", ".join(f"'{value}'" for value in vocabulary)
        op.create_table(
            table,
            sa.Column("profile_id", sa.Integer(), nullable=False),
            sa.Column(key, sa.Enum(*vocabulary, native_enum=False,
                                  create_constraint=False, length=length), nullable=False),
            sa.CheckConstraint(f"{key} IN ({allowed})", name=f"ck_{table}_{key}"),
            sa.ForeignKeyConstraint(["profile_id"], ["user_profiles.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("profile_id", key),
        )


def downgrade() -> None:
    op.drop_table("user_profile_common_occasions")
    op.drop_table("user_profile_disliked_colors")
    op.drop_table("user_profile_preferred_colors")
    op.drop_table("user_profiles")
