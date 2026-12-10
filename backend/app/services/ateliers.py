"""Ateliers et réservations : création, modification, annulation, réservation et lectures.

Les décisions sont prises par les règles pures de ``app.services.regles_ateliers`` ; ce module lit la base,
pose les verrous et écrit. Pour éviter la sur-réservation, la ligne de l'atelier est verrouillée pendant
réservation/annulation et celle de l'apprenant pendant ses réservations. L'instant est injectable pour les tests.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Apprenant,
    Atelier,
    Formateur,
    Langue,
    Niveau,
    Reservation,
    StatutAtelier,
    StatutReservation,
    StatutUtilisateur,
    TestDiagnostic,
    Utilisateur,
)
from app.services.parcours import referentiel_de_langue
from app.services.regles_ateliers import (
    DiagnosticResume,
    fin_atelier,
    niveau_courant,
    niveau_suffisant,
    quota_restitue,
    se_chevauchent,
)

CAPACITE_MIN, CAPACITE_MAX = 8, 10
# D-AT-6 : l'apprenant annule sa réservation au plus tard 24 h avant le début de l'atelier (24 h pile comprises)
DELAI_ANNULATION = timedelta(hours=24)
# Champs modifiables d'un atelier qui a déjà des réservations confirmées (la capacité reste modifiable
# sans descendre sous le nombre de confirmées)
CHAMPS_LIBRES_AVEC_RESERVATIONS = frozenset({"titre", "description", "salle", "capacite_max"})


class CodeErreurAtelier(str, Enum):
    ATELIER_INTROUVABLE = "ATELIER_INTROUVABLE"
    RESERVATION_INTROUVABLE = "RESERVATION_INTROUVABLE"
    ATELIER_COMPLET = "ATELIER_COMPLET"
    DOUBLE_RESERVATION = "DOUBLE_RESERVATION"
    CHEVAUCHEMENT_APPRENANT = "CHEVAUCHEMENT_APPRENANT"
    CHEVAUCHEMENT_FORMATEUR = "CHEVAUCHEMENT_FORMATEUR"
    ATELIER_AVEC_RESERVATIONS = "ATELIER_AVEC_RESERVATIONS"
    ANNULATION_IMPOSSIBLE = "ANNULATION_IMPOSSIBLE"
    DELAI_ANNULATION_DEPASSE = "DELAI_ANNULATION_DEPASSE"
    ATELIER_NON_OUVERT = "ATELIER_NON_OUVERT"
    ATELIER_PASSE = "ATELIER_PASSE"
    ABONNEMENT_INACTIF = "ABONNEMENT_INACTIF"
    QUOTA_EPUISE = "QUOTA_EPUISE"
    LANGUE_NON_INCLUSE = "LANGUE_NON_INCLUSE"
    HORS_PERIODE_ABONNEMENT = "HORS_PERIODE_ABONNEMENT"
    NIVEAU_INSUFFISANT = "NIVEAU_INSUFFISANT"
    NIVEAU_INCONNU = "NIVEAU_INCONNU"
    FORMATEUR_LANGUE = "FORMATEUR_LANGUE"
    NIVEAU_HORS_REFERENTIEL = "NIVEAU_HORS_REFERENTIEL"
    CAPACITE_INVALIDE = "CAPACITE_INVALIDE"
    # Ajouts nécessaires à la validation des données d'un atelier (non listés dans la spécification initiale)
    SALLE_OBLIGATOIRE = "SALLE_OBLIGATOIRE"
    LANGUE_INCONNUE = "LANGUE_INCONNUE"
    FORMATEUR_INTROUVABLE = "FORMATEUR_INTROUVABLE"


class ErreurAtelier(Exception):
    """Erreur métier des ateliers, traduite en HTTP par le routeur."""

    def __init__(self, code: CodeErreurAtelier) -> None:
        self.code = code
        super().__init__(code.value)


def maintenant() -> datetime:
    return datetime.now(UTC)


# --- Lectures communes ------------------------------------------------------------------------------------------


def _atelier(db: Session, id_atelier: int, verrou: bool = False) -> Atelier:
    requete = select(Atelier).where(Atelier.id_atelier == id_atelier)
    if verrou:
        requete = requete.with_for_update(of=Atelier)
    atelier = db.scalar(requete)
    if atelier is None:
        raise ErreurAtelier(CodeErreurAtelier.ATELIER_INTROUVABLE)
    return atelier


def nombre_confirmees(db: Session, id_atelier: int) -> int:
    return db.scalar(
        select(func.count())
        .select_from(Reservation)
        .where(Reservation.id_atelier == id_atelier, Reservation.statut == StatutReservation.CONFIRMEE)
    )


def confirmees_par_atelier(db: Session, ids_ateliers: Sequence[int]) -> dict[int, int]:
    """Nombre de réservations confirmées de chaque atelier (0 pour un atelier sans inscrit)."""
    if not ids_ateliers:
        return {}
    lignes = db.execute(
        select(Reservation.id_atelier, func.count())
        .where(Reservation.id_atelier.in_(ids_ateliers), Reservation.statut == StatutReservation.CONFIRMEE)
        .group_by(Reservation.id_atelier)
    ).all()
    comptes = dict(lignes)
    return {id_atelier: comptes.get(id_atelier, 0) for id_atelier in ids_ateliers}


def _actualiser_statut(atelier: Atelier, confirmees: int, instant: datetime) -> None:
    """COMPLET dès que la capacité est atteinte ; OUVERT à nouveau quand une place se libère avant le début."""
    if atelier.statut == StatutAtelier.ANNULE:
        return
    if confirmees >= atelier.capacite_max:
        atelier.statut = StatutAtelier.COMPLET
    elif atelier.statut == StatutAtelier.COMPLET and instant < atelier.date_heure:
        atelier.statut = StatutAtelier.OUVERT


def _niveau_courant(db: Session, id_apprenant: int, id_langue: int) -> str | None:
    tests = db.scalars(
        select(TestDiagnostic).where(TestDiagnostic.id_apprenant == id_apprenant, TestDiagnostic.id_langue == id_langue)
    ).all()
    resumes = [
        DiagnosticResume(test.statut, test.date_fin, test.niveau_final.code if test.niveau_final else None)
        for test in tests
    ]
    # Pas encore d'examen blanc dans la plateforme : la règle retombe sur le dernier diagnostic terminé
    return niveau_courant(None, resumes)


# --- Réservation (R3 à R6, R9, R37, R41) -----------------------------------------------------------------------


def _verifier_reservation(
    db: Session, id_apprenant: int, atelier: Atelier, instant: datetime, verrou: bool = True
) -> None:
    """Vérifie les conditions pédagogiques et la capacité, sans dépendre d'un abonnement ou de son quota.

    Sert aussi, sans écriture, à indiquer à l'apprenant si un atelier lui est réservable (et pourquoi pas).
    """
    if atelier.statut == StatutAtelier.ANNULE:
        raise ErreurAtelier(CodeErreurAtelier.ATELIER_NON_OUVERT)
    if instant >= atelier.date_heure:
        raise ErreurAtelier(CodeErreurAtelier.ATELIER_PASSE)

    if verrou:
        db.scalar(select(Apprenant).where(Apprenant.id_user == id_apprenant).with_for_update(of=Apprenant))

    code_courant = _niveau_courant(db, id_apprenant, atelier.id_langue)
    if code_courant is None:
        raise ErreurAtelier(CodeErreurAtelier.NIVEAU_INCONNU)
    suffisant = niveau_suffisant(code_courant, atelier.niveau.code, referentiel_de_langue(atelier.langue.code))
    if suffisant is None:
        raise ErreurAtelier(CodeErreurAtelier.NIVEAU_INCONNU)
    if not suffisant:
        raise ErreurAtelier(CodeErreurAtelier.NIVEAU_INSUFFISANT)

    actives = db.scalars(
        select(Reservation).where(
            Reservation.id_apprenant == id_apprenant, Reservation.statut == StatutReservation.CONFIRMEE
        )
    ).all()
    if any(reservation.id_atelier == atelier.id_atelier for reservation in actives):
        raise ErreurAtelier(CodeErreurAtelier.DOUBLE_RESERVATION)
    fin = fin_atelier(atelier.date_heure, atelier.duree)
    for reservation in actives:
        autre = reservation.atelier
        if se_chevauchent(atelier.date_heure, fin, autre.date_heure, fin_atelier(autre.date_heure, autre.duree)):
            raise ErreurAtelier(CodeErreurAtelier.CHEVAUCHEMENT_APPRENANT)

    if nombre_confirmees(db, atelier.id_atelier) >= atelier.capacite_max:
        raise ErreurAtelier(CodeErreurAtelier.ATELIER_COMPLET)


def reserver(db: Session, id_apprenant: int, id_atelier: int, instant: datetime | None = None) -> Reservation:
    """Réserve une place (immédiatement CONFIRMEE, AT1) ; l'atelier passe COMPLET à la dernière place."""
    instant = instant or maintenant()
    try:
        atelier = _atelier(db, id_atelier, verrou=True)
        _verifier_reservation(db, id_apprenant, atelier, instant)
        reservation = Reservation(
            id_apprenant=id_apprenant,
            id_atelier=atelier.id_atelier,
            id_abonnement=None,
            date_reservation=instant,
            statut=StatutReservation.CONFIRMEE,
        )
        db.add(reservation)
        db.flush()
        _actualiser_statut(atelier, nombre_confirmees(db, atelier.id_atelier), instant)
        db.commit()
    except ErreurAtelier:
        db.rollback()
        raise
    except IntegrityError as erreur:
        # Index unique partiel (R4) : dernier filet si deux requêtes du même apprenant se croisent
        db.rollback()
        if "uq_reservation_active" in str(erreur.orig):
            raise ErreurAtelier(CodeErreurAtelier.DOUBLE_RESERVATION) from erreur
        raise
    return reservation


