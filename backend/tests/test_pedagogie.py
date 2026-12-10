"""Langues et niveaux : /langues, /niveaux, l'association LangueNiveau et les certifications des langues."""

from sqlalchemy import func, select

from app.models import Certification, Langue
from tests.conftest import creer_utilisateur, entete
from tests.fabriques_ateliers import creer_formateur


def ids_niveaux(client, en_tete, *codes):
    niveaux = {n["code"]: n["id_niveau"] for n in client.get("/api/v1/niveaux", headers=en_tete).json()}
    return [niveaux[c] for c in codes]


class TestNiveaux:
    def test_liste_du_referentiel_reservee_aux_administrateurs(self, client, db, admin_entete):
        codes = [n["code"] for n in client.get("/api/v1/niveaux", headers=admin_entete).json()]
        assert {"A1", "C2", "HSK 1", "HSK 6"} <= set(codes)
        assert client.get("/api/v1/niveaux", headers=entete(creer_utilisateur(db))).status_code == 403

    def test_cree_modifie_et_refuse_un_code_deja_pris(self, client, admin_entete):
        cree = client.post("/api/v1/niveaux", headers=admin_entete, json={"code": " hsk   7 ", "libelle": "Expert"})
        assert cree.status_code == 201
        assert cree.json()["code"] == "HSK 7"

        doublon = client.post("/api/v1/niveaux", headers=admin_entete, json={"code": "A1", "libelle": "Autre"})
        assert doublon.status_code == 409

        id_niveau = cree.json()["id_niveau"]
        modifie = client.patch(
            f"/api/v1/niveaux/{id_niveau}", headers=admin_entete, json={"code": "HSK 7", "libelle": "Maîtrise+"}
        )
        assert modifie.json()["libelle"] == "Maîtrise+"
        assert (
            client.patch("/api/v1/niveaux/9999", headers=admin_entete, json={"code": "X", "libelle": "Y"}).status_code
            == 404
        )

    def test_supprimer_un_niveau_le_retire_des_langues(self, client, admin_entete):
        (id_a1,) = ids_niveaux(client, admin_entete, "A1")
        assert client.delete(f"/api/v1/niveaux/{id_a1}", headers=admin_entete).status_code == 204
        francais = client.get("/api/v1/langues", headers=admin_entete, params={"search": "fr"}).json()["items"][0]
        assert "A1" not in [n["code"] for n in francais["niveaux"]]


class TestLangues:
    def test_liste_paginee_avec_les_niveaux_de_chaque_langue(self, client, admin_entete):
        corps = client.get("/api/v1/langues", headers=admin_entete).json()
        assert corps["total"] == 5
        mandarin = next(langue for langue in corps["items"] if langue["code"] == "zh")
        assert {n["code"] for n in mandarin["niveaux"]} == {f"HSK {i}" for i in range(1, 7)}

    def test_recherche_sans_accents(self, client, admin_entete):
        corps = client.get("/api/v1/langues", headers=admin_entete, params={"search": "FRANCAIS"}).json()
        assert [langue["libelle"] for langue in corps["items"]] == ["Français"]

    def test_cree_une_langue_avec_ses_niveaux(self, client, admin_entete):
        ids = ids_niveaux(client, admin_entete, "A1", "A2")
        reponse = client.post(
            "/api/v1/langues",
            headers=admin_entete,
            json={
                "libelle": "Swahili",
                "code": "SW",
                "id_niveaux": ids,
                "certifications": [" Kiswahili  Test ", "KPT"],
            },
        )
        assert reponse.status_code == 201, reponse.text
        assert reponse.json()["code"] == "sw"
        assert sorted(n["code"] for n in reponse.json()["niveaux"]) == ["A1", "A2"]
        # Espaces normalisés, triées par libellé
        assert [c["libelle"] for c in reponse.json()["certifications"]] == ["KPT", "Kiswahili Test"]

    def test_erreurs_de_creation(self, client, admin_entete):
        ids = ids_niveaux(client, admin_entete, "A1")
        base = {"libelle": "Swahili", "code": "sw", "id_niveaux": ids, "certifications": ["KPT"]}
        assert client.post("/api/v1/langues", headers=admin_entete, json={**base, "code": "fr"}).status_code == 409
        assert client.post("/api/v1/langues", headers=admin_entete, json={**base, "id_niveaux": []}).status_code == 422
        assert (
            client.post("/api/v1/langues", headers=admin_entete, json={**base, "id_niveaux": [9999]}).status_code == 422
        )
        assert client.post("/api/v1/langues", headers=admin_entete, json={**base, "code": "s"}).status_code == 422
        # Certifications : au moins une, libellé non vide, 100 caractères au plus
        sans = {cle: valeur for cle, valeur in base.items() if cle != "certifications"}
        assert client.post("/api/v1/langues", headers=admin_entete, json=sans).status_code == 422
        for certifications, message in [
            ([], "au moins une certification"),
            (["  "], "est requis"),
            (["x" * 101], "100 caractères"),
        ]:
            reponse = client.post(
                "/api/v1/langues", headers=admin_entete, json={**base, "certifications": certifications}
            )
            assert reponse.status_code == 422, certifications
            assert message in reponse.json()["detail"][0]["msg"]

    def test_id_niveaux_remplace_toute_la_liste(self, client, db, admin_entete):
        allemand = db.scalar(select(Langue).where(Langue.code == "de"))
        ids = ids_niveaux(client, admin_entete, "B1", "C1")
        reponse = client.patch(f"/api/v1/langues/{allemand.id_langue}", headers=admin_entete, json={"id_niveaux": ids})
        assert sorted(n["code"] for n in reponse.json()["niveaux"]) == ["B1", "C1"]
        assert reponse.json()["libelle"] == "Allemand"

    def test_supprime_une_langue_inutilisee_et_refuse_une_langue_suivie(self, client, db, admin_entete):
        langues = {langue.code: langue.id_langue for langue in db.scalars(select(Langue))}
        assert client.delete(f"/api/v1/langues/{langues['it']}", headers=admin_entete).status_code == 204
        # Ses certifications sont supprimées avec elle
        restantes = select(func.count()).select_from(Certification).where(Certification.id_langue == langues["it"])
        assert db.scalar(restantes) == 0

        inscription = {
            "prenom": "Rova", "nom": "RAKOTO", "email": "rova@exemple.com", "mot_de_passe": "Langue2026",
            "date_naissance": "2000-05-01", "langues": ["de"], "id_formule": 1,
        }  # fmt: skip
        assert client.post("/api/v1/auth/register", json=inscription).status_code == 201
        assert client.delete(f"/api/v1/langues/{langues['de']}", headers=admin_entete).status_code == 409
        assert client.delete("/api/v1/langues/9999", headers=admin_entete).status_code == 404

    def test_refuse_de_supprimer_la_langue_d_un_formateur(self, client, db, admin_entete):
        creer_formateur(db, code_langue="it")
        italien = db.scalar(select(Langue).where(Langue.code == "it"))
        assert client.delete(f"/api/v1/langues/{italien.id_langue}", headers=admin_entete).status_code == 409


