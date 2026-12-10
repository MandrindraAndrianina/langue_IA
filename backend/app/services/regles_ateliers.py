"""Règles métier pures des ateliers et réservations (sans base de données, testables directement).

Les services (``app.services.ateliers``) lisent la base puis délèguent les décisions à ces fonctions :
chevauchement (R1, R5), restitution du quota à 24 h (R11), quota restant, comparaison de niveaux et niveau
courant (R6), abonnement actif (R9, R37), période de l'abonnement (R12) et langues de la formule (R41).
"""

import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Protocol, TypeVar

from app.models.enums import StatutAbonnement, StatutAtelier, StatutDiagnostic, StatutReservation

logger = logging.getLogger(__name__)

DELAI_RESTITUTION = timedelta(hours=24)

# Ordre pédagogique des échelles, identique aux listes CECRL et HSK du référentiel (app/seed.py)
ECHELLE_CECRL: tuple[str, ...] = ("A1", "A2", "B1", "B2", "C1", "C2")
ECHELLE_HSK: tuple[str, ...] = ("HSK 1", "HSK 2", "HSK 3", "HSK 4", "HSK 5", "HSK 6")
ECHELLES: dict[str, tuple[str, ...]] = {"CECRL": ECHELLE_CECRL, "HSK": ECHELLE_HSK}


# --- Intervalles (R1, R5) ---------------------------------------------------------------------------------------


def fin_atelier(date_heure: datetime, duree_minutes: int) -> datetime:
    """Fin d'un atelier : début + durée. L'intervalle occupé est [début, fin)."""
    return date_heure + timedelta(minutes=duree_minutes)


def statut_disponibilite(statut_enregistre: StatutAtelier, capacite_max: int, confirmees: int) -> StatutAtelier:
    """US57 : statut de disponibilité calculé à partir des réservations confirmées, jamais saisi à la main.

    ``ANNULE`` est définitif ; sinon l'atelier est ``COMPLET`` dès que les confirmées atteignent la capacité, et
    ``OUVERT`` tant qu'il reste une place.
    """
    if statut_enregistre == StatutAtelier.ANNULE:
        return StatutAtelier.ANNULE
    return StatutAtelier.COMPLET if confirmees >= capacite_max else StatutAtelier.OUVERT


def se_chevauchent(debut1: datetime, fin1: datetime, debut2: datetime, fin2: datetime) -> bool:
    """Deux intervalles semi-ouverts se chevauchent si début1 < fin2 et début2 < fin1 (bout à bout : non)."""
    return debut1 < fin2 and debut2 < fin1


# --- Quota (R10, R11, R7) ---------------------------------------------------------------------------------------


def quota_restitue(date_heure_atelier: datetime, moment_annulation: datetime) -> bool:
    """R11 : annuler au moins 24 h avant le début restitue le quota (24 h 00 min 00 s pile : restitué)."""
    return date_heure_atelier - moment_annulation >= DELAI_RESTITUTION


class _AtelierQuota(Protocol):
    date_heure: datetime
    statut: StatutAtelier


class _ReservationQuota(Protocol):
    statut: StatutReservation
    date_annulation: datetime | None
    atelier: _AtelierQuota


class _AbonnementQuota(Protocol):
    quota_ateliers: int


def reservation_consomme(reservation: _ReservationQuota) -> bool:
    """Une réservation consomme une unité de quota si elle est confirmée, ou annulée par l'apprenant à moins de 24 h.

    Une réservation annulée sur un atelier annulé (annulation par le centre, R7) ne consomme jamais.
    """
    if reservation.statut == StatutReservation.CONFIRMEE:
        return True
    if reservation.statut != StatutReservation.ANNULEE or reservation.date_annulation is None:
        return False
    if reservation.atelier.statut == StatutAtelier.ANNULE:
        return False
    return not quota_restitue(reservation.atelier.date_heure, reservation.date_annulation)


def quota_atelier_restant(abonnement: _AbonnementQuota, reservations_avec_atelier: Iterable[_ReservationQuota]) -> int:
    """Quota d'ateliers restant : quota de l'abonnement moins les réservations qui lui sont imputées et consomment."""
    consommees = sum(1 for reservation in reservations_avec_atelier if reservation_consomme(reservation))
    return max(abonnement.quota_ateliers - consommees, 0)


