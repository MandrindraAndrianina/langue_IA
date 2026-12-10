"""Fabriques des tests d'ateliers : formateur, apprenant prêt à réserver (abonnement actif, niveau), atelier."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Abonnement,
    Atelier,
    Formule,
    Langue,
    Niveau,
    Role,
    StatutAbonnement,
    StatutAtelier,
    StatutDiagnostic,
    TestDiagnostic,
    Utilisateur,
)
from tests.conftest import creer_utilisateur


def langue(db: Session, code: str) -> Langue:
    return db.scalar(select(Langue).where(Langue.code == code))


def niveau(db: Session, code: str) -> Niveau:
    return db.scalar(select(Niveau).where(Niveau.code == code))


def creer_formateur(db: Session, email: str = "hery@exemple.com", code_langue: str = "en") -> Utilisateur:
    """Formateur actif qui enseigne une seule langue (l'anglais par défaut)."""
    formateur = creer_utilisateur(db, Role.FORMATEUR, email=email, prenom="Hery", nom="RANDRIA")
    formateur.formateur.langue_enseignee = langue(db, code_langue)
    db.commit()
    return formateur


def ajouter_abonnement(
    db: Session,
    apprenant: Utilisateur,
    *,
    quota: int = 3,
    debut: date | None = None,
    fin: date | None = None,
    statut: StatutAbonnement = StatutAbonnement.ACTIF,
    langues: tuple[str, ...] = (),
) -> Abonnement:
    formule = db.scalar(select(Formule).where(Formule.libelle == "Luxe"))
    if langues:
        formule.langues = [langue(db, code) for code in langues]
    abonnement = Abonnement(
        id_apprenant=apprenant.id_user,
        id_formule=formule.id_formule,
        date_debut=debut or date.today() - timedelta(days=1),
        date_fin=fin or date.today() + timedelta(days=60),
        statut=statut,
        quota_heures=12,
        quota_ateliers=quota,
    )
    db.add(abonnement)
    db.commit()
    return abonnement


def ajouter_diagnostic(db: Session, apprenant: Utilisateur, code_langue: str, code_niveau: str) -> TestDiagnostic:
    test = TestDiagnostic(
        id_apprenant=apprenant.id_user,
        id_langue=langue(db, code_langue).id_langue,
        id_niveau=niveau(db, code_niveau).id_niveau,
        id_niveau_final=niveau(db, code_niveau).id_niveau,
        statut=StatutDiagnostic.TERMINE,
        date_fin=datetime.now(UTC),
    )
    db.add(test)
    db.commit()
    return test


def creer_apprenant_pret(
    db: Session,
    email: str = "rova@exemple.com",
    *,
    code_langue: str = "en",
    code_niveau: str = "B2",
    quota: int = 3,
) -> Utilisateur:
    """Apprenant avec un abonnement actif (quota d'ateliers) et un diagnostic terminé dans la langue."""
    apprenant = creer_utilisateur(db, email=email)
    ajouter_abonnement(db, apprenant, quota=quota)
    ajouter_diagnostic(db, apprenant, code_langue, code_niveau)
    return apprenant


def creer_atelier(
    db: Session,
    formateur: Utilisateur,
    *,
    dans: timedelta = timedelta(days=3),
    duree: int = 60,
    capacite: int = 8,
    code_langue: str = "en",
    code_niveau: str = "B1",
    statut: StatutAtelier = StatutAtelier.OUVERT,
    salle: str = "Salle Tana",
) -> Atelier:
    """Atelier inséré directement (sans les contrôles du service), à ``dans`` de maintenant."""
    atelier = Atelier(
        titre="Conversation",
        description="Atelier de conversation.",
        date_heure=(datetime.now(UTC) + dans).replace(microsecond=0),
        duree=duree,
        capacite_max=capacite,
        salle=salle,
        statut=statut,
        id_formateur=formateur.id_user,
        id_langue=langue(db, code_langue).id_langue,
        id_niveau=niveau(db, code_niveau).id_niveau,
    )
    db.add(atelier)
    db.commit()
    return atelier
