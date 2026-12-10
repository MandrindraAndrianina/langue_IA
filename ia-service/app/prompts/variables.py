"""Données structurées rendues dans les prompts du diagnostic, du chatbot et de la correction."""

from collections.abc import Sequence
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.schemas.base import ModeleStrict
from app.schemas.chatbot import HISTORIQUE_CHATBOT_MAX, MESSAGE_CHATBOT_MAX, MessageHistorique
from app.schemas.contexte import ContexteApprenant
from app.schemas.correction import EntreeCorrection, phase_de_lecon
from app.schemas.diagnostic import PreuveReponse, ResultatDiagnostic
from app.schemas.regles import CodeLangue, CodeNiveau, Competence, Referentiel, erreur, niveaux_du_referentiel

ScenarioDiagnostic = Literal["quotidien", "entretien", "examen"]


class ReponseDiagnosticPrompt(ModeleStrict):
    """Réponse fournie par le backend, considérée comme une donnée non fiable."""

    id_question: str = Field(min_length=1, max_length=64)
    competence: Competence
    type_reponse: Literal["choix", "texte", "audio"]
    contenu: str = Field(min_length=1, max_length=5000)


def preuves_depuis_reponses(reponses: Sequence[ReponseDiagnosticPrompt]) -> tuple[PreuveReponse, ...]:
    """Réduire les réponses aux indices vérifiables par le résultat du diagnostic."""
    return tuple(
        PreuveReponse(
            id_question=reponse.id_question,
            competence=reponse.competence,
            type_reponse=reponse.type_reponse,
        )
        for reponse in reponses
    )


class DescripteurRAGPrompt(ModeleStrict):
    """Descripteur documentaire renvoyé par le récupérateur partagé."""

    identifiant: str = Field(min_length=1, max_length=128)
    code_langue: CodeLangue
    referentiel: Referentiel
    niveau: CodeNiveau
    competence: Competence
    contenu: str = Field(min_length=1, max_length=3000)

    @model_validator(mode="after")
    def verifier_referentiel(self) -> "DescripteurRAGPrompt":
        if self.referentiel != ("HSK" if self.code_langue == "zh" else "CECRL"):
            raise erreur("Le référentiel du descripteur ne correspond pas à sa langue.")
        if self.niveau not in niveaux_du_referentiel(self.referentiel):
            raise erreur("Le niveau du descripteur n'appartient pas à son référentiel.")
        return self


class EntreeExempleFewShot(ModeleStrict):
    """Entrée anonymisée d'un exemple pédagogique approuvé."""

    contexte_apprenant: ContexteApprenant
    reponses: list[ReponseDiagnosticPrompt] = Field(min_length=1, max_length=10)
    score_preliminaire: float | None = Field(default=None, ge=0, le=100)
    descripteurs_rag: list[DescripteurRAGPrompt] = Field(min_length=1, max_length=10)

    @field_validator("score_preliminaire", mode="before")
    @classmethod
    def refuser_booleen(cls, valeur: object) -> object:
        if isinstance(valeur, bool):
            raise erreur("Le score préliminaire doit être un nombre entre 0 et 100.")
        return valeur

    @model_validator(mode="after")
    def verifier_descripteurs(self) -> "EntreeExempleFewShot":
        contexte = self.contexte_apprenant
        if any(
            descripteur.code_langue != contexte.code_langue or descripteur.referentiel != contexte.referentiel
            for descripteur in self.descripteurs_rag
        ):
            raise erreur("Les descripteurs few-shot doivent correspondre au contexte de l'exemple.")
        identifiants = [reponse.id_question for reponse in self.reponses]
        if len(identifiants) != len(set(identifiants)):
            raise erreur("Deux réponses d'un exemple few-shot ne peuvent pas partager le même identifiant.")
        return self


class ExempleFewShot(ModeleStrict):
    """Exemple d'entrée et de sortie validé par le contrat Pydantic du diagnostic."""

    scenario: ScenarioDiagnostic = "quotidien"
    entree: EntreeExempleFewShot
    sortie: ResultatDiagnostic
    justification: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def verifier_sortie(self) -> "ExempleFewShot":
        self.sortie.verifier_coherence(
            self.entree.contexte_apprenant,
            preuves_depuis_reponses(self.entree.reponses),
        )
        return self


