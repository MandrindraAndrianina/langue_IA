"""US65 : table presence (suivi de participation) et intégrité des tables atelier et reservation.

Contraintes vérifiées sur base réelle : une présence par réservation, statut connu, suppressions en cascade ou à
NULL, niveau utilisé non supprimable, capacité d'atelier bornée ; puis réversibilité de la migration.
"""

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from alembic.config import Config
from app.core.database import engine
from app.models import Abonnement, Presence, Reservation, Role, StatutPresence, Utilisateur
from app.models.enums import CODES
from app.services import ateliers as service
from tests.conftest import creer_utilisateur
from tests.fabriques_ateliers import creer_apprenant_pret, creer_atelier, creer_formateur, niveau

REVISION_PRESENCE = "20261210_presence"
REVISION_PRECEDENTE = "20261209_res_annulee_par"


def _reservation(db: Session) -> tuple[Utilisateur, Reservation]:
    formateur = creer_formateur(db)
    atelier = creer_atelier(db, formateur)
    apprenant = creer_apprenant_pret(db)
    return formateur, service.reserver(db, apprenant.id_user, atelier.id_atelier)


def _contrainte_violee(db: Session, instruction, *params) -> str:
    """Exécute l'écriture, vérifie qu'elle est refusée par la base et renvoie le nom de la contrainte."""
    with pytest.raises(IntegrityError) as erreur:
        instruction(*params)
        db.flush()
    db.rollback()
    return erreur.value.orig.diag.constraint_name


class TestPresence:
    def test_valeurs_par_defaut(self, db: Session):
        formateur, reservation = _reservation(db)
        presence = Presence(id_reservation=reservation.id_reservation, saisi_par=formateur.id_user)
        db.add(presence)
        db.commit()
        db.refresh(presence)
        assert presence.statut_presence == StatutPresence.NON_RENSEIGNE
        assert presence.date_saisie_presence is not None
        assert presence.reservation.id_atelier == reservation.id_atelier  # atelier atteint par la réservation

    def test_saisie_par_le_formateur(self, db: Session):
        formateur, reservation = _reservation(db)
        db.add(
            Presence(
                id_reservation=reservation.id_reservation,
                statut_presence=StatutPresence.PRESENT,
                saisi_par=formateur.id_user,
            )
        )
        db.commit()
        code = db.scalar(text("SELECT statut_presence FROM presence"))
        assert code == CODES[StatutPresence][StatutPresence.PRESENT]

    def test_une_seule_presence_par_reservation(self, db: Session):
        formateur, reservation = _reservation(db)
        db.add(Presence(id_reservation=reservation.id_reservation, saisi_par=formateur.id_user))
        db.commit()
        doublon = Presence(id_reservation=reservation.id_reservation, statut_presence=StatutPresence.ABSENT)
        assert _contrainte_violee(db, db.add, doublon) == "presence_id_reservation_key"

    def test_statut_inconnu_refuse(self, db: Session):
        _, reservation = _reservation(db)
        requete = text("INSERT INTO presence (id_reservation, statut_presence) VALUES (:id, 9)")
        assert (
            _contrainte_violee(db, db.execute, requete, {"id": reservation.id_reservation})
            == "ck_presence_statut_connu"
        )

    def test_reservation_inconnue_refusee(self, db: Session):
        orpheline = Presence(id_reservation=999999)
        assert _contrainte_violee(db, db.add, orpheline) == "fk_presence_id_reservation_reservation"

    def test_presence_supprimee_avec_sa_reservation(self, db: Session):
        formateur, reservation = _reservation(db)
        db.add(Presence(id_reservation=reservation.id_reservation, saisi_par=formateur.id_user))
        db.commit()
        db.execute(text("DELETE FROM reservation WHERE id_reservation = :id"), {"id": reservation.id_reservation})
        db.commit()
        assert db.scalar(text("SELECT count(*) FROM presence")) == 0

    def test_saisi_par_mis_a_null_si_le_compte_est_supprime(self, db: Session):
        _, reservation = _reservation(db)
        autre = creer_utilisateur(db, Role.FORMATEUR, email="saisie@exemple.com")
        db.add(Presence(id_reservation=reservation.id_reservation, saisi_par=autre.id_user))
        db.commit()
        db.execute(text("DELETE FROM utilisateur WHERE id_user = :id"), {"id": autre.id_user})
        db.commit()
        presence = db.scalar(select(Presence))
        db.refresh(presence)
        assert presence.saisi_par is None


class TestIntegriteAteliers:
    def test_un_niveau_utilise_par_un_atelier_ne_peut_pas_etre_supprime(self, db: Session):
        creer_atelier(db, creer_formateur(db), code_niveau="B1")
        requete = text("DELETE FROM niveau WHERE id_niveau = :id")
        assert (
            _contrainte_violee(db, db.execute, requete, {"id": niveau(db, "B1").id_niveau})
            == "fk_atelier_id_niveau_niveau"
        )

    @pytest.mark.parametrize("capacite", [0, 7, 11])
    def test_capacite_hors_8_10_refusee(self, db: Session, capacite: int):
        formateur = creer_formateur(db)
        with pytest.raises(IntegrityError) as erreur:
            creer_atelier(db, formateur, capacite=capacite)
        db.rollback()
        assert erreur.value.orig.diag.constraint_name == "ck_atelier_capacite_8_10"

    def test_une_seule_reservation_active_par_apprenant_et_atelier(self, db: Session):
        _, reservation = _reservation(db)
        doublon = Reservation(
            id_apprenant=reservation.id_apprenant,
            id_atelier=reservation.id_atelier,
            id_abonnement=reservation.id_abonnement,
        )
        assert _contrainte_violee(db, db.add, doublon) == "uq_reservation_active"


class TestMigration:
    def test_migration_reversible(self, db: Session):
        """downgrade retire la table presence sans toucher aux réservations ; upgrade la recrée à l'identique."""
        _, reservation = _reservation(db)
        # Rattachée à un abonnement : le downgrade traverse 20261209_res_abonnement_null (US57), qui refuse de
        # rétablir NOT NULL tant qu'une réservation n'a pas d'abonnement
        reservation.id_abonnement = db.scalar(
            select(Abonnement.id_abonnement).where(Abonnement.id_apprenant == reservation.id_apprenant)
        )
        db.commit()
        id_reservation = reservation.id_reservation
        db.close()
        config = Config("alembic.ini")

        command.downgrade(config, REVISION_PRECEDENTE)
        try:
            assert "presence" not in inspect(engine).get_table_names()
            with engine.connect() as connexion:
                assert connexion.scalar(text("SELECT count(*) FROM reservation")) == 1
        finally:
            command.upgrade(config, "head")

        inspection = inspect(engine)
        assert "presence" in inspection.get_table_names()
        assert {c["name"] for c in inspection.get_check_constraints("presence")} == {"ck_presence_statut_connu"}
        assert {u["name"] for u in inspection.get_unique_constraints("presence")} == {"presence_id_reservation_key"}
        cles = {fk["name"]: fk["options"].get("ondelete") for fk in inspection.get_foreign_keys("presence")}
        assert cles == {
            "fk_presence_id_reservation_reservation": "CASCADE",
            "fk_presence_saisi_par_utilisateur": "SET NULL",
        }
        with engine.connect() as connexion:
            assert connexion.scalar(text("SELECT count(*) FROM reservation")) == 1
            assert connexion.scalar(text("SELECT id_reservation FROM reservation")) == id_reservation