# --- Niveaux (R6) -----------------------------------------------------------------------------------------------


def rang_niveau(code_niveau: str, referentiel: str) -> int | None:
    """Rang d'un niveau dans l'échelle du référentiel (A1 = 0) ; ``None`` s'il n'en fait pas partie."""
    echelle = ECHELLES.get(referentiel, ())
    return echelle.index(code_niveau) if code_niveau in echelle else None


def niveau_suffisant(code_courant: str, code_requis: str, referentiel: str) -> bool | None:
    """Vrai si le niveau courant atteint le niveau requis ; ``None`` si l'un des deux est hors du référentiel."""
    rang_courant = rang_niveau(code_courant, referentiel)
    rang_requis = rang_niveau(code_requis, referentiel)
    if rang_courant is None or rang_requis is None:
        return None
    return rang_courant >= rang_requis


@dataclass(frozen=True)
class DiagnosticResume:
    """Ce que la règle du niveau courant retient d'un test de diagnostic dans la langue de l'atelier."""

    statut: StatutDiagnostic
    date_fin: datetime | None
    code_niveau_final: str | None


def niveau_courant(code_examen_blanc: str | None, diagnostics: Sequence[DiagnosticResume]) -> str | None:
    """Niveau courant d'un apprenant dans une langue (H6).

    Le niveau validé par le dernier examen blanc s'il existe (les examens blancs ne sont pas encore implémentés :
    l'appelant passe ``None``), sinon le niveau estimé du dernier diagnostic TERMINE ; ``None`` si aucun.
    """
    if code_examen_blanc:
        return code_examen_blanc
    termines = [
        d
        for d in diagnostics
        if d.statut == StatutDiagnostic.TERMINE and d.code_niveau_final and d.date_fin is not None
    ]
    if not termines:
        return None
    return max(termines, key=lambda d: d.date_fin).code_niveau_final


# --- Abonnement (R9, R12, R37, R41) -----------------------------------------------------------------------------


class _Abonnement(Protocol):
    id_abonnement: int
    statut: StatutAbonnement
    date_debut: date
    date_fin: date


def abonnement_est_actif(abonnement: _Abonnement, aujourd_hui: date) -> bool:
    """R9 / R36 : statut ACTIF et date du jour comprise dans [date_debut, date_fin]."""
    return abonnement.statut == StatutAbonnement.ACTIF and abonnement.date_debut <= aujourd_hui <= abonnement.date_fin


_A = TypeVar("_A", bound=_Abonnement)


def abonnement_actif(abonnements: Iterable[_A], aujourd_hui: date) -> _A | None:
    """R37 : le seul abonnement actif, ou ``None``.

    Plusieurs abonnements actifs sont une anomalie de données : elle est journalisée et aucun n'est retenu
    (la réservation est refusée plutôt que d'imputer la place à un abonnement choisi au hasard).
    """
    actifs = [abonnement for abonnement in abonnements if abonnement_est_actif(abonnement, aujourd_hui)]
    if len(actifs) > 1:
        logger.error(
            "Anomalie R37 : plusieurs abonnements actifs (%s)", ", ".join(str(a.id_abonnement) for a in actifs)
        )
        return None
    return actifs[0] if actifs else None


def date_utc(moment: datetime) -> date:
    """Date calendaire UTC d'un instant (les dates d'abonnement sont des dates sans heure)."""
    return moment.astimezone(UTC).date()


def atelier_dans_periode(abonnement: _Abonnement, date_heure_atelier: datetime) -> bool:
    """R12 : l'atelier a lieu pendant la période de l'abonnement imputé (bornes incluses)."""
    return abonnement.date_debut <= date_utc(date_heure_atelier) <= abonnement.date_fin


def langue_incluse(codes_langues_formule: Iterable[str], code_langue: str) -> bool:
    """R41 : la langue fait partie de la formule. Une formule sans langue couvre toutes les langues (convention)."""
    codes = set(codes_langues_formule)
    return not codes or code_langue in codes