class VariablesEvaluationDiagnostic(ModeleStrict):
    """Variables dynamiques du prompt d'évaluation, contrôlées avant tout rendu."""

    scenario: ScenarioDiagnostic = "quotidien"
    code_langue: CodeLangue
    referentiel: Referentiel
    reponses: list[ReponseDiagnosticPrompt] = Field(max_length=100)
    score_preliminaire: float | None = Field(default=None, ge=0, le=100)
    contexte_apprenant: ContexteApprenant
    descripteurs_rag: list[DescripteurRAGPrompt] = Field(max_length=20)
    exemples_few_shot: list[ExempleFewShot] | None = Field(default=None, max_length=3)

    @field_validator("score_preliminaire", mode="before")
    @classmethod
    def refuser_booleen(cls, valeur: object) -> object:
        if isinstance(valeur, bool):
            raise erreur("Le score préliminaire doit être un nombre entre 0 et 100.")
        return valeur

    @model_validator(mode="after")
    def verifier_coherence(self) -> "VariablesEvaluationDiagnostic":
        contexte = self.contexte_apprenant
        if self.code_langue != contexte.code_langue or self.referentiel != contexte.referentiel:
            raise erreur("La langue et le référentiel doivent correspondre au contexte apprenant.")
        if self.exemples_few_shot is not None and any(
            exemple.scenario != self.scenario or exemple.entree.contexte_apprenant.code_langue != self.code_langue
            for exemple in self.exemples_few_shot
        ):
            raise erreur("Les exemples few-shot doivent correspondre au scénario et à la langue du diagnostic.")
        if any(
            descripteur.code_langue != self.code_langue or descripteur.referentiel != self.referentiel
            for descripteur in self.descripteurs_rag
        ):
            raise erreur("Les descripteurs RAG doivent correspondre à la langue et au référentiel du diagnostic.")
        return self


class VariablesConversationChatbot(ModeleStrict):
    """Variables dynamiques du prompt de conversation du chatbot."""

    contexte_apprenant: ContexteApprenant
    historique: list[MessageHistorique] = Field(max_length=HISTORIQUE_CHATBOT_MAX)
    message: str = Field(min_length=1, max_length=MESSAGE_CHATBOT_MAX)


class VariablesBilanSession(ModeleStrict):
    """Variables du prompt du bilan de fin de session (US158) : contexte et historique récent."""

    contexte_apprenant: ContexteApprenant
    historique: list[MessageHistorique] = Field(min_length=1, max_length=HISTORIQUE_CHATBOT_MAX)


class VariablesCorrectionReponseLibre(ModeleStrict):
    """Variables du prompt de correction d'une réponse libre (US157).

    La phase est recalculée depuis la leçon atteinte du contexte : elle n'est jamais fournie librement par
    l'appelant. Les descripteurs, s'il y en a, correspondent à la langue et au référentiel de l'apprenant.
    """

    contexte_apprenant: ContexteApprenant
    phase: Literal["PASSIVE", "ACTIVE"]
    exercice: EntreeCorrection
    descripteurs_rag: list[DescripteurRAGPrompt] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def verifier_coherence(self) -> "VariablesCorrectionReponseLibre":
        contexte = self.contexte_apprenant
        if contexte.lecon_atteinte is None:
            raise erreur("La correction d'une réponse libre exige la leçon atteinte dans le contexte.")
        if self.phase != phase_de_lecon(contexte.lecon_atteinte):
            raise erreur("La phase doit découler de la leçon atteinte du contexte.")
        if any(
            descripteur.code_langue != contexte.code_langue or descripteur.referentiel != contexte.referentiel
            for descripteur in self.descripteurs_rag
        ):
            raise erreur("Les descripteurs RAG doivent correspondre à la langue et au référentiel de l'apprenant.")
        return self