def raison_non_reservable(
    db: Session, id_apprenant: int, atelier: Atelier, instant: datetime | None = None
) -> CodeErreurAtelier | None:
    """Code de la première règle qui empêcherait la réservation, ou ``None`` si l'atelier est réservable."""
    try:
        _verifier_reservation(db, id_apprenant, atelier, instant or maintenant(), verrou=False)
    except ErreurAtelier as erreur:
        return erreur.code
    return None


@dataclass
class ResultatAnnulation:
    reservation: Reservation
    quota_restitue: bool | None


def annuler_reservation(
    db: Session, id_apprenant: int, id_reservation: int, instant: datetime | None = None
) -> ResultatAnnulation:
    """Annulation par l'apprenant (AT2) d'une réservation confirmée, au plus tard 24 h avant le début (D-AT-6).

    La réservation passe ANNULEE avec sa date et son auteur ; la place est libérée aussitôt (statut recalculé).
    """
    instant = instant or maintenant()
    try:
        id_atelier = db.scalar(
            select(Reservation.id_atelier).where(
                Reservation.id_reservation == id_reservation, Reservation.id_apprenant == id_apprenant
            )
        )
        if id_atelier is None:
            # Même réponse pour une réservation d'un autre apprenant : son existence n'est pas révélée
            raise ErreurAtelier(CodeErreurAtelier.RESERVATION_INTROUVABLE)
        atelier = _atelier(db, id_atelier, verrou=True)
        reservation = db.scalar(
            select(Reservation).where(Reservation.id_reservation == id_reservation).with_for_update(of=Reservation)
        )
        if reservation.statut != StatutReservation.CONFIRMEE:
            raise ErreurAtelier(CodeErreurAtelier.ANNULATION_IMPOSSIBLE)
        if instant > atelier.date_heure - DELAI_ANNULATION:
            raise ErreurAtelier(CodeErreurAtelier.DELAI_ANNULATION_DEPASSE)
        reservation.statut = StatutReservation.ANNULEE
        reservation.date_annulation = instant
        reservation.annulee_par = id_apprenant
        db.flush()
        _actualiser_statut(atelier, nombre_confirmees(db, atelier.id_atelier), instant)
        db.commit()
    except ErreurAtelier:
        db.rollback()
        raise
    quota = quota_restitue(atelier.date_heure, instant) if reservation.id_abonnement is not None else None
    return ResultatAnnulation(reservation, quota)


