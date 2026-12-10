"""Adaptateur de synthèse vocale désactivé (US163).

C'est le comportement par défaut (``TTS_FOURNISSEUR=desactive``) : le service démarre sans clé ni réseau, le chat
continue en texte seul et aucun appel payant n'est possible. Une demande de synthèse échoue avec un code public
stable, que le backend traduit en fonctionnalité indisponible sans casser la conversation.
"""

from app.core.erreurs import ErreurTtsDesactive
from app.tts.base import RequeteSynthese, ResultatSynthese


class ClientTTSDesactive:
    """Client inerte : aucune ressource, aucun appel réseau, aucune donnée conservée."""

    nom = "desactive"
    actif = False

    async def synthetiser(self, requete: RequeteSynthese) -> ResultatSynthese:
        """Refuser proprement : la synthèse n'est pas configurée sur ce service."""
        raise ErreurTtsDesactive("TTS_FOURNISSEUR=desactive : aucune synthèse vocale n'est configurée sur ce service.")

    async def fermer(self) -> None:
        """Rien à libérer."""
        return None
