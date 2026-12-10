"""Contrat commun de la synthèse vocale (US163).

Le backend ne connaît que ce contrat : un adaptateur (désactivé en attendant l'US164, puis Google Cloud TTS) peut être
remplacé sans toucher au reste du service. Le service IA ne persiste rien : l'audio produit est renvoyé au backend, qui
décide de le mettre en cache ou non (D-TTS-5).
"""

from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import Field, field_validator

from app.schemas.base import ModeleStrict
from app.schemas.regles import CodeLangue
from app.tts.constantes import LANGUE_TTS_DEFAUT, LOCALES_TTS, LONGUEUR_TEXTE_TTS_MAX, LONGUEUR_VOIX_MAX


class RequeteSynthese(ModeleStrict):
    """Demande de synthèse validée avant tout appel fournisseur.

    ``langue`` reste le code interne du chat (``fr``, ``en``, ``zh``, ``it``, ``de``) ; la locale fournisseur est
    dérivée par ``locale``. ``voix`` vaut ``None`` par défaut : c'est le service IA qui choisit la voix de la langue,
    aucun nom de voix n'est inventé côté backend (décision du 05/12/2026).
    """

    texte: str = Field(min_length=1, max_length=LONGUEUR_TEXTE_TTS_MAX)
    langue: CodeLangue = LANGUE_TTS_DEFAUT
    voix: str | None = Field(default=None, min_length=1, max_length=LONGUEUR_VOIX_MAX)

    @field_validator("texte")
    @classmethod
    def texte_non_blanc(cls, valeur: str) -> str:
        """Un texte fait uniquement d'espaces ne déclenche pas un appel payant."""
        if not valeur.strip():
            raise ValueError("Le texte à synthétiser ne peut pas être vide.")
        return valeur

    @property
    def locale(self) -> str:
        """Locale attendue par le fournisseur, déduite de la langue du chat (``fr`` → ``fr-FR``)."""
        return LOCALES_TTS[self.langue]


@dataclass(frozen=True, slots=True)
class ResultatSynthese:
    """Audio complet produit par un fournisseur (D-TTS-4 : aucun streaming).

    ``audio`` contient les octets du fichier ; ``format_mime`` est fixé à ``audio/mpeg`` pour le MVP. Les métadonnées
    d'exécution (fournisseur, voix, durée) permettent de journaliser sans recopier le texte ni l'audio.
    """

    audio: bytes
    fournisseur: str
    langue: CodeLangue
    voix: str | None
    duree_ms: int
    format_mime: Literal["audio/mpeg"] = "audio/mpeg"

    def __post_init__(self) -> None:
        if not self.audio:
            raise ValueError("L'audio synthétisé ne peut pas être vide.")
        if self.duree_ms < 0:
            raise ValueError("La durée de synthèse ne peut pas être négative.")

    @property
    def taille_octets(self) -> int:
        """Taille de l'audio, utile au plafond de réponse du backend (T4)."""
        return len(self.audio)


class ClientTTS(Protocol):
    """Contrat structurel d'un adaptateur de synthèse vocale.

    Aucun héritage n'est imposé. ``actif`` vaut ``False`` pour l'adaptateur désactivé : le backend s'en sert pour
    exposer ``synthese_active`` sans tenter d'appel. ``fermer`` est idempotent.
    """

    nom: str
    actif: bool

    async def synthetiser(self, requete: RequeteSynthese) -> ResultatSynthese:
        """Produire l'audio complet d'une requête déjà validée.

        Lève ``ErreurTtsDesactive`` si la synthèse est désactivée, ``ErreurTtsRequete`` si le fournisseur refuse le
        texte, ``ErreurTtsTimeout`` en cas de délai dépassé et ``ErreurTts`` si le fournisseur est indisponible.
        """
        ...

    async def fermer(self) -> None:
        """Libérer les ressources réseau. Idempotent."""
        ...