# --- Administration des ateliers (R1, R2, R7, R8, R14, R49, R52) ------------------------------------------------


def _langue(db: Session, code_langue: str) -> Langue:
    langue = db.scalar(select(Langue).where(Langue.code == code_langue.strip().lower()))
    if langue is None:
        raise ErreurAtelier(CodeErreurAtelier.LANGUE_INCONNUE)
    return langue


def _niveau_de_langue(langue: Langue, code_niveau: str) -> Niveau:
    """R52 : le niveau requis appartient au référentiel ouvert pour la langue (langue_niveau)."""
    niveau = next((n for n in langue.niveaux if n.code == code_niveau.strip()), None)
    if niveau is None:
        raise ErreurAtelier(CodeErreurAtelier.NIVEAU_HORS_REFERENTIEL)
    return niveau


def _formateur_actif(db: Session, id_formateur: int) -> Formateur:
    formateur = db.scalar(
        select(Formateur)
        .join(Utilisateur, Utilisateur.id_user == Formateur.id_user)
        .where(Formateur.id_user == id_formateur, Utilisateur.statut == StatutUtilisateur.ACTIF)
        .with_for_update(of=Formateur)
    )
    if formateur is None:
        raise ErreurAtelier(CodeErreurAtelier.FORMATEUR_INTROUVABLE)
    return formateur


