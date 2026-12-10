"""Add profile fields for public viewer registration.

Revision ID: c4f9a2d731ab
Revises: 6681a6c09b0a
"""
from alembic import op
import sqlalchemy as sa


revision = "c4f9a2d731ab"
down_revision = "6681a6c09b0a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("full_name", sa.String(length=100), nullable=True))
    op.add_column("users", sa.Column("mobile_number", sa.String(length=16), nullable=True))
    op.create_index("ix_users_mobile_number", "users", ["mobile_number"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_users_mobile_number", table_name="users")
    op.drop_column("users", "mobile_number")
    op.drop_column("users", "full_name")
