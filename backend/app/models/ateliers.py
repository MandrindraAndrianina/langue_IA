"""Paquetage Ateliers : Atelier (« animé par » un Formateur, dans une Langue, à un Niveau requis), Reservation et
Presence (participation de l'apprenant à l'atelier réservé, US65).

Ateliers de conversation en présentiel (8 à 10 places). Une réservation est imputée à l'abonnement actif de
l'apprenant ; les règles de gestion (chevauchements, quota, niveau, 24 h) sont dans ``app.services.ateliers``.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import CODES, EnumEntier, StatutAtelier, StatutPresence, StatutReservation
from app.models.pedagogie import Langue, Niveau

_ANNULEE = CODES[StatutReservation][StatutReservation.ANNULEE]


class Atelier(Base):
    __tablename__ = "atelier"
    __table_args__ = (
        CheckConstraint("duree > 0", name="ck_atelier_duree_positive"),
        CheckConstraint("capacite_max BETWEEN 8 AND 10", name="ck_atelier_capacite_8_10"),
        CheckConstraint("length(trim(salle)) > 0", name="ck_atelier_salle_non_vide"),
        Index("ix_atelier_formateur_date", "id_formateur", "date_heure"),
        Index("ix_atelier_langue_niveau", "id_langue", "id_niveau"),
    )

    id_atelier: Mapped[int] = mapped_column(primary_key=True)
    titre: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    # Début de l'atelier (UTC) ; la fin est date_heure + duree minutes
    date_heure: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    duree: Mapped[int] = mapped_column(Integer)
    capacite_max: Mapped[int] = mapped_column(Integer)
    salle: Mapped[str] = mapped_column(String(100))
    statut: Mapped[StatutAtelier] = mapped_column(EnumEntier(StatutAtelier), default=StatutAtelier.OUVERT)
    id_langue: Mapped[int] = mapped_column(ForeignKey("langue.id_langue", ondelete="RESTRICT"))
    id_formateur: Mapped[int] = mapped_column(ForeignKey("formateur.id_user", ondelete="RESTRICT"))
    # Niveau minimal requis, dans le référentiel de la langue (langue_niveau)
    id_niveau: Mapped[int] = mapped_column(ForeignKey("niveau.id_niveau", ondelete="RESTRICT"))

    langue: Mapped[Langue] = relationship(lazy="joined")
    niveau: Mapped[Niveau] = relationship(lazy="joined")
    formateur: Mapped["Formateur"] = relationship(lazy="joined")  # noqa: F821


class Reservation(Base):
    __tablename__ = "reservation"
    __table_args__ = (
        CheckConstraint(
            f"(statut = {_ANNULEE}) = (date_annulation IS NOT NULL)", name="ck_reservation_annulation_coherente"
        ),
        CheckConstraint(
            "date_annulation IS NULL OR date_annulation >= date_reservation", name="ck_reservation_dates_ordonnees"
        ),
        # R4 : une seule réservation active par apprenant et par atelier ; une nouvelle reste possible après annulation
        Index(
            "uq_reservation_active",
            "id_apprenant",
            "id_atelier",
            unique=True,
            postgresql_where=text(f"statut <> {_ANNULEE}"),
        ),
    )

    id_reservation: Mapped[int] = mapped_column(primary_key=True)
    id_apprenant: Mapped[int] = mapped_column(ForeignKey("apprenant.id_user", ondelete="CASCADE"), index=True)
    id_atelier: Mapped[int] = mapped_column(ForeignKey("atelier.id_atelier", ondelete="RESTRICT"), index=True)
    # Association optionnelle, en attente de la gestion des abonnements et de la facturation.
    id_abonnement: Mapped[int | None] = mapped_column(
        ForeignKey("abonnement.id_abonnement", ondelete="RESTRICT"), nullable=True
    )
    date_reservation: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    date_annulation: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # D-AT-4 : auteur de l'annulation (l'apprenant lui-même, ou l'administrateur qui annule l'atelier)
    annulee_par: Mapped[int | None] = mapped_column(
        ForeignKey("utilisateur.id_user", ondelete="SET NULL"), nullable=True
    )
    statut: Mapped[StatutReservation] = mapped_column(
        EnumEntier(StatutReservation), default=StatutReservation.CONFIRMEE
    )

    atelier: Mapped[Atelier] = relationship(lazy="joined")


class Presence(Base):
    """Suivi de participation (US65) : au plus une présence par réservation, saisie par le formateur.

    Sans ligne de présence, la participation est considérée comme ``NON_RENSEIGNE``. L'atelier s'obtient par la
    réservation (``reservation.id_atelier``), sans duplication de clé.
    """

    __tablename__ = "presence"
    __table_args__ = (CheckConstraint("statut_presence BETWEEN 1 AND 4", name="ck_presence_statut_connu"),)

    id_presence: Mapped[int] = mapped_column(primary_key=True)
    id_reservation: Mapped[int] = mapped_column(
        ForeignKey("reservation.id_reservation", ondelete="CASCADE"), unique=True
    )
    statut_presence: Mapped[StatutPresence] = mapped_column(
        EnumEntier(StatutPresence),
        default=StatutPresence.NON_RENSEIGNE,
        server_default=text(str(CODES[StatutPresence][StatutPresence.NON_RENSEIGNE])),
    )
    date_saisie_presence: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Formateur ayant enregistré la présence ; conservé à NULL si son compte est supprimé
    saisi_par: Mapped[int | None] = mapped_column(
        ForeignKey("utilisateur.id_user", ondelete="SET NULL"), nullable=True, index=True
    )

    reservation: Mapped[Reservation] = relationship(lazy="joined")
