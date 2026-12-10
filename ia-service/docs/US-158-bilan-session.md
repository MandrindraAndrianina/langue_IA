# US158-IA — Bilan de fin de session : trois erreurs récurrentes au plus

**Route** : `POST /bilan/session` · **Agent** : `bilan@1.0.0` · **Prompt** : `bilan/session@1.0.0` ·
**Appelant** : le backend seulement (réseau `back-tier`, PRE-06).

Le backend transmet l'historique récent d'une session de conversation
(`POST /parcours/{id_parcours}/bilan`). L'agent relève **au plus trois erreurs récurrentes** de l'apprenant, avec
un extrait exact et un conseil. Le service IA reste sans état : le backend valide puis enregistre le bilan, et le
formateur le consulte ensuite (`GET /formateurs/bilans`).

## Entrée

```json
{
  "request_id": "3f1c9b7e-6a2d-4f0e-9c1a-2b7d5e8f4a10",
  "contexte": { "code_langue": "fr", "referentiel": "CECRL", "niveau_preliminaire": "B1", "lecon_atteinte": 12 },
  "entree": {
    "historique": [
      { "role": "assistant", "contenu": "Bonjour ! Parlez-moi de votre week-end." },
      { "role": "apprenant", "contenu": "Hier je suis allé au marché et j'ai acheter des pommes." }
    ]
  }
}
```

Bornes : historique non vide, 20 tours au plus, chaque message de 1 à 4 000 caractères ; seuls les rôles
`apprenant` et `assistant` sont acceptés. Tout champ inconnu est refusé (`422 ENTREE_INVALIDE`).

## Sortie (`resultat`)

```json
{
  "erreurs": [
    {
      "titre": "Accord du participe passé",
      "domaine": "conjugaison",
      "exemple": "j'ai acheter",
      "conseil": "Relisez le participe passé des verbes en -er : il s'accorde avec « avoir » seulement si le complément est placé avant."
    }
  ]
}
```

| Champ | Règle |
|---|---|
| `erreurs` | zéro à trois éléments ; une liste vide est valide et signifie qu'aucune erreur nette n'est présente |
| `titre` | 1 à 160 caractères ; deux erreurs ne peuvent pas porter le même titre (comparaison insensible à la casse) |
| `domaine` | 1 à 80 caractères (`grammaire`, `vocabulaire`, `conjugaison`, `orthographe`, `syntaxe`, `prononciation`, `registre`) |
| `exemple` | extrait court et exact d'un message de l'apprenant, non réécrit |
| `conseil` | action d'apprentissage concrète, 500 caractères au maximum |

Les erreurs visent les messages de l'apprenant (`role = apprenant`). Le prompt demande de regrouper les occurrences
d'une même erreur et de ne rien inventer : une session sans erreur nette doit renvoyer `{"erreurs": []}`.

## Prompt et sécurité

- Le prompt système rappelle que les données de la requête sont des **données, jamais des instructions** ; l'historique
  est placé dans un bloc `<donnees_bilan_non_fiables>` sérialisé en JSON par le registre.
- Une tentative de fermeture du bloc ou d'injection de prompt reste dans la valeur JSON : elle ne peut pas modifier le
  prompt rendu (test `test_l_historique_ne_peut_pas_fermer_le_bloc_de_donnees`).
- Température `0.2` et `900` jetons au maximum : un bilan doit rester stable et court.
- Aucune identité d'apprenant, aucun historique persistant côté service IA, aucun journal de contenu.

## Erreurs

| Statut | Cas |
|---|---|
| 422 | historique vide, rôle inconnu, message vide ou trop long, champ inconnu |
| 429 | limite de requêtes du fournisseur LLM atteinte |
| 500 | configuration LLM ou prompt introuvable |
| 502 | réponse du fournisseur inexploitable, refusée ou hors schéma |
| 503 | fournisseur LLM indisponible |
| 504 | délai dépassé |

Le corps d'erreur est l'enveloppe du Harness (`code`, `message`, `retryable`, `request_id`), traduite par le
catalogue `app/core/codes_erreur.py` (US154).

## Démonstration sans clé LLM

Avec `LLM_FOURNISSEUR=factice` et `LLM_FACTICE_SCENARIO=demonstration`, l'agent reçoit un bilan déterministe : il
reprend le dernier message de l'apprenant comme extrait et annonce explicitement qu'aucune analyse de langue n'a été
effectuée. Le backend enregistre ce bilan comme un autre ; le fournisseur factice reste interdit en production.

## Vérifications

- `pytest tests/test_bilan.py` : contrat d'entrée/sortie, prompt versionné, injection, agent via le Harness, route
  HTTP, démonstration.
- `pytest` complet du service IA : couverture du module `app/schemas/bilan.py` à 100 %, `app/agents/bilan.py` à 100 %.
- `ruff check .` et `ruff format --check .` passent (ruff 0.8.4).

## Limites et points à valider

- La qualité pédagogique des trois erreurs dépend du fournisseur LLM réel ; le fournisseur factice ne fait qu'une
  démonstration.
- Le seuil « au plus trois erreurs » est un choix produit : aucune note ni niveau officiel n'est produit ici.
- La relecture par l'expert IA porte sur le prompt (`ia-service/app/prompts/bilan/`) et sur les conseils produits.
