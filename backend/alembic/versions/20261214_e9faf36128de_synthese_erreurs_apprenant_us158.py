"""Synthèse des erreurs récurrentes d'un apprenant pour le formateur (US158-BE)."""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "e9faf36128de"
# Chaînée après la migration du bilan de session (US158) : deux fonctionnalités livrées en parallèle sur la même
# branche, une seule tête Alembic pour que `alembic upgrade head` applique les deux tables.
down_revision: str | None = "20261209_us158_bilan_session"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "synthese_erreurs",
        sa.Column("id_synthese", sa.Integer(), nullable=False),
        sa.Column("id_apprenant", sa.Integer(), nullable=False),
        sa.Column("erreurs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("date_generation", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "jsonb_typeof(erreurs) = 'array' AND jsonb_array_length(erreurs) <= 3",
            name="ck_synthese_erreurs_max_3",
        ),
        sa.ForeignKeyConstraint(["id_apprenant"], ["apprenant.id_user"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id_synthese"),
        sa.UniqueConstraint("id_apprenant", name="uq_synthese_erreurs_apprenant"),
    )


def downgrade() -> None:
    op.drop_table("synthese_erreurs")
