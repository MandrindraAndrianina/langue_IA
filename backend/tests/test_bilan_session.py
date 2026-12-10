"""Tests du bilan de fin de session (US158), sur PostgreSQL de test et sans réseau.

Le service IA est remplacé par un faux qui rejoue une enveloppe ; le client HTTP réel vers le service IA est testé
plus bas avec ``httpx.MockTransport``.
"""

import json
from collections.abc import Iterator
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    BilanSession,
    Exercice,
    Langue,
    Niveau,
    Parcours,
    Role,
    TypeExercice,
)
from app.models import (
    TestDiagnostic as Diagnostic,
)
from app.schemas.ia import (
    ContexteApprenantIA,
    EntreeBilanIA,
    MessageHistoriqueIA,
    ReponseBilanIA,
    RequeteBilanIA,
)
from app.services import bilan_session
from app.services.ia import ErreurServiceIA, analyser_bilan_session
from tests.conftest import creer_utilisateur, entete

HISTORIQUE = [
    {"role": "assistant", "contenu": "Bonjour ! Parlez-moi de votre week-end."},
    {"role": "apprenant", "contenu": "Hier je suis allé au marché et j'ai acheter des pommes."},
]
ERREURS = [
    {
        "titre": "Accord du participe passé",
        "domaine": "conjugaison",
        "exemple": "j'ai acheter",
        "conseil": "Relisez les participes passés des verbes en -er.",
    },
    {
        "titre": "Préposition de lieu",
        "domaine": "grammaire",
        "exemple": "au marché",
        "conseil": "Distinguez « au », « à la » et « aux ».",
    },
]


def enveloppe(request_id: UUID, erreurs: list[dict[str, str]] | None = None) -> dict[str, object]:
    return {
        "request_id": str(request_id),
        "agent": "bilan",
        "version_agent": "1.0.0",
        "version_prompt": "bilan/session@1.0.0",
        "statut": "succes",
        "resultat": {"erreurs": ERREURS if erreurs is None else erreurs},
        "meta": {
            "duree_ms": 800,
            "fournisseur": "factice",
            "modele": "modele-test",
            "version_corpus": None,
            "empreinte_prompt": "sha256:" + "c" * 64,
        },
    }


class FauxServiceIA:
    """Remplace l'appel HTTP : garde les requêtes et rejoue une enveloppe ou une erreur."""

    def __init__(self) -> None:
        self.requetes: list[RequeteBilanIA] = []
        self.erreur: Exception | None = None
        self.erreurs: list[dict[str, str]] | None = None

    def __call__(self, requete: RequeteBilanIA) -> ReponseBilanIA:
        self.requetes.append(requete)
        if self.erreur is not None:
            raise self.erreur
        try:
            return ReponseBilanIA.model_validate(enveloppe(requete.request_id, self.erreurs))
        except ValidationError:
            raise ErreurServiceIA("reponse_invalide") from None


@pytest.fixture
def faux_ia(monkeypatch: pytest.MonkeyPatch) -> FauxServiceIA:
    faux = FauxServiceIA()
    monkeypatch.setattr(bilan_session, "analyser_bilan_session", faux)
    return faux


def creer_parcours(db: Session, apprenant, *, langue: str = "en") -> int:
    langue_ = db.scalar(select(Langue).where(Langue.code == langue))
    niveau = db.scalar(select(Niveau).where(Niveau.code == "B1"))
    assert langue_ is not None and niveau is not None
    test = Diagnostic(apprenant=apprenant.apprenant, langue=langue_, niveau=niveau)
    parcours = Parcours(test_diagnostic=test, langue=langue_, niveau_vise=niveau, lecon_atteinte=12)
    exercice = Exercice(
        type=TypeExercice.GRAMMAIRE,
        contenu=json.dumps({"format": "choix", "consigne": "Choisir.", "enonce": "___", "choix": ["a", "b"]}),
        difficulte=1,
        langue=langue_,
        niveau=niveau,
    )
    db.add_all([test, parcours, exercice])
    db.commit()
    return parcours.id_parcours


