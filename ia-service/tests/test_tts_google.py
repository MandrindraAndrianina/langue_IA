"""Tests de l'adaptateur Google Cloud TTS (US164).

Aucun test ne contacte le fournisseur : le transport ``httpx.MockTransport`` remplace le réseau et aucune clé réelle
n'est utilisée. Les messages d'erreur sont vérifiés pour ne jamais recopier le texte ni la clé.
"""

import asyncio
import base64
import json
from collections.abc import Callable

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import ConfigTTS, charger_config_tts
from app.core.erreurs import (
    ErreurConfiguration,
    ErreurReponseTts,
    ErreurTts,
    ErreurTtsConfiguration,
    ErreurTtsRequete,
    ErreurTtsTimeout,
)
from app.tts import fabrique
from app.tts.base import RequeteSynthese, ResultatSynthese
from app.tts.google import URL_SYNTHESE, AdaptateurGoogleTTS

CLE_TEST = "cle-google-de-test-jamais-affichee"
AUDIO = b"ID3-audio-de-test"
MESSAGE = "Bonjour, comment allez-vous ?"


@pytest.fixture(autouse=True)
def client_tts_reinitialise() -> None:
    """Isole chaque test du cache global de la fabrique TTS."""
    fabrique.reinitialiser_client()
    yield
    fabrique.reinitialiser_client()


def config(**surcharges: object) -> ConfigTTS:
    base: dict[str, object] = {
        "environnement": "dev",
        "fournisseur": "google",
        "cle": CLE_TEST,
        "timeout_ms": 5_000,
        "longueur_max": 500,
        "voix": None,
    }
    base.update(surcharges)
    return ConfigTTS(**base)