def _verifier_formateur(db: Session, atelier: Atelier, formateur: Formateur) -> None:
    """R2 : l'atelier est dans la langue du formateur ; R1 : aucun autre de ses ateliers non annulés ne chevauche."""
    if atelier.id_langue != formateur.id_langue:
        raise ErreurAtelier(CodeErreurAtelier.FORMATEUR_LANGUE)
    fin = fin_atelier(atelier.date_heure, atelier.duree)
    autres = db.scalars(
        select(Atelier).where(
            Atelier.id_formateur == formateur.id_user,
            Atelier.statut != StatutAtelier.ANNULE,
            Atelier.date_heure < fin,
            *([Atelier.id_atelier != atelier.id_atelier] if atelier.id_atelier is not None else []),
        )
    ).all()
    for autre in autres:
        if se_chevauchent(atelier.date_heure, fin, autre.date_heure, fin_atelier(autre.date_heure, autre.duree)):
            raise ErreurAtelier(CodeErreurAtelier.CHEVAUCHEMENT_FORMATEUR)


def _verifier_champs_simples(atelier: Atelier) -> None:
    if not CAPACITE_MIN <= atelier.capacite_max <= CAPACITE_MAX:
        raise ErreurAtelier(CodeErreurAtelier.CAPACITE_INVALIDE)
    if not (atelier.salle or "").strip():
        raise ErreurAtelier(CodeErreurAtelier.SALLE_OBLIGATOIRE)
    atelier.salle = atelier.salle.strip()


