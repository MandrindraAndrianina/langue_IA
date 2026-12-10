"""US65 : suivi de participation aux ateliers (table presence, au plus une présence par réservation)."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261210_presence"
down_revision: str | None = "20261209_res_annulee_par"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Code SMALLINT de StatutPresence.NON_RENSEIGNE (app/models/enums.py, ne jamais le changer)
_NON_RENSEIGNE = 4


def upgrade() -> None:
    op.create_table(
        "presence",
        sa.Column("id_presence", sa.Integer(), nullable=False),
        sa.Column("id_reservation", sa.Integer(), nullable=False),
        sa.Column("statut_presence", sa.SmallInteger(), server_default=sa.text(str(_NON_RENSEIGNE)), nullable=False),
        sa.Column("date_saisie_presence", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("saisi_par", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["id_reservation"],
            ["reservation.id_reservation"],
            name="fk_presence_id_reservation_reservation",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["saisi_par"], ["utilisateur.id_user"], name="fk_presence_saisi_par_utilisateur", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id_presence", name="presence_pkey"),
        sa.UniqueConstraint("id_reservation", name="presence_id_reservation_key"),
        sa.CheckConstraint("statut_presence BETWEEN 1 AND 4", name="ck_presence_statut_connu"),
    )
    op.create_index("ix_presence_saisi_par", "presence", ["saisi_par"])


def downgrade() -> None:
    op.drop_index("ix_presence_saisi_par", table_name="presence")
    op.drop_table("presence")