def client_simule(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def reponse_audio(audio: bytes = AUDIO) -> httpx.Response:
    return httpx.Response(200, json={"audioContent": base64.b64encode(audio).decode()})


def synthese(configuration: ConfigTTS, requete: RequeteSynthese) -> tuple[ResultatSynthese, list[httpx.Request]]:
    """Exécuter une synthèse simulée et rendre le résultat et les requêtes capturées."""
    captures: list[httpx.Request] = []

    def handler(requete_http: httpx.Request) -> httpx.Response:
        captures.append(requete_http)
        return reponse_audio()

    async def scenario() -> ResultatSynthese:
        adaptateur = AdaptateurGoogleTTS(configuration, client=client_simule(handler))
        return await adaptateur.synthetiser(requete)

    return asyncio.run(scenario()), captures


def test_synthetiser_envoie_la_requete_attendue(env_propre: pytest.MonkeyPatch) -> None:
    resultat, captures = synthese(config(), RequeteSynthese(texte=MESSAGE, langue="fr"))

    assert len(captures) == 1
    requete = captures[0]
    assert requete.method == "POST"
    assert str(requete.url) == URL_SYNTHESE
    assert CLE_TEST not in str(requete.url)
    assert requete.headers["X-Goog-Api-Key"] == CLE_TEST
    assert json.loads(requete.content) == {
        "input": {"text": MESSAGE},
        "voice": {"languageCode": "fr-FR"},
        "audioConfig": {"audioEncoding": "MP3"},
    }

    assert resultat.audio == AUDIO
    assert resultat.format_mime == "audio/mpeg"
    assert resultat.fournisseur == "google"
    assert resultat.langue == "fr"
    assert resultat.voix is None
    assert resultat.taille_octets == len(AUDIO)
    assert resultat.duree_ms >= 0


def test_locale_mandarin_est_derivee(env_propre: pytest.MonkeyPatch) -> None:
    _, captures = synthese(config(), RequeteSynthese(texte="你好", langue="zh"))

    corps = json.loads(captures[0].content)
    assert corps["voice"]["languageCode"] == "cmn-CN"


@pytest.mark.parametrize(
    ("voix_requete", "voix_config", "attendue"),
    [
        (None, None, None),
        (None, "voix-de-configuration", "voix-de-configuration"),
        ("voix-de-la-requete", "voix-de-configuration", "voix-de-la-requete"),
    ],
)
def test_voix_requete_puis_configuration(
    env_propre: pytest.MonkeyPatch,
    voix_requete: str | None,
    voix_config: str | None,
    attendue: str | None,
) -> None:
    resultat, captures = synthese(
        config(voix=voix_config),
        RequeteSynthese(texte=MESSAGE, langue="en", voix=voix_requete),
    )

    corps = json.loads(captures[0].content)
    if attendue is None:
        assert "name" not in corps["voice"]
    else:
        assert corps["voice"]["name"] == attendue
    assert resultat.voix == attendue


@pytest.mark.parametrize(
    ("statut", "erreur"),
    [
        (400, ErreurTtsRequete),
        (401, ErreurTtsConfiguration),
        (403, ErreurTtsConfiguration),
        (404, ErreurTtsRequete),
        (422, ErreurTtsRequete),
        (429, ErreurTts),
        (500, ErreurTts),
        (503, ErreurTts),
    ],
)
def test_statut_http_traduit_en_erreur_typee(
    env_propre: pytest.MonkeyPatch,
    statut: int,
    erreur: type[Exception],
) -> None:
    def handler(requete: httpx.Request) -> httpx.Response:
        return httpx.Response(statut, json={"error": {"message": MESSAGE}})

    async def scenario() -> None:
        adaptateur = AdaptateurGoogleTTS(config(), client=client_simule(handler))
        await adaptateur.synthetiser(RequeteSynthese(texte=MESSAGE))

    with pytest.raises(erreur) as levee:
        asyncio.run(scenario())
    assert type(levee.value) is erreur
    message = str(levee.value)
    assert MESSAGE not in message
    assert CLE_TEST not in message


def test_timeout_traduit_en_erreur_rejouable(env_propre: pytest.MonkeyPatch) -> None:
    def handler(requete: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("délai dépassé", request=requete)

    async def scenario() -> None:
        adaptateur = AdaptateurGoogleTTS(config(), client=client_simule(handler))
        await adaptateur.synthetiser(RequeteSynthese(texte=MESSAGE))

    with pytest.raises(ErreurTtsTimeout):
        asyncio.run(scenario())


def test_erreur_transport_traduite_en_indisponible(env_propre: pytest.MonkeyPatch) -> None:
    def handler(requete: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connexion refusée", request=requete)

    async def scenario() -> None:
        adaptateur = AdaptateurGoogleTTS(config(), client=client_simule(handler))
        await adaptateur.synthetiser(RequeteSynthese(texte=MESSAGE))

    with pytest.raises(ErreurTts):
        asyncio.run(scenario())


@pytest.mark.parametrize(
    "reponse",
    [
        httpx.Response(200, content=b"pas du json"),
        httpx.Response(200, json=["pas", "un", "objet"]),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"audioContent": ""}),
        httpx.Response(200, json={"audioContent": 42}),
        httpx.Response(200, json={"audioContent": "!!!pas-du-base64!!!"}),
    ],
)
def test_reponse_inexploitable_refusee(env_propre: pytest.MonkeyPatch, reponse: httpx.Response) -> None:
    def handler(requete: httpx.Request) -> httpx.Response:
        return reponse

    async def scenario() -> None:
        adaptateur = AdaptateurGoogleTTS(config(), client=client_simule(handler))
        await adaptateur.synthetiser(RequeteSynthese(texte=MESSAGE))

    with pytest.raises(ErreurReponseTts):
        asyncio.run(scenario())


def test_fermer_est_idempotent_et_preserve_un_client_injecte(env_propre: pytest.MonkeyPatch) -> None:
    client = client_simule(lambda requete: reponse_audio())
    adaptateur = AdaptateurGoogleTTS(config(), client=client)

    asyncio.run(adaptateur.fermer())
    asyncio.run(adaptateur.fermer())

    assert client.is_closed is False
    asyncio.run(client.aclose())


def test_adaptateur_refuse_une_configuration_desactivee(env_propre: pytest.MonkeyPatch) -> None:
    with pytest.raises(ErreurTtsConfiguration):
        AdaptateurGoogleTTS(ConfigTTS(fournisseur="desactive"))


def test_config_google_exige_une_cle(env_propre: pytest.MonkeyPatch) -> None:
    env_propre.setenv("TTS_FOURNISSEUR", "google")
    env_propre.delenv("TTS_CLE", raising=False)

    with pytest.raises(ValidationError):
        ConfigTTS()

    with pytest.raises(ErreurConfiguration) as levee:
        charger_config_tts()
    message = str(levee.value)
    assert "Configuration TTS invalide" in message
    assert "cle" in message
    assert CLE_TEST not in message


def test_config_google_active_avec_cle(env_propre: pytest.MonkeyPatch) -> None:
    config_lue = ConfigTTS(fournisseur="google", cle=CLE_TEST)

    assert config_lue.active is True
    assert CLE_TEST not in repr(config_lue)


def test_fabrique_cree_l_adaptateur_google(env_propre: pytest.MonkeyPatch) -> None:
    adaptateur = fabrique.creer_client(config())

    assert isinstance(adaptateur, AdaptateurGoogleTTS)
    assert adaptateur.actif is True
    assert adaptateur.nom == "google"


def test_fabrique_met_en_cache_le_client_google(env_propre: pytest.MonkeyPatch) -> None:
    env_propre.setenv("TTS_FOURNISSEUR", "google")
    env_propre.setenv("TTS_CLE", CLE_TEST)

    premier = fabrique.obtenir_client()
    second = fabrique.obtenir_client()

    assert isinstance(premier, AdaptateurGoogleTTS)
    assert premier is second
