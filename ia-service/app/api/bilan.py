"""Route du bilan de fin de session (US158) : ``POST /bilan/session``.

La route ne contient aucune logique : elle confie l'enveloppe validée au Harness et traduit une ``ReponseErreur``
en statut HTTP grâce au catalogue des codes (US-154). Le corps d'erreur reste l'enveloppe du Harness, pour que le
backend retrouve ``request_id`` et ``retryable``.
"""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.agents.bilan import CODE_AGENT_BILAN
from app.core.codes_erreur import STATUTS_HTTP
from app.schemas.bilan import EntreeBilan, ResultatBilan
from app.schemas.commun import ErreurAgent, ReponseAgent, ReponseErreur, RequeteAgent

router = APIRouter(prefix="/bilan", tags=["bilan"])


@router.post(
    "/session",
    response_model=ReponseAgent[ResultatBilan],
    responses={
        # Corps refusé avant d'atteindre le Harness : pas encore d'enveloppe, seulement {code, message, retryable}.
        422: {"model": ErreurAgent, "description": "Entrée hors contrat (ENTREE_INVALIDE)"},
        429: {"model": ReponseErreur, "description": "Limite de requêtes du fournisseur LLM atteinte"},
        500: {"model": ReponseErreur, "description": "Configuration LLM, prompt introuvable ou erreur interne"},
        502: {"model": ReponseErreur, "description": "Réponse du fournisseur LLM inexploitable ou refusée"},
        503: {"model": ReponseErreur, "description": "Fournisseur LLM indisponible"},
        504: {"model": ReponseErreur, "description": "Délai dépassé"},
    },
)
async def analyser_session(
    requete: RequeteAgent[EntreeBilan], request: Request
) -> ReponseAgent[ResultatBilan] | JSONResponse:
    """Analyser la session et retourner au plus trois erreurs récurrentes validées."""
    reponse = await request.app.state.harness.executer(CODE_AGENT_BILAN, requete)
    if isinstance(reponse, ReponseErreur):
        return JSONResponse(
            status_code=STATUTS_HTTP[reponse.erreur.code],
            content=reponse.model_dump(mode="json"),
        )
    return reponse
