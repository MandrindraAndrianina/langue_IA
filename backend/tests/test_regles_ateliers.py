"""Règles pures des ateliers (sans base) : chevauchement, 24 h, quota restant, niveaux, abonnement actif."""

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest

from app import seed
from app.models.enums import StatutAbonnement, StatutAtelier, StatutDiagnostic, StatutReservation
from app.services import regles_ateliers
from app.services.regles_ateliers import (
    ECHELLE_CECRL,
    ECHELLE_HSK,
    DiagnosticResume,
    abonnement_actif,
    atelier_dans_periode,
    fin_atelier,
    langue_incluse,
    niveau_courant,
    niveau_suffisant,
    quota_atelier_restant,
    quota_restitue,
    se_chevauchent,
)

DEBUT = datetime(2026, 12, 3, 13, 0, tzinfo=UTC)


class TestChevauchement:
    def test_ateliers_bout_a_bout_ne_se_chevauchent_pas(self):
        fin = fin_atelier(DEBUT, 60)
        assert not se_chevauchent(DEBUT, fin, fin, fin_atelier(fin, 60))
        assert not se_chevauchent(fin, fin_atelier(fin, 60), DEBUT, fin)

    def test_une_minute_de_recouvrement_est_un_chevauchement(self):
        fin = fin_atelier(DEBUT, 60)
        suivant = fin - timedelta(minutes=1)
        assert se_chevauchent(DEBUT, fin, suivant, fin_atelier(suivant, 60))

    def test_inclusion_et_identite(self):
        fin = fin_atelier(DEBUT, 120)
        assert se_chevauchent(DEBUT, fin, DEBUT + timedelta(minutes=30), DEBUT + timedelta(minutes=60))
        assert se_chevauchent(DEBUT, fin, DEBUT, fin)


class TestRestitution24h:
    def test_24h_pile_restitue(self):
        assert quota_restitue(DEBUT, DEBUT - timedelta(hours=24))

    def test_une_seconde_de_moins_ne_restitue_pas(self):
        assert not quota_restitue(DEBUT, DEBUT - timedelta(hours=23, minutes=59, seconds=59))

    def test_largement_avant_restitue(self):
        assert quota_restitue(DEBUT, DEBUT - timedelta(days=5))


def _reservation(statut, date_annulation=None, statut_atelier=StatutAtelier.OUVERT):
    atelier = SimpleNamespace(date_heure=DEBUT, statut=statut_atelier)
    return SimpleNamespace(statut=statut, date_annulation=date_annulation, atelier=atelier)


class TestQuotaRestant:
    abonnement = SimpleNamespace(quota_ateliers=3)

    def test_sans_reservation(self):
        assert quota_atelier_restant(self.abonnement, []) == 3

    def test_confirmee_consomme(self):
        assert quota_atelier_restant(self.abonnement, [_reservation(StatutReservation.CONFIRMEE)]) == 2

    def test_annulee_a_plus_de_24h_ne_consomme_pas(self):
        tot = _reservation(StatutReservation.ANNULEE, DEBUT - timedelta(hours=30))
        assert quota_atelier_restant(self.abonnement, [tot]) == 3

    def test_annulee_a_moins_de_24h_consomme(self):
        tard = _reservation(StatutReservation.ANNULEE, DEBUT - timedelta(hours=2))
        assert quota_atelier_restant(self.abonnement, [tard]) == 2

    def test_annulee_parce_que_l_atelier_est_annule_ne_consomme_pas(self):
        centre = _reservation(StatutReservation.ANNULEE, DEBUT - timedelta(hours=1), StatutAtelier.ANNULE)
        assert quota_atelier_restant(self.abonnement, [centre]) == 3

    def test_en_attente_ne_consomme_pas(self):
        assert quota_atelier_restant(self.abonnement, [_reservation(StatutReservation.EN_ATTENTE)]) == 3

    def test_jamais_negatif(self):
        confirmees = [_reservation(StatutReservation.CONFIRMEE) for _ in range(5)]
        assert quota_atelier_restant(self.abonnement, confirmees) == 0


class TestNiveaux:
    def test_echelles_identiques_au_referentiel(self):
        assert ECHELLE_CECRL == tuple(code for code, _ in seed.CECRL)
        assert ECHELLE_HSK == tuple(code for code, _ in seed.HSK)

    @pytest.mark.parametrize(
        ("courant", "requis", "attendu"),
        [("B2", "B1", True), ("B1", "B1", True), ("A2", "B1", False), ("C2", "A1", True)],
    )
    def test_comparaison_cecrl(self, courant, requis, attendu):
        assert niveau_suffisant(courant, requis, "CECRL") is attendu

    @pytest.mark.parametrize(
        ("courant", "requis", "attendu"),
        [("HSK 4", "HSK 3", True), ("HSK 3", "HSK 3", True), ("HSK 2", "HSK 3", False)],
    )
    def test_comparaison_hsk(self, courant, requis, attendu):
        assert niveau_suffisant(courant, requis, "HSK") is attendu

    def test_niveaux_de_referentiels_differents_incomparables(self):
        assert niveau_suffisant("HSK 4", "B1", "CECRL") is None
        assert niveau_suffisant("B2", "HSK 1", "HSK") is None


