"""US55-QA - verification des calculs KPI de progression (agregats backend)."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Progression
from app.services.progression import actualiser_apres_action, enregistrer_heures_ia
from tests.conftest import creer_utilisateur, entete
from tests.fabriques_parcours import ajouter_exercice, creer_parcours_vide, url_reponse

CONTENU_QCM = {
    "format": "choix",
    "intitule": "Les articles",
    "consigne": "Choisissez l'article correct.",
    "enonce": "I see ___ apple.",
    "choix": ["a", "an"],
    "reponses": ["an"],
}


def _progression(db: Session, id_apprenant: int) -> Progression | None:
    db.expire_all()
    return db.scalar(select(Progression).where(Progression.id_apprenant == id_apprenant))


def test_score_moyen_recalcule_apres_nouvelle_reponse(client, db: Session) -> None:
    """Le KPI score moyen est recalcule apres chaque action (re-correction incluse)."""
    apprenant = creer_utilisateur(db)
    parcours = creer_parcours_vide(db, apprenant, lecon_atteinte=1)
    ex1 = ajouter_exercice(db, parcours, numero_lecon=1, contenu=CONTENU_QCM)
    ex2 = ajouter_exercice(db, parcours, numero_lecon=1, contenu=CONTENU_QCM)
    db.commit()

    rep = client.post(
        url_reponse(parcours.id_parcours, ex1.id_parcours_exercice),
        headers=entete(apprenant),
        json={"format": "choix", "reponse": "an"},
    )
    assert rep.status_code == 200
    prog = _progression(db, apprenant.id_user)
    assert prog is not None
    assert prog.exercices_realises == 1
    assert float(prog.score_moyen) == 100.0

    # Re-reponse sur le meme exercice (mauvaise) : le score moyen doit baisser.
    rep = client.post(
        url_reponse(parcours.id_parcours, ex1.id_parcours_exercice),
        headers=entete(apprenant),
        json={"format": "choix", "reponse": "a"},
    )
    assert rep.status_code == 200
    prog = _progression(db, apprenant.id_user)
    assert prog.exercices_realises == 1
    assert float(prog.score_moyen) == 0.0

    # Deuxieme exercice correct : moyenne sur 2 exercices.
    rep = client.post(
        url_reponse(parcours.id_parcours, ex2.id_parcours_exercice),
        headers=entete(apprenant),
        json={"format": "choix", "reponse": "an"},
    )
    assert rep.status_code == 200
    prog = _progression(db, apprenant.id_user)
    assert prog.exercices_realises == 2
    assert float(prog.score_moyen) == 50.0
    assert prog.id_parcours == parcours.id_parcours
    assert prog.derniere_lecon == parcours.lecon_atteinte


def test_heures_ia_cumulees(db: Session) -> None:
    """Les heures IA s'accumulent (ms -> heures) sans ecraser la valeur precedente."""
    apprenant = creer_utilisateur(db)
    enregistrer_heures_ia(db, apprenant.id_user, 90_000)
    enregistrer_heures_ia(db, apprenant.id_user, 3_600_000)
    db.commit()

    prog = _progression(db, apprenant.id_user)
    assert prog is not None
    assert float(prog.heures_ia) == 1.025


def test_action_met_a_jour_contexte_sans_ecraser_scores(db: Session) -> None:
    """Une action (non-correction) met a jour le contexte/date sans perdre les KPIs."""
    apprenant = creer_utilisateur(db)
    parcours = creer_parcours_vide(db, apprenant, lecon_atteinte=3)
    db.commit()

    enregistrer_heures_ia(db, apprenant.id_user, 3_600_000, id_parcours=parcours.id_parcours)
    actualiser_apres_action(db, id_apprenant=apprenant.id_user, id_parcours=parcours.id_parcours, derniere_lecon=3)
    db.commit()

    prog = _progression(db, apprenant.id_user)
    assert prog is not None
    assert prog.id_parcours == parcours.id_parcours
    assert prog.derniere_lecon == 3
    assert float(prog.heures_ia) == 1.0
    assert prog.score_moyen is None
    assert prog.exercices_realises == 0
    assert prog.date_mise_a_jour is not None
    assert prog.date_mise_a_jour <= datetime.now(UTC)
