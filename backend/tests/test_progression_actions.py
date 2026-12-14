"""Mise à jour de la progression après chaque action apprenant (US48)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Langue, Niveau, Progression, Question
from tests.conftest import creer_utilisateur, entete


def _preparer_diagnostic(client, db: Session, apprenant):
    langue = db.scalar(select(Langue).where(Langue.code == "eng"))
    if langue is None:
        langue = Langue(code="eng", nom="Anglais")
        db.add(langue)
        db.flush()
    niveau = db.scalar(select(Niveau).where(Niveau.code == "A1"))
    if niveau is None:
        niveau = Niveau(code="A1", ordre=1)
        db.add(niveau)
        db.flush()
    if niveau not in langue.niveaux:
        langue.niveaux.append(niveau)
    question = db.scalar(select(Question).where(Question.id_langue == langue.id_langue))
    if question is None:
        question = Question(
            id_langue=langue.id_langue,
            id_niveau=niveau.id_niveau,
            type="qcm",
            type_reponse="choix",
            contenu="Test ?",
            choix=["A", "B"],
            reponse_attendue="A",
            statut="publié",
            usage="diagnostic",
        )
        db.add(question)
    db.commit()
    rep = client.post(
        "/api/v1/diagnostic/tentatives",
        headers=entete(apprenant),
        json={"code_langue": "eng"},
    )
    assert rep.status_code == 201
    return rep.json()


def test_enregistrer_reponse_diagnostic_met_a_jour_progression(client, db: Session) -> None:
    apprenant = creer_utilisateur(db)
    tentative = _preparer_diagnostic(client, db, apprenant)
    question = tentative["questions"][0]
    choix = question.get("choix") or []
    reponse = choix[0] if choix else "A"

    rep = client.post(
        "/api/v1/diagnostic/reponse",
        headers=entete(apprenant),
        json={
            "id_tentative": tentative["id_tentative"],
            "id_question": question["id_question"],
            "reponse_fournie": reponse,
        },
    )
    assert rep.status_code == 201

    db.expire_all()
    prog = db.scalar(select(Progression).where(Progression.id_apprenant == apprenant.id_user))
    assert prog is not None
    assert prog.date_mise_a_jour is not None
