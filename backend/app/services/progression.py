"""Mise à jour des agrégats globaux de progression apprenant (US47/US48).

La table `progression` (US54) alimente le tableau de bord : score moyen, heures IA
cumulées, nombre d'exercices réalisés et dernière leçon atteinte. `progression_lecon`
(US48) reste la source par leçon ; ce service ne recalcule que les agrégats globaux.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Parcours, ParcoursExercice, Progression, TestDiagnostic


def _progression(db: Session, id_apprenant: int) -> Progression:
    progression = db.scalar(select(Progression).where(Progression.id_apprenant == id_apprenant))
    if progression is None:
        progression = Progression(id_apprenant=id_apprenant, heures_ia=0, exercices_realises=0)
        db.add(progression)
        db.flush()
    return progression


def _id_apprenant_du_parcours(db: Session, parcours: Parcours) -> int | None:
    return db.scalar(select(TestDiagnostic.id_apprenant).where(TestDiagnostic.id_test == parcours.id_test))


def enregistrer_heures_ia(db: Session, id_apprenant: int, duree_ms: int, id_parcours: int | None = None) -> None:
    """Ajoute le temps IA consommé (en heures) à l'agrégat de l'apprenant."""
    progression = _progression(db, id_apprenant)
    if duree_ms > 0:
        heures = max(0, duree_ms) / 3_600_000
        progression.heures_ia = float(progression.heures_ia or 0) + heures
    if id_parcours is not None:
        progression.id_parcours = id_parcours
    progression.date_mise_a_jour = datetime.now(UTC)


def actualiser_apres_correction(db: Session, parcours: Parcours, duree_ms_ia: int = 0) -> None:
    """Recalcule score moyen, exercices réalisés et dernière leçon après une correction."""
    id_apprenant = _id_apprenant_du_parcours(db, parcours)
    if id_apprenant is None:
        return
    progression = _progression(db, id_apprenant)
    progression.id_parcours = parcours.id_parcours
    progression.derniere_lecon = parcours.lecon_atteinte
    stats = db.execute(
        select(func.avg(ParcoursExercice.score_obtenu), func.count(ParcoursExercice.id_parcours_exercice)).where(
            ParcoursExercice.id_parcours == parcours.id_parcours,
            ParcoursExercice.score_obtenu.is_not(None),
        )
    ).one()
    score_moyen, nb = stats
    progression.score_moyen = float(score_moyen) if score_moyen is not None else None
    progression.exercices_realises = int(nb or 0)
    if duree_ms_ia > 0:
        progression.heures_ia = float(progression.heures_ia or 0) + (duree_ms_ia / 3_600_000)
    progression.date_mise_a_jour = datetime.now(UTC)


def actualiser_apres_action(
    db: Session,
    *,
    id_apprenant: int,
    id_parcours: int | None = None,
    derniere_lecon: int | None = None,
) -> None:
    """Marque une action apprenant dans l'agrégat global (US48).

    Utilisé pour les actions qui ne produisent pas de score d'exercice (diagnostic,
    génération/consultation de parcours). Met à jour le contexte parcours/leçon quand
    il est connu sans écraser un score existant.
    """
    progression = _progression(db, id_apprenant)
    if id_parcours is not None:
        progression.id_parcours = id_parcours
    if derniere_lecon is not None:
        progression.derniere_lecon = derniere_lecon
    progression.date_mise_a_jour = datetime.now(UTC)
