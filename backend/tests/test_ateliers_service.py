"""Service des ateliers sur base réelle : contraintes, administration, réservation, annulation, concurrence."""

import threading
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.models import Abonnement, Reservation, Role, StatutAbonnement, StatutAtelier, StatutReservation
from app.services import ateliers as service
from app.services.ateliers import CodeErreurAtelier as Code
from app.services.ateliers import ErreurAtelier
from app.services.regles_ateliers import quota_atelier_restant
from tests.conftest import creer_utilisateur
from tests.fabriques_ateliers import (
    ajouter_abonnement,
    ajouter_diagnostic,
    creer_apprenant_pret,
    creer_atelier,
    creer_formateur,
    langue,
    niveau,
)


def _erreur(code: Code, fonction, *args, **kwargs) -> None:
    with pytest.raises(ErreurAtelier) as erreur:
        fonction(*args, **kwargs)
    assert erreur.value.code == code


def _nb_reservations(db) -> int:
    return db.scalar(select(func.count()).select_from(Reservation))


def _donnees(formateur, **surcharges):
    donnees = {
        "titre": "Small talk",
        "description": "Conversation guidée.",
        "date_heure": (datetime.now(UTC) + timedelta(days=5)).replace(microsecond=0),
        "duree": 90,
        "capacite_max": 8,
        "salle": "Salle Ivato",
        "id_formateur": formateur.id_user,
        "code_langue": "en",
        "code_niveau": "B1",
    }
    return donnees | surcharges


class TestContraintesBase:
    @pytest.mark.parametrize("capacite", [7, 11])
    def test_capacite_hors_8_10_refusee_en_base(self, db, capacite):
        with pytest.raises(IntegrityError, match="ck_atelier_capacite_8_10"):
            creer_atelier(db, creer_formateur(db), capacite=capacite)

    @pytest.mark.parametrize("capacite", [8, 10])
    def test_capacite_8_et_10_acceptees(self, db, capacite):
        assert creer_atelier(db, creer_formateur(db), capacite=capacite).id_atelier

    def test_salle_vide_refusee_en_base(self, db):
        with pytest.raises(IntegrityError, match="ck_atelier_salle_non_vide"):
            creer_atelier(db, creer_formateur(db), salle="   ")

    def test_index_unique_partiel(self, db):
        apprenant = creer_apprenant_pret(db)
        atelier = creer_atelier(db, creer_formateur(db))
        abonnement = db.scalar(select(Abonnement))
        ligne = {
            "id_apprenant": apprenant.id_user,
            "id_atelier": atelier.id_atelier,
            "id_abonnement": abonnement.id_abonnement,
        }
        db.add(
            Reservation(
                **ligne, statut=StatutReservation.ANNULEE, date_annulation=datetime.now(UTC) + timedelta(seconds=1)
            )
        )
        db.add(Reservation(**ligne))
        db.commit()  # une annulée + une active : autorisé
        db.add(Reservation(**ligne))
        with pytest.raises(IntegrityError, match="uq_reservation_active"):
            db.commit()


