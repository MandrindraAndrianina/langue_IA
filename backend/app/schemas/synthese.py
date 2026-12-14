"""Contrat HTTP de la synthèse des erreurs récurrentes d'un apprenant (US158-BE, docs/api/contrat-frontend.md)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TypeErreurRecurrente = Literal["grammaire", "orthographe", "syntaxe"]
ERREURS_MAX = 3


class ErreurSyntheseOut(BaseModel):
    """Une erreur récurrente de la synthèse : type, extrait agrégé, fréquence et dernière occurrence."""

    model_config = ConfigDict(extra="forbid")

    type: TypeErreurRecurrente
    erreur: str = Field(min_length=1, max_length=120)
    frequence: int = Field(ge=1)
    derniere_occurrence: datetime


class SyntheseErreursOut(BaseModel):
    """Synthèse sauvegardée d'un apprenant : trois erreurs récurrentes au plus, au format du rapport formateur."""

    model_config = ConfigDict(extra="forbid")

    id_apprenant: int
    erreurs: list[ErreurSyntheseOut] = Field(default_factory=list, max_length=ERREURS_MAX)
    date_generation: datetime
