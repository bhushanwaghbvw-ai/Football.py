"""Add tournament competitions and typed sport result storage.

Revision ID: e16d60ac948b
Revises: c8d2a7f1b906, c4f9a2d731ab
"""
from alembic import op
import sqlalchemy as sa


revision = "e16d60ac948b"
down_revision = ("c8d2a7f1b906", "c4f9a2d731ab")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tournaments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "competitions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tournament_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column(
            "sport",
            sa.Enum(
                "FOOTBALL",
                "TENNIS",
                "CHESS",
                "CRICKET",
                name="sport",
                native_enum=False,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tournament_id"],
            ["tournaments.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tournament_id",
            "name",
            name="uq_competitions_tournament_name",
        ),
    )
    op.create_table(
        "competition_teams",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("competition_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["competition_id"],
            ["competitions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "competition_id",
            "team_id",
            name="uq_competition_team",
        ),
    )
    with op.batch_alter_table("matches") as batch_op:
        batch_op.add_column(sa.Column("competition_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("result", sa.JSON(), nullable=True))
        batch_op.create_foreign_key(
            "fk_matches_competition_id_competitions",
            "competitions",
            ["competition_id"],
            ["id"],
        )

    connection = op.get_bind()
    connection.execute(
        sa.text(
            "INSERT INTO tournaments "
            "(name, description, is_active, created_at, updated_at) "
            "VALUES (:name, :description, :is_active, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ),
        {
            "name": "Legacy football",
            "description": "Existing football fixtures preserved during tournament migration.",
            "is_active": True,
        },
    )
    tournament_id = connection.execute(
        sa.text("SELECT id FROM tournaments WHERE name = :name"),
        {"name": "Legacy football"},
    ).scalar_one()
    connection.execute(
        sa.text(
            "INSERT INTO competitions "
            "(tournament_id, name, sport, is_active, created_at) "
            "VALUES (:tournament_id, :name, :sport, :is_active, CURRENT_TIMESTAMP)"
        ),
        {
            "tournament_id": tournament_id,
            "name": "Legacy football",
            "sport": "FOOTBALL",
            "is_active": True,
        },
    )
    competition_id = connection.execute(
        sa.text(
            "SELECT id FROM competitions "
            "WHERE tournament_id = :tournament_id AND name = :name"
        ),
        {"tournament_id": tournament_id, "name": "Legacy football"},
    ).scalar_one()
    connection.execute(
        sa.text(
            "INSERT INTO competition_teams (competition_id, team_id, created_at) "
            "SELECT :competition_id, id, CURRENT_TIMESTAMP FROM teams"
        ),
        {"competition_id": competition_id},
    )
    connection.execute(
        sa.text("UPDATE matches SET competition_id = :competition_id"),
        {"competition_id": competition_id},
    )


def downgrade() -> None:
    with op.batch_alter_table("matches") as batch_op:
        batch_op.drop_constraint("fk_matches_competition_id_competitions", type_="foreignkey")
        batch_op.drop_column("result")
        batch_op.drop_column("competition_id")
    op.drop_table("competition_teams")
    op.drop_table("competitions")
    op.drop_table("tournaments")
