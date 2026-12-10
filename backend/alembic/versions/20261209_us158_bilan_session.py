"""Crée la table des bilans de fin de session (US158)."""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261209_us158_bilan_session"
# US158 a été développée avant la remise à niveau sur `develop` : la migration suit désormais la tête courante
# (`20261209_res_abonnement_null`) pour garder une seule tête Alembic.
down_revision: str | None = "20261209_res_abonnement_null"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bilan_session",
        sa.Column("id_bilan", sa.Integer(), nullable=False),
        sa.Column("id_apprenant", sa.Integer(), nullable=False),
        sa.Column("id_parcours", sa.Integer(), nullable=True),
        sa.Column("code_langue", sa.String(length=10), nullable=False),
        sa.Column("niveau", sa.String(length=10), nullable=False),
        sa.Column(
            "erreurs",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("date_creation", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["id_apprenant"], ["apprenant.id_user"], name="fk_bilan_session_id_apprenant", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["id_parcours"], ["parcours.id_parcours"], name="fk_bilan_session_id_parcours", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id_bilan"),
    )
    op.create_index("ix_bilan_session_id_apprenant", "bilan_session", ["id_apprenant"])
    op.create_index("ix_bilan_session_id_parcours", "bilan_session", ["id_parcours"])
    op.create_index("ix_bilan_session_code_langue", "bilan_session", ["code_langue"])
    op.create_index("ix_bilan_session_date_creation", "bilan_session", ["date_creation"])


def downgrade() -> None:
    op.drop_index("ix_bilan_session_date_creation", table_name="bilan_session")
    op.drop_index("ix_bilan_session_code_langue", table_name="bilan_session")
    op.drop_index("ix_bilan_session_id_parcours", table_name="bilan_session")
    op.drop_index("ix_bilan_session_id_apprenant", table_name="bilan_session")
    op.drop_table("bilan_session")
