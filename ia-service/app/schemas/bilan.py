"""Contrat de l'agent bilan de fin de session (US158) : au plus trois erreurs récurrentes.

Le backend transmet l'historique récent de la conversation qu'il conserve ; le service IA reste sans état. Le
schéma borne la taille de chaque erreur et le nombre d'erreurs, pour qu'un modèle ne puisse pas renvoyer une liste
illimitée ni un texte arbitrairement long. Une liste vide est valide : une session sans erreur nette ne doit pas
obliger le modèle à en inventer.
"""

from pydantic import Field, model_validator

from app.schemas.base import ModeleStrict
from app.schemas.chatbot import HISTORIQUE_CHATBOT_MAX, MessageHistorique
from app.schemas.regles import erreur

NOMBRE_ERREURS_BILAN_MAX = 3
TITRE_ERREUR_MAX = 160
DOMAINE_ERREUR_MAX = 80
EXEMPLE_ERREUR_MAX = 500
CONSEIL_ERREUR_MAX = 500


class EntreeBilan(ModeleStrict):
    """Historique d'une session de conversation, dans l'ordre chronologique."""

    historique: list[MessageHistorique] = Field(min_length=1, max_length=HISTORIQUE_CHATBOT_MAX)


class ErreurRecurrente(ModeleStrict):
    """Erreur récurrente relevée dans la session, avec une preuve et une action concrète."""

    titre: str = Field(min_length=1, max_length=TITRE_ERREUR_MAX)
    domaine: str = Field(min_length=1, max_length=DOMAINE_ERREUR_MAX)
    exemple: str = Field(min_length=1, max_length=EXEMPLE_ERREUR_MAX)
    conseil: str = Field(min_length=1, max_length=CONSEIL_ERREUR_MAX)


class ResultatBilan(ModeleStrict):
    """Bilan de fin de session : trois erreurs au plus, éventuellement aucune."""

    erreurs: list[ErreurRecurrente] = Field(default_factory=list, max_length=NOMBRE_ERREURS_BILAN_MAX)

    @model_validator(mode="after")
    def verifier_unicite(self) -> "ResultatBilan":
        """Deux erreurs ne peuvent pas porter le même titre (comparaison insensible à la casse)."""
        titres: set[str] = set()
        for element in self.erreurs:
            cle = element.titre.casefold()
            if cle in titres:
                raise erreur(f"L'erreur « {element.titre} » est présente deux fois dans le bilan.")
            titres.add(cle)
        return self