class TestCreationAtelier:
    def test_nominal(self, db):
        formateur = creer_formateur(db)
        atelier = service.creer_atelier(db, **_donnees(formateur, salle="  Salle 2  "))
        assert atelier.statut == StatutAtelier.OUVERT
        assert atelier.salle == "Salle 2"
        assert (atelier.langue.code, atelier.niveau.code) == ("en", "B1")

    @pytest.mark.parametrize("capacite", [7, 11])
    def test_capacite_invalide(self, db, capacite):
        _erreur(
            Code.CAPACITE_INVALIDE, service.creer_atelier, db, **_donnees(creer_formateur(db), capacite_max=capacite)
        )

    def test_salle_vide(self, db):
        _erreur(Code.SALLE_OBLIGATOIRE, service.creer_atelier, db, **_donnees(creer_formateur(db), salle="  "))

    def test_formateur_qui_n_enseigne_pas_la_langue(self, db):
        formateur = creer_formateur(db, code_langue="fr")
        _erreur(Code.FORMATEUR_LANGUE, service.creer_atelier, db, **_donnees(formateur))

    def test_niveau_hors_referentiel_de_la_langue(self, db):
        _erreur(
            Code.NIVEAU_HORS_REFERENTIEL,
            service.creer_atelier,
            db,
            **_donnees(creer_formateur(db), code_niveau="HSK 3"),
        )

    def test_langue_inconnue(self, db):
        _erreur(Code.LANGUE_INCONNUE, service.creer_atelier, db, **_donnees(creer_formateur(db), code_langue="xx"))

    def test_formateur_introuvable(self, db):
        apprenant = creer_utilisateur(db)
        _erreur(Code.FORMATEUR_INTROUVABLE, service.creer_atelier, db, **_donnees(apprenant))

    def test_date_passee(self, db):
        passe = datetime.now(UTC) - timedelta(hours=1)
        _erreur(Code.ATELIER_PASSE, service.creer_atelier, db, **_donnees(creer_formateur(db), date_heure=passe))

    def test_chevauchement_formateur(self, db):
        formateur = creer_formateur(db)
        premier = service.creer_atelier(db, **_donnees(formateur))
        une_minute_avant_la_fin = premier.date_heure + timedelta(minutes=premier.duree - 1)
        _erreur(
            Code.CHEVAUCHEMENT_FORMATEUR,
            service.creer_atelier,
            db,
            **_donnees(formateur, date_heure=une_minute_avant_la_fin),
        )

    def test_bout_a_bout_et_atelier_annule_ne_chevauchent_pas(self, db):
        formateur = creer_formateur(db)
        premier = service.creer_atelier(db, **_donnees(formateur))
        fin = premier.date_heure + timedelta(minutes=premier.duree)
        assert service.creer_atelier(db, **_donnees(formateur, date_heure=fin))
        admin = creer_utilisateur(db, role=Role.ADMINISTRATEUR, email="admin@exemple.com")
        service.annuler_atelier(db, premier.id_atelier, id_auteur=admin.id_user)
        assert service.creer_atelier(db, **_donnees(formateur, date_heure=premier.date_heure))


