"""Bilans de fin de session de conversation, synthétisés par le service IA (US158).

Le backend conserve l'historique transmis par le frontend, valide le contrat du service IA puis enregistre au plus
trois erreurs récurrentes. Le service IA reste sans état et ne persiste rien.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.parcours import Parcours
from app.models.utilisateurs import Apprenant


class BilanSession(Base):
    __tablename__ = "bilan_session"

    id_bilan: Mapped[int] = mapped_column(primary_key=True)
    id_apprenant: Mapped[int] = mapped_column(
        ForeignKey("apprenant.id_user", ondelete="CASCADE", name="fk_bilan_session_id_apprenant"),
        index=True,
    )
    id_parcours: Mapped[int | None] = mapped_column(
        ForeignKey("parcours.id_parcours", ondelete="SET NULL", name="fk_bilan_session_id_parcours"),
        index=True,
    )
    # Dénormalisés pour filtrer les bilans par langue/niveau sans dépendre du parcours (qui peut être supprimé).
    code_langue: Mapped[str] = mapped_column(String(10), index=True)
    niveau: Mapped[str] = mapped_column(String(10))
    # Trois erreurs au plus : [{"titre","domaine","exemple","conseil"}, ...] (contrat IA validé).
    erreurs: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default="[]")
    date_creation: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    apprenant: Mapped[Apprenant] = relationship()
    parcours: Mapped[Parcours | None] = relationship()
