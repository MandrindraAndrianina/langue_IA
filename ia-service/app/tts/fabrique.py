"""Fabrique du client de synthèse vocale unique du processus (US163).

Comme pour le client LLM, la sélection se fait au démarrage : une configuration TTS invalide empêche le service de
démarrer plutôt que d'échouer à la première réponse du chat. L'US164 apporte l'adaptateur Google Cloud TTS sans
changer ce point d'entrée.
"""

import threading

from app.core.config import ConfigTTS, charger_config_tts
from app.core.erreurs import ErreurConfiguration
from app.tts.base import ClientTTS
from app.tts.desactive import ClientTTSDesactive
from app.tts.google import AdaptateurGoogleTTS

_verrou = threading.Lock()
_client: ClientTTS | None = None


def creer_client(config: ConfigTTS) -> ClientTTS:
    """Instancier l'adaptateur correspondant à la configuration, sans appel réseau."""
    if config.fournisseur == "desactive":
        return ClientTTSDesactive()
    if config.fournisseur == "google":
        return AdaptateurGoogleTTS(config)
    raise ErreurConfiguration(f"Fournisseur TTS inconnu : {config.fournisseur}.")


def obtenir_client() -> ClientTTS:
    """Retourner le client unique, construit à partir de l'environnement au premier appel."""
    global _client
    with _verrou:
        if _client is None:
            _client = creer_client(charger_config_tts())
        return _client


def reinitialiser_client() -> None:
    """Oublier le client courant (arrêt du service et isolation des tests)."""
    global _client
    with _verrou:
        _client = None