class TestReservation:
    def test_nominal(self, db):
        apprenant = creer_apprenant_pret(db)
        atelier = creer_atelier(db, creer_formateur(db))
        reservation = service.reserver(db, apprenant.id_user, atelier.id_atelier)
        assert reservation.statut == StatutReservation.CONFIRMEE
        assert reservation.id_abonnement is None
        assert service.nombre_confirmees(db, atelier.id_atelier) == 1

    def test_atelier_introuvable(self, db):
        _erreur(Code.ATELIER_INTROUVABLE, service.reserver, db, creer_apprenant_pret(db).id_user, 999)

    def test_atelier_annule(self, db):
        atelier = creer_atelier(db, creer_formateur(db), statut=StatutAtelier.ANNULE)
        _erreur(Code.ATELIER_NON_OUVERT, service.reserver, db, creer_apprenant_pret(db).id_user, atelier.id_atelier)

    def test_a_l_instant_exact_du_debut(self, db):
        apprenant = creer_apprenant_pret(db)
        atelier = creer_atelier(db, creer_formateur(db))
        _erreur(
            Code.ATELIER_PASSE, service.reserver, db, apprenant.id_user, atelier.id_atelier, instant=atelier.date_heure
        )
        une_seconde_avant = atelier.date_heure - timedelta(seconds=1)
        assert service.reserver(db, apprenant.id_user, atelier.id_atelier, instant=une_seconde_avant)

    def test_sans_abonnement(self, db):
        apprenant = creer_utilisateur(db)
        ajouter_diagnostic(db, apprenant, "en", "B2")
        atelier = creer_atelier(db, creer_formateur(db))
        reservation = service.reserver(db, apprenant.id_user, atelier.id_atelier)
        assert reservation.id_abonnement is None
        assert _nb_reservations(db) == 1

    def test_abonnement_expire_ne_bloque_pas(self, db):
        apprenant = creer_utilisateur(db)
        ajouter_diagnostic(db, apprenant, "en", "B2")
        ajouter_abonnement(db, apprenant, statut=StatutAbonnement.EXPIRE)
        atelier = creer_atelier(db, creer_formateur(db))
        assert service.reserver(db, apprenant.id_user, atelier.id_atelier).id_abonnement is None

    def test_plusieurs_abonnements_actifs(self, db):
        apprenant = creer_apprenant_pret(db)
        ajouter_abonnement(db, apprenant)
        atelier = creer_atelier(db, creer_formateur(db))
        assert service.reserver(db, apprenant.id_user, atelier.id_atelier).id_abonnement is None

    def test_langue_non_incluse_dans_la_formule(self, db):
        apprenant = creer_utilisateur(db)
        ajouter_diagnostic(db, apprenant, "en", "B2")
        ajouter_abonnement(db, apprenant, langues=("fr",))
        atelier = creer_atelier(db, creer_formateur(db))
        assert service.reserver(db, apprenant.id_user, atelier.id_atelier).id_abonnement is None

    def test_hors_periode_de_l_abonnement(self, db):
        apprenant = creer_utilisateur(db)
        ajouter_diagnostic(db, apprenant, "en", "B2")
        ajouter_abonnement(db, apprenant, fin=date.today() + timedelta(days=2))
        atelier = creer_atelier(db, creer_formateur(db), dans=timedelta(days=10))
        assert service.reserver(db, apprenant.id_user, atelier.id_atelier).id_abonnement is None

    def test_niveau_insuffisant(self, db):
        apprenant = creer_apprenant_pret(db, code_niveau="A2")
        atelier = creer_atelier(db, creer_formateur(db), code_niveau="B1")
        _erreur(Code.NIVEAU_INSUFFISANT, service.reserver, db, apprenant.id_user, atelier.id_atelier)

    def test_niveau_egal_au_niveau_requis(self, db):
        apprenant = creer_apprenant_pret(db, code_niveau="B1")
        atelier = creer_atelier(db, creer_formateur(db), code_niveau="B1")
        assert service.reserver(db, apprenant.id_user, atelier.id_atelier)

    def test_niveau_inconnu_sans_diagnostic_dans_la_langue(self, db):
        apprenant = creer_apprenant_pret(db, code_langue="fr")
        atelier = creer_atelier(db, creer_formateur(db), code_langue="en")
        _erreur(Code.NIVEAU_INCONNU, service.reserver, db, apprenant.id_user, atelier.id_atelier)

    def test_double_reservation_puis_nouvelle_apres_annulation(self, db):
        apprenant = creer_apprenant_pret(db)
        atelier = creer_atelier(db, creer_formateur(db))
        premiere = service.reserver(db, apprenant.id_user, atelier.id_atelier)
        _erreur(Code.DOUBLE_RESERVATION, service.reserver, db, apprenant.id_user, atelier.id_atelier)
        service.annuler_reservation(db, apprenant.id_user, premiere.id_reservation)
        assert service.reserver(db, apprenant.id_user, atelier.id_atelier).statut == StatutReservation.CONFIRMEE

    def test_chevauchement_apprenant(self, db):
        apprenant = creer_apprenant_pret(db)
        premier = creer_atelier(db, creer_formateur(db), duree=60)
        second = creer_atelier(
            db, creer_formateur(db, "lova@exemple.com"), dans=timedelta(days=3, minutes=59), duree=60
        )
        service.reserver(db, apprenant.id_user, premier.id_atelier)
        _erreur(Code.CHEVAUCHEMENT_APPRENANT, service.reserver, db, apprenant.id_user, second.id_atelier)

    def test_complet_puis_ouvert(self, db):
        atelier = creer_atelier(db, creer_formateur(db), capacite=8)
        apprenants = [creer_apprenant_pret(db, f"a{i}@exemple.com") for i in range(9)]
        reservations = [service.reserver(db, a.id_user, atelier.id_atelier) for a in apprenants[:8]]
        db.refresh(atelier)
        assert atelier.statut == StatutAtelier.COMPLET
        _erreur(Code.ATELIER_COMPLET, service.reserver, db, apprenants[8].id_user, atelier.id_atelier)

        service.annuler_reservation(db, apprenants[0].id_user, reservations[0].id_reservation)
        db.refresh(atelier)
        assert atelier.statut == StatutAtelier.OUVERT
        assert service.reserver(db, apprenants[8].id_user, atelier.id_atelier)

    def test_quota_epuise_ne_bloque_pas(self, db):
        apprenant = creer_apprenant_pret(db, quota=1)
        formateur = creer_formateur(db)
        premier = creer_atelier(db, formateur, dans=timedelta(days=3))
        second = creer_atelier(db, formateur, dans=timedelta(days=4))
        service.reserver(db, apprenant.id_user, premier.id_atelier)
        reservation = service.reserver(db, apprenant.id_user, second.id_atelier)
        assert reservation.id_abonnement is None
        assert _nb_reservations(db) == 2

    def test_reste_valide_apres_renouvellement(self, db):
        apprenant = creer_apprenant_pret(db)
        atelier = creer_atelier(db, creer_formateur(db))
        reservation = service.reserver(db, apprenant.id_user, atelier.id_atelier)
        ancien = db.scalar(select(Abonnement).where(Abonnement.id_apprenant == apprenant.id_user))
        reservation.id_abonnement = ancien.id_abonnement
        db.commit()
        ancien.statut = StatutAbonnement.EXPIRE
        db.commit()
        ajouter_abonnement(db, apprenant)

        db.refresh(reservation)
        assert reservation.statut == StatutReservation.CONFIRMEE
        assert reservation.id_abonnement == ancien.id_abonnement

    def test_raison_non_reservable_sans_ecriture(self, db):
        apprenant = creer_apprenant_pret(db, code_niveau="A1")
        atelier = creer_atelier(db, creer_formateur(db))
        assert service.raison_non_reservable(db, apprenant.id_user, atelier) == Code.NIVEAU_INSUFFISANT
        assert _nb_reservations(db) == 0


