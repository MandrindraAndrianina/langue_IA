"""Schémas Formateur (docs/api/contrat-frontend.md, section « Formateurs »)."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel

from app.models import StatutUtilisateur
from app.models.utilisateurs import Utilisateur
from app.schemas import regles
from app.schemas.pedagogie import LangueOut
from app.schemas.utilisateurs import Email, Nom, Prenom, Telephone, UtilisateurOut

# Valeurs proposées par le frontend (la colonne type_contrat reste un texte libre en base)
TypeContrat = Literal["CDI", "CDD", "VACATAIRE", "PRESTATAIRE"]
Certifications = Annotated[str | None, AfterValidator(regles.valider_certifications)]


class FormateurOut(UtilisateurOut):
    """Utilisateur + attributs de la classe Formateur et la seule langue qu'il enseigne."""

    type_contrat: str | None
    certifications: str | None
    # null : compte devenu formateur par changement de rôle, langue pas encore choisie
    langue_enseignee: LangueOut | None

    @classmethod
    def depuis(cls, utilisateur: Utilisateur) -> "FormateurOut":
        formateur = utilisateur.formateur
        langue = formateur.langue_enseignee if formateur else None
        return cls(
            **UtilisateurOut.model_validate(utilisateur).model_dump(),
            type_contrat=formateur.type_contrat if formateur else None,
            certifications=formateur.certifications if formateur else None,
            langue_enseignee=LangueOut.model_validate(langue) if langue else None,
        )


class FormateurCreate(BaseModel):
    prenom: Prenom
    nom: Nom
    email: Email
    telephone: Telephone = None
    type_contrat: TypeContrat
    certifications: Certifications = None
    # Un formateur n'enseigne qu'une seule langue
    id_langue: int


class FormateurUpdate(BaseModel):
    """Modification partielle ; `id_langue` remplace la langue enseignée."""

    prenom: Prenom | None = None
    nom: Nom | None = None
    email: Email | None = None
    telephone: Telephone = None
    type_contrat: TypeContrat | None = None
    certifications: Certifications = None
    id_langue: int | None = None
    statut: StatutUtilisateur | None = None


class PageFormateurs(BaseModel):
    items: list[FormateurOut]
    total: int
    page: int
    page_size: int