class TestCertifications:
    """Langue 1 — 0..* Certification : renvoyées par /langues, remplacées par PATCH."""

    def test_le_referentiel_associe_ses_certifications_a_chaque_langue(self, client, admin_entete):
        corps = client.get("/api/v1/langues", headers=admin_entete).json()
        certifications = {lg["code"]: [c["libelle"] for c in lg["certifications"]] for lg in corps["items"]}
        assert certifications["fr"] == ["DALF", "DELF", "TCF"]
        assert certifications["zh"] == ["HSK"]
        assert all(certifications.values())

    def test_patch_remplace_la_liste_et_garde_les_identifiants_existants(self, client, db, admin_entete):
        francais = db.scalar(select(Langue).where(Langue.code == "fr"))
        ids = {c["libelle"]: c["id_certification"] for c in _langue(client, admin_entete, "fr")["certifications"]}

        reponse = client.patch(
            f"/api/v1/langues/{francais.id_langue}",
            headers=admin_entete,
            json={"certifications": ["delf", "DELF Pro", "Delf"]},
        )
        assert reponse.status_code == 200, reponse.text
        apres = reponse.json()["certifications"]
        # « delf » retrouve « DELF » (casse ignorée) : même ligne, libellé conservé ; doublon fusionné
        assert apres == [
            {"id_certification": ids["DELF"], "libelle": "DELF"},
            {"id_certification": apres[1]["id_certification"], "libelle": "DELF Pro"},
        ]
        assert apres[1]["id_certification"] not in ids.values()
        # DALF et TCF ont été supprimées
        assert (
            db.scalar(
                select(func.count()).select_from(Certification).where(Certification.id_langue == francais.id_langue)
            )
            == 2
        )

    def test_patch_sans_certifications_les_conserve(self, client, db, admin_entete):
        allemand = db.scalar(select(Langue).where(Langue.code == "de"))
        reponse = client.patch(
            f"/api/v1/langues/{allemand.id_langue}", headers=admin_entete, json={"libelle": "Deutsch"}
        )
        assert [c["libelle"] for c in reponse.json()["certifications"]] == ["Goethe-Zertifikat", "TestDaF"]

    def test_patch_refuse_une_liste_vide(self, client, db, admin_entete):
        allemand = db.scalar(select(Langue).where(Langue.code == "de"))
        reponse = client.patch(
            f"/api/v1/langues/{allemand.id_langue}", headers=admin_entete, json={"certifications": []}
        )
        assert reponse.status_code == 422


def _langue(client, en_tete, code):
    corps = client.get("/api/v1/langues", headers=en_tete, params={"search": code}).json()
    return next(langue for langue in corps["items"] if langue["code"] == code)