class TestAnnulation:
    def _reserver(self, db, dans: timedelta):
        apprenant = creer_apprenant_pret(db, quota=1)
        atelier = creer_atelier(db, creer_formateur(db), dans=dans)
        reservation = service.reserver(db, apprenant.id_user, atelier.id_atelier)
        abonnement_id = db.scalar(select(Abonnement.id_abonnement).where(Abonnement.id_apprenant == apprenant.id_user))
        reservation.id_abonnement = abonnement_id
        db.commit()
        return apprenant, atelier, reservation

    def test_annulation_sans_abonnement_ne_signale_pas_de_restitution(self, db):
        apprenant = creer_utilisateur(db)
        ajouter_diagnostic(db, apprenant, "en", "B2")
        atelier = creer_atelier(db, creer_formateur(db), dans=timedelta(days=3))
        reservation = service.reserver(db, apprenant.id_user, atelier.id_atelier)

        resultat = service.annuler_reservation(db, apprenant.id_user, reservation.id_reservation)

        assert resultat.quota_restitue is None
        # D-AT-4 : l'apprenant est l'auteur de sa propre annulation
        assert resultat.reservation.annulee_par == apprenant.id_user
        assert resultat.reservation.date_annulation is not None

    def _quota_restant(self, db, reservation):
        abonnement = db.get(Abonnement, reservation.id_abonnement)
        imputees = db.scalars(select(Reservation).where(Reservation.id_abonnement == abonnement.id_abonnement)).all()
        return quota_atelier_restant(abonnement, imputees)

    def test_24h_pile_restitue_le_quota(self, db):
        apprenant, atelier, reservation = self._reserver(db, timedelta(days=3))
        instant = atelier.date_heure - timedelta(hours=24)
        resultat = service.annuler_reservation(db, apprenant.id_user, reservation.id_reservation, instant=instant)
        assert resultat.quota_restitue is True
        assert resultat.reservation.statut == StatutReservation.ANNULEE
        assert self._quota_restant(db, reservation) == 1
        # D-AT-4 : l'apprenant est l'auteur de sa propre annulation
        assert resultat.reservation.annulee_par == apprenant.id_user

    def test_moins_de_24h_refusee(self, db):
        """D-AT-6 : à moins de 24 h du début, l'annulation est refusée et la réservation reste confirmée."""
        apprenant, _, reservation = self._reserver(db, timedelta(hours=10))
        _erreur(
            Code.DELAI_ANNULATION_DEPASSE,
            service.annuler_reservation,
            db,
            apprenant.id_user,
            reservation.id_reservation,
        )
        db.refresh(reservation)
        assert (reservation.statut, reservation.date_annulation) == (StatutReservation.CONFIRMEE, None)

    def test_apres_le_debut_impossible(self, db):
        apprenant, atelier, reservation = self._reserver(db, timedelta(days=3))
        _erreur(
            Code.DELAI_ANNULATION_DEPASSE,
            service.annuler_reservation,
            db,
            apprenant.id_user,
            reservation.id_reservation,
            instant=atelier.date_heure,
        )

    def test_deja_annulee(self, db):
        apprenant, _, reservation = self._reserver(db, timedelta(days=3))
        service.annuler_reservation(db, apprenant.id_user, reservation.id_reservation)
        _erreur(
            Code.ANNULATION_IMPOSSIBLE, service.annuler_reservation, db, apprenant.id_user, reservation.id_reservation
        )

    def test_reservation_d_un_autre_apprenant(self, db):
        _, _, reservation = self._reserver(db, timedelta(days=3))
        autre = creer_utilisateur(db, email="autre@exemple.com")
        _erreur(
            Code.RESERVATION_INTROUVABLE, service.annuler_reservation, db, autre.id_user, reservation.id_reservation
        )

    def test_annulation_de_l_atelier_par_le_centre(self, db):
        apprenant, atelier, reservation = self._reserver(db, timedelta(hours=2))
        admin = creer_utilisateur(db, role=Role.ADMINISTRATEUR, email="admin@exemple.com")
        annule = service.annuler_atelier(db, atelier.id_atelier, id_auteur=admin.id_user)
        assert annule.statut == StatutAtelier.ANNULE
        db.refresh(reservation)
        assert reservation.statut == StatutReservation.ANNULEE
        assert reservation.date_annulation is not None
        # D-AT-4 : trace de l'auteur de l'annulation
        assert reservation.annulee_par == admin.id_user
        # Moins de 24 h avant, mais annulée par le centre : le quota n'est pas consommé (R7)
        assert self._quota_restant(db, reservation) == 1
        idempotent = service.annuler_atelier(db, atelier.id_atelier, id_auteur=apprenant.id_user)
        assert idempotent.statut == StatutAtelier.ANNULE
        db.refresh(reservation)
        assert reservation.annulee_par == admin.id_user  # la trace d'origine n'est pas écrasée


