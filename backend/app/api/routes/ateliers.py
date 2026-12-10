"""Ateliers de conversation et réservations (docs/api/contrat-frontend.md, « Ateliers et réservations »).

- Tout utilisateur connecté consulte les ateliers ; l'apprenant réserve et annule ses réservations ;
- le formateur consulte ses ateliers et leurs inscrits ;
- l'administrateur (permission ``workshops:manage``, R49) crée, modifie et annule les ateliers.

Les erreurs métier (``ErreurAtelier``) sont rendues par ``gerer_erreur_atelier`` sous la forme
``{"detail": "<message lisible>", "code": "<CODE_STABLE>"}``.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse

from app.api.deps import DbSession, Pagination, UtilisateurConnecte, permission_requise
from app.models import Role, StatutAtelier, Utilisateur
from app.schemas.ateliers import (
    AnnulationOut,
    AtelierCreate,
    AtelierDetailOut,
    AtelierFormateurOut,
    AtelierOut,
    AteliersFormateurOut,
    AtelierUpdate,
    MaReservation,
    PageAteliers,
    PersonneResume,
    ReservationOut,
    personne,
)
from app.services import ateliers as service
from app.services.ateliers import CodeErreurAtelier as Code
from app.services.ateliers import ErreurAtelier

router = APIRouter(tags=["ateliers"])


def _administrateur_ateliers(
    utilisateur: Annotated[Utilisateur, Depends(permission_requise("workshops:manage"))],
) -> Utilisateur:
    _exiger_role(utilisateur, Role.ADMINISTRATEUR)
    return utilisateur


GestionAteliers = Annotated[Utilisateur, Depends(_administrateur_ateliers)]

_404, _409, _422 = status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT, status.HTTP_422_UNPROCESSABLE_ENTITY

_ERREURS_ATELIER_HTTP: dict[Code, tuple[int, str]] = {
    Code.ATELIER_INTROUVABLE: (_404, "Atelier introuvable."),
    Code.RESERVATION_INTROUVABLE: (_404, "Réservation introuvable."),
    Code.ATELIER_COMPLET: (_409, "Cet atelier est complet."),
    Code.DOUBLE_RESERVATION: (_409, "Vous avez déjà réservé cet atelier."),
    Code.CHEVAUCHEMENT_APPRENANT: (_409, "Vous avez déjà un atelier réservé sur ce créneau."),
    Code.CHEVAUCHEMENT_FORMATEUR: (_409, "Ce formateur anime déjà un atelier sur ce créneau."),
    Code.ATELIER_AVEC_RESERVATIONS: (
        _409,
        "Cet atelier a des inscrits : seuls le titre, la description, la salle et la capacité sont modifiables.",
    ),
    Code.ANNULATION_IMPOSSIBLE: (_409, "Cette réservation ne peut plus être annulée."),
    Code.DELAI_ANNULATION_DEPASSE: (
        _409,
        "L'annulation n'est plus possible à moins de 24 h du début de l'atelier.",
    ),
    Code.ATELIER_NON_OUVERT: (_409, "Cet atelier a été annulé."),
    Code.ATELIER_PASSE: (_409, "Cet atelier a déjà commencé ou est passé."),
    Code.ABONNEMENT_INACTIF: (_422, "Vous n'avez pas d'abonnement actif."),
    Code.QUOTA_EPUISE: (_422, "Vous avez utilisé tous les ateliers inclus dans votre abonnement."),
    Code.LANGUE_NON_INCLUSE: (_422, "La langue de cet atelier n'est pas incluse dans votre formule."),
    Code.HORS_PERIODE_ABONNEMENT: (_422, "Cet atelier a lieu après la fin de votre abonnement."),
    Code.NIVEAU_INSUFFISANT: (_422, "Votre niveau dans cette langue est inférieur au niveau requis."),
    Code.NIVEAU_INCONNU: (_422, "Passez le test de positionnement."),
    Code.FORMATEUR_LANGUE: (_422, "Ce formateur n'enseigne pas la langue de l'atelier."),
    Code.NIVEAU_HORS_REFERENTIEL: (_422, "Ce niveau n'est pas proposé pour cette langue."),
    Code.CAPACITE_INVALIDE: (
        _422,
        "La capacité doit être comprise entre 8 et 10 places, sans descendre sous le nombre d'inscrits.",
    ),
    Code.SALLE_OBLIGATOIRE: (_422, "La salle est obligatoire."),
    Code.LANGUE_INCONNUE: (_422, "Langue inconnue."),
    Code.FORMATEUR_INTROUVABLE: (_422, "Formateur introuvable ou inactif."),
}


def gerer_erreur_atelier(_request: Request, erreur: ErreurAtelier) -> JSONResponse:
    """Gestionnaire d'exception enregistré sur l'application (app/main.py)."""
    code_http, message = _ERREURS_ATELIER_HTTP[erreur.code]
    return JSONResponse(status_code=code_http, content={"detail": message, "code": erreur.code.value})


def _exiger_role(utilisateur: Utilisateur, role: Role) -> None:
    if utilisateur.role != role:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Droits insuffisants.")


# --- Consultation -----------------------------------------------------------------------------------------------


@router.get("/ateliers", response_model=PageAteliers)
def lister_ateliers(
    db: DbSession,
    _utilisateur: UtilisateurConnecte,
    pagination: Annotated[Pagination, Depends()],
    code_langue: str | None = None,
    code_niveau: str | None = None,
    a_partir_du: Annotated[datetime | None, Query(description="Début au plus tôt (ISO 8601)")] = None,
    statut: StatutAtelier | None = None,
) -> PageAteliers:
    ateliers, total = service.lister_ateliers(
        db,
        code_langue=code_langue,
        code_niveau=code_niveau,
        a_partir_du=a_partir_du,
        statut=statut,
        offset=pagination.offset,
        limite=pagination.page_size,
    )
    confirmees = service.confirmees_par_atelier(db, [a.id_atelier for a in ateliers])
    return PageAteliers(
        items=[AtelierOut.depuis(a, confirmees[a.id_atelier]) for a in ateliers],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/ateliers/{id_atelier}", response_model=AtelierDetailOut)
def detail_atelier(id_atelier: int, db: DbSession, utilisateur: UtilisateurConnecte) -> AtelierDetailOut:
    atelier = service.lire_atelier(db, id_atelier)
    detail = AtelierDetailOut(
        **AtelierOut.depuis(atelier, service.nombre_confirmees(db, id_atelier)).model_dump(),
    )
    if utilisateur.role == Role.APPRENANT:
        active = service.reservation_active(db, utilisateur.id_user, id_atelier)
        raison = service.raison_non_reservable(db, utilisateur.id_user, atelier)
        detail.ma_reservation = (
            MaReservation(id_reservation=active.id_reservation, statut=active.statut) if active else None
        )
        detail.reservable = raison is None
        detail.raison_non_reservable = raison.value if raison else None
    return detail


# --- Réservations (apprenant) -----------------------------------------------------------------------------------


@router.post("/ateliers/{id_atelier}/reservations", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
def reserver(id_atelier: int, db: DbSession, utilisateur: UtilisateurConnecte) -> ReservationOut:
    _exiger_role(utilisateur, Role.APPRENANT)
    return ReservationOut.depuis(service.reserver(db, utilisateur.id_user, id_atelier))


@router.delete("/reservations/{id_reservation}", response_model=AnnulationOut)
@router.post("/reservations/{id_reservation}/annuler", response_model=AnnulationOut)
def annuler_reservation(id_reservation: int, db: DbSession, utilisateur: UtilisateurConnecte) -> AnnulationOut:
    _exiger_role(utilisateur, Role.APPRENANT)
    resultat = service.annuler_reservation(db, utilisateur.id_user, id_reservation)
    return AnnulationOut(
        reservation=ReservationOut.depuis(resultat.reservation), quota_restitue=resultat.quota_restitue
    )


@router.get("/reservations/mes", response_model=list[ReservationOut])
def mes_reservations(
    db: DbSession,
    utilisateur: UtilisateurConnecte,
    a_venir: bool = True,
    limite: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[ReservationOut]:
    _exiger_role(utilisateur, Role.APPRENANT)
    return [ReservationOut.depuis(r) for r in service.mes_reservations(db, utilisateur.id_user, a_venir, limite)]


# --- Administration (R49) ---------------------------------------------------------------------------------------


def _atelier_out(db: DbSession, id_atelier: int) -> AtelierOut:
    atelier = service.lire_atelier(db, id_atelier)
    return AtelierOut.depuis(atelier, service.nombre_confirmees(db, id_atelier))


@router.post("/ateliers", response_model=AtelierOut, status_code=status.HTTP_201_CREATED)
def creer_atelier(donnees: AtelierCreate, db: DbSession, _admin: GestionAteliers) -> AtelierOut:
    atelier = service.creer_atelier(db, **donnees.model_dump())
    return _atelier_out(db, atelier.id_atelier)


@router.patch("/ateliers/{id_atelier}", response_model=AtelierOut)
def modifier_atelier(id_atelier: int, donnees: AtelierUpdate, db: DbSession, _admin: GestionAteliers) -> AtelierOut:
    changements = {
        champ: valeur for champ, valeur in donnees.model_dump(exclude_unset=True).items() if valeur is not None
    }
    service.modifier_atelier(db, id_atelier, changements)
    return _atelier_out(db, id_atelier)


@router.post("/ateliers/{id_atelier}/annuler", response_model=AtelierOut)
def annuler_atelier(id_atelier: int, db: DbSession, admin: GestionAteliers) -> AtelierOut:
    service.annuler_atelier(db, id_atelier, id_auteur=admin.id_user)
    return _atelier_out(db, id_atelier)


# --- Formateur --------------------------------------------------------------------------------------------------


@router.get("/formateur/ateliers", response_model=AteliersFormateurOut)
def ateliers_du_formateur(db: DbSession, utilisateur: UtilisateurConnecte) -> AteliersFormateurOut:
    _exiger_role(utilisateur, Role.FORMATEUR)
    ateliers = service.ateliers_du_formateur(db, utilisateur.id_user)
    confirmees = service.confirmees_par_atelier(db, [a.id_atelier for a in ateliers])
    instant = service.maintenant()
    sorties = [
        AtelierFormateurOut(
            **AtelierOut.depuis(a, confirmees[a.id_atelier]).model_dump(), nombre_inscrits=confirmees[a.id_atelier]
        )
        for a in ateliers
    ]
    # ateliers_du_formateur trie du plus récent au plus ancien
    return AteliersFormateurOut(
        a_venir=[s for s in reversed(sorties) if s.date_heure > instant],
        passes=[s for s in sorties if s.date_heure <= instant],
    )


@router.get("/ateliers/{id_atelier}/inscrits", response_model=list[PersonneResume])
def inscrits(id_atelier: int, db: DbSession, utilisateur: UtilisateurConnecte) -> list[PersonneResume]:
    atelier = service.lire_atelier(db, id_atelier)
    est_son_formateur = utilisateur.role == Role.FORMATEUR and atelier.id_formateur == utilisateur.id_user
    if not (est_son_formateur or utilisateur.role == Role.ADMINISTRATEUR):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Droits insuffisants.")
    return [personne(u) for u in service.inscrits(db, id_atelier)]
