"""Tests du socle de synthèse vocale (US163).

Aucun test ne contacte un fournisseur : l'adaptateur par défaut est inerte et les erreurs sont vérifiées sur leur code
public. Les tests de l'adaptateur Google arriveront avec l'US164.
"""

import asyncio

import pytest
from pydantic import SecretStr, ValidationError

from app.core.codes_erreur import MESSAGES_PUBLICS, CodeErreur, est_rejouable
from app.core.config import ConfigTTS, charger_config_tts
from app.core.erreurs import ErreurConfiguration, ErreurTtsDesactive
from app.tts import fabrique
from app.tts.base import RequeteSynthese, ResultatSynthese
from app.tts.constantes import LANGUE_TTS_DEFAUT, LOCALES_TTS, LONGUEUR_TEXTE_TTS_MAX
from app.tts.desactive import ClientTTSDesactive


@pytest.fixture(autouse=True)
def client_tts_reinitialise() -> None:
    """Isole chaque test du cache global de la fabrique TTS."""
    fabrique.reinitialiser_client()
    yield
    fabrique.reinitialiser_client()


def test_config_tts_defauts(env_propre: pytest.MonkeyPatch) -> None:
    config = ConfigTTS()
    assert config.fournisseur == "desactive"
    assert config.cle is None
    assert config.timeout_ms == 8_000
    assert config.longueur_max == LONGUEUR_TEXTE_TTS_MAX
    assert config.voix is None
    assert config.active is False


def test_config_tts_cle_vide_vaut_absente(env_propre: pytest.MonkeyPatch) -> None:
    env_propre.setenv("TTS_CLE", "   ")
    env_propre.setenv("TTS_VOIX", "")
    config = ConfigTTS()
    assert config.cle is None
    assert config.voix is None


def test_config_tts_cle_reste_secrete(env_propre: pytest.MonkeyPatch) -> None:
    env_propre.setenv("TTS_CLE", "cle-de-test-jamais-affichee")
    config = ConfigTTS()
    assert isinstance(config.cle, SecretStr)
    assert "cle-de-test-jamais-affichee" not in repr(config)
    assert "cle-de-test-jamais-affichee" not in str(config)


def test_config_tts_refuse_une_longueur_superieure_a_500(env_propre: pytest.MonkeyPatch) -> None:
    env_propre.setenv("TTS_LONGUEUR_MAX", str(LONGUEUR_TEXTE_TTS_MAX + 1))
    with pytest.raises(ValidationError):
        ConfigTTS()


def test_charger_config_tts_traduit_une_valeur_inconnue(env_propre: pytest.MonkeyPatch) -> None:
    env_propre.setenv("TTS_FOURNISSEUR", "fournisseur-inconnu")
    with pytest.raises(ErreurConfiguration) as erreur:
        charger_config_tts()
    message = str(erreur.value)
    assert "Configuration TTS invalide" in message
    assert "fournisseur-inconnu" not in message


def test_requete_synthese_valide_par_defaut() -> None:
    requete = RequeteSynthese(texte="Bonjour, comment allez-vous ?")
    assert requete.langue == LANGUE_TTS_DEFAUT
    assert requete.voix is None
    assert requete.locale == LOCALES_TTS[LANGUE_TTS_DEFAUT]


def test_requete_synthese_derive_la_locale_de_la_langue() -> None:
    for langue, locale in LOCALES_TTS.items():
        assert RequeteSynthese(texte="Texte", langue=langue).locale == locale


def test_requete_synthese_refuse_plus_de_500_caracteres() -> None:
    with pytest.raises(ValidationError):
        RequeteSynthese(texte="a" * (LONGUEUR_TEXTE_TTS_MAX + 1))


def test_requete_synthese_refuse_un_texte_vide_ou_blanc() -> None:
    with pytest.raises(ValidationError):
        RequeteSynthese(texte="")
    with pytest.raises(ValidationError):
        RequeteSynthese(texte="   ")


def test_requete_synthese_refuse_une_langue_hors_referentiel() -> None:
    with pytest.raises(ValidationError):
        RequeteSynthese(texte="Hola", langue="es")


def test_requete_synthese_refuse_un_champ_inconnu() -> None:
    with pytest.raises(ValidationError):
        RequeteSynthese(texte="Bonjour", ssml=True)


def test_resultat_synthese_expose_les_metadonnees() -> None:
    resultat = ResultatSynthese(
        audio=b"audio-mp3",
        fournisseur="desactive",
        langue="fr",
        voix=None,
        duree_ms=42,
    )
    assert resultat.format_mime == "audio/mpeg"
    assert resultat.taille_octets == len(b"audio-mp3")


def test_resultat_synthese_refuse_un_audio_vide() -> None:
    with pytest.raises(ValueError):
        ResultatSynthese(audio=b"", fournisseur="desactive", langue="fr", voix=None, duree_ms=0)


def test_client_desactive_est_inactif() -> None:
    client = ClientTTSDesactive()
    assert client.nom == "desactive"
    assert client.actif is False


def test_client_desactive_refuse_la_synthese() -> None:
    client = ClientTTSDesactive()
    with pytest.raises(ErreurTtsDesactive) as erreur:
        asyncio.run(client.synthetiser(RequeteSynthese(texte="Bonjour")))
    assert erreur.value.code == CodeErreur.TTS_DESACTIVE
    assert erreur.value.rejouable is False
    assert "Bonjour" not in str(erreur.value)


def test_erreurs_tts_cataloguees() -> None:
    codes_tts = {code for code in CodeErreur if code.value.startswith("TTS_")}
    assert codes_tts
    assert codes_tts <= set(MESSAGES_PUBLICS)
    assert est_rejouable(CodeErreur.TTS_TIMEOUT)
    assert est_rejouable(CodeErreur.TTS_INDISPONIBLE)
    assert not est_rejouable(CodeErreur.TTS_DESACTIVE)
    assert not est_rejouable(CodeErreur.TTS_REQUETE_INVALIDE)


def test_fabrique_cree_le_client_desactive(env_propre: pytest.MonkeyPatch) -> None:
    client = fabrique.creer_client(ConfigTTS())
    assert isinstance(client, ClientTTSDesactive)


def test_fabrique_met_le_client_en_cache(env_propre: pytest.MonkeyPatch) -> None:
    premier = fabrique.obtenir_client()
    second = fabrique.obtenir_client()
    assert premier is second
    fabrique.reinitialiser_client()
    assert fabrique.obtenir_client() is not premier


def test_le_service_demarre_avec_la_synthese_desactivee(env_propre: pytest.MonkeyPatch) -> None:
    """Le branchement dans la durée de vie du service n'ajoute ni clé ni réseau au démarrage."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        assert isinstance(app.state.client_tts, ClientTTSDesactive)
        assert app.state.client_tts.actif is False
        assert client.get("/health").status_code == 200