class TestModification:
    def test_sans_reservation_tout_est_modifiable(self, db):
        formateur = creer_formateur(db)
        atelier = service.creer_atelier(db, **_donnees(formateur))
        nouvelle_date = atelier.date_heure + timedelta(days=1)
        modifie = service.modifier_atelier(db, atelier.id_atelier, {"date_heure": nouvelle_date, "code_niveau": "B2"})
        assert (modifie.date_heure, modifie.niveau.code) == (nouvelle_date, "B2")

    def test_avec_reservations(self, db):
        apprenant = creer_apprenant_pret(db)
        atelier = creer_atelier(db, creer_formateur(db))
        service.reserver(db, apprenant.id_user, atelier.id_atelier)
        _erreur(Code.ATELIER_AVEC_RESERVATIONS, service.modifier_atelier, db, atelier.id_atelier, {"duree": 30})
        modifie = service.modifier_atelier(
            db, atelier.id_atelier, {"titre": "Débat", "salle": "Salle 3", "capacite_max": 10}
        )
        assert (modifie.titre, modifie.salle, modifie.capacite_max) == ("Débat", "Salle 3", 10)

    def test_capacite_sous_les_confirmees(self, db):
        atelier = creer_atelier(db, creer_formateur(db), capacite=10)
        for i in range(9):
            service.reserver(db, creer_apprenant_pret(db, f"a{i}@exemple.com").id_user, atelier.id_atelier)
        _erreur(Code.CAPACITE_INVALIDE, service.modifier_atelier, db, atelier.id_atelier, {"capacite_max": 8})
        assert service.modifier_atelier(db, atelier.id_atelier, {"capacite_max": 9}).statut == StatutAtelier.COMPLET

    def test_capacite_augmentee_rouvre_un_atelier_complet(self, db):
        atelier = creer_atelier(db, creer_formateur(db), capacite=8)
        for i in range(8):
            service.reserver(db, creer_apprenant_pret(db, f"a{i}@exemple.com").id_user, atelier.id_atelier)
        db.refresh(atelier)
        assert atelier.statut == StatutAtelier.COMPLET
        assert service.modifier_atelier(db, atelier.id_atelier, {"capacite_max": 10}).statut == StatutAtelier.OUVERT

    def test_chevauchement_formateur_a_la_modification(self, db):
        formateur = creer_formateur(db)
        premier = service.creer_atelier(db, **_donnees(formateur))
        second = service.creer_atelier(db, **_donnees(formateur, date_heure=premier.date_heure + timedelta(days=1)))
        _erreur(
            Code.CHEVAUCHEMENT_FORMATEUR,
            service.modifier_atelier,
            db,
            second.id_atelier,
            {"date_heure": premier.date_heure + timedelta(minutes=30)},
        )
        # Déplacer un atelier sur son propre créneau n'est pas un chevauchement avec lui-même
        assert service.modifier_atelier(db, premier.id_atelier, {"duree": 120})

    def test_atelier_annule_non_modifiable(self, db):
        atelier = creer_atelier(db, creer_formateur(db), statut=StatutAtelier.ANNULE)
        _erreur(Code.ATELIER_NON_OUVERT, service.modifier_atelier, db, atelier.id_atelier, {"titre": "X"})