def creer_atelier(
    db: Session,
    *,
    titre: str,
    description: str,
    date_heure: datetime,
    duree: int,
    capacite_max: int,
    salle: str,
    id_formateur: int,
    code_langue: str,
    code_niveau: str,
    instant: datetime | None = None,
) -> Atelier:
    instant = instant or maintenant()
    try:
        if date_heure <= instant:
            raise ErreurAtelier(CodeErreurAtelier.ATELIER_PASSE)
        langue = _langue(db, code_langue)
        niveau = _niveau_de_langue(langue, code_niveau)
        atelier = Atelier(
            titre=titre.strip(),
            description=description.strip(),
            date_heure=date_heure,
            duree=duree,
            capacite_max=capacite_max,
            salle=salle,
            statut=StatutAtelier.OUVERT,
            id_langue=langue.id_langue,
            id_niveau=niveau.id_niveau,
            id_formateur=id_formateur,
        )
        _verifier_champs_simples(atelier)
        _verifier_formateur(db, atelier, _formateur_actif(db, id_formateur))
        db.add(atelier)
        db.commit()
    except ErreurAtelier:
        db.rollback()
        raise
    db.refresh(atelier)
    return atelier


def modifier_atelier(
    db: Session, id_atelier: int, changements: dict[str, Any], instant: datetime | None = None
) -> Atelier:
    """Modifie un atelier à venir et non annulé. Avec des inscrits, seuls titre, description, salle et capacité
    (sans descendre sous le nombre de confirmées) peuvent changer (ATELIER_AVEC_RESERVATIONS sinon)."""
    instant = instant or maintenant()
    try:
        atelier = _atelier(db, id_atelier, verrou=True)
        if atelier.statut == StatutAtelier.ANNULE:
            raise ErreurAtelier(CodeErreurAtelier.ATELIER_NON_OUVERT)
        if instant >= atelier.date_heure:
            raise ErreurAtelier(CodeErreurAtelier.ATELIER_PASSE)
        confirmees = nombre_confirmees(db, id_atelier)
        if confirmees and set(changements) - CHAMPS_LIBRES_AVEC_RESERVATIONS:
            raise ErreurAtelier(CodeErreurAtelier.ATELIER_AVEC_RESERVATIONS)
        if "capacite_max" in changements and changements["capacite_max"] < confirmees:
            raise ErreurAtelier(CodeErreurAtelier.CAPACITE_INVALIDE)

        if "date_heure" in changements and changements["date_heure"] <= instant:
            raise ErreurAtelier(CodeErreurAtelier.ATELIER_PASSE)
        langue = _langue(db, changements["code_langue"]) if "code_langue" in changements else atelier.langue
        if "code_langue" in changements or "code_niveau" in changements:
            niveau = _niveau_de_langue(langue, changements.get("code_niveau", atelier.niveau.code))
            atelier.id_langue, atelier.id_niveau = langue.id_langue, niveau.id_niveau
            atelier.langue, atelier.niveau = langue, niveau
        for champ in ("titre", "description"):
            if champ in changements:
                setattr(atelier, champ, changements[champ].strip())
        for champ in ("date_heure", "duree", "capacite_max", "salle", "id_formateur"):
            if champ in changements:
                setattr(atelier, champ, changements[champ])
        _verifier_champs_simples(atelier)
        if {"date_heure", "duree", "id_formateur", "code_langue"} & set(changements):
            _verifier_formateur(db, atelier, _formateur_actif(db, atelier.id_formateur))
        _actualiser_statut(atelier, confirmees, instant)
        db.commit()
    except ErreurAtelier:
        db.rollback()
        raise
    db.refresh(atelier)
    return atelier


