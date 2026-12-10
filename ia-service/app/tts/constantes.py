"""Constantes partagées de la synthèse vocale (US163).

Elles sont isolées dans un module sans import interne pour que ``app.core.config`` et ``app.tts.base`` puissent les
lire sans dépendre l'un de l'autre.
"""

# D-TTS-3 : aucune lecture ni bouton au-delà de 500 caractères. La limite est aussi portée par le schéma de requête,
# donc une valeur de configuration ne peut pas l'élargir.
LONGUEUR_TEXTE_TTS_MAX = 500

# Longueur d'un nom de voix fournisseur ; aucune voix réelle n'est écrite dans le code (D-TTS-3).
LONGUEUR_VOIX_MAX = 64

# Langue utilisée quand la requête n'en précise pas : le chat est francophone par défaut.
LANGUE_TTS_DEFAUT = "fr"

# Locales du fournisseur, déduites du code langue interne (``app/schemas/regles.py``) : l'apprenant ne saisit jamais
# de locale, et le backend n'a pas à connaître le vocabulaire d'un fournisseur.
LOCALES_TTS: dict[str, str] = {
    "fr": "fr-FR",
    "en": "en-US",
    "de": "de-DE",
    "it": "it-IT",
    "zh": "cmn-CN",
}
