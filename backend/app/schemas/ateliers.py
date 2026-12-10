"""Schémas Ateliers et Réservations (docs/api/contrat-frontend.md, section « Ateliers et réservations »).

Le client ne fournit jamais l'abonnement, le statut ni les dates d'une réservation : le serveur les détermine.
"""

from datetime import datetime
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from app.models import Atelier, Reservation, StatutAtelier, StatutReservation, Utilisateur
from app.services.regles_ateliers import fin_atelier, statut_disponibilite

Titre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
# Salle : longueur seulement ; une salle vide est refusée par le service (SALLE_OBLIGATOIRE)
Salle = Annotated[str, StringConstraints(max_length=100)]
Duree = Annotated[int, Field(gt=0, le=600, description="Durée en minutes")]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class LangueResume(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    libelle: str


class NiveauResume(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    libelle: str


class PersonneResume(BaseModel):
    """Identité affichable d'un formateur ou d'un inscrit : jamais d'e-mail ni de mot de passe."""

    model_config = ConfigDict(from_attributes=True)

    id_user: int
    nom: str
    prenom: str


class AtelierResume(BaseModel):
    id_atelier: int
    titre: str
    date_heure: datetime
    fin: datetime
    duree: int
    salle: str
    statut: StatutAtelier
    langue: LangueResume
    niveau: NiveauResume
    formateur: PersonneResume

    @classmethod
    def depuis(cls, atelier: Atelier) -> "AtelierResume":
        return cls(
            id_atelier=atelier.id_atelier,
            titre=atelier.titre,
            date_heure=atelier.date_heure,
            fin=fin_atelier(atelier.date_heure, atelier.duree),
            duree=atelier.duree,
            salle=atelier.salle,
            statut=atelier.statut,
            langue=LangueResume.model_validate(atelier.langue),
            niveau=NiveauResume.model_validate(atelier.niveau),
            formateur=PersonneResume.model_validate(atelier.formateur.utilisateur),
        )


class AtelierOut(AtelierResume):
    description: str
    capacite_max: int
    places_restantes: int

    @classmethod
    def depuis(cls, atelier: Atelier, confirmees: int) -> "AtelierOut":
        resume = AtelierResume.depuis(atelier).model_dump()
        # US57 : statut et places recalculés depuis les réservations confirmées à chaque lecture
        resume["statut"] = statut_disponibilite(atelier.statut, atelier.capacite_max, confirmees)
        return cls(
            **resume,
            description=atelier.description,
            capacite_max=atelier.capacite_max,
            places_restantes=max(atelier.capacite_max - confirmees, 0),
        )


class MaReservation(BaseModel):
    id_reservation: int
    statut: StatutReservation


class AtelierDetailOut(AtelierOut):
    """Détail : pour un apprenant, sa réservation active et si l'atelier lui est réservable (null sinon)."""

    ma_reservation: MaReservation | None = None
    reservable: bool | None = None
    raison_non_reservable: str | None = None


class PageAteliers(BaseModel):
    items: list[AtelierOut]
    total: int
    page: int
    page_size: int


class AtelierCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titre: Titre
    description: Description
    date_heure: AwareDatetime
    duree: Duree
    # 8 à 10 vérifié par le service (CAPACITE_INVALIDE)
    capacite_max: int
    salle: Salle
    id_formateur: int
    code_langue: Code
    code_niveau: Code


class AtelierUpdate(BaseModel):
    """Modification partielle : seuls les champs envoyés (non nuls) sont modifiés."""

    model_config = ConfigDict(extra="forbid")

    titre: Titre | None = None
    description: Description | None = None
    date_heure: AwareDatetime | None = None
    duree: Duree | None = None
    capacite_max: int | None = None
    salle: Salle | None = None
    id_formateur: int | None = None
    code_langue: Code | None = None
    code_niveau: Code | None = None


class ReservationOut(BaseModel):
    id_reservation: int
    id_atelier: int
    statut: StatutReservation
    date_reservation: datetime
    date_annulation: datetime | None
    atelier: AtelierResume

    @classmethod
    def depuis(cls, reservation: Reservation) -> "ReservationOut":
        return cls(
            id_reservation=reservation.id_reservation,
            id_atelier=reservation.id_atelier,
            statut=reservation.statut,
            date_reservation=reservation.date_reservation,
            date_annulation=reservation.date_annulation,
            atelier=AtelierResume.depuis(reservation.atelier),
        )


class AnnulationOut(BaseModel):
    reservation: ReservationOut
    quota_restitue: bool | None


class AtelierFormateurOut(AtelierOut):
    nombre_inscrits: int


class AteliersFormateurOut(BaseModel):
    """Ateliers du formateur : à venir (les plus proches d'abord) et passés (les plus récents d'abord)."""

    a_venir: list[AtelierFormateurOut]
    passes: list[AtelierFormateurOut]


def personne(utilisateur: Utilisateur) -> PersonneResume:
    return PersonneResume.model_validate(utilisateur)
