# US163 - Socle de la synthese vocale (`ClientTTS`)

| Element | Valeur |
| --- | --- |
| User Story | US163 (tache T2 du lot Sprint 6, partie 1) |
| Decisions | D-TTS-1 a D-TTS-5, validees le 04/12/2026, precisions du 05/12/2026 |
| Perimetre | `ia-service/app/tts/`, `app/core/config.py`, `app/core/codes_erreur.py`, `app/core/erreurs.py`, `app/main.py` |
| Exclus | Adaptateur Google Cloud TTS (US164), route backend (US165), frontend (US166), cache Redis (US169) |

## 1. Objectif et perimetre

### Objectif

Poser le contrat commun de la synthese vocale et livrer un adaptateur **desactive par defaut**, afin que les taches
suivantes (T3 a T8) s'ajoutent sans modifier le backend ni les agents.

### Perimetre

- Inclus : le protocole `ClientTTS`, les modeles `RequeteSynthese` et `ResultatSynthese`, la configuration `ConfigTTS`,
  les codes d'erreur `TTS_*`, la fabrique et le client desactive.
- Inclus : le branchement dans la duree de vie du service (construction au demarrage, fermeture a l'arret).
- Inclus : les variables `TTS_*` dans Compose, `.env.example` et la documentation.
- Exclus : tout appel reseau, toute cle reelle, toute route HTTP et toute modification du backend ou du frontend.

### Resultat attendu

- Le service demarre avec `TTS_FOURNISSEUR=desactive` (defaut), sans cle et sans acces reseau.
- Une demande de synthese echoue avec un code public stable (`TTS_DESACTIVE`), sans casser le chat.
- Une configuration TTS invalide empeche le demarrage, comme pour le client LLM.
- Aucun texte d'apprenant, aucune cle et aucun audio n'apparait dans un journal ou un message public.

## 2. Audit preliminaire

Le depot ne contenait aucun module TTS avant cette US : ni `app/tts/`, ni `ClientTTS`, ni variable `TTS_*`, ni
dependance fournisseur. Les points d'appui reutilises sont :

- `app/core/config.py` : `BaseSettings` gele, `SecretStr` pour les cles, `_detail_validation` pour des messages qui ne
  recopient jamais une valeur ;
- `app/core/codes_erreur.py` et `app/core/erreurs.py` : catalogue unique des codes publics, unicite verifiee par les
  tests existants ;
- `app/llm/base.py` et `app/llm/fabrique.py` : separation contrat / adaptateur / fabrique unique ;
- `app/schemas/regles.py` : codes langue `fr`, `en`, `zh`, `it`, `de`, deja utilises par le backend ;
- `app/main.py` : construction des ressources partagees dans `duree_vie`, fermeture a l'arret.

La lecture des langues impose une traduction : le chat manipule `zh`, alors que le fournisseur attend `cmn-CN`. Cette
traduction est centralisee dans `app/tts/constantes.py` ; le backend n'a jamais a connaitre le vocabulaire d'un
fournisseur.

## 3. Architecture

```text
backend (US165)
   -> service IA
        -> app.tts.fabrique.obtenir_client()
             -> ClientTTSDesactive   (TTS_FOURNISSEUR=desactive, defaut)
             -> Adaptateur Google    (US164, a venir)
        -> ClientTTS.synthetiser(RequeteSynthese) -> ResultatSynthese
```

| Module | Role |
| --- | --- |
| `app/tts/constantes.py` | Limite de 500 caracteres, longueur de voix, locales `fr-FR` / `en-US` / `de-DE` / `it-IT` / `cmn-CN` |
| `app/tts/base.py` | `ClientTTS`, `RequeteSynthese`, `ResultatSynthese` |
| `app/tts/desactive.py` | `ClientTTSDesactive`, inerte, leve `ErreurTtsDesactive` |
| `app/tts/fabrique.py` | `creer_client`, `obtenir_client` (cache), `reinitialiser_client` |

`app/tts/__init__.py` reste vide : les modules s'importent explicitement, ce qui evite un cycle entre
`app.core.config` et la fabrique.

## 4. Contrat

### `RequeteSynthese`

| Champ | Regle |
| --- | --- |
| `texte` | 1 a 500 caracteres, non blanc ; `extra="forbid"` herite de `ModeleStrict` |
| `langue` | `fr`, `en`, `zh`, `it`, `de` ; `fr` par defaut |
| `voix` | `None` par defaut, 1 a 64 caracteres si renseignee |

La propriete `locale` rend la locale fournisseur (`zh` -> `cmn-CN`). Aucun nom de voix n'est ecrit dans le code : la
voix reste `None` et sera derivee de la langue par l'adaptateur (decision du 05/12/2026).

### `ResultatSynthese`

`audio` (octets non vides), `format_mime` (`audio/mpeg`, D-TTS-4), `fournisseur`, `langue`, `voix`, `duree_ms` et
`taille_octets`. Ce sont les metadonnees que le backend pourra journaliser et renvoyer sans recopier le texte.

### `ClientTTS`

Deux attributs (`nom`, `actif`) et deux methodes (`synthetiser`, `fermer`). `actif` vaut `False` pour l'adaptateur
desactive : le backend pourra exposer `synthese_active` sans tenter d'appel.

## 5. Configuration

| Variable | Defaut | Regle |
| --- | --- | --- |
| `TTS_FOURNISSEUR` | `desactive` | seule valeur acceptee en US163 ; l'US164 ajoutera `google` |
| `TTS_CLE` | vide | `SecretStr`, jamais journalisee ; vide = absente |
| `TTS_TIMEOUT_MS` | `8000` | 100 a 60 000 ms, valeur provisoire a ajuster apres mesure |
| `TTS_LONGUEUR_MAX` | `500` | 1 a 500 ; une valeur superieure est refusee |
| `TTS_VOIX` | vide | voix fixe facultative ; vide = derivee de la langue |

Une configuration invalide est traduite en `ErreurConfiguration` sans citer la valeur refusee. `charger_config_tts`
suit exactement le modele de `charger_config` et `charger_config_memoire`.

## 6. Codes d'erreur

| Code | Origine | Rejouable | HTTP |
| --- | --- | --- | --- |
| `TTS_DESACTIVE` | `ErreurTtsDesactive` (adaptateur desactive) | non | 503 |
| `TTS_INDISPONIBLE` | `ErreurTts` (fournisseur injoignable) | oui | 503 |
| `TTS_TIMEOUT` | `ErreurTtsTimeout` | oui | 504 |
| `TTS_CONFIGURATION` | `ErreurTtsConfiguration` | non | 500 |
| `TTS_REQUETE_INVALIDE` | `ErreurTtsRequete` | non | 502 |
| `TTS_REPONSE_INVALIDE` | `ErreurReponseTts` | oui | 502 |

Les messages publics sont ajoutes au catalogue unique : `test_chaque_code_a_un_message_public` et
`test_chaque_code_a_un_statut_http` couvrent automatiquement les nouveaux codes.

## 7. Tests

`ia-service/tests/test_tts_socle.py`, sans Docker ni cle ni reseau :

- defauts de `ConfigTTS`, cle vide traitee comme absente, cle masquee dans `repr` et `str` ;
- refus de `TTS_LONGUEUR_MAX > 500` et d'un fournisseur inconnu, message sans la valeur fautive ;
- validation de `RequeteSynthese` : langue par defaut, locales derivees, texte vide/blanc, plus de 500 caracteres,
  langue hors referentiel, champ inconnu ;
- `ResultatSynthese` : metadonnees, audio vide refuse ;
- client desactive : `actif is False`, `ErreurTtsDesactive`, message sans le texte d'entree ;
- fabrique : client desactive, cache, reinitialisation ;
- catalogue : presence des codes `TTS_*`, caractere rejouable conforme.

`tests/conftest.py` supprime aussi les variables `TTS_*` de la machine pour rendre les tests deterministes.

## 8. Definition of Done

- [x] `ClientTTS`, `RequeteSynthese`, `ResultatSynthese`, `ConfigTTS` et adaptateur desactive livres.
- [x] `TTS_FOURNISSEUR=desactive` par defaut ; le service demarre sans cle ni reseau.
- [x] Validation d'entree stricte, texte limite a 500 caracteres, langue dans les cinq du MVP.
- [x] Codes et exceptions `TTS_*` ajoutes au catalogue unique, sans doublon.
- [x] Variables documentees dans Compose, `.env.example`, `README.md` et `docs/fonctionnalites/05-ia-service.md`.
- [x] Tests unitaires sans appel fournisseur.
- [x] Aucun secret ni texte d'apprenant journalise.

## 9. Limites et suite

- L'adaptateur Google Cloud TTS et le choix des voix sont l'US164 (T3) ; la verification des voix reste la tache
  humaine T7 / US168.
- La route `POST /api/v1/chatbot/messages/{id}/audio`, le masquage e-mail/telephone et `synthese_active` sont l'US165
  (T4), cote backend. Le present socle ne les anticipe pas.
- Le cache Redis (D-TTS-5) est l'US169 (T8), apres T4 a T6. La duree reste provisoire.
- `TTS_TIMEOUT_MS` est provisoire : la mesure de latence prevue par D-TTS-4 fixera la valeur cible.
