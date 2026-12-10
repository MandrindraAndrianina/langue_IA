"""API des ateliers et réservations : droits par rôle, format des erreurs, contrat des réponses."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.models import Permission, Reservation, RoleRBAC, StatutAtelier, StatutReservation, role_permission
from tests.conftest import creer_utilisateur, entete
from tests.fabriques_ateliers import ajouter_diagnostic, creer_apprenant_pret, creer_atelier, creer_formateur

API = "/api/v1"


def _corps_creation(formateur, **surcharges):
    corps = {
        "titre": "Small talk",
        "description": "Conversation guidée.",
        "date_heure": (datetime.now(UTC) + timedelta(days=5)).replace(microsecond=0).isoformat(),
        "duree": 90,
        "capacite_max": 8,
        "salle": "Salle Ivato",
        "id_formateur": formateur.id_user,
        "code_langue": "en",
        "code_niveau": "B1",
    }
    return corps | surcharges


class TestDroits:
    def test_non_connecte(self, client):
        assert client.get(f"{API}/ateliers").status_code == 401

    def test_seul_l_administrateur_cree_modifie_et_annule(self, client, db, admin_entete):
        formateur = creer_formateur(db)
        apprenant = entete(creer_utilisateur(db, email="a@exemple.com"))
        entete_formateur = entete(formateur)
        for en_tete in (apprenant, entete_formateur):
            assert client.post(f"{API}/ateliers", json=_corps_creation(formateur), headers=en_tete).status_code == 403

        reponse = client.post(f"{API}/ateliers", json=_corps_creation(formateur), headers=admin_entete)
        assert reponse.status_code == 201
        id_atelier = reponse.json()["id_atelier"]
        for en_tete in (apprenant, entete_formateur):
            assert client.patch(f"{API}/ateliers/{id_atelier}", json={"titre": "X"}, headers=en_tete).status_code == 403
            assert client.post(f"{API}/ateliers/{id_atelier}/annuler", headers=en_tete).status_code == 403

    def test_formateur_avec_permission_ne_peut_pas_gerer_les_ateliers(self, client, db):
        formateur = creer_formateur(db)
        atelier = creer_atelier(db, formateur)
        id_role = db.scalar(select(RoleRBAC.id_role).where(RoleRBAC.code == "FORMATEUR"))
        id_permission = db.scalar(select(Permission.id_permission).where(Permission.code == "workshops:manage"))
        db.execute(role_permission.insert().values(id_role=id_role, id_permission=id_permission))
        db.commit()
        headers = entete(formateur)

        assert client.post(f"{API}/ateliers", json=_corps_creation(formateur), headers=headers).status_code == 403
        assert (
            client.patch(f"{API}/ateliers/{atelier.id_atelier}", json={"titre": "X"}, headers=headers).status_code
            == 403
        )
        assert client.post(f"{API}/ateliers/{atelier.id_atelier}/annuler", headers=headers).status_code == 403

    def test_seul_l_apprenant_reserve(self, client, db, admin_entete):
        formateur = creer_formateur(db)
        atelier = creer_atelier(db, formateur)
        url = f"{API}/ateliers/{atelier.id_atelier}/reservations"
        assert client.post(url).status_code == 401
        assert client.post(url, headers=admin_entete).status_code == 403
        assert client.post(url, headers=entete(formateur)).status_code == 403
        assert client.get(f"{API}/reservations/mes", headers=admin_entete).status_code == 403

    def test_un_apprenant_n_annule_pas_la_reservation_d_un_autre(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db))
        proprietaire = creer_apprenant_pret(db)
        reservation = client.post(
            f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(proprietaire)
        ).json()
        autre = entete(creer_utilisateur(db, email="autre@exemple.com"))
        reponse = client.post(f"{API}/reservations/{reservation['id_reservation']}/annuler", headers=autre)
        assert reponse.status_code == 404
        assert reponse.json()["code"] == "RESERVATION_INTROUVABLE"

    def test_formateur_ne_voit_que_ses_ateliers(self, client, db):
        hery = creer_formateur(db)
        lova = creer_formateur(db, "lova@exemple.com")
        a_venir = creer_atelier(db, hery, dans=timedelta(days=2))
        creer_atelier(db, hery, dans=timedelta(days=9))
        passe = creer_atelier(db, hery, dans=timedelta(days=-2))
        creer_atelier(db, lova, dans=timedelta(days=4))

        corps = client.get(f"{API}/formateur/ateliers", headers=entete(hery)).json()
        assert [a["id_atelier"] for a in corps["a_venir"]][0] == a_venir.id_atelier
        assert len(corps["a_venir"]) == 2
        assert [a["id_atelier"] for a in corps["passes"]] == [passe.id_atelier]
        assert all(a["formateur"]["id_user"] == hery.id_user for a in corps["a_venir"] + corps["passes"])
        assert client.get(f"{API}/formateur/ateliers", headers=entete(creer_utilisateur(db))).status_code == 403

    def test_inscrits_sans_email_et_reserves_au_formateur_ou_a_l_admin(self, client, db, admin_entete):
        hery = creer_formateur(db)
        atelier = creer_atelier(db, hery)
        apprenant = creer_apprenant_pret(db, "mamy@exemple.com")
        client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(apprenant))
        url = f"{API}/ateliers/{atelier.id_atelier}/inscrits"

        for en_tete in (entete(hery), admin_entete):
            reponse = client.get(url, headers=en_tete)
            assert reponse.status_code == 200
            assert reponse.json() == [{"id_user": apprenant.id_user, "nom": "RAKOTO", "prenom": "Rova"}]
            assert "mamy@exemple.com" not in reponse.text and "mot_de_passe" not in reponse.text

        assert client.get(url, headers=entete(creer_formateur(db, "lova@exemple.com"))).status_code == 403
        assert client.get(url, headers=entete(apprenant)).status_code == 403


class TestContrat:
    def test_conflit_formateur_retourne_un_message_explicite(self, client, db, admin_entete):
        formateur = creer_formateur(db)
        debut = (datetime.now(UTC) + timedelta(days=5)).replace(microsecond=0)
        premier = client.post(
            f"{API}/ateliers",
            json=_corps_creation(formateur, date_heure=debut.isoformat()),
            headers=admin_entete,
        )
        assert premier.status_code == 201

        conflit = client.post(
            f"{API}/ateliers",
            json=_corps_creation(formateur, date_heure=(debut + timedelta(minutes=30)).isoformat()),
            headers=admin_entete,
        )
        assert conflit.status_code == 409
        assert conflit.json() == {
            "detail": "Ce formateur anime déjà un atelier sur ce créneau.",
            "code": "CHEVAUCHEMENT_FORMATEUR",
        }
        assert client.get(f"{API}/ateliers", headers=admin_entete).json()["total"] == 1

    def test_creation_et_liste(self, client, db, admin_entete):
        formateur = creer_formateur(db)
        cree = client.post(f"{API}/ateliers", json=_corps_creation(formateur), headers=admin_entete).json()
        assert cree["statut"] == "OUVERT"
        assert cree["places_restantes"] == 8
        assert cree["langue"] == {"code": "en", "libelle": "Anglais"}
        assert cree["niveau"]["code"] == "B1"
        assert cree["formateur"] == {"id_user": formateur.id_user, "nom": "RANDRIA", "prenom": "Hery"}
        debut = datetime.fromisoformat(cree["date_heure"])
        assert datetime.fromisoformat(cree["fin"]) - debut == timedelta(minutes=90)

        francais = creer_formateur(db, "lova@exemple.com", code_langue="fr")
        creer_atelier(db, francais, dans=timedelta(days=2), code_langue="fr")
        page = client.get(f"{API}/ateliers", params={"code_langue": "en"}, headers=admin_entete).json()
        assert page["total"] == 1 and page["page"] == 1 and page["page_size"] == 10
        assert page["items"][0]["id_atelier"] == cree["id_atelier"]
        tous = client.get(f"{API}/ateliers", headers=admin_entete).json()
        assert [a["langue"]["code"] for a in tous["items"]] == ["fr", "en"]  # le plus proche d'abord

    def test_filtre_statut_et_date(self, client, db, admin_entete):
        formateur = creer_formateur(db)
        creer_atelier(db, formateur, dans=timedelta(days=1), statut=StatutAtelier.ANNULE)
        prochain = creer_atelier(db, formateur, dans=timedelta(days=6))
        params = {"statut": "OUVERT", "a_partir_du": (datetime.now(UTC) + timedelta(days=2)).isoformat()}
        page = client.get(f"{API}/ateliers", params=params, headers=admin_entete).json()
        assert [a["id_atelier"] for a in page["items"]] == [prochain.id_atelier]

    def test_erreur_metier_detail_et_code(self, client, db, admin_entete):
        corps = _corps_creation(creer_formateur(db), capacite_max=11)
        reponse = client.post(f"{API}/ateliers", json=corps, headers=admin_entete)
        assert reponse.status_code == 422
        assert reponse.json() == {
            "detail": "La capacité doit être comprise entre 8 et 10 places, sans descendre sous le nombre d'inscrits.",
            "code": "CAPACITE_INVALIDE",
        }

    def test_le_client_ne_fournit_pas_le_statut(self, client, db, admin_entete):
        corps = _corps_creation(creer_formateur(db), statut="COMPLET")
        assert client.post(f"{API}/ateliers", json=corps, headers=admin_entete).status_code == 422

    def test_atelier_introuvable(self, client, admin_entete):
        reponse = client.get(f"{API}/ateliers/999", headers=admin_entete)
        assert reponse.status_code == 404
        assert reponse.json()["code"] == "ATELIER_INTROUVABLE"

    def test_modification_partielle(self, client, db, admin_entete):
        atelier = creer_atelier(db, creer_formateur(db))
        reponse = client.patch(
            f"{API}/ateliers/{atelier.id_atelier}", json={"salle": "Salle 4", "titre": None}, headers=admin_entete
        )
        assert reponse.status_code == 200
        assert (reponse.json()["salle"], reponse.json()["titre"]) == ("Salle 4", "Conversation")

    def test_annulation_par_l_admin(self, client, db, admin, admin_entete):
        atelier = creer_atelier(db, creer_formateur(db))
        apprenant = creer_apprenant_pret(db)
        client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(apprenant))
        reponse = client.post(f"{API}/ateliers/{atelier.id_atelier}/annuler", headers=admin_entete)
        assert reponse.status_code == 200
        assert reponse.json()["statut"] == "ANNULE"
        assert client.get(f"{API}/reservations/mes", headers=entete(apprenant)).json() == []
        # D-AT-4 : trace persistée en base (auteur = l'administrateur connecté, date)
        reservation = db.scalar(select(Reservation).where(Reservation.id_atelier == atelier.id_atelier))
        db.refresh(reservation)
        assert reservation.statut == StatutReservation.ANNULEE
        assert (reservation.annulee_par, reservation.date_annulation is not None) == (admin.id_user, True)


class TestParcoursApprenant:
    def test_detail_reserver_mes_reservations_annuler(self, client, db):
        formateur = creer_formateur(db)
        loin = creer_atelier(db, formateur, dans=timedelta(days=8))
        proche = creer_atelier(db, formateur, dans=timedelta(days=2))
        apprenant = entete(creer_apprenant_pret(db))

        detail = client.get(f"{API}/ateliers/{proche.id_atelier}", headers=apprenant).json()
        assert (detail["ma_reservation"], detail["reservable"], detail["raison_non_reservable"]) == (None, True, None)

        reponse = client.post(f"{API}/ateliers/{proche.id_atelier}/reservations", headers=apprenant)
        assert reponse.status_code == 201
        reservation = reponse.json()
        assert reservation["statut"] == "CONFIRMEE"
        assert reservation["date_annulation"] is None
        assert reservation["atelier"]["id_atelier"] == proche.id_atelier
        # Résumé d'atelier des réservations : avec le formateur (identité sans e-mail)
        assert reservation["atelier"]["formateur"] == {"id_user": formateur.id_user, "nom": "RANDRIA", "prenom": "Hery"}
        assert "id_abonnement" not in reservation
        client.post(f"{API}/ateliers/{loin.id_atelier}/reservations", headers=apprenant)

        detail = client.get(f"{API}/ateliers/{proche.id_atelier}", headers=apprenant).json()
        assert detail["ma_reservation"] == {"id_reservation": reservation["id_reservation"], "statut": "CONFIRMEE"}
        assert (detail["reservable"], detail["raison_non_reservable"]) == (False, "DOUBLE_RESERVATION")
        assert detail["places_restantes"] == 7

        mes = client.get(f"{API}/reservations/mes", params={"limite": 1}, headers=apprenant).json()
        assert [r["id_atelier"] for r in mes] == [proche.id_atelier]  # le prochain atelier

        annulation = client.post(f"{API}/reservations/{reservation['id_reservation']}/annuler", headers=apprenant)
        assert annulation.status_code == 200
        assert annulation.json()["quota_restitue"] is None
        assert annulation.json()["reservation"]["statut"] == "ANNULEE"
        mes = client.get(f"{API}/reservations/mes", headers=apprenant).json()
        assert [r["id_atelier"] for r in mes] == [loin.id_atelier]

    def test_refus_metier_sans_reservation_creee(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db), code_niveau="C1")
        apprenant = entete(creer_apprenant_pret(db, code_niveau="B1"))
        reponse = client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=apprenant)
        assert reponse.status_code == 422
        assert reponse.json()["code"] == "NIVEAU_INSUFFISANT"
        assert client.get(f"{API}/reservations/mes", headers=apprenant).json() == []

    def test_apprenant_sans_abonnement_peut_reserver_et_places_sont_recalculees(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db))
        apprenant = creer_utilisateur(db, email="nouveau@exemple.com")
        ajouter_diagnostic(db, apprenant, "en", "B2")
        headers = entete(apprenant)

        detail = client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=headers).json()
        assert (detail["reservable"], detail["raison_non_reservable"]) == (True, None)

        reponse = client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=headers)
        assert reponse.status_code == 201
        assert "id_abonnement" not in reponse.json()
        detail = client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=headers).json()
        assert detail["places_restantes"] == atelier.capacite_max - 1


class TestDisponibilite:
    """US57 : places, statut complet calculé, unicité de la réservation active, cloisonnement par rôle."""

    def _remplir(self, db, atelier, nombre):
        """Réservations confirmées insérées directement : le statut enregistré de l'atelier n'est pas mis à jour."""
        for i in range(nombre):
            apprenant = creer_utilisateur(db, email=f"plein{i}@exemple.com")
            db.add(Reservation(id_apprenant=apprenant.id_user, id_atelier=atelier.id_atelier))
        db.commit()

    def test_statut_complet_calcule_depuis_les_confirmees(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db), capacite=8)
        self._remplir(db, atelier, 8)
        db.refresh(atelier)
        assert atelier.statut == StatutAtelier.OUVERT  # rien n'a été saisi à la main

        apprenant = creer_apprenant_pret(db)
        headers = entete(apprenant)
        detail = client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=headers).json()
        assert (detail["statut"], detail["places_restantes"]) == ("COMPLET", 0)
        assert (detail["reservable"], detail["raison_non_reservable"]) == (False, "ATELIER_COMPLET")
        liste = client.get(f"{API}/ateliers", headers=headers).json()["items"]
        assert [(a["statut"], a["places_restantes"]) for a in liste] == [("COMPLET", 0)]

        reponse = client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=headers)
        assert reponse.status_code == 409
        assert reponse.json()["code"] == "ATELIER_COMPLET"  # D-AT-2 : pas de liste d'attente

    def test_places_restantes_suivent_les_reservations(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db), capacite=8)
        apprenant = entete(creer_apprenant_pret(db))
        url = f"{API}/ateliers/{atelier.id_atelier}"
        reservation = client.post(f"{url}/reservations", headers=apprenant).json()
        assert client.get(url, headers=apprenant).json()["places_restantes"] == 7
        client.post(f"{API}/reservations/{reservation['id_reservation']}/annuler", headers=apprenant)
        detail = client.get(url, headers=apprenant).json()
        assert (detail["statut"], detail["places_restantes"]) == ("OUVERT", 8)

    def test_double_reservation_active_refusee(self, client, db):
        atelier = creer_atelier(db, creer_formateur(db))
        apprenant = entete(creer_apprenant_pret(db))
        url = f"{API}/ateliers/{atelier.id_atelier}/reservations"
        assert client.post(url, headers=apprenant).status_code == 201
        reponse = client.post(url, headers=apprenant)
        assert reponse.status_code == 409
        assert reponse.json() == {"detail": "Vous avez déjà réservé cet atelier.", "code": "DOUBLE_RESERVATION"}
        assert db.scalar(select(func.count()).select_from(Reservation)) == 1

    def test_cloisonnement_par_role(self, client, db, admin_entete):
        formateur = creer_formateur(db)
        atelier = creer_atelier(db, formateur)
        apprenant = creer_apprenant_pret(db)
        reservation = client.post(f"{API}/ateliers/{atelier.id_atelier}/reservations", headers=entete(apprenant)).json()
        annuler = f"{API}/reservations/{reservation['id_reservation']}/annuler"

        # Apprenant : ni gestion des ateliers, ni espace formateur, ni liste des inscrits
        assert (
            client.post(f"{API}/ateliers", json=_corps_creation(formateur), headers=entete(apprenant)).status_code
            == 403
        )
        assert client.get(f"{API}/formateur/ateliers", headers=entete(apprenant)).status_code == 403
        assert client.get(f"{API}/ateliers/{atelier.id_atelier}/inscrits", headers=entete(apprenant)).status_code == 403
        # Formateur et administrateur : pas d'accès aux réservations d'un apprenant
        for en_tete in (entete(formateur), admin_entete):
            assert client.get(f"{API}/reservations/mes", headers=en_tete).status_code == 403
            assert client.post(annuler, headers=en_tete).status_code == 403
        # La réservation reste intacte
        assert db.scalar(select(Reservation.statut)) == StatutReservation.CONFIRMEE


def test_role_formateur_detail_sans_champs_apprenant(client, db):
    formateur = creer_formateur(db)
    atelier = creer_atelier(db, formateur)
    detail = client.get(f"{API}/ateliers/{atelier.id_atelier}", headers=entete(formateur)).json()
    assert detail["ma_reservation"] is None and detail["reservable"] is None
