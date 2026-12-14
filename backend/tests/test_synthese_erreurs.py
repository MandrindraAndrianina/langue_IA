"""Synthèse des erreurs récurrentes d'un apprenant (US158-BE) : génération, sauvegarde, lecture formateur.

Le profil de mémoire et ses erreurs récurrentes sont ceux que le LLM a résumés depuis l'historique court
du chat (US159-IA) et que le backend a persistés (`services/memoire_chatbot.py`) ; ici on les fabrique
directement. La synthèse sauvegardée ne contient jamais plus de trois erreurs.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ErreurRecurrenteChatbot, ProfilMemoireChatbot, Role, SyntheseErreursApprenant, Utilisateur
from tests.conftest import creer_utilisateur, entete


def _profil(
    db: Session,
    apprenant: Utilisateur,
    erreurs: list[tuple[str, str, int, datetime]],
) -> ProfilMemoireChatbot:
    profil = ProfilMemoireChatbot(
        id_apprenant=apprenant.id_user,
        profil_id=f"profil-{apprenant.id_user}",
        code_langue="en",
        niveau_effectif="B1",
    )
    db.add(profil)
    db.flush()
    for type_, erreur, frequence, date in erreurs:
        db.add(
            ErreurRecurrenteChatbot(
                id_profil=profil.id_profil,
                type=type_,
                erreur=erreur,
                frequence=frequence,
                date_derniere_occurrence=date,
            )
        )
    db.commit()
    return profil


def _url(id_apprenant: int) -> str:
    return f"/api/v1/formateur/apprenants/{id_apprenant}/synthese-erreurs"


@pytest.fixture
def formateur(db: Session) -> Utilisateur:
    return creer_utilisateur(db, Role.FORMATEUR, email="formateur@exemple.com")


@pytest.fixture
def apprenant(db: Session) -> Utilisateur:
    return creer_utilisateur(db)


def _cinq_erreurs() -> list[tuple[str, str, int, datetime]]:
    return [
        ("grammaire", "I go yesterday", 2, datetime(2026, 11, 10, tzinfo=UTC)),
        ("grammaire", "we buy apples", 9, datetime(2026, 11, 18, tzinfo=UTC)),
        ("syntaxe", "the market yesterday I went", 5, datetime(2026, 11, 15, tzinfo=UTC)),
        ("orthographe", "tomorow", 9, datetime(2026, 11, 20, tzinfo=UTC)),
        ("syntaxe", "I have ate", 1, datetime(2026, 11, 21, tzinfo=UTC)),
    ]


def test_genere_top_3_et_sauvegarde(client, db: Session, formateur, apprenant) -> None:
    _profil(db, apprenant, _cinq_erreurs())

    reponse = client.post(_url(apprenant.id_user), headers=entete(formateur))

    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    assert corps["id_apprenant"] == apprenant.id_user
    # Fréquence décroissante, puis occurrence la plus récente : 9 (20/11), 9 (18/11), 5.
    assert [(e["erreur"], e["frequence"]) for e in corps["erreurs"]] == [
        ("tomorow", 9),
        ("we buy apples", 9),
        ("the market yesterday I went", 5),
    ]
    assert corps["date_generation"] is not None
    lignes = db.scalars(select(SyntheseErreursApprenant)).all()
    assert len(lignes) == 1 and lignes[0].erreurs == corps["erreurs"]


def test_get_relance_la_synthese_sauvegardee(client, db: Session, formateur, apprenant) -> None:
    profil = _profil(db, apprenant, _cinq_erreurs())
    sauvegardee = client.post(_url(apprenant.id_user), headers=entete(formateur)).json()
    # Le profil évolue après la génération : la lecture ne régénère pas.
    db.add(
        ErreurRecurrenteChatbot(
            id_profil=profil.id_profil,
            type="grammaire",
            erreur="she don't",
            frequence=100,
            date_derniere_occurrence=datetime(2026, 11, 22, tzinfo=UTC),
        )
    )
    db.commit()

    reponse = client.get(_url(apprenant.id_user), headers=entete(formateur))

    assert reponse.status_code == 200
    assert reponse.json() == sauvegardee


def test_regeneration_remplace_la_synthese(client, db: Session, formateur, apprenant) -> None:
    profil = _profil(db, apprenant, _cinq_erreurs())
    premiere = client.post(_url(apprenant.id_user), headers=entete(formateur)).json()
    db.add(
        ErreurRecurrenteChatbot(
            id_profil=profil.id_profil,
            type="grammaire",
            erreur="she don't",
            frequence=50,
            date_derniere_occurrence=datetime(2026, 11, 22, tzinfo=UTC),
        )
    )
    db.commit()

    reponse = client.post(_url(apprenant.id_user), headers=entete(formateur))

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["erreurs"][0]["erreur"] == "she don't"
    assert db.scalar(select(func.count()).select_from(SyntheseErreursApprenant)) == 1
    assert reponse.json()["date_generation"] >= premiere["date_generation"]


def test_sans_profil_la_synthese_est_vide_mais_sauvegardee(client, db: Session, formateur, apprenant) -> None:
    reponse = client.post(_url(apprenant.id_user), headers=entete(formateur))

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["erreurs"] == []
    relue = client.get(_url(apprenant.id_user), headers=entete(formateur))
    assert relue.status_code == 200 and relue.json()["erreurs"] == []


def test_get_sans_synthese_generee_404(client, db: Session, formateur, apprenant) -> None:
    _profil(db, apprenant, _cinq_erreurs())

    reponse = client.get(_url(apprenant.id_user), headers=entete(formateur))

    assert reponse.status_code == 404


@pytest.mark.parametrize("methode", ["get", "post"])
def test_apprenant_introuvable_404(client, db: Session, formateur, methode) -> None:
    reponse = getattr(client, methode)(_url(999999), headers=entete(formateur))

    assert reponse.status_code == 404


def test_cible_non_apprenant_404(client, db: Session, formateur) -> None:
    reponse = client.post(_url(formateur.id_user), headers=entete(formateur))

    assert reponse.status_code == 404


@pytest.mark.parametrize("methode", ["get", "post"])
def test_roles_autres_que_formateur_refuses(client, db: Session, formateur, apprenant, methode) -> None:
    admin = creer_utilisateur(db, Role.ADMINISTRATEUR, email="admin@exemple.com", prenom="A", nom="B")

    assert getattr(client, methode)(_url(apprenant.id_user), headers=entete(apprenant)).status_code == 403
    assert getattr(client, methode)(_url(apprenant.id_user), headers=entete(admin)).status_code == 403
    assert getattr(client, methode)(_url(apprenant.id_user)).status_code == 401
