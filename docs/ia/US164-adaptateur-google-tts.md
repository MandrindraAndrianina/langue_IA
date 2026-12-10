# US164 - Adaptateur Google Cloud TTS

| Element | Valeur |
| --- | --- |
| User Story | US164 (tache T3 du lot Sprint 6, partie 1) |
| Decisions | D-TTS-1, D-TTS-3 et D-TTS-4, validees le 04/12/2026 |
| Perimetre | `ia-service/app/tts/google.py`, `app/core/config.py`, `app/tts/fabrique.py`, tests et documentation |
| Exclus | Route backend (US165), masquage e-mail/telephone (US165), frontend (US166), cache Redis (US169) |

## 1. Objectif et perimetre

### Objectif

Rendre la synthese vocale reellement utilisable : derriere le contrat `ClientTTS` livre par l'US163, fournir un
adaptateur **Google Cloud TTS** selectionne par `TTS_FOURNISSEUR=google`, sans modifier le backend ni le frontend.

Le defaut reste `desactive` : sans configuration explicite, le service demarre sans cle et sans acces reseau.

### Perimetre

- Inclus : l'adaptateur `AdaptateurGoogleTTS`, l'appel REST `text:synthesize`, le decodage de l'audio MP3.
- Inclus : l'extension de `FournisseurTTS` (`desactive`, `google`) et le refus au demarrage d'un fournisseur reel
  sans cle.
- Inclus : le branchement de la fabrique et les tests sans reseau ni cle reelle.
- Exclus : toute route HTTP, tout masquage cote backend, toute lecture automatique cote frontend et tout cache.

### Resultat attendu

- `TTS_FOURNISSEUR=google` avec `TTS_CLE` : `synthetiser()` renvoie un audio MP3 complet et ses metadonnees.
- `TTS_FOURNISSEUR=google` sans cle : le service refuse de demarrer (`ErreurConfiguration`), sans citer de secret.
- `TTS_FOURNISSEUR=desactive` (defaut) : comportement de l'US163 inchange.
- Aucun texte d'apprenant, aucune cle et aucun audio n'apparait dans un journal ou un message public.

## 2. Architecture

```text
backend (US165, a venir)
   -> service IA
        -> app.tts.fabrique.obtenir_client()
             -> ClientTTSDesactive   (TTS_FOURNISSEUR=desactive, defaut)
             -> AdaptateurGoogleTTS  (TTS_FOURNISSEUR=google, US164)
        -> ClientTTS.synthetiser(RequeteSynthese) -> ResultatSynthese
```

| Module | Role |
| --- | --- |
| `app/tts/google.py` | `AdaptateurGoogleTTS` : HTTP REST, decodage base64, traduction des erreurs |
| `app/core/config.py` | `FournisseurTTS` etendu, cle obligatoire pour un fournisseur reel |
| `app/tts/fabrique.py` | branche `google` de `creer_client`, cache inchange |
| `app/tts/base.py` | contrat inchange (`RequeteSynthese`, `ResultatSynthese`, `ClientTTS`) |

`app/tts/__init__.py` reste vide : les modules continuent de s'importer explicitement.

## 3. Requete fournisseur

`POST https://texttospeech.googleapis.com/v1/text:synthesize`

| Element | Valeur |
| --- | --- |
| Authentification | en-tete `X-Goog-Api-Key`, jamais la cle dans l'URL |
| `input.text` | texte de l'agent, deja valide (1 a 500 caracteres) |
| `voice.languageCode` | locale derivee du code langue (`fr` -> `fr-FR`, `zh` -> `cmn-CN`) |
| `voice.name` | voix explicite si fournie ; omis sinon (Google choisit la voix de la locale) |
| `audioConfig.audioEncoding` | `MP3` (D-TTS-4 : audio complet, pas de streaming) |