class TestNiveauCourant:
    def test_dernier_diagnostic_termine(self):
        diagnostics = [
            DiagnosticResume(StatutDiagnostic.TERMINE, DEBUT - timedelta(days=30), "A2"),
            DiagnosticResume(StatutDiagnostic.TERMINE, DEBUT - timedelta(days=2), "B1"),
            DiagnosticResume(StatutDiagnostic.EN_COURS, None, None),
        ]
        assert niveau_courant(None, diagnostics) == "B1"

    def test_examen_blanc_prioritaire(self):
        diagnostics = [DiagnosticResume(StatutDiagnostic.TERMINE, DEBUT, "A2")]
        assert niveau_courant("B2", diagnostics) == "B2"

    def test_inconnu_sans_diagnostic_termine(self):
        assert niveau_courant(None, []) is None
        assert niveau_courant(None, [DiagnosticResume(StatutDiagnostic.ANNULE, DEBUT, "B1")]) is None
        assert niveau_courant(None, [DiagnosticResume(StatutDiagnostic.TERMINE, DEBUT, None)]) is None


def _abonnement(id_abonnement=1, statut=StatutAbonnement.ACTIF, debut=date(2026, 11, 1), fin=date(2026, 12, 31)):
    return SimpleNamespace(id_abonnement=id_abonnement, statut=statut, date_debut=debut, date_fin=fin)


class TestAbonnement:
    jour = date(2026, 11, 26)

    def test_seul_actif(self):
        actif = _abonnement(2)
        assert abonnement_actif([_abonnement(1, StatutAbonnement.EXPIRE), actif], self.jour) is actif

    def test_actif_hors_dates_ignore(self):
        assert abonnement_actif([_abonnement(fin=date(2026, 11, 25))], self.jour) is None
        assert abonnement_actif([_abonnement(debut=date(2026, 11, 27))], self.jour) is None

    def test_plusieurs_actifs_anomalie(self, monkeypatch):
        # Le logger est intercepté directement : la configuration Alembic des tests désactive les loggers existants
        messages: list[str] = []
        monkeypatch.setattr(regles_ateliers.logger, "error", lambda message, *args: messages.append(message % args))
        assert abonnement_actif([_abonnement(1), _abonnement(2)], self.jour) is None
        assert messages == ["Anomalie R37 : plusieurs abonnements actifs (1, 2)"]

    def test_periode_bornes_incluses(self):
        abonnement = _abonnement()
        assert atelier_dans_periode(abonnement, datetime(2026, 12, 31, 23, 0, tzinfo=UTC))
        assert atelier_dans_periode(abonnement, datetime(2026, 11, 1, 0, 0, tzinfo=UTC))
        assert not atelier_dans_periode(abonnement, datetime(2027, 1, 1, 0, 0, tzinfo=UTC))

    def test_langue_incluse(self):
        assert langue_incluse(["en", "fr"], "en")
        assert not langue_incluse(["fr"], "en")
        assert langue_incluse([], "zh")  # formule sans langue : toutes les langues


class TestStatutDisponibilite:
    """US57 : statut de disponibilité calculé depuis les réservations confirmées."""

    @pytest.mark.parametrize(
        ("enregistre", "capacite", "confirmees", "attendu"),
        [
            (StatutAtelier.OUVERT, 8, 0, StatutAtelier.OUVERT),
            (StatutAtelier.OUVERT, 8, 7, StatutAtelier.OUVERT),
            (StatutAtelier.OUVERT, 8, 8, StatutAtelier.COMPLET),  # resté OUVERT en base : recalculé
            (StatutAtelier.COMPLET, 10, 9, StatutAtelier.OUVERT),  # capacité augmentée : une place libre
            (StatutAtelier.ANNULE, 8, 8, StatutAtelier.ANNULE),  # définitif
            (StatutAtelier.ANNULE, 8, 0, StatutAtelier.ANNULE),
        ],
    )
    def test_statut(self, enregistre, capacite, confirmees, attendu):
        assert regles_ateliers.statut_disponibilite(enregistre, capacite, confirmees) == attendu
