"""Routes du parcours personnalisé (rôle APPRENANT) : correction d'une réponse libre (US157-BE) et bilan de fin de
session (US158-BE).

Les autres routes du contrat (``GET /parcours/en-cours``, exercices, leçon) et la correction déterministe
(US43-BE) restent à créer : voir docs/api/contrat-frontend.md, section « Parcours personnalisé ».
"""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from app.api.deps import DbSession, UtilisateurConnecte
from app.models import Role
from app.schemas.bilan import BilanSessionCreate, BilanSessionOut
from app.schemas.parcours import CorrectionExerciceOut, ReponseExerciceIn
from app.services.bilan_session import CodeErreurBilan, ErreurBilan, creer_bilan_session
from app.services.correction_exercice import CodeErreurCorrection, ErreurCorrection, corriger_exercice

router = APIRouter(prefix="/parcours", tags=["parcours"])

_ERREURS_HTTP = {
    CodeErreurCorrection.PARCOURS_INCONNU: (status.HTTP_404_NOT_FOUND, "Parcours introuvable."),
    CodeErreurCorrection.EXERCICE_INCONNU: (status.HTTP_404_NOT_FOUND, "Exercice introuvable dans ce parcours."),
    CodeErreurCorrection.LECON_NON_ATTEINTE: (
        status.HTTP_403_FORBIDDEN,
        "Cet exercice appartient à une leçon que vous n'avez pas encore atteinte.",
    ),
    CodeErreurCorrection.EXERCICE_MAL_CONFIGURE: (
        status.HTTP_409_CONFLICT,
        "Cet exercice est mal configuré : il ne peut pas être corrigé pour le moment.",
    ),
    CodeErreurCorrection.FORMAT_DIFFERENT: (
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "Le format de la réponse ne correspond pas à celui de l'exercice.",
    ),
    CodeErreurCorrection.CORRECTION_AUTOMATIQUE_ABSENTE: (
        status.HTTP_501_NOT_IMPLEMENTED,
        "La correction automatique de ce format d'exercice n'est pas encore disponible.",
    ),
    CodeErreurCorrection.IA_NON_DISPONIBLE_POUR_LANGUE: (
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Le professeur IA ne corrige pas encore cette langue ou ce niveau.",
    ),
    CodeErreurCorrection.IA_TIMEOUT: (
        status.HTTP_504_GATEWAY_TIMEOUT,
        "La correction de votre réponse prend plus de temps que prévu. Réessayez dans un instant.",
    ),
    CodeErreurCorrection.IA_INDISPONIBLE: (
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Le professeur IA est momentanément indisponible. Réessayez dans un instant.",
    ),
    CodeErreurCorrection.IA_REPONSE_INVALIDE: (
        status.HTTP_502_BAD_GATEWAY,
        "La correction n'a pas pu être obtenue. Réessayez dans un instant.",
    ),
}


_ERREURS_BILAN_HTTP = {
    CodeErreurBilan.PARCOURS_INCONNU: (status.HTTP_404_NOT_FOUND, "Parcours introuvable."),
    CodeErreurBilan.IA_NON_DISPONIBLE_POUR_LANGUE: (
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Le professeur IA ne prépare pas encore le bilan pour cette langue ou ce niveau.",
    ),
    CodeErreurBilan.IA_TIMEOUT: (
        status.HTTP_504_GATEWAY_TIMEOUT,
        "Le bilan de votre session prend plus de temps que prévu. Réessayez dans un instant.",
    ),
    CodeErreurBilan.IA_INDISPONIBLE: (
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Le professeur IA est momentanément indisponible. Réessayez dans un instant.",
    ),
    CodeErreurBilan.IA_REPONSE_INVALIDE: (
        status.HTTP_502_BAD_GATEWAY,
        "Le bilan n'a pas pu être obtenu. Réessayez dans un instant.",
    ),
}


@router.post("/{id_parcours}/bilan", response_model=BilanSessionOut, status_code=status.HTTP_201_CREATED)
def creer_bilan(
    id_parcours: Annotated[int, Path(gt=0)],
    corps: BilanSessionCreate,
    db: DbSession,
    utilisateur: UtilisateurConnecte,
) -> BilanSessionOut:
    """Synthétiser puis enregistrer le bilan de fin de session d'un parcours de l'apprenant."""
    if utilisateur.role != Role.APPRENANT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Seul un apprenant peut clôturer une session de son parcours.")
    id_user = utilisateur.id_user
    # Libérer la connexion PostgreSQL avant l'appel HTTP : le service IA peut prendre plusieurs dizaines de secondes.
    db.close()
    try:
        return creer_bilan_session(id_user, id_parcours, corps)
    except ErreurBilan as erreur:
        statut_http, message = _ERREURS_BILAN_HTTP[erreur.code]
        raise HTTPException(statut_http, message) from None


@router.post("/{id_parcours}/exercices/{id_parcours_exercice}/reponse", response_model=CorrectionExerciceOut)
def corriger_reponse(
    id_parcours: Annotated[int, Path(gt=0)],
    id_parcours_exercice: Annotated[int, Path(gt=0)],
    corps: ReponseExerciceIn,
    db: DbSession,
    utilisateur: UtilisateurConnecte,
) -> CorrectionExerciceOut:
    """Corriger la réponse à un exercice du parcours ; seule la rédaction (réponse libre) est prise en charge."""
    if utilisateur.role != Role.APPRENANT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Seul un apprenant peut répondre à un exercice de son parcours.")
    id_user = utilisateur.id_user
    # Libérer la connexion PostgreSQL avant l'appel HTTP : le service IA peut prendre plusieurs dizaines de secondes.
    db.close()
    try:
        return corriger_exercice(id_user, id_parcours, id_parcours_exercice, corps)
    except ErreurCorrection as erreur:
        statut_http, message = _ERREURS_HTTP[erreur.code]
        raise HTTPException(statut_http, message) from None
