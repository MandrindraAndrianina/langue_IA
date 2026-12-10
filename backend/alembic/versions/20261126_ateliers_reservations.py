"""Ateliers et réservations : colonnes manquantes d'atelier, table reservation, permission workshops:manage.

- atelier : titre, description, duree, salle, id_niveau (remplace niveau_requis, texte libre) ; CHECK durée > 0,
  capacité 8 à 10 (R14), salle non vide (R8) ; index (id_formateur, date_heure) et (id_langue, id_niveau).
- reservation : une place réservée par un apprenant, imputée à un abonnement ; index unique partiel (R4).
- workshops:manage : accordée à ADMINISTRATEUR (le seed est en insertion seule et ne l'ajouterait pas).

La migration refuse de s'appliquer si la table atelier contient déjà des lignes : leurs nouvelles colonnes
obligatoires (titre, salle, niveau…) n'ont pas de valeur sûre par défaut.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261126_ateliers_reserv"
down_revision: str | None = "20261125_diag_questions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Codes figés de StatutReservation (app/models/enums.py) : CONFIRMEE=1, ANNULEE=2, EN_ATTENTE=3
_ANNULEE = 2
# Code figé de Role.ADMINISTRATEUR (= roles.id_role)
_ID_ROLE_ADMINISTRATEUR = 3
_PERMISSION = "workshops:manage"


def upgrade() -> None:
    connexion = op.get_bind()
    if connexion.scalar(sa.text("SELECT count(*) FROM atelier")):
        raise RuntimeError(
            "La table atelier contient déjà des lignes : renseignez titre, description, durée, salle et niveau "
            "requis (ou videz la table) avant d'appliquer la migration 20261126_ateliers_reserv."
        )

    op.add_column("atelier", sa.Column("titre", sa.String(length=150), nullable=False))
    op.add_column("atelier", sa.Column("description", sa.Text(), nullable=False))
    op.add_column("atelier", sa.Column("duree", sa.Integer(), nullable=False))
    op.add_column("atelier", sa.Column("salle", sa.String(length=100), nullable=False))
    op.add_column("atelier", sa.Column("id_niveau", sa.Integer(), nullable=False))
    op.create_foreign_key(
        "fk_atelier_id_niveau_niveau", "atelier", "niveau", ["id_niveau"], ["id_niveau"], ondelete="RESTRICT"
    )
    op.drop_column("atelier", "niveau_requis")
    op.create_check_constraint("ck_atelier_duree_positive", "atelier", "duree > 0")
    op.create_check_constraint("ck_atelier_capacite_8_10", "atelier", "capacite_max BETWEEN 8 AND 10")
    op.create_check_constraint("ck_atelier_salle_non_vide", "atelier", "length(trim(salle)) > 0")
    op.create_index("ix_atelier_formateur_date", "atelier", ["id_formateur", "date_heure"])
    op.create_index("ix_atelier_langue_niveau", "atelier", ["id_langue", "id_niveau"])

    op.create_table(
        "reservation",
        sa.Column("id_reservation", sa.Integer(), nullable=False),
        sa.Column("id_apprenant", sa.Integer(), nullable=False),
        sa.Column("id_atelier", sa.Integer(), nullable=False),
        sa.Column("id_abonnement", sa.Integer(), nullable=False),
        sa.Column("date_reservation", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("date_annulation", sa.DateTime(timezone=True), nullable=True),
        sa.Column("statut", sa.SmallInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["id_apprenant"], ["apprenant.id_user"], name="fk_reservation_id_apprenant_apprenant", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["id_atelier"], ["atelier.id_atelier"], name="fk_reservation_id_atelier_atelier", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["id_abonnement"],
            ["abonnement.id_abonnement"],
            name="fk_reservation_id_abonnement_abonnement",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id_reservation", name="pk_reservation"),
        sa.CheckConstraint(
            f"(statut = {_ANNULEE}) = (date_annulation IS NOT NULL)", name="ck_reservation_annulation_coherente"
        ),
        sa.CheckConstraint(
            "date_annulation IS NULL OR date_annulation >= date_reservation", name="ck_reservation_dates_ordonnees"
        ),
    )
    op.create_index("ix_reservation_id_apprenant", "reservation", ["id_apprenant"])
    op.create_index("ix_reservation_id_atelier", "reservation", ["id_atelier"])
    op.create_index(
        "uq_reservation_active",
        "reservation",
        ["id_apprenant", "id_atelier"],
        unique=True,
        postgresql_where=sa.text(f"statut <> {_ANNULEE}"),
    )

    # Permission d'administration des ateliers (R49), accordée à ADMINISTRATEUR si le rôle existe déjà
    connexion.execute(
        sa.text(
            "INSERT INTO permissions (id_permission, code, description) "
            "SELECT COALESCE(MAX(id_permission), 0) + 1, :code, :description FROM permissions "
            "WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE code = :code)"
        ),
        {"code": _PERMISSION, "description": "Créer, modifier et annuler les ateliers."},
    )
    connexion.execute(
        sa.text(
            "INSERT INTO role_permission (id_role, id_permission) "
            "SELECT r.id_role, p.id_permission FROM roles r, permissions p "
            "WHERE r.id_role = :id_role AND p.code = :code "
            "ON CONFLICT DO NOTHING"
        ),
        {"id_role": _ID_ROLE_ADMINISTRATEUR, "code": _PERMISSION},
    )


def downgrade() -> None:
    # role_permission est supprimée en cascade avec la permission
    op.execute(sa.text("DELETE FROM permissions WHERE code = :code").bindparams(code=_PERMISSION))

    op.drop_index("uq_reservation_active", table_name="reservation")
    op.drop_index("ix_reservation_id_atelier", table_name="reservation")
    op.drop_index("ix_reservation_id_apprenant", table_name="reservation")
    op.drop_table("reservation")

    op.drop_index("ix_atelier_langue_niveau", table_name="atelier")
    op.drop_index("ix_atelier_formateur_date", table_name="atelier")
    op.drop_constraint("ck_atelier_salle_non_vide", "atelier", type_="check")
    op.drop_constraint("ck_atelier_capacite_8_10", "atelier", type_="check")
    op.drop_constraint("ck_atelier_duree_positive", "atelier", type_="check")
    op.add_column("atelier", sa.Column("niveau_requis", sa.String(length=20), nullable=True))
    # Le code du niveau requis est recopié dans l'ancienne colonne texte avant la suppression de la clé étrangère
    op.execute("UPDATE atelier SET niveau_requis = niveau.code FROM niveau WHERE niveau.id_niveau = atelier.id_niveau")
    op.drop_constraint("fk_atelier_id_niveau_niveau", "atelier", type_="foreignkey")
    op.drop_column("atelier", "id_niveau")
    op.drop_column("atelier", "salle")
    op.drop_column("atelier", "duree")
    op.drop_column("atelier", "description")
    op.drop_column("atelier", "titre")
