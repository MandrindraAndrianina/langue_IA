"""Rapport formateur : synthèse des erreurs récurrentes d'un apprenant (US158-BE).

Le formateur génère la synthèse (le backend valide les trois erreurs les plus fréquentes du profil de
mémoire de l'apprenant et les sauvegarde), puis la relit avant la séance. Le formateur reste décisionnaire :
la route ne fait que produire et servir le rapport sauvegardé.
"""

from fastapi import APIRouter, HTTPException, status

from app.api.deps import DbSession, UtilisateurConnecte
from app.models import Role, SyntheseErreursApprenant, Utilisateur
from app.schemas.synthese import SyntheseErreursOut
from app.services import synthese_erreurs
from app.services.synthese_erreurs import ApprenantIntrouvable

router = APIRouter(prefix="/formateur/apprenants", tags=["synthese des erreurs"])


def _exiger_formateur(utilisateur: Utilisateur) -> None:
    if utilisateur.role != Role.FORMATEUR:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Droits insuffisants.")


def _vers_synthese_out(synthese: SyntheseErreursApprenant) -> SyntheseErreursOut:
    return SyntheseErreursOut(
        id_apprenant=synthese.id_apprenant,
        erreurs=synthese.erreurs,
        date_generation=synthese.date_generation,
    )


@router.post(
    "/{id_apprenant}/synthese-erreurs",
    response_model=SyntheseErreursOut,
)
def generer_synthese(
    id_apprenant: int,
    db: DbSession,
    utilisateur: UtilisateurConnecte,
) -> SyntheseErreursOut:
    """Génère la synthèse des trois erreurs les plus fréquentes de l'apprenant et la sauvegarde."""
    _exiger_formateur(utilisateur)
    try:
        synthese = synthese_erreurs.generer_et_sauvegarder(db, id_apprenant)
    except ApprenantIntrouvable:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Apprenant introuvable.") from None
    return _vers_synthese_out(synthese)


@router.get(
    "/{id_apprenant}/synthese-erreurs",
    response_model=SyntheseErreursOut,
)
def lire_synthese(
    id_apprenant: int,
    db: DbSession,
    utilisateur: UtilisateurConnecte,
) -> SyntheseErreursOut:
    """Relit la synthèse sauvegardée de l'apprenant (404 si aucune n'a été générée)."""
    _exiger_formateur(utilisateur)
    try:
        synthese = synthese_erreurs.lire_synthese(db, id_apprenant)
    except ApprenantIntrouvable:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Apprenant introuvable.") from None
    if synthese is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucune synthèse sauvegardée pour cet apprenant.")
    return _vers_synthese_out(synthese)