def url(id_parcours: int) -> str:
    return f"/api/v1/parcours/{id_parcours}/bilan"


def envoyer(client: TestClient, apprenant, id_parcours: int, **corps: object):
    return client.post(url(id_parcours), json={"historique": HISTORIQUE, **corps}, headers=entete(apprenant))


# Création et persistance


def test_cree_le_bilan_et_enregistre_les_erreurs(client, db, faux_ia) -> None:
    apprenant = creer_utilisateur(db)
    id_parcours = creer_parcours(db, apprenant)

    reponse = envoyer(client, apprenant, id_parcours)

    assert reponse.status_code == 201
    corps = reponse.json()
    assert corps["id_parcours"] == id_parcours
    assert corps["code_langue"] == "en"
    assert corps["niveau"] == "B1"
    assert corps["erreurs"] == ERREURS
    bilan = db.scalar(select(BilanSession))
    assert bilan is not None
    assert bilan.id_apprenant == apprenant.id_user
    assert bilan.erreurs == ERREURS
    (requete,) = faux_ia.requetes
    assert requete.contexte.code_langue == "en"
    assert [message.contenu for message in requete.entree.historique] == [m["contenu"] for m in HISTORIQUE]


def test_un_bilan_sans_erreur_est_accepte(client, db, faux_ia) -> None:
    apprenant = creer_utilisateur(db)
    id_parcours = creer_parcours(db, apprenant)
    faux_ia.erreurs = []

    reponse = envoyer(client, apprenant, id_parcours)

    assert reponse.status_code == 201
    assert reponse.json()["erreurs"] == []


def test_historique_vide_refuse(client, db, faux_ia) -> None:
    apprenant = creer_utilisateur(db)
    id_parcours = creer_parcours(db, apprenant)

    reponse = envoyer(client, apprenant, id_parcours, historique=[])

    assert reponse.status_code == 422
    assert faux_ia.requetes == []


def test_parcours_d_un_autre_apprenant_introuvable(client, db, faux_ia) -> None:
    proprietaire = creer_utilisateur(db)
    id_parcours = creer_parcours(db, proprietaire)
    autre = creer_utilisateur(db, email="autre@exemple.com")

    reponse = envoyer(client, autre, id_parcours)

    assert reponse.status_code == 404
    assert faux_ia.requetes == []


def test_un_formateur_ne_cree_pas_de_bilan(client, db, faux_ia) -> None:
    formateur = creer_utilisateur(db, Role.FORMATEUR, "formateur@exemple.com")

    reponse = client.post(url(1), json={"historique": HISTORIQUE}, headers=entete(formateur))

    assert reponse.status_code == 403


# Pannes et réponses hors contrat


@pytest.mark.parametrize(
    ("code", "statut"),
    [("timeout", 504), ("indisponible", 503), ("reponse_invalide", 502)],
)
def test_panne_ia_traduite_et_rien_enregistre(client, db, faux_ia, code: str, statut: int) -> None:
    apprenant = creer_utilisateur(db)
    id_parcours = creer_parcours(db, apprenant)
    faux_ia.erreur = ErreurServiceIA(code)

    reponse = envoyer(client, apprenant, id_parcours)

    assert reponse.status_code == statut
    assert db.scalar(select(BilanSession)) is None


def test_reponse_ia_avec_quatre_erreurs_refusee(client, db, faux_ia) -> None:
    apprenant = creer_utilisateur(db)
    id_parcours = creer_parcours(db, apprenant)
    faux_ia.erreurs = [*ERREURS, {**ERREURS[0], "titre": "Troisième"}, {**ERREURS[0], "titre": "Quatrième"}]

    reponse = envoyer(client, apprenant, id_parcours)

    assert reponse.status_code == 502
    assert db.scalar(select(BilanSession)) is None


# Lecture formateur


def _bilan(db: Session, id_apprenant: int, code_langue: str, titre: str = "Erreur") -> BilanSession:
    bilan = BilanSession(
        id_apprenant=id_apprenant,
        code_langue=code_langue,
        niveau="B1",
        erreurs=[{**ERREURS[0], "titre": titre}],
    )
    db.add(bilan)
    db.commit()
    return bilan


