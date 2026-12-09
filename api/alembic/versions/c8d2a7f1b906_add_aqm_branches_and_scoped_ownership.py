"""Add branches and branch ownership for grounds and teams.

Revision ID: c8d2a7f1b906
Revises: 6681a6c09b0a
"""
from alembic import op
import sqlalchemy as sa


revision = "c8d2a7f1b906"
down_revision = "6681a6c09b0a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "branches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_branches_name_lower",
        "branches",
        [sa.text("lower(name)")],
        unique=True,
    )

    op.drop_index("uq_grounds_name_lower", table_name="grounds")
    op.add_column("grounds", sa.Column("branch_id", sa.Integer(), nullable=True))
    with op.batch_alter_table("grounds") as batch_op:
        batch_op.create_foreign_key(
            "fk_grounds_branch_id_branches",
            "branches",
            ["branch_id"],
            ["id"],
        )
    op.create_index(
        "uq_grounds_branch_name_lower",
        "grounds",
        ["branch_id", sa.text("lower(name)")],
        unique=True,
    )

    op.drop_index("uq_teams_name_lower", table_name="teams")
    op.add_column("teams", sa.Column("branch_id", sa.Integer(), nullable=True))
    with op.batch_alter_table("teams") as batch_op:
        batch_op.create_foreign_key(
            "fk_teams_branch_id_branches",
            "branches",
            ["branch_id"],
            ["id"],
        )
    op.create_index(
        "uq_teams_branch_name_lower",
        "teams",
        ["branch_id", sa.text("lower(name)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_teams_branch_name_lower", table_name="teams")
    with op.batch_alter_table("teams") as batch_op:
        batch_op.drop_constraint("fk_teams_branch_id_branches", type_="foreignkey")
        batch_op.drop_column("branch_id")
    op.create_index(
        "uq_teams_name_lower",
        "teams",
        [sa.text("lower(name)")],
        unique=True,
    )

    op.drop_index("uq_grounds_branch_name_lower", table_name="grounds")
    with op.batch_alter_table("grounds") as batch_op:
        batch_op.drop_constraint("fk_grounds_branch_id_branches", type_="foreignkey")
        batch_op.drop_column("branch_id")
    op.create_index(
        "uq_grounds_name_lower",
        "grounds",
        [sa.text("lower(name)")],
        unique=True,
    )

    op.drop_index("uq_branches_name_lower", table_name="branches")
    op.drop_table("branches")
