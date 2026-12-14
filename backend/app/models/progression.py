"""Progression globale de l'apprenant (US54) : agrégats pour le tableau de bord.

Table distincte de ``progression_lecon`` (US48, score par leçon) : ici on stocke les
indicateurs agrégés côté apprenant (score moyen, heures IA, exercices réalisés,
dernière leçon). Mise à jour par ``services/progression.py`` (US47/US48).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.parcours import Parcours
from app.models.utilisateurs import Apprenant


class Progression(Base):
    __tablename__ = "progression"
    __table_args__ = (
        CheckConstraint("derniere_lecon IS NULL OR derniere_lecon >= 1", name="ck_progression_derniere_lecon_positive"),
        CheckConstraint(
            "score_moyen IS NULL OR (score_moyen >= 0 AND score_moyen <= 100)",
            name="ck_progression_score_moyen_0_100",
        ),
        CheckConstraint("heures_ia >= 0", name="ck_progression_heures_ia_positive"),
        CheckConstraint("exercices_realises >= 0", name="ck_progression_exercices_realises_positive"),
        UniqueConstraint("id_apprenant", name="uq_progression_id_apprenant"),
    )

    id_progression: Mapped[int] = mapped_column(primary_key=True)
    id_apprenant: Mapped[int] = mapped_column(
        ForeignKey("apprenant.id_user", ondelete="CASCADE", name="fk_progression_id_apprenant"),
    )
    id_parcours: Mapped[int | None] = mapped_column(
        ForeignKey("parcours.id_parcours", ondelete="SET NULL", name="fk_progression_id_parcours"),
        index=True,
    )
    score_moyen: Mapped[float | None] = mapped_column(Numeric(5, 2))
    heures_ia: Mapped[float] = mapped_column(Numeric(8, 2), default=0, server_default=text("0"))
    exercices_realises: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    derniere_lecon: Mapped[int | None] = mapped_column(Integer)
    date_mise_a_jour: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    apprenant: Mapped[Apprenant] = relationship()
    parcours: Mapped[Parcours | None] = relationship()
