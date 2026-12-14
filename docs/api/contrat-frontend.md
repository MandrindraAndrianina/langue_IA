# Contrat d'API attendu par le frontend

Ce document liste les routes que le frontend appelle déjà, avec le format exact des requêtes et des réponses.
Le frontend a deux presets : `NEXT_PUBLIC_MODE=reel` utilise ce contrat partout ; `NEXT_PUBLIC_MODE=demo` simule le test et le parcours affiché, mais continue d'appeler le backend pour le chat et les recommandations.

- Côté frontend, les routes sont déclarées dans [`frontend/src/services/endpoints.ts`](../../frontend/src/services/endpoints.ts)
  et les conversions de format dans `frontend/src/services/*.service.ts`.
- Ces conversions sont vérifiées par les tests unitaires [`services.test.ts`](../../frontend/src/services/__tests__/services.test.ts).
- **Si une route ou un champ change, mettez à jour ce document, `endpoints.ts` et le service concerné dans la même PR.**

## Règle d'architecture : le navigateur ne parle jamais au service IA

Le frontend n'appelle que le backend. Le service IA (`ia-service`) n'est joignable que depuis le backend, sur le réseau
interne, avec un jeton `X-IA-Token` interne obligatoire en environnement de production. Aucune variable `NEXT_PUBLIC_IA_URL`
n'existe ; un test de garde
(`frontend/src/lib/__tests__/garde-service-ia.test.ts`) l'interdit.

## Règles générales