class TestConcurrence:
    def test_deux_creations_concurrentes_ne_chevauchent_pas_pour_un_formateur(self, db):
        formateur = creer_formateur(db)
        debut = (datetime.now(UTC) + timedelta(days=5)).replace(microsecond=0)
        donnees = [
            _donnees(formateur, date_heure=debut),
            _donnees(formateur, date_heure=debut + timedelta(minutes=30)),
        ]
        depart = threading.Barrier(2)
        resultats: list[str] = []

        def tenter(donnees_atelier: dict) -> None:
            with SessionLocal() as session:
                depart.wait()
                try:
                    service.creer_atelier(session, **donnees_atelier)
                    resultats.append("ok")
                except ErreurAtelier as erreur:
                    resultats.append(erreur.code.value)

        fils = [threading.Thread(target=tenter, args=(donnees_atelier,)) for donnees_atelier in donnees]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(timeout=30)

        assert all(not fil.is_alive() for fil in fils)
        assert sorted(resultats) == ["CHEVAUCHEMENT_FORMATEUR", "ok"]
        assert service.lister_ateliers(db)[1] == 1

    def test_deux_reservations_pour_la_derniere_place(self, db):
        """Deux sessions réservent la dernière place en même temps : le verrou FOR UPDATE n'en laisse passer qu'une."""
        atelier = creer_atelier(db, creer_formateur(db), capacite=8)
        for i in range(7):
            service.reserver(db, creer_apprenant_pret(db, f"a{i}@exemple.com").id_user, atelier.id_atelier)
        candidats = [creer_apprenant_pret(db, f"b{i}@exemple.com").id_user for i in range(2)]

        depart = threading.Barrier(2)
        resultats: list[str] = []

        def tenter(id_apprenant: int) -> None:
            with SessionLocal() as session:
                depart.wait()
                try:
                    service.reserver(session, id_apprenant, atelier.id_atelier)
                    resultats.append("ok")
                except ErreurAtelier as erreur:
                    resultats.append(erreur.code.value)

        fils = [threading.Thread(target=tenter, args=(id_apprenant,)) for id_apprenant in candidats]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(timeout=30)

        assert sorted(resultats) == ["ATELIER_COMPLET", "ok"]
        assert service.nombre_confirmees(db, atelier.id_atelier) == 8

    def test_deux_reservations_simultanees_d_un_apprenant_ne_chevauchent_pas(self, db):
        apprenant = creer_utilisateur(db)
        ajouter_diagnostic(db, apprenant, "en", "B2")
        ateliers = [
            creer_atelier(db, creer_formateur(db), dans=timedelta(days=5)),
            creer_atelier(db, creer_formateur(db, "lova@exemple.com"), dans=timedelta(days=5)),
        ]
        depart = threading.Barrier(2)
        resultats: list[str] = []

        def tenter(id_atelier: int) -> None:
            with SessionLocal() as session:
                depart.wait()
                try:
                    service.reserver(session, apprenant.id_user, id_atelier)
                    resultats.append("ok")
                except ErreurAtelier as erreur:
                    resultats.append(erreur.code.value)

        fils = [threading.Thread(target=tenter, args=(atelier.id_atelier,)) for atelier in ateliers]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join(timeout=30)

        assert all(not fil.is_alive() for fil in fils)
        assert sorted(resultats) == ["CHEVAUCHEMENT_APPRENANT", "ok"]


def test_niveau_et_langue_des_fabriques(db):
    assert langue(db, "en").code == "en"
    assert niveau(db, "B1").code == "B1"