def test_formateur_ne_voit_que_les_bilans_de_ses_langues(client, db) -> None:
    formateur = creer_utilisateur(db, Role.FORMATEUR, "formateur@exemple.com")
    anglais = db.scalar(select(Langue).where(Langue.code == "en"))
    formateur.formateur.langues_enseignees = [anglais]
    db.commit()
    apprenant = creer_utilisateur(db)
    _bilan(db, apprenant.id_user, "en", "Erreur anglaise")
    _bilan(db, apprenant.id_user, "fr", "Erreur française")

    reponse = client.get("/api/v1/formateurs/bilans", headers=entete(formateur))

    assert reponse.status_code == 200
    corps = reponse.json()
    assert [b["erreurs"][0]["titre"] for b in corps] == ["Erreur anglaise"]
    assert corps[0]["prenom_apprenant"] == apprenant.prenom
    assert corps[0]["nom_apprenant"] == apprenant.nom


def test_un_apprenant_ne_lit_pas_les_bilans_formateur(client, db) -> None:
    apprenant = creer_utilisateur(db)

    reponse = client.get("/api/v1/formateurs/bilans", headers=entete(apprenant))

    assert reponse.status_code == 403


def test_formateur_sans_langue_ne_voit_aucun_bilan(client, db) -> None:
    formateur = creer_utilisateur(db, Role.FORMATEUR, "formateur@exemple.com")
    apprenant = creer_utilisateur(db)
    _bilan(db, apprenant.id_user, "en", "Erreur anglaise")

    reponse = client.get("/api/v1/formateurs/bilans", headers=entete(formateur))

    assert reponse.status_code == 200
    assert reponse.json() == []


# Client HTTP réel vers le service IA


@pytest.fixture
def service_ia(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("IA_SERVICE_URL", "http://ia.test")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def requete_ia() -> RequeteBilanIA:
    return RequeteBilanIA(
        request_id=UUID("3f1c9b7e-6a2d-4f0e-9c1a-2b7d5e8f4a10"),
        contexte=ContexteApprenantIA(code_langue="en", referentiel="CECRL", niveau_preliminaire="B1"),
        entree=EntreeBilanIA(historique=[MessageHistoriqueIA(**message) for message in HISTORIQUE]),
    )


def test_client_appelle_la_route_de_bilan(service_ia) -> None:
    appels: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        appels.append(request)
        return httpx.Response(200, json=enveloppe(requete_ia().request_id))

    reponse = analyser_bilan_session(requete_ia(), transport=httpx.MockTransport(handler))

    assert [erreur.titre for erreur in reponse.resultat.erreurs] == [erreur["titre"] for erreur in ERREURS]
    (appel,) = appels
    assert appel.url == "http://ia.test/bilan/session"
    corps = json.loads(appel.read())
    assert set(corps) == {"request_id", "contexte", "entree"}
    assert corps["entree"]["historique"] == HISTORIQUE


@pytest.mark.parametrize(
    "corps",
    [
        {"agent": "diagnostic"},
        {
            "resultat": {
                "erreurs": [*ERREURS, {**ERREURS[0], "titre": "Troisième"}, {**ERREURS[0], "titre": "Quatrième"}]
            }
        },
        {"resultat": {"erreurs": [{"titre": "Erreur incomplète"}]}},
        {"resultat": {"erreurs": [ERREURS[0], {**ERREURS[0], "exemple": "autre extrait"}]}},
    ],
    ids=["autre-agent", "quatre-erreurs", "erreur-incomplete", "titres-dupliques"],
)
def test_client_refuse_un_bilan_hors_contrat(service_ia, corps: dict[str, object]) -> None:
    contenu = {**enveloppe(requete_ia().request_id), **corps}

    with pytest.raises(ErreurServiceIA) as erreur:
        analyser_bilan_session(requete_ia(), transport=httpx.MockTransport(lambda _: httpx.Response(200, json=contenu)))

    assert erreur.value.code == "reponse_invalide"