| Sujet | Règle |
| --- | --- |
| Préfixe | Toutes les routes commencent par `/api/v1` |
| Format | JSON, champs en `snake_case` ; dates en ISO 8601 (`2025-01-12T10:00:00Z`, ou `AAAA-MM-JJ` pour une date seule) |
| Authentification | En-tête `Authorization: Bearer <access_token>` sur toutes les routes, sauf celles marquées **publique** |
| JWT | Le frontend lit seulement le champ `exp` (date d'expiration) ; il ne vérifie pas la signature |
| CORS | Autoriser l'origine du frontend (`http://localhost:3000` en développement), les en-têtes `Content-Type` et `Authorization`, et les méthodes `GET, POST, PUT, PATCH, DELETE, OPTIONS` |
| Erreurs | Format FastAPI : `{ "detail": "message" }`, ou la liste de validation par défaut (422). Les ateliers ajoutent un champ `code` stable (voir « Ateliers et réservations ») |

### Codes d'erreur interprétés par le frontend

| Code | Signification attendue | Réaction du frontend |
| --- | --- | --- |
| 401 | Route publique : identifiants incorrects. Route protégée : JWT absent, expiré ou révoqué | Message d'erreur. Sur une route protégée : session effacée et retour à la connexion |
| 403 | Compte inactif/suspendu (connexion) ou droits insuffisants | Message dédié |
| 409 | Ressource déjà existante (e-mail déjà utilisé) | Message dédié sur le champ e-mail |
| 422 | Données refusées | Affiche `detail` (premier message s'il s'agit d'une liste) |
| 5xx | Panne | « Le serveur rencontre un problème », une seule nouvelle tentative pour les lectures |

## Objet `Utilisateur`

Renvoyé par la connexion, le profil et la liste d'administration. Il reprend les colonnes de la table `Utilisateur`.

```json
{
  "id_user": 7,
  "nom": "RAKOTO",
  "prenom": "Rova",
  "email": "rova@exemple.com",
  "telephone": "034 12 345 67",
  "role": "APPRENANT",
  "statut": "ACTIF",
  "date_inscription": "2025-01-12T10:00:00Z",
  "photo_url": "/media/photos/7.jpg"
}
```

- `id_user` : colonne `Utilisateur.Id_user`.
- `role` : `APPRENANT` | `FORMATEUR` | `ADMINISTRATEUR`, et `statut` : `ACTIF` | `INACTIF` | `SUSPENDU`.
  Ces colonnes sont des entiers en base : l'API les renvoie et les reçoit **en texte**.
- `telephone` peut être `null`. Le frontend l'envoie au **format malgache local** `034 12 345 67`
  (10 chiffres commençant par 0, groupés 3-2-3-2). Un numéro reçu au format international (`+261 34 12 345 67`)
  est affiché au format local.
- `photo_url` : nouvelle colonne `Utilisateur.photo_url` (texte, `null` sans photo). Elle contient le **chemin** du
  fichier, servi par le backend (le frontend le préfixe par `NEXT_PUBLIC_API_URL`), ou une URL complète
  (stockage externe). L'image elle-même n'est **pas** stockée en base.
- `mot_de_passe` ne doit jamais figurer dans une réponse.

## Authentification

### `POST /auth/login` — publique

```json
{ "email": "rova@exemple.com", "mot_de_passe": "Langue2026" }
```

**200** :

```json
{ "access_token": "<jwt>", "token_type": "bearer", "utilisateur": { /* Utilisateur */ } }
```

Erreurs : **401** identifiants incorrects, **403** compte `INACTIF` ou `SUSPENDU`.

### `POST /auth/register` — publique

Crée un apprenant et son abonnement à la formule choisie. L'apprenant doit ensuite se connecter.

```json
{
  "prenom": "Rova",
  "nom": "RAKOTO",
  "email": "rova@exemple.com",
  "mot_de_passe": "Langue2026",
  "date_naissance": "2000-05-01",
  "langues": ["en", "zh"],
  "id_formule": 2
}
```

**201** : `Utilisateur` + `date_naissance`, `pays`, `ville`, `objectif` (nullables).
Erreur : **409** e-mail déjà utilisé.
Codes de langue : `fr`, `en`, `zh`, `it`, `de`.

## Rôles et permissions

Ces routes sont réservées aux utilisateurs dont le rôle possède la permission `roles:manage`.

### `GET /roles`

**200** : liste des trois rôles configurés avec leurs permissions effectives.

```json
[
  {
    "id_role": 1,
    "code": "APPRENANT",
    "libelle": "Apprenant",
    "permissions": ["profile:read", "profile:write"]
  }
]
```

### `GET /roles/permissions`

**200** : catalogue des permissions que le backend applique aux routes. Chaque élément contient `code` et
`description`.

### `PUT /roles/{id_role}/permissions`

Remplace la liste complète des permissions d'un rôle. Exemple :

```json
{ "permissions": ["profile:read", "profile:write", "users:read"] }
```

**200** : rôle mis à jour, avec sa liste de permissions. Erreurs : **404** rôle inconnu, **409** si la modification
retire la dernière permission `roles:manage`, **422** si une permission est inconnue ou répétée. Au moins un rôle
doit conserver `roles:manage`.

Les rôles existants et leurs codes (`APPRENANT`, `FORMATEUR`, `ADMINISTRATEUR`) restent stables. Les permissions
effectivement contrôlées sont `profile:read`, `profile:write`, `users:read`, `users:manage`, `trainers:read`,
`trainers:manage`, `pedagogy:manage`, `stats:read`, `roles:manage` et `workshops:manage` (ateliers).

### `POST /auth/forgot-password` — publique

```json
{ "email": "rova@exemple.com" }
```

**204** (ou 200), même si l'adresse est inconnue : la réponse ne doit pas révéler si un compte existe.

### `POST /auth/reset-password` — publique

```json
{ "token": "<jeton reçu par e-mail>", "nouveau_mot_de_passe": "Nouveau2026" }
```

**204** (ou 200). Le lien envoyé par e-mail doit pointer vers `<frontend>/reset-password?token=<jeton>`.

## Formules

### `GET /formules` — publique

**200** :

```json
[
  {
    "id_formule": 1,
    "libelle": "Simple",
    "prix_mensuel": 60000,
    "duree_mois": 1,
    "quota_heures": 6,
    "quota_ateliers": 1,
    "langues": [{ "code": "en", "libelle": "Anglais" }]
  }
]
```

Une liste `langues` vide signifie que la formule couvre toutes les langues.

## Profil de l'utilisateur connecté

### `GET /users/me`

**200** : `Utilisateur`.

### `PATCH /users/me`

```json
{
  "prenom": "Rova",
  "nom": "RAKOTO",
  "email": "rova@exemple.com",
  "telephone": "034 12 345 67",
  "mot_de_passe": "Nouveau2026",
  "mot_de_passe_actuel": "Actuel2026"
}
```

- `mot_de_passe` et `mot_de_passe_actuel` ne sont envoyés que si l'utilisateur change de mot de passe.
  Le backend **vérifie `mot_de_passe_actuel`** avant d'accepter le changement : une session restée ouverte
  ne doit pas suffire à s'approprier le compte.
- `telephone` est facultatif : `null` si l'utilisateur l'a vidé (le numéro est alors retiré).
- Le rôle et le statut ne sont jamais envoyés et ne doivent pas être modifiables par cette route.

**200** : `Utilisateur` à jour. Erreurs :
- **400** mot de passe actuel incorrect (surtout **pas 401**, qui signifie « session expirée » et déconnecterait l'utilisateur) ;
- **409** e-mail déjà utilisé par un autre compte.

Aucune modification n'est enregistrée si une vérification échoue.

### `POST /users/me/photo`

Envoi de la photo de profil en `multipart/form-data`, champ **`photo`**.

- Le frontend accepte JPEG, PNG ou WebP de 2 Mo au plus, puis **réduit l'image à 512 px** (côté le plus long) et
  l'envoie en **JPEG** (`photo.jpg`, quelques dizaines de Ko).
- Le backend revérifie le type et la taille, enregistre le fichier (ex. `media/photos/<id_user>.jpg`, en remplaçant
  l'ancienne photo), met à jour `photo_url` et sert le fichier en lecture publique (ex. `GET /media/photos/7.jpg`).
- Conseil : ajouter un suffixe de version au nom (`7-<horodatage>.jpg`) pour que le navigateur ne garde pas
  l'ancienne image en cache.

**200** : `Utilisateur` à jour, avec `photo_url`. Erreurs : **413** fichier trop lourd, **415** format refusé.

### `DELETE /users/me/photo`

Supprime le fichier et remet `photo_url` à `null` : les initiales sont de nouveau affichées.

**200** : `Utilisateur` à jour.

## Administration — rôle `ADMINISTRATEUR`

### `GET /users`

| Paramètre | Type | Défaut | Rôle |
| --- | --- | --- | --- |
| `page` | entier ≥ 1 | 1 | Numéro de page |
| `page_size` | 10, 20 ou 50 | 10 | Taille de page |
| `search` | texte | — | Recherche dans le nom, le prénom et l'e-mail (insensible à la casse et, si possible, aux accents) |
| `role` | `APPRENANT` \| `FORMATEUR` \| `ADMINISTRATEUR` | — | Filtre par rôle |

Les paramètres vides ne sont pas envoyés.

**200** :

```json
{ "items": [ /* Utilisateur */ ], "total": 47, "page": 2, "page_size": 10 }
```

`total` est le nombre de résultats correspondant au filtre, toutes pages confondues.
Erreur : **403** si l'utilisateur connecté n'est pas administrateur.

### `PATCH /users/{id_user}`

Modification partielle d'un utilisateur par un administrateur : seuls les champs envoyés sont modifiés.

Modifier les informations (bouton Modifier) :

```json
{ "prenom": "Jean", "nom": "RAKOTO", "email": "jean@exemple.com", "telephone": null, "role": "FORMATEUR" }
```

Désactiver ou réactiver un compte (boutons Désactiver / Réactiver, après confirmation) :

```json
{ "statut": "INACTIF" }
```

**200** : `Utilisateur` à jour.

Erreurs :
- **409** : e-mail déjà utilisé par un autre compte ;
- **404** : utilisateur inconnu ;
- **403** : l'utilisateur connecté n'est pas administrateur.

Règles à appliquer aussi côté backend (le frontend les impose déjà dans l'interface) :
- un administrateur ne peut ni désactiver son propre compte, ni changer son propre rôle ;
- un compte `INACTIF` est refusé à la connexion (**403**).

### `GET /admin/statistiques`

`Administrateur.consulterStatistiques()` : vue calculée, sans table propre. Elle ne contient **que des objets du
diagramme de classes, au même format que les autres routes** (`Utilisateur`/Apprenant, `Langue`, Abonnement, `Formule`) :
quand une classe évolue, on la change une seule fois pour toutes les routes.

**200** :

```json
{
  "totaux": { "utilisateurs": 248, "apprenants": 186, "formateurs": 42, "ateliers_programmes": 18 },
  "apprenants_par_langue": [
    { "langue": { /* Langue */ }, "apprenants": 71 }
  ],
  "dernieres_inscriptions": [
    {
      "apprenant": { /* Utilisateur + date_naissance, pays, ville, objectif */ },
      "langues": [ /* Langue */ ],
      "abonnement": {
        "id_abonnement": 12,
        "date_debut": "2026-10-01",
        "date_fin": "2027-01-01",
        "statut": "ACTIF",
        "quota_heures": 12,
        "quota_ateliers": 3,
        "formule": { /* Formule, comme GET /formules */ }
      }
    }
  ]
}
```

- `totaux.utilisateurs` : toutes les lignes `Utilisateur`, quel que soit le statut ; `apprenants` / `formateurs` :
  par `role` ; `ateliers_programmes` : `Atelier` dont `date_heure` est à venir et `statut` ≠ `ANNULE` (`StatutAtelier`).
- `apprenants_par_langue` : nombre d'apprenants **distincts** par `Langue` suivie.
  Un apprenant peut suivre plusieurs langues : la somme peut dépasser `totaux.apprenants`.
  Le frontend calcule la part de chaque langue sur `totaux.apprenants` et trie par nombre décroissant.
- `dernieres_inscriptions` : les **5** derniers **apprenants** (`date_inscription` décroissante), avec les `langues`
  choisies à l'inscription (`langues` de `POST /auth/register`) et leur `Abonnement` (`statut` : `StatutAbonnement`
  `ACTIF` | `EXPIRE` | `SUSPENDU`) avec sa `Formule`. `abonnement` vaut `null` si aucun abonnement n'existe.

Erreur : **403** si l'utilisateur connecté n'est pas administrateur.

### `GET /admin/statistiques/inscriptions`

| Paramètre | Type | Défaut | Rôle |
| --- | --- | --- | --- |
| `jours` | 7, 30 ou 90 | 30 | Période, aujourd'hui compris |

**200** : un élément **par jour** de la période, du plus ancien au plus récent, y compris les jours sans inscription
(`nombre: 0`) :

```json
[{ "date": "2026-10-13", "nombre": 6 }, { "date": "2026-10-14", "nombre": 4 }]
```

## Langues — rôle `ADMINISTRATEUR`

### Objet `Langue`

Colonnes de la table `Langue`, et ses niveaux ouverts : association **`Langue 0..* — 0..* Niveau`**, table
`LangueNiveau(id_langue, id_niveau)` (voir [`docs/uml/evolutions.md`](../uml/evolutions.md)). Tous les niveaux ne
sont pas ouverts pour toutes les langues (ex. HSK pour le mandarin, A1–C2 pour l'anglais).

Chaque langue est aussi associée à ses **certifications** : association **`Langue 1 — 0..* Certification`**, table
`certification(id_certification, id_langue, libelle)` (ex. DELF et DALF pour le français, IELTS et TOEIC pour
l'anglais, HSK pour le mandarin).

```json
{
  "id_langue": 3,
  "code": "zh",
  "libelle": "Mandarin",
  "niveaux": [{ "id_niveau": 7, "code": "HSK 1", "libelle": "Mandarin – débutant" }],
  "certifications": [{ "id_certification": 5, "libelle": "HSK" }]
}
```

- `code` : code ISO 639 en minuscules (2 ou 3 lettres), unique. Le frontend l'affiche en majuscules.
- `niveaux` : objets `Niveau` (dans n'importe quel ordre : le frontend les trie par code). Renvoyé par les routes
  `/langues` ci-dessous ; les autres routes qui contiennent une langue (formules, tableau de bord) peuvent l'omettre.
- `certifications` : objets `Certification`, triés par libellé. Même règle : renvoyé par les routes `/langues`
  seulement. Une langue créée avant cette évolution peut avoir une liste vide ; elle reçoit ses certifications à sa
  prochaine modification.

### `GET /langues`

Mêmes paramètres de pagination que `GET /users` (`page`, `page_size`, `search`).
`search` porte sur la désignation et le code.

**200** :

```json
{ "items": [ /* Langue, avec niveaux */ ], "total": 12, "page": 1, "page_size": 10 }
```

### `POST /langues`

```json
{ "libelle": "Swahili", "code": "sw", "id_niveaux": [1, 2, 3], "certifications": ["Kiswahili Proficiency Test"] }
```

`id_niveaux` : niveaux ouverts, **au moins un** (le frontend l'impose). Le backend crée les lignes `LangueNiveau`.

`certifications` : libellés des certifications de la langue, **au moins un** (le frontend l'impose). Chaque libellé
est nettoyé (espaces en trop) et compte 1 à 100 caractères ; les doublons (sans tenir compte de la casse) sont
fusionnés.

**201** : `Langue` avec `niveaux` et `certifications`. Erreurs : **409** code déjà utilisé, **422** niveau inconnu,
liste vide ou libellé de certification invalide.

### `PATCH /langues/{id_langue}`

Modification partielle : seuls les champs envoyés (`libelle`, `code`, `id_niveaux`, `certifications`) sont changés.
`id_niveaux` **remplace** entièrement la liste des niveaux ouverts (lignes `LangueNiveau` ajoutées ou supprimées).
`certifications` **remplace** entièrement la liste des certifications : un libellé déjà présent (sans tenir compte de
la casse) garde son `id_certification`, les autres sont créés, les absents sont supprimés.

**200** : `Langue` à jour, avec `niveaux` et `certifications`. Erreurs : **409** code déjà utilisé, **404** langue
inconnue, **422** niveau inconnu, liste vide ou libellé de certification invalide.

À vérifier côté backend : retirer un niveau d'une langue ne doit pas rendre incohérents les `Parcours`, `Exercice`
ou `TestDiagnostic` existants de cette langue à ce niveau (refuser avec **409**, ou les conserver : à décider).

### `DELETE /langues/{id_langue}`

**204** (les lignes `LangueNiveau` et les certifications de la langue sont supprimées avec elle).
Erreur : **409** si la langue est utilisée (`FormuleLangue`, `Parcours`).

## Niveaux — rôle `ADMINISTRATEUR`

### Objet `Niveau`

Colonnes de la table `Niveau`. Un niveau est créé une fois, puis ouvert pour une ou plusieurs langues
(`LangueNiveau`, depuis l'écran des langues).

```json
{ "id_niveau": 1, "code": "A1", "libelle": "Débutant" }
```

- `code` : 20 caractères au maximum, unique (« A1 », « HSK 3 »). Le frontend le met en majuscules.
- `libelle` : obligatoire.

### `GET /niveaux`

**200** : liste complète, sans pagination : `[ /* Niveau */ ]`. Le frontend la trie par code.

### `POST /niveaux`

```json
{ "code": "HSK 3", "libelle": "Mandarin – intermédiaire" }
```

**201** : `Niveau`. Erreur : **409** code déjà utilisé.

### `PATCH /niveaux/{id_niveau}`

Même corps que `POST` (code et libellé).

**200** : `Niveau` à jour. Erreurs : **409** code déjà utilisé, **404** niveau inconnu.

### `DELETE /niveaux/{id_niveau}`

**204** : les lignes `LangueNiveau` du niveau sont supprimées avec lui (il disparaît des langues où il était ouvert).
Erreur : **409** si le niveau est utilisé (`TestDiagnostic`, `Parcours`, `Exercice`).

## Test de positionnement adaptatif

Le backend permet de créer une tentative persistée, de charger les questions de son niveau initial, d'enregistrer
les réponses et de calculer un score déterministe à la clôture. Les questions à choix utilisées par le scoring
doivent avoir une `reponse_correcte` configurée en base ; cette clé reste privée et n'est jamais renvoyée par l'API
apprenant. Les questions sans réponse comptent comme incorrectes. Si une clé manque ou ne correspond pas à une
option, la clôture est refusée. Le futur service IA pourra enrichir ou compléter cette première évaluation, sans
remplacer le contrat de persistance des réponses. Aucune suppression automatique n'est configurée.

### `GET /diagnostic/langues` — rôle `APPRENANT`

Langues choisies à l'inscription par l'apprenant connecté, triées par libellé. Une langue inscrite reste incluse même si elle n'a pas encore de questions ; dans ce cas, `disponible` vaut `false`.

**200** :

```json
[
  {
    "code": "en",
    "libelle": "Anglais",
    "cadre": "CECRL",
    "niveaux": ["A1", "A2", "B1", "B2", "C1", "C2"],
    "nombre_questions": 20,
    "disponible": true
  },
  {
    "code": "zh",
    "libelle": "Chinois",
    "cadre": "HSK",
    "niveaux": ["HSK 1", "HSK 2", "HSK 3", "HSK 4", "HSK 5", "HSK 6"],
    "nombre_questions": 0,
    "disponible": false
  }
]
```

- `cadre` vaut `HSK` pour le chinois (`zh`) et `CECRL` pour les autres langues : c'est aussi le référentiel du score
  final.
- `niveaux` liste les niveaux ouverts pour la langue, du plus bas au plus haut.
- `nombre_questions` compte les questions à choix ou à réponse textuelle retenues sur les niveaux ouverts, jusqu'à
  20 questions. La tentative conserve la liste choisie afin que réponses et score portent sur le même ensemble.
- `disponible` vaut `false` tant que la langue n'a aucune question de ce type. Le frontend l'affiche alors
  « Bientôt disponible » et ne permet pas de la choisir.
- La liste ne contient pas les langues du catalogue auxquelles l'apprenant n'est pas inscrit.

Erreurs : **401** session absente ou invalide, **403** rôle autre qu'`APPRENANT`.

### `POST /diagnostic/tentatives` — rôle `APPRENANT`

Crée une tentative pour la langue demandée. Le backend choisit jusqu'à 20 questions enregistrables sur les niveaux
ouverts, en commençant par les niveaux les plus bas, puis fige leurs identifiants dans la tentative. La réponse
contient la banque exacte à afficher, sans correction.

```json
{ "code_langue": "en" }
```

**201** :

```json
{
  "id_tentative": 42,
  "code_langue": "en",
  "code_niveau": "A1",
  "questions": [
    {
      "id_question": "12",
      "niveau": "A1",
      "competence": "grammaire",
      "type_reponse": "choix",
      "enonce": "She ___ a student.",
      "choix": ["is", "are", "am", "be"]
    }
  ]
}
```

`questions` contient jusqu'à 20 objets sans clé de correction. `code_niveau` est le niveau le plus bas présent dans
la banque figée.

Erreurs : **401** session absente ou invalide, **403** rôle autre qu'`APPRENANT`, **404** langue inconnue ou aucune
question enregistrable n'est disponible.

### `GET /diagnostic/questions` — rôle `APPRENANT`

Les paramètres de requête sont obligatoires :

```text
GET /api/v1/diagnostic/questions?code_langue=en&code_niveau=A1
```

**200** : liste des questions correspondant exactement à la langue et au niveau demandés. La liste est vide si aucune
question n'a encore été enregistrée pour cette combinaison.

```json
[
  {
    "id_question": "12",
    "niveau": "A1",
    "competence": "grammaire",
    "type_reponse": "choix",
    "enonce": "She ___ a student.",
    "choix": ["is", "are", "am", "be"]
  }
]
```

Une question peut également contenir `support`, `audio_url` ou `audio_texte`. Les champs sans valeur sont omis.

#### Test de positionnement enrichi (champs facultatifs)

Le mock frontend (`src/mocks/questions-test.mock.ts`) fournit 20 exercices par langue : 5 par compétence
`lecture` (lire), `ecoute` (écouter), `ecrit` (écrire), `oral` (parler). Le backend réel sélectionne jusqu'à 20
questions sur plusieurs niveaux à partir de sa banque publiée. Les réponses audio restent indisponibles côté backend ;
les banques de démonstration actuelles proposent donc des QCM enregistrables pour l'anglais et le français.
Les champs ci-dessous sont **optionnels** et absents des questions historiques ; le backend les expose depuis la phase 2 quand l'exercice les porte dans son `contenu`.
Le frontend les ignore s'ils manquent. Le format pédagogique est stocké dans `contenu.format_exercice` ;
`contenu.format` reste le type de réponse (`choix`, `texte`, `audio`).

| Champ | Type | Usage |
| --- | --- | --- |
| `format` | `qcm`, `vrai_faux`, `texte_a_trous`, `dictee`, `parler` | Choix de l'interface et de la consigne |
| `lettres_melangees` | `string[]` | Jetons à remettre dans l'ordre pour le mot manquant |
| `duree_secondes` | nombre | Temps imparti à l'exercice avant passage automatique (60 s par défaut) |

Sans `format`, l'ancien comportement reste inchangé (QCM, rédaction libre ou expression orale libre d'après
`competence`). La note est calculée par le service : 20 exercices × 5 points = 100.

Le frontend range les questions en quatre étapes d'après leur `competence`, dans cet ordre :

| Étape | Compétences | Réponse |
|---|---|---|
| QCM : grammaire et lexique | `grammaire`, `lecture` | `choix` |
| Compréhension orale | `ecoute` | `choix`, après écoute de `audio_url` (deux écoutes au plus) |
| Expression orale | `oral` | `audio` |
| Expression écrite | `ecrit` | `texte` |

Le test dure 15 minutes au total. À la fin du temps, le frontend appelle
`POST /diagnostic/tentatives/{id_tentative}/terminer`, même si des questions restent sans réponse.

Deux champs facultatifs, prévus pour le backend, précisent ce qui est attendu :

- `duree_minimale_secondes` : durée de parole minimale d'une question `oral` (30 secondes par défaut) ;
- `mots_minimum` : nombre de mots minimal d'une question `ecrit` (30 par défaut).
La route ne renvoie aucune correction ni bonne réponse. Erreurs : **401** session absente ou invalide, **403** rôle
autre qu'`APPRENANT`, **404** langue ou niveau inconnu, **422** niveau connu mais non ouvert pour cette langue.

### `POST /diagnostic/reponse` — rôle `APPRENANT`

Enregistre une réponse dans une tentative appartenant à l'apprenant et encore en cours. Pour une question à choix,
`reponse_fournie` contient le texte de l'option sélectionnée ; pour une question textuelle, il contient le texte saisi.
Cette route ne corrige pas la réponse.

```json
{
  "id_tentative": 42,
  "id_question": "12",
  "reponse_fournie": "is"
}
```

La question doit appartenir à la même langue et au même niveau initial que la tentative. Pour une question à choix, la
valeur fournie doit correspondre à l'une des options. Une même réponse renvoyée après une erreur réseau est idempotente ;
une réponse différente pour la même question est refusée.

**201** :

```json
{
  "id_reponse": 81,
  "id_tentative": 42,
  "id_question": "12",
  "reponse_fournie": "is"
}
```

Erreurs : **401** session absente ou invalide, **403** rôle autre qu'`APPRENANT`, **404** tentative non accessible ou
question inconnue, **409** tentative terminée/annulée ou réponse différente déjà enregistrée, **422** réponse vide,
identifiant invalide ou question ne correspondant pas à la tentative. La colonne d'évaluation reste `null` en attente
de l'intégration IA. Les réponses audio ne sont pas acceptées tant qu'un stockage de médias n'est pas disponible.

### `POST /diagnostic/tentatives/{id_tentative}/terminer` — rôle `APPRENANT`

Corrige de manière déterministe les questions à choix de la tentative, enregistre le score et le niveau de référence,
puis passe la tentative au statut terminé. Le score est le pourcentage de bonnes réponses parmi les questions à choix,
arrondi à deux décimales. Une nouvelle requête sur une tentative terminée renvoie le résultat déjà enregistré.

**200** :

```json
{
  "id_tentative": 42,
  "score": 72.0,
  "max_score": 100,
  "percentage": 72.0,
  "level": "B2",
  "framework": "CECRL",
  "competences": [{ "competence": "grammaire", "score": 1, "total": 2 }],
  "points_faibles": [],
  "phase_assimil": "impregnation"
}
```

`score` et `percentage` sont identiques, sur 100. Les trois derniers champs (`competences`, `points_faibles`,
`phase_assimil`) viennent de l'analyse IA de la tentative, faite à la clôture ; ils sont décrits plus bas, dans la section
de l'analyse, et absents quand elle n'existe pas.

Le dossier factuel destiné à l'agent diagnostic peut aussi être fourni dans `donnees_analyse` (facultatif). Le backend
le renvoie depuis la phase 2 pour les exercices enrichis. Chaque ligne décrit un exercice : `id_question`,
`competence`, `format`, `difficulte` (entier ≥ 1), `justesse` (booléen), `temps_reponse_secondes` (nombre ≥ 0,
encore à 0 côté backend tant que le client ne transmet pas la durée) et, le cas échéant, `transcription` et
`confiance_stt` fournies plus tard par le service vocal. L'agent interprète ces faits : il ne calcule ni la note ni la
pondération. Le frontend écarte les lignes invalides et n'affiche rien si le champ est absent.

Quand la banque est enrichie, le backend renvoie aussi un `competences` déterministe (une ligne par compétence
`lecture`/`ecoute`/`ecrit`/`oral`, avec `score` et `total`) qui prime sur l'analyse IA : l'agent interprète, il ne
recalcule pas les scores. Sans exercice enrichi, le comportement historique est conservé.

La grille de référence utilisée par le backend est :

| Pourcentage | CECRL | HSK |
| --- | --- | --- |
| 0 à moins de 20 % | A1 | HSK 1 |
| 20 à moins de 40 % | A2 | HSK 2 |
| 40 à moins de 60 % | B1 | HSK 3 |
| 60 à moins de 75 % | B2 | HSK 4 |
| 75 à moins de 90 % | C1 | HSK 5 |
| 90 à 100 % | C2 | HSK 6 |

Le mandarin (`zh`) utilise HSK ; les autres langues utilisent CECRL. Erreurs : **401** session absente ou invalide,
**403** rôle autre qu'`APPRENANT`, **404** tentative inconnue ou appartenant à un autre apprenant, **409** tentative
annulée ou questions/clés de correction non configurées.

Après l'enregistrement de la dernière réponse, le frontend appelle cette route et affiche le score, le niveau et le
cadre de référence retournés par le backend. Les réponses détaillées (`evaluation`) restent réservées à une future
évaluation par réponse ; l'analyse globale du test est stockée sur la tentative. La progression fixe et les champs de
personnalisation `objectif` et `creneaux` ne sont pas encore pilotés ou persistés par le backend.

#### Analyse détaillée : points faibles, phase Assimil, justification (RAG)

Champs **facultatifs** ajoutés à la réponse **200** quand l'analyse (LLM + RAG) est disponible. Chacun peut être
absent ou `null` : l'écran de résultats affiche alors le niveau et le score, et signale « Résultat partiel » avec la
liste des parties encore à venir. Le backend n'a donc pas besoin de tout fournir en même temps.

**P0 (actuel)** — l'analyse est **synchrone** : le backend clôt le score, appelle le service IA puis renvoie un
**200** unique. `competences` est calculé par le backend sur les seules questions à choix (une compétence sans
question corrigeable est absente), `points_faibles` et `phase_assimil` viennent du service IA. `justification` et ses
`sources` restent en P1. Si le service IA est indisponible, si la langue n'est pas couverte par l'IA ou si aucune
réponse n'est exploitable, la route renvoie quand même **200** avec le score déterministe et sans ces champs. La
réponse **202** décrite plus bas reste un contrat futur : le backend ne l'émet pas encore.


```json
{
  "id_tentative": 42,
  "score": 40.0,
  "max_score": 100,
  "percentage": 40.0,
  "level": "A2",
  "framework": "CECRL",
  "competences": [
    { "competence": "grammaire", "score": 4, "total": 5 },
    { "competence": "oral", "score": 0, "total": 1 }
  ],
  "points_faibles": [
    { "domaine": "vocabulaire", "detail": "Le vocabulaire reste limité aux situations du quotidien." },
    { "domaine": "expression_orale", "detail": null }
  ],
  "phase_assimil": "impregnation",
  "justification": {
    "resume": "Vos réponses correspondent aux descripteurs du niveau A2, avec un vocabulaire à enrichir.",
    "sources": [
      {
        "id": 12,
        "referentiel": "CECRL",
        "niveau": "A2",
        "competence": null,
        "titre": "Échelle globale — niveau A2",
        "extrait": "Comprend des phrases isolées liées à des domaines familiers.",
        "url": "https://www.coe.int/fr/web/common-european-framework-reference-languages"
      }
    ]
  }
}
```

| Champ | Valeurs | Traitement côté frontend |
| --- | --- | --- |
| `competences[].competence` | `grammaire`, `lecture`, `ecoute`, `ecrit`, `oral` | Score par compétence ; une compétence sous 50 % est une lacune. Entrée ignorée si la compétence est inconnue ou si `score` n'est pas entre 0 et `total` (> 0). |
| `points_faibles[].domaine` | `grammaire`, `vocabulaire`, `comprehension_ecrite`, `comprehension_orale`, `expression_ecrite`, `expression_orale` | Domaine inconnu ou en double ignoré. `detail` (texte du LLM) est facultatif. Une liste vide signifie « aucun point faible » ; un champ absent signifie « pas encore connu » (le frontend se rabat alors sur les compétences en lacune). |
| `phase_assimil` | `impregnation` (phase passive) ou `activation` (phase active) | Toute autre valeur est ignorée : la phase s'affiche « Non déterminée ». |
| `justification.resume` | Synthèse du LLM | Sans résumé non vide, la justification entière est ignorée. |
| `justification.sources[]` | Descripteurs du référentiel retrouvés par le RAG | `id` (entier ou chaîne), `referentiel` (`CECRL` ou `HSK`), `niveau`, `titre` et `extrait` sont obligatoires, sinon la source est écartée ; `id` en double écarté. `url` n'est rendue cliquable que si elle est en `http(s)`. |

**Repères non officiels (décision D2)** : un repère dont `id` commence par `synthetique_fallback:` provient du repli
synthétique du service IA (US150-B), et un repère dont `id` commence par `carcl:` provient du corpus expérimental
d'exercices pédagogiques (US150-A). Aucun des deux n'est extrait d'un référentiel officiel. L'écran l'étiquette
« Repère non officiel » et affiche « Repères non officiels » au-dessus des sources. Les préfixes sont définis côté
service IA (`PREFIXE_IDENTIFIANT_SYNTHETIQUE`, `PREFIXE_IDENTIFIANT_EXPERIMENTAL`) et côté frontend
(`PREFIXES_REPERES_NON_OFFICIELS`) ; un test vérifie la détection des deux.

Les textes (`detail`, `resume`, `titre`, `extrait`) sont affichés tels quels, sans interprétation HTML.

#### Analyse par le LLM : lenteur, indisponibilité, résultat en attente

Quand l'évaluation des réponses écrites et orales sera confiée au service IA, cette route pourra répondre avant la fin
de l'analyse :

**202** :

```json
{ "id_tentative": 42, "statut": "en_attente" }
```

Le frontend affiche alors « Résultat en attente » et rappelle la même route toutes les 10 secondes, ou quand
l'apprenant clique sur « Vérifier mon résultat », jusqu'à recevoir le **200** ci-dessus. La route doit donc rester
idempotente : une tentative déjà terminée renvoie son résultat.

Délais côté frontend :

- **60 secondes** pour cette route (clôture du test, qui déclenche l'analyse par le service IA) ;
- **15 secondes** pour les autres appels, dont `POST /diagnostic/reponse` : l'enregistrement d'une réponse ne déclenche
  aucun appel au service IA.

Chaîne des délais, du plus court au plus long (test de garde `frontend/src/lib/__tests__/chaine-delais.test.ts`) :
budget total du service IA (30 s) < correction d'exercice côté frontend (45 s) < délai du backend vers le service IA
(55 s) < clôture du test côté frontend (60 s).

Au-delà, la requête est abandonnée et l'apprenant voit un message clair et un bouton « Réessayer ». Ses réponses
déjà saisies restent affichées.

Les messages d'erreur du test ne reprennent jamais le champ `detail`, un code HTTP ni un message technique : le
backend peut y mettre des informations de diagnostic sans risque qu'elles soient montrées à l'apprenant.

### `GET /diagnostic/tentatives/en-cours` — rôle `APPRENANT` — contrat frontend à implémenter côté backend

Reprise d'un test interrompu (onglet fermé, autre appareil) : dernière tentative de l'apprenant connecté au statut
`EN_COURS`, avec les réponses déjà enregistrées. Le frontend l'appelle à l'ouverture de l'écran de démarrage quand
aucun test n'est en cours dans l'onglet.

**200** :

```json
{
  "id_tentative": 42,
  "code_langue": "en",
  "code_niveau": "A1",
  "date_debut": "2026-11-03T08:12:00Z",
  "reponses": [
    { "id_question": "12", "reponse_fournie": "is" }
  ]
}
```

**204** (sans corps) : aucune tentative en cours. Erreurs : **401** session absente ou invalide, **403** rôle autre
qu'`APPRENANT`.

Le frontend recharge les questions du niveau (`GET /diagnostic/questions`), ne repose pas celles qui ont une réponse
et reprend à la première sans réponse. `date_debut` (ISO 8601 avec fuseau) sert au compte à rebours : les 15 minutes
courent depuis le début de la tentative, pas depuis la reprise ; une fois écoulées, la reprise calcule directement le
résultat avec les réponses enregistrées. `id_question` peut être un entier ou une chaîne.

L'écran de démarrage affiche alors « Test interrompu » (langue, date de début, réponses enregistrées, temps restant)
avec deux choix : **Reprendre le test** ou **Commencer un nouveau test** (après confirmation, voir ci-dessous).

### `POST /diagnostic/tentatives/{id_tentative}/abandonner` — rôle `APPRENANT` — contrat frontend à implémenter côté backend

Passe la tentative au statut `ANNULE` : elle n'est plus renvoyée par `GET /diagnostic/tentatives/en-cours`. Appelée
quand l'apprenant choisit « Commencer un nouveau test » sur un test interrompu, ou « Quitter le test » pendant le test.

**204** (sans corps). Erreurs : **401**, **403**, **404** tentative inconnue ou appartenant à un autre apprenant,
**409** tentative déjà terminée ou annulée.

Quitter la page **sans** passer par « Quitter le test » (lien du menu, fermeture de l'onglet) n'abandonne rien : le
frontend demande confirmation, et la tentative reste `EN_COURS` pour être reprise.

## Formateurs — rôle `ADMINISTRATEUR`

> Routes implémentées dans `backend/app/api/routes/formateurs.py`.

### Objet `Formateur`

Un `Utilisateur` de rôle `FORMATEUR` (mêmes champs, voir plus haut), avec les colonnes de la table `Formateur`,
dont **la** langue qu'il enseigne (colonne `formateur.id_langue`) : un formateur n'enseigne qu'une seule langue.

```json
{
  "id_user": 2,
  "prenom": "Hery",
  "nom": "RANDRIA",
  "email": "formateur@digitheque.mg",
  "telephone": "034 12 345 67",
  "role": "FORMATEUR",
  "statut": "ACTIF",
  "date_inscription": "2025-01-12T10:00:00Z",
  "photo_url": null,
  "type_contrat": "CDI",
  "certifications": "DALF C2, habilitation examinateur DELF",
  "langue_enseignee": { "id_langue": 1, "code": "fr", "libelle": "Français" }
}
```

- `type_contrat` : `CDI` | `CDD` | `VACATAIRE` | `PRESTATAIRE`, ou `null`. La colonne est un texte libre (50
  caractères) : le frontend affiche « Non renseigné » pour toute autre valeur. À valider par l'équipe.
- `certifications` : texte libre, 500 caractères au plus, ou `null`.
- `langue_enseignee` : objet `Langue` **sans** `niveaux` ni `certifications`, ou `null` pour un compte devenu
  formateur par changement de rôle et dont la langue n'est pas encore choisie.

### `GET /formateurs`

Mêmes paramètres que `GET /users` (`page`, `page_size`, `search`), plus :

| Paramètre | Type | Défaut | Rôle |
| --- | --- | --- | --- |
| `statut` | `ACTIF` \| `INACTIF` \| `SUSPENDU` | — | Filtre par statut |

Seuls les utilisateurs de rôle `FORMATEUR` sont renvoyés, triés par nom puis prénom.

**200** :

```json
{ "items": [ /* Formateur */ ], "total": 12, "page": 1, "page_size": 10 }
```

### `POST /formateurs`

```json
{
  "prenom": "Lova",
  "nom": "RABE",
  "email": "lova.rabe@digitheque.mg",
  "telephone": null,
  "type_contrat": "CDD",
  "certifications": null,
  "id_langue": 3
}
```

Le backend crée l'`Utilisateur` (rôle `FORMATEUR`, statut `ACTIF`, **sans mot de passe utilisable**), la ligne
`Formateur` (avec sa langue), puis envoie au formateur un e-mail avec un lien pour choisir son mot
de passe (même jeton que `POST /auth/forgot-password`, page `/reset-password`), valable 3 jours
(`INVITATION_TOKEN_EXPIRE_MINUTES`, 4320 par défaut). Le lien ne sert qu'une fois.

`id_langue` : **une seule** langue, obligatoire ; `type_contrat` obligatoire.

**201** : `Formateur`. Erreurs : **409** e-mail déjà utilisé, **422** langue inconnue ou absente.

### `PATCH /formateurs/{id_user}`

Modification partielle : seuls les champs envoyés sont changés (mêmes champs que `POST`).
`id_langue` **remplace** la langue enseignée. Refusé (**409**, `"Ce formateur anime des ateliers à venir dans sa
langue actuelle : annulez-les ou réaffectez-les avant de changer de langue."`) tant que le formateur anime un atelier
à venir et non annulé (`OUVERT` ou `COMPLET`) dans une autre langue que la nouvelle.

Désactiver ou réactiver le formateur (après confirmation) :

```json
{ "statut": "INACTIF" }
```

**200** : `Formateur` à jour. Erreurs : **409** e-mail déjà utilisé, **404** formateur inconnu (ou utilisateur
d'un autre rôle), **409** ateliers à venir dans l'ancienne langue, **422** langue inconnue.

Pas de `DELETE` : un formateur est lié à ses ateliers (`Atelier.id_formateur`, `ON DELETE RESTRICT`), il est donc
désactivé plutôt que supprimé. Un compte `INACTIF` est refusé à la connexion (**403**), comme pour tout utilisateur.

### `GET /formateurs/bilans` — rôle `FORMATEUR` (US158)

Bilans de fin de session des apprenants, limités à la **langue enseignée par le formateur connecté** (aucune
relation formateur ↔ apprenant n'existe en base). Jusqu'à 100 bilans, les plus récents d'abord. Un autre rôle reçoit
**403**.

**200** : `[ { "id_bilan": 12, "id_parcours": 3, "code_langue": "fr", "niveau": "B1",
"date_creation": "2026-12-08T17:30:00Z", "prenom_apprenant": "Rova", "nom_apprenant": "RAKOTO",
"erreurs": [ { "titre": "Accord du participe passé", "domaine": "Conjugaison", "exemple": "« j'ai acheter »",
"conseil": "Relisez le participe passé des verbes en -er." } ] } ]`. `erreurs` contient trois éléments au plus,
éventuellement aucun. `id_parcours` peut être `null` si le parcours a été supprimé depuis.

## Parcours personnalisé (US41 à US44) — rôle `APPRENANT` — contrat frontend

Les trois routes de lecture ci-dessous existent côté backend (`backend/app/api/routes/parcours.py`, logique dans
`backend/app/services/lecture_parcours.py`). Le preset `NEXT_PUBLIC_MODE=demo` affiche les données simulées
(`frontend/src/mocks/parcours-personnalise.mock.ts`) pour ces routes de lecture, mais appelle bien le backend pour
`POST /parcours/{id}/recommandations` et les routes `/chatbot/*`. Conversion côté
frontend : `frontend/src/services/parcours-personnalise.mapper.ts`. Les contenus simulés
(`frontend/src/mocks/parcours-langues.ts`) existent en `fr`, `en`, `it`, `de` et `zh` (HSK). Le test simulé n'écrit
rien dans le backend : sa langue (choix explicite de l'apprenant, conservée dans le store de session avec le
résultat) pilote le mock une fois le test terminé ; sinon la langue est lue sur le parcours backend de l'apprenant,
avec repli français si le backend est indisponible.

Écrans : « Mon parcours » (`/espace/apprenant/parcours`), un module (`/parcours/modules/{numero}`) et une leçon
(`/parcours/lecons/{numero}`) ; la barre latérale liste les modules sous « Mon parcours ».

**Tables concernées** (`backend/app/models/parcours.py`) :

| Table | Utilisée pour |
|---|---|
| `parcours` | statut, `lecon_atteinte`, langue, niveau visé ; propriétés `phase` et `est_lecon_de_revision` (`services/phase_parcours.py`) |
| `parcours_exercice` | exercices d'une leçon (`numero_lecon`), `score_obtenu` (le statut en est déduit) |
| `exercice` | `type` (`GRAMMAIRE`, `VOCABULAIRE`, `COMPREHENSION`, `ECOUTE`, `ORAL`), `difficulte`, `contenu` (JSON décrit plus bas) |
| `test_diagnostic` | niveau de départ (facultatif) |
| *aucune* | **modules** : regroupement de leçons consécutives sous un thème — à décider (table `module` ou configuration) |

Le frontend **affiche** la phase et les statuts reçus, il ne les recalcule pas. Une valeur d'énumération inconnue
est refusée (message d'erreur) plutôt qu'interprétée ; la casse n'a pas d'importance.

### `GET /parcours/en-cours`

**200** :

```json
{
  "id_parcours": 7, "statut": "EN_COURS", "date_creation": "2026-10-02T09:30:00Z",
  "code_langue": "fr", "libelle_langue": "Français",
  "cadre": "CECRL", "niveaux_cadre": ["A1", "A2", "B1", "B2", "C1", "C2"],
  "niveau_depart": "A2", "niveau_vise": "B1",
  "lecon_atteinte": 23, "phase": "PASSIVE", "est_lecon_de_revision": false,
  "modules": [{ "numero": 1, "titre": "Premiers contacts", "description": "…", "premiere_lecon": 1, "derniere_lecon": 7 }],
  "progressions": [{ "numero_lecon": 23, "last_score": 78, "best_score": 78, "is_validated": true }],
  "recommandation": null
}
```

`recommandation` est `null` tant que l'apprenant n'a pas demandé de recommandation (REC-03). Sinon, c'est l'objet
décrit par `POST /parcours/{id_parcours}/recommandations` ci-dessous, tel que persisté par le backend.

Statut d'un module ou d'une leçon, déduit côté frontend de `lecon_atteinte` : terminé avant, en cours, à venir après.
**404** : aucun parcours (le frontend invite à passer le test de positionnement).

`progressions` (US48) : une entrée par leçon ayant un score de leçon, triée par numéro. `last_score` = dernier score de
leçon calculé, `best_score` = meilleur score atteint, `is_validated` = `best_score` ≥ 70 (règle du contrat « Avancement de
la leçon »). Liste vide tant qu'aucune leçon n'est notée.

> **État** : `modules` est renvoyé vide (`[]`) en attendant la décision sur le modèle des modules (table ou
> configuration, titres et descriptions). Les autres champs sont en place. Le frontend ne lit pas encore `progressions`.

### `POST /parcours/{id_parcours}/recommandations` (REC-03)

Point d'entrée explicite : l'apprenant demande ou actualise ses recommandations pédagogiques. Le backend prépare la
requête à partir des points faibles de l'analyse diagnostique et du niveau visé, appelle le service IA **sans état**
(`POST /recommandation/actions`), revalide la réponse puis la persiste sur `parcours.recommandation_ia`. Une requête
identique à la dernière est servie sans nouvel appel IA (idempotence) ; un rafraîchissement après une panne retente.

**200** (aucun corps de requête) :

```json
{
  "statut": "COMPLET",
  "code_langue": "fr", "referentiel": "CECRL", "niveau_cible": "B1",
  "recommandations": [
    {
      "domaine": "grammaire", "type_exercice": "GRAMMAIRE",
      "action": "Refaire un exercice sur le passé composé.",
      "justification": "Les formes au passé sont encore hésitantes.",
      "priorite": 1
    }
  ],
  "resume": "Une action courte : conjugaison au passé.",
  "confiance": 0.72
}
```

`statut` vaut `COMPLET` ou `PARTIEL`. **`PARTIEL` n'est pas une erreur** : le service IA est indisponible, hors
contrat (langue ou niveau) ou sa réponse est incohérente ; `recommandations` est alors `[]`, `confiance` vaut `0` et
`resume` est un message générique. Aucun code technique n'est exposé. Un domaine `expression_ecrite` sans type
d'exercice associé produit également un résultat vide, sans appel IA.

Contraintes revalidées par le backend : `niveau_cible == niveau_vise`, domaines ⊆ points faibles reçus, type
d'exercice imposé par le domaine, priorités contiguës de 1 à N, au plus 5 actions, pas de doublon de domaine.
`confiance = 0` implique une liste vide. En mode mock, la réponse est simulée puis relue dans `GET /parcours/en-cours`.

**403** pour un rôle autre qu'apprenant ; **404** si le parcours n'appartient pas à l'apprenant connecté.

### `GET /parcours/{id_parcours}/exercices`

Une ligne par `parcours_exercice` jusqu'à la leçon atteinte (le backend ne crée pas les leçons futures) :

```json
[{ "id_parcours_exercice": 231, "id_exercice": 1231, "numero_lecon": 23, "type": "GRAMMAIRE",
   "difficulte": 2, "intitule": "Le passé composé", "statut": "REUSSI", "score_obtenu": 85 }]
```

`statut` : `A_FAIRE` si `score_obtenu` est `null`, `REUSSI` si ≥ 50, `A_REVOIR` sinon (seuil à confirmer).
`intitule` vient de la clé `intitule` du `contenu` de l'exercice (`null` si absente).
**403** pour un rôle autre qu'apprenant ; **404** si le parcours n'appartient pas à l'apprenant connecté.

### `GET /parcours/{id_parcours}/lecons/{numero_lecon}`

Mêmes lignes que ci-dessus pour une leçon, plus le `contenu` de chaque exercice. Ce `contenu` ne garde que les champs
`format`, `consigne`, `enonce`, `choix`, `question`, `audio_url`, `texte_audio`, `phrase`, `sujet`, `message_initial`,
`echanges_minimum`, `mots_minimum` (liste blanche : la bonne réponse et l'explication n'y figurent jamais). **403** si la
leçon n'est pas atteinte.

```json
{ "numero_lecon": 23, "est_lecon_de_revision": false, "code_langue": "fr",
  "exercices": [{ "id_parcours_exercice": 233, "type": "ECOUTE", "…": "…",
                  "contenu": "{\"format\":\"ecoute\",\"consigne\":\"…\",\"question\":\"…\",\"choix\":[\"…\"],\"audio_url\":null,\"texte_audio\":\"…\"}" }] }
```

Formats de `contenu` : `choix` (`enonce`, `choix`), `texte` (`enonce`, `___` marque un trou), `redaction` (`enonce`,
`mots_minimum`, 30 par défaut ; réponse libre corrigée par l'IA), `ecoute` (`question`, `choix`, `audio_url` ou
`texte_audio` lu par le navigateur), `prononciation` (`phrase` à lire à voix haute, transcrite par la reconnaissance
vocale du navigateur), `conversation` (`sujet`, `message_initial`, `echanges_minimum`).
**403** leçon pas encore atteinte (le `detail` est affiché).

> **US43-BE — la bonne réponse ne quitte jamais le backend avant la réponse.** `exercice.contenu` peut stocker la ou
> les réponses acceptées et l'explication (par exemple `reponses`, `explication`), mais le backend les **retire** du
> `contenu` renvoyé ici. Elles ne sont communiquées que dans la correction.

La rédaction n'a pas encore de type dans l'enum `TypeExercice` : en attendant un type `EXPRESSION_ECRITE`, les données
simulées la rangent en `GRAMMAIRE`.

### `POST /parcours/{id_parcours}/exercices/{id_parcours_exercice}/reponse`

Corps : `{ "format": "choix" | "texte" | "redaction" | "ecoute" | "prononciation", "reponse": "…" }` (pour la
prononciation, la transcription), ou `{ "format": "conversation", "messages": [{ "role": "apprenant", "contenu": "…" }] }`.
Délai côté frontend : 45 s (correction possible par l'IA).

Deux modes de correction (US43, US44) :

| `mode_correction` | Formats | Qui corrige |
|---|---|---|
| `AUTOMATIQUE` | `choix`, `ecoute`, `texte`, `prononciation` | le backend, de façon **déterministe** (US43-BE) : réponse comparée aux réponses acceptées, sans tenir compte de la casse, des accents ni de la ponctuation ; même réponse, même résultat |
| `IA` | `redaction`, `conversation` | le service IA, via le backend (prompt de correction à créer) |

Correction `AUTOMATIQUE` (US43-BE, `backend/app/services/correction_automatique.py`) : aucun appel à l'IA. `score_obtenu`
vaut **100** si la réponse est acceptée, **0** sinon ; `statut` en découle (`REUSSI` / `A_REVOIR`). `reponse_attendue`
n'est renvoyée que si la réponse est fausse. `phase`, `lecon_atteinte` et `reformulation` sont `null`. Le `contenu` de
l'exercice doit contenir `reponses`, une liste non vide de chaînes ; sinon **409**, rien n'est enregistré. Le backend
enregistre la réponse, le score et la date sur `parcours_exercice` et vide `feedback_ia`.

**200** :

```json
{
  "statut": "A_REVOIR",
  "score_obtenu": 40,
  "mode_correction": "IA",
  "commentaire": "Votre texte doit être complété et corrigé.",
  "reponse_attendue": null,
  "explication": null,
  "points_forts": ["Vous reliez vos idées avec des connecteurs (mais, parce que, ensuite…)."],
  "erreurs": [{ "extrait": "j'ai allé", "correction": "je suis allé(e)", "explication": "« Aller » se conjugue avec l'auxiliaire être au passé composé." }],
  "conseil": "Développez davantage : écrivez au moins 25 mots."
}
```

- `reponse_attendue` : la bonne réponse, renvoyée seulement quand la réponse est fausse (correction automatique).
- `explication` : la règle ou la raison de la bonne réponse (correction automatique), renvoyée dans les deux cas.
- `points_forts`, `erreurs`, `conseil` : retour détaillé de l'IA (facultatifs, listes vides par défaut).
- `mode_correction` inconnu : refusé par le frontend, comme les autres énumérations.

#### Contrat v2 (US157) — retour de l'IA selon la leçon atteinte

> **Proposition côté frontend, à aligner sur le schéma Pydantic de US157-IA** (service IA). Les champs ne font
> qu'ajouter au contrat v1 : une correction `AUTOMATIQUE` est inchangée.

Quand `mode_correction` vaut `IA`, la réponse contient en plus :

| Champ | Type | Règle |
|---|---|---|
| `phase` | `PASSIVE` \| `ACTIVE` | **obligatoire** : phase du parcours au moment de la correction (`parcours.phase`, règle `services/phase_parcours.py`) |
| `lecon_atteinte` | entier ≥ 1 | **obligatoire** : `parcours.lecon_atteinte` transmise au service IA dans le contexte |
| `reformulation` | texte ou `null` | phase **active** seulement : la réponse de l'apprenant entièrement corrigée ; `null` en phase passive |

```json
{
  "statut": "A_REVOIR", "score_obtenu": 40, "mode_correction": "IA",
  "phase": "ACTIVE", "lecon_atteinte": 56,
  "commentaire": "Votre texte doit être complété et corrigé.",
  "points_forts": [], "erreurs": [{ "extrait": "j'ai allé", "correction": "je suis allé(e)", "explication": "…" }],
  "reformulation": "Samedi, je suis allé(e) au cinéma.",
  "conseil": "Comparez votre texte à la version corrigée, puis réécrivez-le sans la regarder."
}
```

Ce que la phase change dans le retour (le **score**, lui, ne dépend que de la réponse) :

| Phase | Leçons | `erreurs` | `reformulation` | Ton du `conseil` |
|---|---|---|---|---|
| `PASSIVE` | 1 à 49 | les **3 essentielles** au plus (grammaire avant forme) | `null` | relire, réécouter la leçon |
| `ACTIVE` | 50 et plus | toutes les erreurs relevées | le texte corrigé | réécrire, produire |

Le frontend affiche « Mode passif (leçon 23) : seules les erreurs essentielles sont relevées. » ou « Mode actif
(leçon 56) : votre texte est corrigé en détail. », puis la « Version corrigée » quand elle est fournie. Une
correction `IA` sans `phase` ou sans `lecon_atteinte`, ou avec une phase inconnue, est **refusée** (erreur de
contrat) ; pour une correction `AUTOMATIQUE`, ces champs sont ignorés.

**État backend (US157-BE)** — la route existe pour le format **`redaction`** (`backend/app/api/routes/parcours.py`) :
contrôle d'accès (parcours de l'apprenant connecté, sinon 404 ; rôle autre qu'apprenant : 403), leçon atteinte
(403), appel de `POST /correction/reponse-libre` du service IA avec `lecon_atteinte` dans le contexte, revalidation
du feedback (leçon, phase, extraits présents dans la réponse), puis enregistrement de `score_obtenu`,
`reponse_apprenant`, `feedback_ia` et `date_reponse` sur `parcours_exercice`. Rien n'est enregistré en cas d'échec.

| Statut | Cas |
|---|---|
| 409 | exercice mal configuré (`contenu` illisible, `consigne` ou `enonce` manquant) |
| 422 | `format` différent de celui de l'exercice, réponse vide, champ inconnu |
| 502 / 503 / 504 | feedback IA hors contrat ou incohérent / IA indisponible ou langue non prise en charge / délai dépassé |

Pas encore fait : les `modules` de `GET /parcours/en-cours` (modèle à décider).

Le backend enregistre la réponse et `score_obtenu` (`parcours_exercice`). L'apprenant peut refaire un exercice : la
dernière correction remplace la précédente, et la correction automatique vide `feedback_ia`.

> **Avancement de la leçon (US48, livré côté backend)** — règle retenue (décision produit) :
>
> | Rang de l'exercice dans la leçon | Poids |
> |---|---:|
> | 1 | 30 |
> | 2 | 30 |
> | 3 | 40 |
>
> Le poids dépend du **rang**, pas du format. **3 exercices par leçon** (QCM, réponse textuelle, écoute, prononciation,
> conversation, rédaction). Chaque exercice est noté sur 100 ; score de leçon = Σ (score × poids / 100), arrondi à l'entier
> le plus proche (moitié vers le haut). Seuls les rangs 1 à 3 comptent : un exercice de rang 4 ou plus n'a pas de poids.
>
> - Le score de leçon est recalculé **à chaque correction** d'un exercice de la leçon, dès que les rangs 1 à 3 ont un score.
> - Stockage (`progression_lecon`, une ligne par parcours et leçon) : `last_score` (dernier score de leçon calculé),
>   `best_score` (maximum atteint), `is_validated`. `attempt_count` est abandonné.
> - **La leçon est validée quand `best_score` ≥ 70.** Une leçon validée le reste, même si une reprise donne un score plus bas.
> - Seule la **leçon atteinte** peut être validée ; sa validation fait passer `lecon_atteinte` à la suivante, d'un pas.
> - Le seuil de 50 reste celui d'un exercice « réussi » (statut) : il ne valide pas la leçon.
>
> **Rattachement des exercices aux leçons** : chaque exercice du catalogue porte un `numero_lecon` (NULL = non rattaché).
> La génération rattache à la leçon de départ les exercices de cette leçon (ou sans leçon). À la validation de la leçon
> N, l'apprenant passe à N+1 et ses exercices lui sont rattachés, du plus facile au plus difficile (le rang suit la
> difficulté). Une leçon sans exercice ne peut pas être validée : il faut donc du contenu pour chaque leçon atteignable.
> Le contenu de démonstration couvre les leçons 1 à 7 (anglais, A1), à relire par l'équipe pédagogique.
>
> La progression par leçon est exposée dans `GET /parcours/en-cours` (champ `progressions`).

### `POST /parcours/{id_parcours}/bilan` — fin de session (US158)

Au terme d'une session de conversation, le frontend transmet l'historique récent au backend, qui demande au service
IA (`POST /bilan/session`) de relever **au plus trois erreurs récurrentes**, revalide la réponse puis l'enregistre.

Corps : `{ "historique": [{ "role": "assistant" | "apprenant", "contenu": "…" }] }` — 20 tours au plus (seuls les
derniers sont transmis), chaque message de 1 à 4 000 caractères, liste non vide.

**201** :

```json
{
  "id_bilan": 12, "id_parcours": 3, "code_langue": "fr", "niveau": "B1",
  "date_creation": "2026-12-08T17:30:00Z",
  "erreurs": [
    { "titre": "Accord du participe passé", "domaine": "Conjugaison", "exemple": "« j'ai acheter des pommes »",
      "conseil": "Relisez le participe passé des verbes en -er." }
  ]
}
```

| Statut | Cas |
|---|---|
| 201 | bilan enregistré ; `erreurs` peut être vide si la session ne montre pas d'erreur nette |
| 403 | rôle autre qu'apprenant |
| 404 | parcours inconnu ou appartenant à un autre apprenant |
| 422 | historique vide, rôle inconnu, message vide ou trop long |
| 502 | réponse du service IA hors contrat |
| 503 | service IA indisponible, ou langue/niveau non pris en charge ; rien n'est enregistré |
| 504 | délai du service IA dépassé ; rien n'est enregistré |

Le service IA reste sans état ; le frontend demande le bilan en parallèle de l'évaluation de la conversation, sans la
bloquer (une panne du bilan n'empêche pas de terminer la session). Côté frontend, les champs sont convertis par
`frontend/src/services/bilan.mapper.ts`.

**502/503/504** (IA indisponible ou trop lente) : le frontend garde la réponse et propose de la renvoyer.

## Chat apprenant (US67/US74) — rôle `APPRENANT`

Le navigateur n'appelle jamais `ia-service` : il passe uniquement par ces routes backend authentifiées. Le backend
borne l'historique à 20 tours, applique le quota de 20 échanges par session, appelle le service IA puis valide chaque
réponse avant de la renvoyer. L'agent qui parle à l'apprenant est le **tuteur IA**. La langue vient du parcours en
cours, sans sélecteur manuel : le message d'ouverture est dans cette langue, comme la synthèse vocale et la dictée.

Depuis US-IA-CHAT-05, les trois tâches (dialogue, correction, traduction) sont des **appels LLM distincts** ; le
frontend enchaîne les routes séparées ci-dessous. La traduction et l'explication françaises s'affichent hors du fil
dans un panneau à gauche (disposition TalkPal), et non dans la bulle du tuteur.

### `POST /chatbot/message`

Corps : `{ "message": "…", "identifiant_session": "<uuid>", "historique": [{ "role": "assistant", "contenu": "…" }] }`.
L'`identifiant_session` est généré par le frontend ; l'`historique` transmis reste borné à 20 tours.

Réponse `200` : `{ "reponse": "…", "corrections": [{ "extrait": "…", "correction": "…", "explication": "…" }],
"traduction": "…", "explication": "…", "quota_restant": 19, "version_prompt": "chatbot/conversation@1.2.0" }`.
`corrections`, `traduction` et `explication` restent présents pour compatibilité mais **ne sont plus consommés par le
frontend** : ils proviennent désormais des routes séparées. Le frontend lit `reponse` et `quota_restant`.

Erreurs : `403` (pas apprenant), `404` (aucun parcours : le détail du backend est affiché tel quel, avec un accès au
test de positionnement), `422` (langue/niveau non pris en charge), `429` (quota
dépassé), `502`/`503`/`504` (réponse IA invalide, indisponible ou lente — le frontend propose de renvoyer).

### `POST /chatbot/correction`

Corps identique à `/chatbot/message` : `{ "message": "…", "identifiant_session": "<uuid>", "historique": […] }`.

Réponse `200` : `{ "corrections": [{ "type": "grammaire", "extrait": "…", "correction": "…",
"explication": "…" }], "version_prompt": "chatbot/correction@1.0.0" }`. `extrait` est le libellé historique du
frontend ; il correspond au champ `erreur` du contrat interne de l'IA. La liste est vide si le message est correct et
contient au plus trois éléments ; elle s'affiche en marge sans interrompre la conversation.

Erreurs : `403`, `404`, `422` et `502`/`503`/`504` comme pour `/chatbot/message` (pas de quota consommé par cette route).

### `POST /chatbot/traduction`

Corps : `{ "identifiant_session": "<uuid>", "id_message": "<uuid>", "message": "…" }`. `id_message` est généré une
seule fois par réponse du tuteur par le frontend ; il sert de clé de cache au sein du service IA, qui peut répondre
sans nouvel appel LLM lors d'une demande identique.

Réponse `200` : `{ "id_message": "<uuid>", "traduction": "…", "explication": "…",
"version_prompt": "chatbot/traduction@1.0.0" }`. La dernière paire s'affiche dans le panneau latéral gauche, hors du
fil, sans remplacer la réponse du tuteur.

Erreurs : `403`, `404`, `422` (identifiant de message invalide) et `502`/`503`/`504`. Une panne de la traduction ne
supprime pas la réponse du tuteur : le frontend continue sans panneau.

### `POST /chatbot/exercice`

Corps : `{ "identifiant_session": "<uuid>", "type_erreur": "grammaire" | "orthographe" | "syntaxe",
"erreur": "…" }` ; `type_erreur` et `erreur` proviennent de la première correction affichée.

Réponse `200` : `{ "id_exercice": 42, "enonce": "…", "consigne": "…", "descripteur_id": "cecrl-a1-grammaire-1",
"niveau": "A1" }`. Le backend enregistre l'exercice en `brouillon` avec l'origine `systeme:ia_chat` et ne renvoie ni
score ni correction. Le niveau et le descripteur sont validés côté backend avant persistance.

Erreurs : `403`, `404` (aucun parcours), `422` (langue/niveau non pris en charge) et `502`/`503`/`504`.

### `DELETE /chatbot/session/{identifiant_session}`

Supprime l'historique et le quota de la session. Le journal anonymisé (durée, modèle, version, nombre de corrections)
reste conservé côté backend, sans texte brut.

## Ateliers et réservations

> Routes du backend : `backend/app/api/routes/ateliers.py` ; côté frontend : `ENDPOINTS.ateliers` dans `endpoints.ts`.
> **Branché**, conversions dans `src/services/atelier.mapper.ts` :
> - administration : page `/espace/admin/ateliers`, `src/services/ateliers.service.ts` ;
> - apprenant : pages `/espace/apprenant/ateliers` (« Mes ateliers ») et `/espace/apprenant/ateliers/reserver`
>   (catalogue), `src/services/reservations.service.ts`. Le catalogue appelle `GET /ateliers?statut=OUVERT&a_partir_du=<maintenant>`
>   (un atelier complet n'y figure pas) ; ses filtres de langue et de niveau viennent de `GET /diagnostic/langues`,
>   car `GET /langues` est réservé à l'administrateur.
> - formateur : page `/espace/formateur/ateliers` (« Mes ateliers »), `src/services/ateliers-formateur.service.ts` ;
>   la liste est complète (sans pagination), la recherche et le filtre de statut s'appliquent donc dans le navigateur.
>   Les inscrits viennent de `GET /ateliers/{id_atelier}/inscrits`, comme pour l'administrateur.
> Ateliers de conversation **en présentiel** (8 à 10 places), animés par un formateur. Toutes les dates sont en UTC
> (ISO 8601) ; le frontend les affiche et les saisit en heure d'Antananarivo (UTC+3, `src/lib/atelier.ts`) et envoie
> la date d'un atelier avec son fuseau (`2026-12-03T16:00:00+03:00`).

Règles appliquées par le backend :

- l'apprenant réserve une place si son niveau atteint le niveau requis, s'il n'a pas déjà réservé cet atelier ni un
  atelier qui le chevauche, et s'il reste une place. Pour l'instant, la réservation ne dépend **ni d'un abonnement ni
  d'un quota** : aucun abonnement n'est imputé et les codes `ABONNEMENT_INACTIF`, `QUOTA_EPUISE`, `LANGUE_NON_INCLUSE`
  et `HORS_PERIODE_ABONNEMENT` ne sont plus renvoyés (réservés au retour de la gestion des abonnements) ;
- niveau de l'apprenant : niveau estimé de son dernier test de positionnement **terminé** dans la langue de
  l'atelier ; sans test terminé, la réservation est refusée (`NIVEAU_INCONNU`, « Passez le test de positionnement. ») ;
- la réservation est confirmée immédiatement (pas de liste d'attente) ; on peut réserver jusqu'à l'heure de début ;
- l'apprenant annule au plus tard **24 h avant le début** (24 h pile comprises, D-AT-6) ; au-delà, refus 409
  `DELAI_ANNULATION_DEPASSE`. La place libérée redevient aussitôt réservable (pas de liste d'attente). Quand le
  centre annule un atelier, toutes ses réservations
  confirmées passent `ANNULEE`. Dans les deux cas, le backend enregistre l'auteur (`annulee_par`, non exposé) et la
  date (`date_annulation`) de l'annulation ;
- le statut et `places_restantes` sont **calculés** à partir des réservations confirmées (US57), jamais saisis :
  l'atelier est `COMPLET` dès que toutes les places sont prises et redevient `OUVERT` quand une place se libère
  (annulation ou capacité augmentée). Un atelier complet refuse toute réservation (409 `ATELIER_COMPLET`, pas de
  liste d'attente). `ANNULE` est définitif.

### Erreurs métier

Les refus métier ajoutent un champ `code` stable au format habituel :

```json
{ "detail": "Cet atelier est complet.", "code": "ATELIER_COMPLET" }
```

Le frontend affiche `detail` (message en français, sans détail technique) et peut adapter l'écran selon `code`.

| HTTP | `code` |
| --- | --- |
| 404 | `ATELIER_INTROUVABLE`, `RESERVATION_INTROUVABLE` (y compris la réservation d'un autre apprenant) |
| 409 | `ATELIER_COMPLET`, `DOUBLE_RESERVATION`, `CHEVAUCHEMENT_APPRENANT`, `CHEVAUCHEMENT_FORMATEUR`, `ATELIER_AVEC_RESERVATIONS`, `ANNULATION_IMPOSSIBLE`, `DELAI_ANNULATION_DEPASSE`, `ATELIER_NON_OUVERT` (atelier annulé), `ATELIER_PASSE` (déjà commencé ou passé) |
| 422 | `ABONNEMENT_INACTIF`, `QUOTA_EPUISE`, `LANGUE_NON_INCLUSE`, `HORS_PERIODE_ABONNEMENT`, `NIVEAU_INSUFFISANT`, `NIVEAU_INCONNU`, `FORMATEUR_LANGUE`, `NIVEAU_HORS_REFERENTIEL`, `CAPACITE_INVALIDE`, `SALLE_OBLIGATOIRE`, `LANGUE_INCONNUE`, `FORMATEUR_INTROUVABLE` |

Un rôle non autorisé reçoit **403** `{ "detail": "Droits insuffisants." }` (sans `code`) ; un champ inconnu ou mal
formé dans le corps reçoit la **422** de validation par défaut.

### Objet `Atelier`

```json
{
  "id_atelier": 3,
  "titre": "Small talk au quotidien",
  "description": "Engager et relancer une conversation simple.",
  "date_heure": "2026-12-03T13:00:00Z",
  "fin": "2026-12-03T14:30:00Z",
  "duree": 90,
  "salle": "S001",
  "statut": "OUVERT",
  "capacite_max": 8,
  "places_restantes": 5,
  "langue": { "code": "en", "libelle": "Anglais" },
  "niveau": { "code": "B1", "libelle": "Intermédiaire" },
  "formateur": { "id_user": 12, "nom": "RANDRIA", "prenom": "Hery" }
}
```

- `fin` = `date_heure` + `duree` minutes (calculée) ; `statut` : `OUVERT` | `COMPLET` | `ANNULE` ;
- `niveau` est le **niveau minimal requis** ; `places_restantes` = `capacite_max` − réservations confirmées.

### `GET /ateliers` — tout utilisateur connecté

Paramètres facultatifs : `code_langue`, `code_niveau`, `a_partir_du` (ISO 8601), `statut`, `page`, `page_size`
(10, 20 ou 50). **200** : `{ "items": [Atelier], "total": 6, "page": 1, "page_size": 10 }`, du plus proche au plus
lointain.

### `GET /ateliers/{id_atelier}` — tout utilisateur connecté

**200** : `Atelier` avec trois champs de plus, renseignés pour un apprenant et `null` pour les autres rôles :

```json
{
  "ma_reservation": { "id_reservation": 41, "statut": "CONFIRMEE" },
  "reservable": false,
  "raison_non_reservable": "DOUBLE_RESERVATION"
}
```

`raison_non_reservable` reprend le `code` d'erreur que renverrait la réservation (`null` si `reservable` est vrai).

### Objet `Reservation`

```json
{
  "id_reservation": 41,
  "id_atelier": 3,
  "statut": "CONFIRMEE",
  "date_reservation": "2026-11-26T08:15:00Z",
  "date_annulation": null,
  "atelier": {
    "id_atelier": 3, "titre": "Small talk au quotidien", "date_heure": "2026-12-03T13:00:00Z",
    "fin": "2026-12-03T14:30:00Z", "duree": 90, "salle": "S001", "statut": "OUVERT",
    "langue": { "code": "en", "libelle": "Anglais" }, "niveau": { "code": "B1", "libelle": "Intermédiaire" },
    "formateur": { "id_user": 12, "nom": "RANDRIA", "prenom": "Hery" }
  }
}
```

`statut` : `CONFIRMEE` | `ANNULEE` (`EN_ATTENTE` est réservé à une future liste d'attente). Le statut et les dates
sont décidés par le serveur : le client ne les envoie jamais.

### `POST /ateliers/{id_atelier}/reservations` — rôle `APPRENANT`

Corps vide. **201** : `Reservation`. Erreurs : voir le tableau ci-dessus ; aucune réservation n'est créée en cas de refus.

### `DELETE /reservations/{id_reservation}` — rôle `APPRENANT` (propriétaire)

Alias conservé : `POST /reservations/{id_reservation}/annuler` (même comportement).

Corps vide. **200** : `{ "reservation": Reservation, "quota_restitue": true | false | null }`.
`quota_restitue` vaut `null` lorsqu'aucun abonnement n'est associé à la réservation. Erreurs : **404**
`RESERVATION_INTROUVABLE` (y compris la réservation d'un autre apprenant), **409** `ANNULATION_IMPOSSIBLE` (déjà
annulée), **409** `DELAI_ANNULATION_DEPASSE` à moins de 24 h du début, avec le `detail` exact « L'annulation n'est
plus possible à moins de 24 h du début de l'atelier. ».

### `GET /reservations/mes` — rôle `APPRENANT`

Paramètres : `a_venir` (défaut `true`) et `limite` (1 à 50, défaut 20). Avec `a_venir=true` : réservations
confirmées des ateliers à venir, **les plus proches d'abord** (`limite=1` donne le bloc « prochain atelier ») ;
avec `a_venir=false` : toutes les réservations, les plus récentes d'abord. **200** : `[Reservation]`.

Le frontend en tire deux onglets : **À venir** (`a_venir=true`) et **Historique**, c'est-à-dire les réservations de
`a_venir=false` qui ne sont pas à venir (ateliers passés, réservations annulées).

### `POST /ateliers` — rôle `ADMINISTRATEUR` (permission `workshops:manage`)

```json
{
  "titre": "Small talk au quotidien",
  "description": "Engager et relancer une conversation simple.",
  "date_heure": "2026-12-03T13:00:00Z",
  "duree": 90,
  "capacite_max": 8,
  "salle": "S001",
  "id_formateur": 12,
  "code_langue": "en",
  "code_niveau": "B1"
}
```

**201** : `Atelier`. Le backend vérifie : date à venir, capacité de 8 à 10, salle non vide, niveau ouvert pour la
langue, formateur actif qui enseigne la langue et qui n'anime pas un autre atelier non annulé sur un créneau qui
chevauche (des ateliers bout à bout ne se chevauchent pas).

### `PATCH /ateliers/{id_atelier}` — rôle `ADMINISTRATEUR`

Mêmes champs, tous facultatifs (un champ `null` est ignoré). **200** : `Atelier`. Un atelier qui a des inscrits
n'accepte que `titre`, `description`, `salle` et `capacite_max` (jamais sous le nombre d'inscrits) ; sinon **409**
`ATELIER_AVEC_RESERVATIONS`. Un atelier annulé ou commencé n'est plus modifiable.

Un champ verrouillé est refusé même si sa valeur est inchangée : le frontend n'envoie donc que les champs modifiés
(`toAtelierPayload` dans `src/lib/atelier.ts`).

### `POST /ateliers/{id_atelier}/annuler` — rôle `ADMINISTRATEUR`

Corps vide. **200** : `Atelier` au statut `ANNULE` ; ses réservations confirmées sont annulées et leur quota restitué.
Rejouer l'appel ne change rien. **409** `ATELIER_PASSE` si l'atelier a déjà commencé.

### `GET /formateur/ateliers` — rôle `FORMATEUR`

**200** : ses seuls ateliers, avec le nombre d'inscrits :

```json
{ "a_venir": [{ "...Atelier": "...", "nombre_inscrits": 3 }], "passes": [] }
```

`a_venir` : du plus proche au plus lointain ; `passes` : du plus récent au plus ancien.

### `GET /ateliers/{id_atelier}/inscrits` — formateur de l'atelier ou `ADMINISTRATEUR`

**200** : apprenants dont la réservation est confirmée, triés par nom : `[{ "id_user": 7, "nom": "RAKOTO",
"prenom": "Rova" }]`. Jamais d'e-mail ni d'autre donnée personnelle. **403** pour un autre formateur ou un apprenant.

## Synthèse des erreurs récurrentes (US158-BE) — rôle `FORMATEUR`

> Routes implémentées dans `backend/app/api/routes/synthese.py`. Le LLM résume les erreurs depuis
> l'historique court du chat (agent mémoire, US159-IA) et le backend les persiste dans le profil de
> mémoire long terme de l'apprenant. La synthèse ci-dessous en retient les **trois erreurs les plus
> fréquentes**, les valide et les **sauvegarde** : le formateur la génère puis la relit avant la séance ;
> il reste décisionnaire de l'usage qui en est fait. Le branchement de la page formateur (US52) sur ces
> routes relève d'une sous-tâche frontend dédiée.

### `POST /formateur/apprenants/{id_apprenant}/synthese-erreurs`

Génère la synthèse depuis le profil de mémoire de l'apprenant et la sauvegarde (une synthèse courante par
apprenant ; régénérer la remplace). **200** :

```json
{
  "id_apprenant": 7,
  "erreurs": [
    { "type": "grammaire", "erreur": "we buy apples", "frequence": 9, "derniere_occurrence": "2026-11-18T10:00:00Z" }
  ],
  "date_generation": "2026-11-24T10:00:00Z"
}
```

`erreurs` : trois entrées au plus, triées par fréquence décroissante (puis occurrence la plus récente) ;
liste vide si le profil ne contient aucune erreur exploitable. **404** si l'identifiant ne désigne pas un
apprenant. **403** pour tout rôle autre que `FORMATEUR`.

### `GET /formateur/apprenants/{id_apprenant}/synthese-erreurs`

**200** : la synthèse sauvegardée, sans régénération. **404** si l'apprenant est inconnu ou si aucune
synthèse n'a encore été générée pour lui. **403** pour tout rôle autre que `FORMATEUR`.

## Contenus pédagogiques du formateur (USPxx) — rôle `FORMATEUR` — **proposition, non implémentée**

> Le frontend utilise aujourd'hui des données simulées (`frontend/src/lib/contenus/mock-service.ts`) derrière
> l'interface `ContenusService` (`frontend/src/lib/contenus/service.ts`). Les routes ci-dessous en sont la traduction
> directe ; elles ne figurent pas encore dans `frontend/src/services/endpoints.ts`. Les brancher demande une
> implémentation HTTP de `ContenusService` (avec un `contenus.mapper.ts` pour le `snake_case`), choisie dans
> `frontend/src/hooks/useContenus.ts`. Règles RG-GP-01 à RG-GP-10 : [`../gestion-pedagogique.md`](../gestion-pedagogique.md).
>
> Points à trancher avec le backend : codes de permission du formateur (voir
> [`../fonctionnalites/09-gestion-pedagogique.md`](../fonctionnalites/09-gestion-pedagogique.md), §2) ; une activité
> est-elle un `exercice` de la banque unique (D1, `usage = parcours`, D3) ; `framework` CECRL/HSK du niveau (D6).

Le backend **revalide** toutes les règles (le frontend les applique aussi, mais ne fait pas foi). Les
identifiants sont des chaînes côté frontend : un entier sérialisé convient.

### Champs communs

`statut` : `BROUILLON` | `PUBLIE` | `ARCHIVE` (Brouillon → Publié → Archivé, sans retour en arrière ; `ARCHIVE`
seulement par la route `/archiver`). Traçabilité (RG-GP-10), posée par le backend à partir du JWT :

```json
{ "cree_par": "Hery RANDRIA", "cree_le": "2026-11-24T10:00:00Z", "modifie_par": "Hery RANDRIA", "modifie_le": "2026-11-24T10:00:00Z" }
```

### `GET /contenus/langues`

Toutes les langues, avec leurs niveaux ouverts et leurs compteurs (toutes les entités, archivées comprises).

```json
[
  {
    "code": "zh",
    "libelle": "Mandarin",
    "niveaux": [{ "id_niveau": 7, "code": "HSK 1", "referentiel": "HSK" }],
    "compteurs": { "modules": 1, "lecons": 8, "activites": 48, "parcours": 1 }
  }
]
```

Une langue sans niveau (`niveaux: []`) reste listée : le frontend y interdit toute création.

### Listes : `GET /contenus/{code}/modules`, `/lecons`, `/activites`, `/parcours`

| Paramètre | Rôle |
| --- | --- |
| `search` | Titre (consigne pour une activité), insensible à la casse et aux accents |
| `statut` | Filtre par statut |
| `id_lecon` | `/activites` seulement : activités d'une leçon |

**200** : tableau complet, non paginé (tri : `ordre` pour modules et leçons ; ordre de la leçon puis type pour les
activités ; titre pour les parcours). **404** langue inconnue.

### Objets

Chaque objet porte aussi les quatre champs de traçabilité ci-dessus.

```json
// Module
{ "id": "12", "code_langue": "en", "titre": "Module 1", "ordre": 1, "statut": "PUBLIE" }

// Leçon (phase Assimil calculée par le frontend : passive de 1 à 49, active à partir de 50)
{ "id": "40", "code_langue": "en", "id_module": "12", "id_niveau": 1, "titre": "Leçon 1", "ordre": 1,
  "description": "", "statut": "PUBLIE" }

// Activité ; caracteres, pinyin, tons_attendus : langue zh seulement (chaînes vides sinon)
{ "id": "301", "code_langue": "zh", "id_lecon": "41", "type": "QCM", "competence": "LECTURE", "difficulte": 2,
  "consigne": "…", "contenu": "…", "critere_correction": "", "emplacement_media": "", "caracteres": "", "pinyin": "",
  "tons_attendus": "", "statut": "BROUILLON" }

// Parcours : éléments ordonnés
{ "id": "7", "code_langue": "en", "titre": "Parcours A1", "id_niveau_cible": 1, "statut": "PUBLIE",
  "elements": [{ "type": "lecon", "id": "40" }, { "type": "activite", "id": "301" }] }
```

- `type` d'activité (D5) : `QCM`, `ASSOCIATION`, `TEXTE_A_TROUS`, `VRAI_FAUX_NON_MENTIONNE`, `REMISE_EN_ORDRE`,
  `PRODUCTION_LIBRE`. `competence` : `LECTURE`, `ECOUTE`, `ECRITURE`, `ORAL`. `difficulte` : 1 à 5.
- `emplacement_media` : texte décrivant l'emplacement attendu d'un fichier audio ou image (aucun téléversement ; D7).

### `GET /contenus/{modules|lecons|activites|parcours}/{id}`

**200** : l'objet. **404** inconnu.

### `POST /contenus/{code}/{modules|lecons|activites|parcours}`

Corps : l'objet sans `id`, `code_langue` ni traçabilité. **201** : l'objet créé.

### `PATCH /contenus/{modules|lecons|activites|parcours}/{id}`

Champs modifiés seulement ; `elements` d'un parcours remplace toute la liste. **200** : l'objet à jour.
**409** si l'élément est archivé (il ne se modifie plus).

### `POST /contenus/{modules|lecons|activites|parcours}/{id}/archiver`

**204**. **409** déjà archivé.

### `DELETE /contenus/{modules|lecons|activites|parcours}/{id}`

**204**. **409** si l'élément est utilisé (RG-GP-08) : leçon ou activité présente dans un parcours, module qui
contient des leçons, leçon qui contient des activités.

### Erreurs de règles (création, modification)

| Code | Cas |
| --- | --- |
| **409** | Numéro d'ordre déjà utilisé dans la langue (RG-GP-01) |
| **422** | Niveau hors de la langue (RG-GP-02) ; leçon publiée sans activité publiée (RG-GP-03) ; production libre sans critère (RG-GP-04) ; parcours vide (RG-GP-05) ; élément archivé ajouté (RG-GP-06) ; parcours publié avec un élément non publié (RG-GP-07) ; transition de statut interdite ; langue sans niveau |

Pour afficher l'erreur sous le bon champ, le frontend attend `detail` en texte et, si possible, `champs` :
`{ "detail": "Le formulaire contient des erreurs.", "champs": { "ordre": "Le numéro 1 est déjà utilisé…" } }`
(noms de champs en `snake_case`, convertis par le mapper).