def annuler_atelier(db: Session, id_atelier: int, *, id_auteur: int, instant: datetime | None = None) -> Atelier:
    """R7 : l'atelier passe ANNULE (définitif) et ses réservations confirmées sont annulées par le centre.

    D-AT-4 : chaque réservation annulée garde la trace de l'auteur (``annulee_par``) et de la date.

    Le quota de ces réservations est restitué quel que soit le délai (une réservation annulée sur un atelier
    annulé ne consomme jamais). Idempotent ; un atelier déjà commencé ne peut plus être annulé.
    """
    instant = instant or maintenant()
    try:
        atelier = _atelier(db, id_atelier, verrou=True)
        if atelier.statut == StatutAtelier.ANNULE:
            db.rollback()
            return atelier
        if instant >= atelier.date_heure:
            raise ErreurAtelier(CodeErreurAtelier.ATELIER_PASSE)
        atelier.statut = StatutAtelier.ANNULE
        confirmees = db.scalars(
            select(Reservation)
            .where(Reservation.id_atelier == id_atelier, Reservation.statut == StatutReservation.CONFIRMEE)
            .with_for_update(of=Reservation)
        ).all()
        for reservation in confirmees:
            reservation.statut = StatutReservation.ANNULEE
            reservation.date_annulation = max(instant, reservation.date_reservation)
            reservation.annulee_par = id_auteur
        db.commit()
    except ErreurAtelier:
        db.rollback()
        raise
    db.refresh(atelier)
    return atelier


# --- Lectures pour les routes -----------------------------------------------------------------------------------


def lister_ateliers(
    db: Session,
    *,
    code_langue: str | None = None,
    code_niveau: str | None = None,
    a_partir_du: datetime | None = None,
    statut: StatutAtelier | None = None,
    offset: int = 0,
    limite: int = 10,
) -> tuple[list[Atelier], int]:
    """Ateliers filtrés, du plus proche au plus lointain, et leur nombre total."""
    filtres = []
    if code_langue:
        filtres.append(Atelier.langue.has(Langue.code == code_langue.strip().lower()))
    if code_niveau:
        filtres.append(Atelier.niveau.has(Niveau.code == code_niveau.strip()))
    if a_partir_du:
        filtres.append(Atelier.date_heure >= a_partir_du)
    if statut:
        filtres.append(Atelier.statut == statut)
    total = db.scalar(select(func.count()).select_from(Atelier).where(*filtres))
    ateliers = db.scalars(
        select(Atelier).where(*filtres).order_by(Atelier.date_heure, Atelier.id_atelier).offset(offset).limit(limite)
    ).all()
    return list(ateliers), total


def reservation_active(db: Session, id_apprenant: int, id_atelier: int) -> Reservation | None:
    return db.scalar(
        select(Reservation).where(
            Reservation.id_apprenant == id_apprenant,
            Reservation.id_atelier == id_atelier,
            Reservation.statut != StatutReservation.ANNULEE,
        )
    )


def mes_reservations(
    db: Session, id_apprenant: int, a_venir: bool = True, limite: int = 20, instant: datetime | None = None
) -> list[Reservation]:
    """Réservations de l'apprenant ; à venir : confirmées, les plus proches d'abord ; sinon toutes, récentes d'abord."""
    requete = select(Reservation).join(Atelier).where(Reservation.id_apprenant == id_apprenant)
    if a_venir:
        requete = requete.where(
            Atelier.date_heure > (instant or maintenant()), Reservation.statut == StatutReservation.CONFIRMEE
        ).order_by(Atelier.date_heure)
    else:
        requete = requete.order_by(Atelier.date_heure.desc())
    return list(db.scalars(requete.limit(limite)).all())


def ateliers_du_formateur(db: Session, id_formateur: int) -> list[Atelier]:
    return list(
        db.scalars(
            select(Atelier).where(Atelier.id_formateur == id_formateur).order_by(Atelier.date_heure.desc())
        ).all()
    )


def inscrits(db: Session, id_atelier: int) -> list[Utilisateur]:
    """Apprenants dont la réservation est confirmée, par nom puis prénom."""
    return list(
        db.scalars(
            select(Utilisateur)
            .join(Reservation, Reservation.id_apprenant == Utilisateur.id_user)
            .where(Reservation.id_atelier == id_atelier, Reservation.statut == StatutReservation.CONFIRMEE)
            .order_by(Utilisateur.nom, Utilisateur.prenom)
        ).all()
    )


def lire_atelier(db: Session, id_atelier: int) -> Atelier:
    return _atelier(db, id_atelier)