La reponse contient `audioContent` encode en base64 : il est decode en octets puis valide (non vide). Le
`ResultatSynthese` expose `audio`, `format_mime` (`audio/mpeg`), `fournisseur`, `langue`, `voix`, `duree_ms` (latence
mesuree de l'appel) et `taille_octets`. Le texte n'est jamais recopie dans les metadonnees.

## 4. Voix et langues

La voix suit l'ordre de priorite suivant :

1. `RequeteSynthese.voix` (demande explicite de l'appelant) ;
2. `TTS_VOIX` (voix fixe de la configuration) ;
3. aucune voix envoyee : Google choisit la voix standard de la locale.

Aucun nom de voix n'est invente dans le code. Le choix et la validation a l'ecoute des voix restent la tache T7
(US168) ; D-TTS-2 prevoit qu'une langue dont la qualite n'est pas validee sera retiree du MVP, sans changer cet
adaptateur.

## 5. Configuration

| Variable | Defaut | Regle |
| --- | --- | --- |
| `TTS_FOURNISSEUR` | `desactive` | `desactive` ou `google` |
| `TTS_CLE` | vide | obligatoire avec `google` ; `SecretStr`, jamais journalisee |
| `TTS_TIMEOUT_MS` | `8000` | 100 a 60 000 ms, applique a l'appel HTTP (valeur provisoire) |
| `TTS_LONGUEUR_MAX` | `500` | 1 a 500 ; une valeur superieure est refusee |
| `TTS_VOIX` | vide | voix fixe facultative ; vide = choix par defaut du fournisseur |

Une configuration invalide empeche le demarrage : la cle manquante est signalee par le nom du champ, jamais par une
valeur. `charger_config_tts` conserve son message public stable, sans secret.

## 6. Codes d'erreur

| Cas | Exception | Code | Rejouable |
| --- | --- | --- | --- |
| 400, 404, 422 ou redirection inattendue | `ErreurTtsRequete` | `TTS_REQUETE_INVALIDE` | non |
| 401 / 403 (cle refusee) | `ErreurTtsConfiguration` | `TTS_CONFIGURATION` | non |
| 429, 5xx, erreur de transport | `ErreurTts` | `TTS_INDISPONIBLE` | oui |
| Delai HTTP depasse | `ErreurTtsTimeout` | `TTS_TIMEOUT` | oui |
| JSON invalide, `audioContent` absent, base64 invalide ou audio vide | `ErreurReponseTts` | `TTS_REPONSE_INVALIDE` | oui |

Les messages internes citent au plus le statut HTTP : ni le texte envoye, ni la cle, ni le corps de la reponse.
L'adaptateur fait **une** tentative ; la reprise eventuelle appartient a l'appelant (politique commune).

## 7. Tests

`ia-service/tests/test_tts_google.py`, avec `httpx.MockTransport` (aucun reseau, aucune cle reelle) :

- requete attendue : methode, URL, en-tete d'authentification, corps JSON, absence de la cle dans l'URL ;
- locale derivee (`zh` -> `cmn-CN`) et priorite des voix (`requete` > `TTS_VOIX` > defaut) ;
- traduction des statuts 400, 401, 403, 404, 422, 429, 500 et 503 en erreurs typees ;
- timeout et erreur de transport ;
- reponses inexploitables (JSON invalide, `audioContent` absent, vide ou base64 invalide) ;
- fermeture idempotente et preservation d'un client injecte ;
- configuration : `google` sans cle refuse au demarrage, `google` avec cle actif, cle masquee ;
- fabrique : creation, `actif`, cache et reinitialisation.

`tests/test_tts_socle.py` reste inchange : le defaut `desactive` et le contrat de l'US163 ne regressent pas.

## 8. Definition of Done

- [x] `AdaptateurGoogleTTS` implemente `ClientTTS` (`nom`, `actif`, `synthetiser`, `fermer`).
- [x] `TTS_FOURNISSEUR=google` selectionne l'adaptateur ; `desactive` reste le defaut.
- [x] `google` sans cle empeche le demarrage, avec un message sans valeur sensible.
- [x] Audio MP3 complet, `audio/mpeg`, sans streaming (D-TTS-4).
- [x] Locale derivee de la langue, aucun nom de voix invente dans le code.
- [x] Statuts, timeout et reponses invalides traduits vers le catalogue `TTS_*` existant.
- [x] Tests sans appel reseau ni cle reelle ; suite IA verte avec une couverture superieure au seuil.
- [x] Documentation, Compose et `.env.example` mis a jour.

## 9. Limites et suite

- La verification des voix et de la qualite (mandarin notamment) reste T7 / US168, tache humaine.
- La route `POST /api/v1/chatbot/messages/{id}/audio`, le masquage e-mail/telephone et `synthese_active` sont
  l'US165 (T4), cote backend.
- La lecture automatique et le bouton d'arret sont l'US166 (T5), cote frontend.
- Le cache Redis (D-TTS-5) est l'US169 (T8), apres T4 a T6.
- `TTS_TIMEOUT_MS` reste provisoire : la mesure de latence prevue par D-TTS-4 fixera la valeur cible.
