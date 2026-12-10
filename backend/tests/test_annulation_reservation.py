"""US59 : annulation d'une réservation par l'apprenant (DELETE /reservations/{id}, alias POST …/annuler).

D-AT-6 : annulation possible jusqu'à 24 h avant le début (24 h pile comprises), refus 409 explicite au-delà ;
la réservation passe ANNULEE avec sa date et la place est libérée. Pas de liste d'attente (D-AT-2).
"""

from datetime import timedelta

import pytest

from app.models import Reservation, StatutReservation
from app.services import ateliers as service
from app.services.ateliers import DELAI_ANNULATION, ErreurAtelier
from tests.conftest import creer_utilisateur, entete
from tests.fabriques_ateliers import creer_apprenant_pret, creer_atelier, creer_formateur

API = "/api/v1"
MESSAGE_DELAI = "L'annulation n'est plus possible à moins de 24 h du début de l'atelier."


def _reserver(client, db, dans: timedelta = timedelta(days=3), capacite: int = 8, email: str = "rova@exemple.com"):
    atelier = creer_atelier(db, creer_formateur(db), dans=dans, capacite=capacite)
    apprenant = creer_apprenant_pret(db, email)
    corps = client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(apprenant)).json()
    return atelier, apprenant, corps["id_reservation"]


class TestAnnulationAcceptee:
    def test_delete_annule_et_libere_la_place(self, client, db):
        atelier, apprenant, id_reservation = _reserver(client, db)
        headers = entete(apprenant)
        assert client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=headers).json()["places_restantes"] == 7

        reponse = client.delete(f"{API}/reservations/{id_reservation}", headers=headers)

        assert reponse.status_code == 200
        corps = reponse.json()
        assert corps["reservation"]["statut"] == "ANNULEE"
        assert corps["reservation"]["date_annulation"] is not None
        assert corps["quota_restitue"] is None  # aucun abonnement (D-AT-3)
        # État persisté : statut, date et auteur (D-AT-4)
        reservation = db.get(Reservation, id_reservation)
        assert reservation.statut == StatutReservation.ANNULEE
        assert reservation.date_annulation is not None
        assert reservation.annulee_par == apprenant.id_user
        # Compteur de places mis à jour
        detail = client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=headers).json()
        assert (detail["places_restantes"], detail["ma_reservation"]) == (8, None)

    def test_place_liberee_d_un_atelier_complet(self, client, db):
        """La place libérée rend l'atelier à nouveau réservable (pas de liste d'attente : D-AT-2)."""
        atelier = creer_atelier(db, creer_formateur(db), capacite=8)
        inscrits = [creer_apprenant_pret(db, f"i{i}@exemple.com") for i in range(8)]
        ids = [
            client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(a)).json()["id_reservation"]
            for a in inscrits
        ]
        autre = entete(creer_apprenant_pret(db, "autre@exemple.com"))
        assert client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=autre).json()["statut"] == "COMPLET"

        assert client.delete(f"{API}/reservations/{ids[0]}", headers=entete(inscrits[0])).status_code == 200

        detail = client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=autre).json()
        assert (detail["statut"], detail["places_restantes"], detail["reservable"]) == ("OUVERT", 1, True)

    def test_alias_post_annuler_conserve(self, client, db):
        _, apprenant, id_reservation = _reserver(client, db)
        reponse = client.post(f"{API}/reservations/{id_reservation}/annuler", headers=entete(apprenant))
        assert (reponse.status_code, reponse.json()["reservation"]["statut"]) == (200, "ANNULEE")


class TestDelaiAnnulation:
    def test_moins_de_24h_refusee_avec_message_explicite(self, client, db):
        _, apprenant, id_reservation = _reserver(client, db, dans=timedelta(hours=23))

        reponse = client.delete(f"{API}/reservations/{id_reservation}", headers=entete(apprenant))

        assert reponse.status_code == 409
        assert reponse.json() == {"detail": MESSAGE_DELAI, "code": "DELAI_ANNULATION_DEPASSE"}
        reservation = db.get(Reservation, id_reservation)
        assert (reservation.statut, reservation.date_annulation) == (StatutReservation.CONFIRMEE, None)

    @pytest.mark.parametrize(
        ("avant_le_debut", "acceptee"),
        [
            (DELAI_ANNULATION + timedelta(hours=1), True),
            (DELAI_ANNULATION, True),  # 24 h pile : encore possible
            (DELAI_ANNULATION - timedelta(seconds=1), False),
            (timedelta(0), False),  # au début de la séance
            (-timedelta(hours=1), False),  # séance commencée
        ],
    )
    def test_borne_des_24_heures(self, db, avant_le_debut, acceptee):
        atelier = creer_atelier(db, creer_formateur(db), dans=timedelta(days=3))
        apprenant = creer_apprenant_pret(db)
        reservation = service.reserver(db, apprenant.id_user, atelier.id_atelier)
        instant = atelier.date_heure - avant_le_debut

        if acceptee:
            resultat = service.annuler_reservation(db, apprenant.id_user, reservation.id_reservation, instant=instant)
            assert (resultat.reservation.statut, resultat.reservation.date_annulation) == (
                StatutReservation.ANNULEE,
                instant,
            )
        else:
            with pytest.raises(ErreurAtelier) as erreur:
                service.annuler_reservation(db, apprenant.id_user, reservation.id_reservation, instant=instant)
            assert erreur.value.code.value == "DELAI_ANNULATION_DEPASSE"
            db.refresh(reservation)
            assert reservation.statut == StatutReservation.CONFIRMEE


class TestRefus:
    def test_deja_annulee_409(self, client, db):
        _, apprenant, id_reservation = _reserver(client, db)
        client.delete(f"{API}/reservations/{id_reservation}", headers=entete(apprenant))
        reponse = client.delete(f"{API}/reservations/{id_reservation}", headers=entete(apprenant))
        assert (reponse.status_code, reponse.json()["code"]) == (409, "ANNULATION_IMPOSSIBLE")

    def test_reservation_d_un_autre_apprenant_404(self, client, db):
        _, _, id_reservation = _reserver(client, db)
        autre = entete(creer_utilisateur(db, email="autre@exemple.com"))
        reponse = client.delete(f"{API}/reservations/{id_reservation}", headers=autre)
        assert (reponse.status_code, reponse.json()["code"]) == (404, "RESERVATION_INTROUVABLE")

    def test_reservation_inexistante_404(self, client, db):
        reponse = client.delete(f"{API}/reservations/999999", headers=entete(creer_apprenant_pret(db)))
        assert (reponse.status_code, reponse.json()["code"]) == (404, "RESERVATION_INTROUVABLE")

    def test_autres_roles_403_et_sans_jeton_401(self, client, db, admin_entete):
        formateur = creer_formateur(db, "lova@exemple.com")
        _, _, id_reservation = _reserver(client, db)
        url = f"{API}/reservations/{id_reservation}"
        assert client.delete(url).status_code == 401
        assert client.delete(url, headers=entete(formateur)).status_code == 403
        assert client.delete(url, headers=admin_entete).status_code == 403
        assert db.get(Reservation, id_reservation).statut == StatutReservation.CONFIRMEE
