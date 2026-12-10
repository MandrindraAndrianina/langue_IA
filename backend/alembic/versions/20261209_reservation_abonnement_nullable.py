"""Autorise les réservations d'ateliers sans association à un abonnement."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261209_res_abonnement_null"
down_revision: str | None = "20261210_presence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("reservation", "id_abonnement", existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    connexion = op.get_bind()
    contient_null = connexion.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM reservation WHERE id_abonnement IS NULL)"))
    if contient_null:
        raise RuntimeError(
            "Impossible de rétablir reservation.id_abonnement NOT NULL : des réservations sans abonnement existent."
        )
    op.alter_column("reservation", "id_abonnement", existing_type=sa.Integer(), nullable=False)
