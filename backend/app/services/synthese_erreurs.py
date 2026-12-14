"""Synthèse des erreurs récurrentes d'un apprenant pour le formateur (US158-BE).

Le LLM a déjà résumé les erreurs depuis l'historique court du chat (agent mémoire, US159-IA) et le backend
les a persistées dans le profil de mémoire long terme (`services/memoire_chatbot.py`). Ici, le backend
sélectionne les **trois** erreurs les plus fréquentes de ce profil, les valide (type connu, fréquence
positive, au plus trois) et sauvegarde la synthèse : une ligne par apprenant, régénérée à la demande du
formateur. La synthèse est un rapport d'information ; le formateur reste décisionnaire de la séance.
"""

from datetime import UTC, datetime

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ErreurRecurrenteChatbot, ProfilMemoireChatbot, Role, SyntheseErreursApprenant, Utilisateur
from app.schemas.synthese import ERREURS_MAX, ErreurSyntheseOut

TYPES_ERREUR = ("grammaire", "orthographe", "syntaxe")


class ApprenantIntrouvable(Exception):
    """L'identifiant ne désigne pas un apprenant."""


def _apprenant(db: Session, id_apprenant: int) -> Utilisateur:
    utilisateur = db.scalar(select(Utilisateur).where(Utilisateur.id_user == id_apprenant))
    if utilisateur is None or utilisateur.role != Role.APPRENANT or utilisateur.apprenant is None:
        raise ApprenantIntrouvable
    return utilisateur


def _top_erreurs(db: Session, id_apprenant: int) -> list[dict]:
    """Les trois erreurs les plus fréquentes du profil de mémoire, validées une à une."""
    profil = db.scalar(select(ProfilMemoireChatbot).where(ProfilMemoireChatbot.id_apprenant == id_apprenant))
    if profil is None:
        return []
    candidates = db.scalars(
        select(ErreurRecurrenteChatbot)
        .where(ErreurRecurrenteChatbot.id_profil == profil.id_profil)
        .order_by(
            ErreurRecurrenteChatbot.frequence.desc(),
            ErreurRecurrenteChatbot.date_derniere_occurrence.desc(),
            ErreurRecurrenteChatbot.id_erreur,
        )
    ).all()
    validees: list[dict] = []
    for candidate in candidates:
        if len(validees) >= ERREURS_MAX:
            break
        try:
            erreur = ErreurSyntheseOut(
                type=candidate.type,
                erreur=candidate.erreur,
                frequence=candidate.frequence,
                derniere_occurrence=candidate.date_derniere_occurrence,
            )
        except ValidationError:
            continue  # une ligne de mémoire inexploitable n'entre pas dans le rapport
        validees.append(erreur.model_dump(mode="json"))
    return validees


def lire_synthese(db: Session, id_apprenant: int) -> SyntheseErreursApprenant | None:
    """La synthèse sauvegardée de l'apprenant, ou ``None`` si aucune n'a encore été générée."""
    _apprenant(db, id_apprenant)
    return db.scalar(select(SyntheseErreursApprenant).where(SyntheseErreursApprenant.id_apprenant == id_apprenant))


def generer_et_sauvegarder(db: Session, id_apprenant: int) -> SyntheseErreursApprenant:
    """Génère la synthèse (top 3) depuis le profil de mémoire et la sauvegarde, en remplaçant l'ancienne."""
    _apprenant(db, id_apprenant)
    erreurs = _top_erreurs(db, id_apprenant)
    synthese = db.scalar(select(SyntheseErreursApprenant).where(SyntheseErreursApprenant.id_apprenant == id_apprenant))
    if synthese is None:
        synthese = SyntheseErreursApprenant(id_apprenant=id_apprenant, erreurs=erreurs)
        db.add(synthese)
    else:
        synthese.erreurs = erreurs
    synthese.date_generation = datetime.now(UTC)
    db.commit()
    db.refresh(synthese)
    return synthese
