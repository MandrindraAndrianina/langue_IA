"""Fixtures partagées des tests du service IA."""

import pytest

VARIABLES_LLM = (
    "ENVIRONNEMENT",
    "IA_SERVICE_TOKEN",
    "LLM_FOURNISSEUR",
    "LLM_FACTICE_SCENARIO",
    "LLM_MODELE",
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "GEMINI_MODEL",
    "GEMINI_API_KEY",
    "LLM_TEMPERATURE",
    "LLM_MAX_TOKENS",
    "LLM_TIMEOUT",
    "LLM_TIMEOUT_S",
    "LLM_MAX_RETRIES",
    "LLM_REPRISE_DELAI_S",
    "LLM_REPRISE_DELAI_MAX_S",
    "LLM_BUDGET_TOTAL_S",
    "REDIS_URL",
    "REDIS_TTL_S",
    "REDIS_TOURS_MAX",
    "TTS_FOURNISSEUR",
    "TTS_CLE",
    "TTS_TIMEOUT_MS",
    "TTS_LONGUEUR_MAX",
    "TTS_VOIX",
)


VARIABLES_RAG = (
    "RAG_CORPUS_ACTIF",
    "RAG_CORPUS_TYPE",
    "RAG_CORPUS_OFFICIEL_AUTORISE",
    "RAG_CORPUS_CHEMIN",
    "RAG_CORPUS_VERIFIER_EMPREINTE",
)


@pytest.fixture
def env_propre(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Supprime les variables LLM, Redis et RAG de la machine pour rendre les tests déterministes."""
    for nom in (*VARIABLES_LLM, *VARIABLES_RAG):
        monkeypatch.delenv(nom, raising=False)
    return monkeypatch
