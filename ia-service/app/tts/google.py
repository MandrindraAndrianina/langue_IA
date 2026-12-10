"""Adaptateur Google Cloud TTS (US164).

Implémente ``ClientTTS`` derrière l'API REST ``text:synthesize`` : aucun SDK propriétaire, seulement ``httpx``. La clé
est lue depuis ``ConfigTTS.cle`` (``SecretStr``) et transmise par l'en-tête ``X-Goog-Api-Key`` : elle n'apparaît jamais
dans l'URL, un journal ou un message d'erreur. Le texte de l'agent est envoyé au fournisseur, jamais conservé ni
journalisé par le service IA ; le backend décide du cache (D-TTS-5, US169).

D-TTS-4 : l'audio complet est demandé en MP3, sans streaming. Une seule tentative est faite : les erreurs rejouables
sont signalées par leur code, la reprise éventuelle appartient à l'appelant.
"""

import base64
import binascii
import time

import httpx

from app.core.config import ConfigTTS
from app.core.erreurs import (
    ErreurReponseTts,
    ErreurTts,
    ErreurTtsConfiguration,
    ErreurTtsRequete,
    ErreurTtsTimeout,
)
from app.tts.base import RequeteSynthese, ResultatSynthese

URL_SYNTHESE = "https://texttospeech.googleapis.com/v1/text:synthesize"
STATUTS_AUTHENTIFICATION = frozenset({401, 403})

MESSAGE_TIMEOUT = "Le fournisseur de synthèse vocale n'a pas répondu dans le délai imparti."
MESSAGE_INDISPONIBLE = "Le fournisseur de synthèse vocale est injoignable."
MESSAGE_REPONSE_INVALIDE = "Le fournisseur de synthèse vocale a renvoyé une réponse inexploitable."
MESSAGE_REQUETE = "Le fournisseur de synthèse vocale a refusé la requête."
MESSAGE_AUTHENTIFICATION = "Le fournisseur de synthèse vocale a refusé l'authentification."


class AdaptateurGoogleTTS:
    """Client HTTP de Google Cloud TTS, actif dès que ``TTS_FOURNISSEUR=google`` et une clé sont fournis."""

    nom = "google"
    actif = True

    def __init__(self, config: ConfigTTS, *, client: httpx.AsyncClient | None = None) -> None:
        if config.fournisseur != "google":
            raise ErreurTtsConfiguration("L'adaptateur Google TTS exige TTS_FOURNISSEUR=google.")
        if config.cle is None:
            raise ErreurTtsConfiguration("L'adaptateur Google TTS exige TTS_CLE.")
        self._config = config
        self._cle = config.cle
        self._delai_s = config.timeout_ms / 1_000
        self._client = client if client is not None else httpx.AsyncClient(timeout=self._delai_s)
        self._client_externe = client is not None

    async def synthetiser(self, requete: RequeteSynthese) -> ResultatSynthese:
        """Produire l'audio complet d'un texte déjà validé, avec un seul appel fournisseur."""
        debut = time.monotonic()
        reponse = await self._poster(self._corps(requete))
        audio = self._extraire_audio(reponse)
        return ResultatSynthese(
            audio=audio,
            fournisseur=self.nom,
            langue=requete.langue,
            voix=self._voix(requete),
            duree_ms=int((time.monotonic() - debut) * 1_000),
        )

    async def fermer(self) -> None:
        """Fermer le client HTTP interne ; un client injecté reste sous la responsabilité de l'appelant."""
        if not self._client_externe:
            await self._client.aclose()

    def _voix(self, requete: RequeteSynthese) -> str | None:
        """Voix demandée par l'appelant, sinon voix fixe de la configuration, sinon choix par défaut de Google.

        Aucun nom de voix n'est inventé dans le code : sans voix explicite, ``voice.name`` est omis et Google choisit
        la voix standard de la locale. La validation d'écoute des voix reste la tâche T7 (US168).
        """
        return requete.voix if requete.voix is not None else self._config.voix

    def _corps(self, requete: RequeteSynthese) -> dict[str, object]:
        """Construire le corps REST attendu par ``text:synthesize`` (MP3, D-TTS-4)."""
        voix: dict[str, str] = {"languageCode": requete.locale}
        nom_voix = self._voix(requete)
        if nom_voix is not None:
            voix["name"] = nom_voix
        return {
            "input": {"text": requete.texte},
            "voice": voix,
            "audioConfig": {"audioEncoding": "MP3"},
        }

    async def _poster(self, corps: dict[str, object]) -> httpx.Response:
        """Envoyer une tentative unique et traduire le transport en erreurs typées."""
        try:
            reponse = await self._client.post(
                URL_SYNTHESE,
                json=corps,
                headers={"X-Goog-Api-Key": self._cle.get_secret_value()},
                timeout=self._delai_s,
            )
        except httpx.TimeoutException as exc:
            raise ErreurTtsTimeout(MESSAGE_TIMEOUT) from exc
        except httpx.TransportError as exc:
            raise ErreurTts(MESSAGE_INDISPONIBLE) from exc
        except httpx.HTTPError as exc:
            raise ErreurTts(MESSAGE_INDISPONIBLE) from exc

        self._verifier_statut(reponse)
        return reponse

    @staticmethod
    def _verifier_statut(reponse: httpx.Response) -> None:
        """Traduire un statut HTTP sans recopier le corps de la réponse ni la requête."""
        statut = reponse.status_code
        if 200 <= statut < 300:
            return
        if statut in STATUTS_AUTHENTIFICATION:
            raise ErreurTtsConfiguration(f"{MESSAGE_AUTHENTIFICATION} (HTTP {statut}).")
        if statut == 429:
            raise ErreurTts(f"{MESSAGE_INDISPONIBLE} (HTTP {statut}).")
        if 300 <= statut < 400:
            raise ErreurTtsRequete(f"{MESSAGE_REQUETE} (redirection HTTP {statut}).")
        if statut < 500:
            raise ErreurTtsRequete(f"{MESSAGE_REQUETE} (HTTP {statut}).")
        raise ErreurTts(f"{MESSAGE_INDISPONIBLE} (HTTP {statut}).")

    @staticmethod
    def _extraire_audio(reponse: httpx.Response) -> bytes:
        """Lire ``audioContent`` en base64 et refuser toute réponse inexploitable."""
        try:
            donnees = reponse.json()
        except ValueError as exc:
            raise ErreurReponseTts(MESSAGE_REPONSE_INVALIDE) from exc
        if not isinstance(donnees, dict):
            raise ErreurReponseTts(MESSAGE_REPONSE_INVALIDE)
        contenu = donnees.get("audioContent")
        if not isinstance(contenu, str) or not contenu:
            raise ErreurReponseTts(MESSAGE_REPONSE_INVALIDE)
        try:
            audio = base64.b64decode(contenu, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ErreurReponseTts(MESSAGE_REPONSE_INVALIDE) from exc
        if not audio:
            raise ErreurReponseTts(MESSAGE_REPONSE_INVALIDE)
        return audio
