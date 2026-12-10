"""US56 (D-AT-4) : trace de l'auteur de l'annulation d'une réservation (reservation.annulee_par)."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261209_res_annulee_par"
down_revision: str | None = "20261201_certif_formateur"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("reservation", sa.Column("annulee_par", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_reservation_annulee_par_utilisateur",
        "reservation",
        "utilisateur",
        ["annulee_par"],
        ["id_user"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_reservation_annulee_par_utilisateur", "reservation", type_="foreignkey")
    op.drop_column("reservation", "annulee_par")
