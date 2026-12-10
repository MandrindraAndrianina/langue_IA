"""Certifications des langues et langue unique du formateur.

- certification : certifications préparées ou reconnues pour une langue (Langue 1 — 0..* Certification), un libellé
  unique par langue sans tenir compte de la casse. Le seed remplit celles des 5 langues du centre qui n'en ont pas.
- formateur.id_langue remplace la table formateur_langue : un formateur n'enseigne qu'une seule langue (null pour un
  compte devenu formateur par changement de rôle, tant que l'administrateur ne l'a pas choisie).

Reprise des données : chaque formateur garde, parmi ses anciennes langues, celle de la majorité de ses ateliers non
annulés ; à égalité ou sans atelier, celle de plus petit identifiant. Les ateliers existants ne sont pas modifiés.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261201_certif_formateur"
down_revision: str | None = "20261126_ateliers_reserv"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Code figé de StatutAtelier.ANNULE (app/models/enums.py)
_ATELIER_ANNULE = 3


def upgrade() -> None:
    op.create_table(
        "certification",
        sa.Column("id_certification", sa.Integer(), nullable=False),
        sa.Column("id_langue", sa.Integer(), nullable=False),
        sa.Column("libelle", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(
            ["id_langue"], ["langue.id_langue"], name="fk_certification_id_langue_langue", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id_certification", name="pk_certification"),
    )
    op.create_index("ix_certification_id_langue", "certification", ["id_langue"])
    op.create_index(
        "uq_certification_langue_libelle", "certification", ["id_langue", sa.text("lower(libelle)")], unique=True
    )

    op.add_column("formateur", sa.Column("id_langue", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_formateur_id_langue_langue", "formateur", "langue", ["id_langue"], ["id_langue"], ondelete="RESTRICT"
    )
    op.create_index("ix_formateur_id_langue", "formateur", ["id_langue"])
    op.execute(
        sa.text(
            """
            UPDATE formateur f SET id_langue = (
                SELECT fl.id_langue
                FROM formateur_langue fl
                LEFT JOIN atelier a
                    ON a.id_formateur = fl.id_formateur AND a.id_langue = fl.id_langue AND a.statut <> :annule
                WHERE fl.id_formateur = f.id_user
                GROUP BY fl.id_langue
                ORDER BY count(a.id_atelier) DESC, fl.id_langue
                LIMIT 1
            )
            """
        ).bindparams(annule=_ATELIER_ANNULE)
    )
    op.drop_table("formateur_langue")


def downgrade() -> None:
    op.create_table(
        "formateur_langue",
        sa.Column("id_formateur", sa.Integer(), nullable=False),
        sa.Column("id_langue", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["id_formateur"], ["formateur.id_user"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["id_langue"], ["langue.id_langue"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id_formateur", "id_langue"),
    )
    op.execute(
        "INSERT INTO formateur_langue (id_formateur, id_langue) "
        "SELECT id_user, id_langue FROM formateur WHERE id_langue IS NOT NULL"
    )
    op.drop_index("ix_formateur_id_langue", table_name="formateur")
    op.drop_constraint("fk_formateur_id_langue_langue", "formateur", type_="foreignkey")
    op.drop_column("formateur", "id_langue")

    op.drop_index("uq_certification_langue_libelle", table_name="certification")
    op.drop_index("ix_certification_id_langue", table_name="certification")
    op.drop_table("certification")
