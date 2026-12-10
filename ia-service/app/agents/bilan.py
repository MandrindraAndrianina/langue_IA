"""Agent bilan de fin de session (US158) : synthèse des erreurs récurrentes d'une conversation.

L'agent reçoit l'historique d'une session de chat et le contexte pédagogique de l'apprenant. Il rend le prompt
versionné, demande au client LLM partagé un résultat validé par ``ResultatBilan`` (trois erreurs au plus) et le
retourne. Le service IA reste sans état et ne persiste rien : le backend valide et enregistre le bilan.
"""

from app.harness.agent import ContexteExecution, DefinitionAgent
from app.prompts import RegistrePrompts
from app.prompts.registre import VERSION_BILAN_SESSION
from app.prompts.variables import VariablesBilanSession
from app.schemas.bilan import EntreeBilan, ResultatBilan

CODE_AGENT_BILAN = "bilan"
VERSION_AGENT_BILAN = "1.0.0"
BUDGET_BILAN_MS = 30_000


async def analyser(entree: EntreeBilan, contexte: ContexteExecution) -> ResultatBilan:
    """Rendre le prompt du bilan et obtenir les erreurs récurrentes relevées par le modèle."""
    variables = VariablesBilanSession(
        contexte_apprenant=contexte.contexte,
        historique=entree.historique,
    )
    rendu = contexte.outils.registre_prompts.rendre_bilan_session(variables)
    resultat, _ = await contexte.outils.client_llm.generer_json(
        rendu.messages,
        schema=ResultatBilan,
        temperature=rendu.temperature,
        max_tokens=rendu.max_tokens,
    )
    return resultat


def definir_agent_bilan(registre_prompts: RegistrePrompts) -> DefinitionAgent[EntreeBilan, ResultatBilan]:
    """Déclarer l'agent avec la version et l'empreinte du prompt réellement chargé."""
    version_prompt, empreinte_prompt = registre_prompts.definition("bilan", "session", VERSION_BILAN_SESSION)
    return DefinitionAgent(
        code=CODE_AGENT_BILAN,
        version=VERSION_AGENT_BILAN,
        schema_entree=EntreeBilan,
        schema_sortie=ResultatBilan,
        budget_ms=BUDGET_BILAN_MS,
        version_prompt=version_prompt,
        empreinte_prompt=empreinte_prompt,
        executer=analyser,
    )
