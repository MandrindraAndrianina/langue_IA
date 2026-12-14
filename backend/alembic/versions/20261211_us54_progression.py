"""Ajoute la table progression globale apprenant (US54).

La table ``progression_lecon`` (US48) stocke le score par leçon ; cette table stocke les
agrégats du tableau de bord (score moyen, heures IA, exercices réalisés, dernière leçon).
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261211_us54_progression"
down_revision: str | None = "20261210_presence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "progression",
        sa.Column("id_progression", sa.Integer(), primary_key=True),
        sa.Column("id_apprenant", sa.Integer(), nullable=False),
        sa.Column("id_parcours", sa.Integer(), nullable=True),
        sa.Column("score_moyen", sa.Numeric(5, 2), nullable=True),
        sa.Column("heures_ia", sa.Numeric(8, 2), server_default=sa.text("0"), nullable=False),
        sa.Column("exercices_realises", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("derniere_lecon", sa.Integer(), nullable=True),
        sa.Column("date_mise_a_jour", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["id_apprenant"],
            ["apprenant.id_user"],
            name="fk_progression_id_apprenant",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_parcours"],
            ["parcours.id_parcours"],
            name="fk_progression_id_parcours",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("id_apprenant", name="uq_progression_id_apprenant"),
        sa.CheckConstraint("derniere_lecon IS NULL OR derniere_lecon >= 1", name="ck_progression_derniere_lecon_positive"),
        sa.CheckConstraint(
            "score_moyen IS NULL OR (score_moyen >= 0 AND score_moyen <= 100)",
            name="ck_progression_score_moyen_0_100",
        ),
        sa.CheckConstraint("heures_ia >= 0", name="ck_progression_heures_ia_positive"),
        sa.CheckConstraint("exercices_realises >= 0", name="ck_progression_exercices_realises_positive"),
    )
    op.create_index("ix_progression_id_parcours", "progression", ["id_parcours"])


def downgrade() -> None:
    op.drop_index("ix_progression_id_parcours", table_name="progression")
    op.drop_table("progression")
