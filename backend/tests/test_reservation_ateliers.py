"""US58 : réservation d'un atelier par un apprenant (POST /ateliers/{id}/reservations).

Réservation confirmée tant qu'il reste une place, refus 409 à capacité atteinte (D-AT-2 : pas de liste d'attente),
erreurs 404/409, et concurrence : des réservations simultanées ne dépassent jamais ``capacite_max``.
"""

import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models import Atelier, Reservation, StatutAtelier, StatutReservation
from app.services import ateliers as service
from app.services.ateliers import ErreurAtelier
from tests.conftest import entete
from tests.fabriques_ateliers import creer_apprenant_pret, creer_atelier, creer_formateur

API = "/api/v1"


def _nb_reservations(db, id_atelier: int) -> int:
    return db.scalar(select(func.count()).select_from(Reservation).where(Reservation.id_atelier == id_atelier))


class TestReservationConfirmee:
    def test_reservation_confirmee_si_place_disponible(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db), capacite=10)
        apprenant = creer_apprenant_pret(db)
        avant = datetime.now(UTC)

        reponse = client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(apprenant))

        assert reponse.status_code == 201
        corps = reponse.json()
        assert (corps["statut"], corps["id_atelier"], corps["date_annulation"]) == (
            "CONFIRMEE",
            atelier.id_atelier,
            None,
        )
        date_reservation = datetime.fromisoformat(corps["date_reservation"])
        assert avant - timedelta(seconds=5) <= date_reservation <= datetime.now(UTC) + timedelta(seconds=5)
        reservation = db.get(Reservation, corps["id_reservation"])
        assert (reservation.statut, reservation.id_apprenant) == (StatutReservation.CONFIRMEE, apprenant.id_user)
        detail = client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=entete(apprenant)).json()
        assert detail["places_restantes"] == 9


class TestAtelierComplet:
    def test_bdd_atelier_complet_de_10_places(self, client, db):
        """Étant donné un atelier complet (10 places prises), quand je réserve, alors c'est refusé (409)."""
        # Étant donné : un atelier de 10 places dont les 10 places sont réservées
        atelier = creer_atelier(db, creer_formateur(db), capacite=10)
        for i in range(10):
            inscrit = creer_apprenant_pret(db, f"inscrit{i}@exemple.com")
            reponse = client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(inscrit))
            assert reponse.status_code == 201
        moi = creer_apprenant_pret(db, "moi@exemple.com")

        # Quand : je réserve
        reponse = client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(moi))

        # Alors : refus 409, aucune réservation créée, ni liste d'attente (D-AT-2)
        assert reponse.status_code == 409
        assert reponse.json() == {"detail": "Cet atelier est complet.", "code": "ATELIER_COMPLET"}
        assert _nb_reservations(db, atelier.id_atelier) == 10
        assert db.scalar(select(func.count()).where(Reservation.statut == StatutReservation.EN_ATTENTE)) == 0
        detail = client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=entete(moi)).json()
        assert (detail["statut"], detail["places_restantes"]) == ("COMPLET", 0)

    def test_une_place_liberee_redevient_reservable(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db), capacite=8)
        premiers = [creer_apprenant_pret(db, f"p{i}@exemple.com") for i in range(8)]
        reservations = [
            client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(a)).json() for a in premiers
        ]
        retardataire = entete(creer_apprenant_pret(db, "tard@exemple.com"))
        url = f"{API}/ateliers/{atelier.id_atelier}/reservations"
        assert client.post(url, headers=retardataire).status_code == 409

        client.post(f"{API}/reservations/{reservations[0]['id_reservation']}/annuler", headers=entete(premiers[0]))

        assert client.post(url, headers=retardataire).status_code == 201


class TestErreurs:
    def test_atelier_introuvable_404(self, client, db):
        reponse = client.post(f"{API}/ateliers/999999/reservations", headers=entete(creer_apprenant_pret(db)))
        assert reponse.status_code == 404
        assert reponse.json()["code"] == "ATELIER_INTROUVABLE"

    def test_atelier_annule_409(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db), statut=StatutAtelier.ANNULE)
        reponse = client.post(
            f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(creer_apprenant_pret(db))
        )
        assert (reponse.status_code, reponse.json()["code"]) == (409, "ATELIER_NON_OUVERT")

    def test_atelier_commence_409(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db), dans=timedelta(minutes=-5))
        reponse = client.post(
            f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(creer_apprenant_pret(db))
        )
        assert (reponse.status_code, reponse.json()["code"]) == (409, "ATELIER_PASSE")
        assert _nb_reservations(db, atelier.id_atelier) == 0


class TestConcurrence:
    def test_reservations_simultanees_ne_depassent_jamais_la_capacite(self, db):
        """12 apprenants réservent en même temps un atelier de 10 places : exactement 10 confirmées, 2 refus."""
        atelier = creer_atelier(db, creer_formateur(db), capacite=10)
        candidats = [creer_apprenant_pret(db, f"c{i}@exemple.com").id_user for i in range(12)]
        depart = threading.Barrier(len(candidats))
        resultats: list[str] = []
        verrou_resultats = threading.Lock()

        def tenter(id_apprenant: int) -> None:
            with SessionLocal() as session:
                depart.wait()
                try:
                    service.reserver(session, id_apprenant, atelier.id_atelier)
                    issue = "ok"
                except ErreurAtelier as erreur:
                    issue = erreur.code.value
            with verrou_resultats:
                resultats.append(issue)

        fils = [threading.Thread(target=tenter, args=(id_apprenant,)) for id_apprenant in candidats]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(timeout=60)

        assert sorted(resultats) == ["ATELIER_COMPLET"] * 2 + ["ok"] * 10
        assert service.nombre_confirmees(db, atelier.id_atelier) == 10
        db.expire_all()
        assert db.get(Atelier, atelier.id_atelier).statut == StatutAtelier.COMPLET
