"""Ateliers de démonstration (app/seed_ateliers.py) : idempotents, valides et sans chevauchement de formateur."""

from datetime import UTC, date, datetime, timedelta
from itertools import combinations

from sqlalchemy import func, select

from app import seed
from app.models import Atelier, Parcours, StatutDiagnostic, TestDiagnostic, Utilisateur
from app.seed_ateliers import (
    ATELIERS_DEMO,
    EMAIL_APPRENANT_DEMO,
    EMAIL_FORMATEUR_2,
    charger_ateliers_demo,
    charger_niveau_apprenant_demo,
    charger_second_formateur,
    date_heure_demo,
    prochain_jeudi,
)
from app.services.regles_ateliers import fin_atelier, se_chevauchent
from tests.conftest import entete
from tests.fabriques_ateliers import ajouter_diagnostic


def _charger(db) -> int:
    seed.charger_comptes_demo(db)
    charger_second_formateur(db, seed.MOT_DE_PASSE_DEMO)
    return charger_ateliers_demo(db)


def test_prochain_jeudi():
    assert prochain_jeudi(date(2026, 11, 26)) == date(2026, 12, 3)  # un jeudi : le jeudi suivant
    assert prochain_jeudi(date(2026, 11, 23)) == date(2026, 11, 26)  # un lundi
    assert prochain_jeudi(date(2026, 11, 29)) == date(2026, 12, 3)  # un dimanche


def test_jeudi_16h_a_antananarivo_vaut_13h_utc():
    assert date_heure_demo(ATELIERS_DEMO[0], date(2026, 11, 23)) == datetime(2026, 11, 26, 13, 0, tzinfo=UTC)


def test_six_ateliers_valides_et_idempotents(db):
    assert _charger(db) == 6
    assert _charger(db) == 0  # second démarrage du conteneur
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Atelier)) == 6
    assert db.scalar(select(func.count()).select_from(Utilisateur).where(Utilisateur.email == EMAIL_FORMATEUR_2)) == 1

    ateliers = db.scalars(select(Atelier)).all()
    assert {a.langue.code for a in ateliers} == {"en", "fr"}
    assert {a.niveau.code for a in ateliers} == {"B1", "B2"}
    assert all(8 <= a.capacite_max <= 10 for a in ateliers)
    assert len({a.salle for a in ateliers}) == 6
    assert all(a.date_heure > datetime.now(UTC) for a in ateliers)
    assert len({a.id_formateur for a in ateliers}) == 2
    for a, b in combinations(ateliers, 2):
        if a.id_formateur == b.id_formateur:
            assert not se_chevauchent(
                a.date_heure, fin_atelier(a.date_heure, a.duree), b.date_heure, fin_atelier(b.date_heure, b.duree)
            )
    # Chaque formateur n'enseigne qu'une langue, celle de tous ses ateliers (R2) : anglais et français
    assert all(a.id_langue == a.formateur.id_langue for a in ateliers)
    assert {a.formateur.langue_enseignee.code for a in ateliers} == {"en", "fr"}


def test_sans_formateur_de_demonstration_aucun_atelier(db):
    assert charger_ateliers_demo(db) == 0


def test_compte_existant_non_modifie(db):
    charger_second_formateur(db, seed.MOT_DE_PASSE_DEMO)
    formateur = db.scalar(select(Utilisateur).where(Utilisateur.email == EMAIL_FORMATEUR_2))
    formateur.nom = "MODIFIÉ"
    db.commit()
    charger_second_formateur(db, seed.MOT_DE_PASSE_DEMO)
    db.refresh(formateur)
    assert formateur.nom == "MODIFIÉ"


def test_dates_relatives_au_jour_du_seed():
    lundi = date(2026, 11, 23)
    dates = [date_heure_demo(demo, lundi) for demo in ATELIERS_DEMO]
    assert min(dates).date() == date(2026, 11, 26)
    assert max(dates) - min(dates) < timedelta(days=10)


class TestNiveauApprenantDemo:
    def test_l_apprenant_de_demonstration_peut_reserver(self, client, db):
        _charger(db)
        assert charger_niveau_apprenant_demo(db) is True
        assert charger_niveau_apprenant_demo(db) is False  # idempotent
        apprenant = db.scalar(select(Utilisateur).where(Utilisateur.email == EMAIL_APPRENANT_DEMO))
        anglais_b2 = db.scalar(select(Atelier).where(Atelier.titre == "Débat : la ville de demain"))

        reponse = client.post(f"/api/v1/ateliers/{anglais_b2.id_atelier}/reservations", headers=entete(apprenant))
        assert reponse.status_code == 201
        # Le français n'a pas de diagnostic : le niveau reste inconnu dans cette langue
        francais = db.scalar(select(Atelier).where(Atelier.titre == "Café-conversation"))
        refus = client.post(f"/api/v1/ateliers/{francais.id_atelier}/reservations", headers=entete(apprenant))
        assert refus.json()["code"] == "NIVEAU_INCONNU"

    def test_un_diagnostic_termine_existant_n_est_pas_double(self, db):
        seed.charger_comptes_demo(db)
        apprenant = db.scalar(select(Utilisateur).where(Utilisateur.email == EMAIL_APPRENANT_DEMO))
        ajouter_diagnostic(db, apprenant, "en", "A2")
        assert charger_niveau_apprenant_demo(db) is False
        assert db.scalar(select(func.count()).select_from(TestDiagnostic)) == 1

    def test_sans_compte_de_demonstration(self, db):
        assert charger_niveau_apprenant_demo(db) is False

    def test_ni_reponse_ni_parcours(self, db):
        seed.charger_comptes_demo(db)
        charger_niveau_apprenant_demo(db)
        test = db.scalar(select(TestDiagnostic))
        assert test.statut == StatutDiagnostic.TERMINE and test.niveau_final.code == "B2"
        assert db.scalar(select(func.count()).select_from(Parcours)) == 0
