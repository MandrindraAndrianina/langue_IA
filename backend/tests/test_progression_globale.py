"""Enregistrement des agrégats globaux de progression (US47) : score moyen, heures IA, exercices."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Progression
from app.services.progression import enregistrer_heures_ia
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


def test_correction_enregistre_score_moyen_et_exercices_realises(client, db: Session) -> None:
    apprenant = creer_utilisateur(db)
    parcours = creer_parcours_vide(db, apprenant, lecon_atteinte=1)
    l1 = ajouter_exercice(db, parcours, numero_lecon=1, contenu=CONTENU_QCM)
    l2 = ajouter_exercice(db, parcours, numero_lecon=1, contenu=CONTENU_QCM)
    db.commit()

    rep = client.post(
        url_reponse(parcours.id_parcours, l1.id_parcours_exercice),
        headers=entete(apprenant),
        json={"format": "choix", "reponse": "an"},
    )
    assert rep.status_code == 200

    prog = _progression(db, apprenant.id_user)
    assert prog is not None
    assert prog.id_parcours == parcours.id_parcours
    assert prog.exercices_realises == 1
    assert float(prog.score_moyen) == 100.0
    assert prog.derniere_lecon == parcours.lecon_atteinte

    rep = client.post(
        url_reponse(parcours.id_parcours, l2.id_parcours_exercice),
        headers=entete(apprenant),
        json={"format": "choix", "reponse": "a"},
    )
    assert rep.status_code == 200

    prog = _progression(db, apprenant.id_user)
    assert prog.exercices_realises == 2
    assert float(prog.score_moyen) == 50.0


def test_enregistrer_heures_ia_cumule(db: Session) -> None:
    apprenant = creer_utilisateur(db)
    enregistrer_heures_ia(db, apprenant.id_user, 3_600_000)
    enregistrer_heures_ia(db, apprenant.id_user, 1_800_000)
    db.commit()

    prog = _progression(db, apprenant.id_user)
    assert prog is not None
    assert float(prog.heures_ia) == 1.5
