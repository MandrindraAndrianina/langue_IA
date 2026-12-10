"""Schémas HTTP du bilan de fin de session (US158)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.ia import ERREURS_BILAN_MAX, HISTORIQUE_BILAN_MAX, MESSAGE_HISTORIQUE_BILAN_MAX


class MessageHistoriqueIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    role: str = Field(pattern="^(apprenant|assistant)$")
    contenu: str = Field(min_length=1, max_length=MESSAGE_HISTORIQUE_BILAN_MAX)


class BilanSessionCreate(BaseModel):
    """Corps de création : l'historique récent de la conversation, dans l'ordre chronologique."""

    model_config = ConfigDict(extra="forbid")

    historique: list[MessageHistoriqueIn] = Field(min_length=1, max_length=HISTORIQUE_BILAN_MAX)


class ErreurRecurrenteOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titre: str
    domaine: str
    exemple: str
    conseil: str


class BilanSessionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_bilan: int
    id_parcours: int | None = None
    code_langue: str
    niveau: str
    date_creation: datetime
    erreurs: list[ErreurRecurrenteOut] = Field(default_factory=list, max_length=ERREURS_BILAN_MAX)


class BilanFormateurOut(BilanSessionOut):
    """Bilan enrichi du nom de l'apprenant, pour la vue formateur."""

    prenom_apprenant: str
    nom_apprenant: str
