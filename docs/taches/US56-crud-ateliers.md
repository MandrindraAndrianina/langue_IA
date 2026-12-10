# US56 — CRUD des ateliers

## Périmètre

La gestion des ateliers reste réservée à l'administrateur. Le contrôle conserve la permission `workshops:manage` et vérifie aussi le rôle `ADMINISTRATEUR`. La « suppression » utilise l'annulation logique déjà existante afin de préserver les réservations et l'historique.

## Décisions actées avec le PO (US56-ST1, 2026-12-09)

- **D-AT-1 — Création et réaffectation** : réservées à l'**administrateur** (permission `workshops:manage` et rôle `ADMINISTRATEUR`). Il crée, modifie, réaffecte et annule les ateliers. Le formateur consulte ses ateliers et leurs inscrits, sans les gérer.
- **D-AT-4 — Annulation** : l'atelier passe `ANNULE` et chacune de ses réservations confirmées passe `ANNULEE`. La trace est enregistrée en base sur la réservation : `annulee_par` (auteur) et `date_annulation`. L'auteur est l'administrateur qui annule l'atelier, ou l'apprenant qui annule sa propre réservation. Si l'annulation est rejouée, la trace d'origine n'est pas écrasée.
- **D-AT-7 — Lieu** : texte libre (champ `salle`, obligatoire, 100 caractères au plus), sans référentiel de salles.
- **Capacité** : on garde la règle du centre, de 8 à 10 places (contrainte `ck_atelier_capacite_8_10`), plus stricte que la règle « capacité > 0 » de l'US. Une capacité inférieure au nombre de réservations confirmées est refusée.
- **Codes HTTP** : on garde le contrat existant, `{detail, code}` en 422 (validation) ou 409 (conflit d'état), au lieu du 400 de l'US. Le frontend gère déjà ces réponses.
- **Hors périmètre** : abonnement et quota. La réservation sans abonnement relève de l'US58 ([fiche](US58-reservation-ateliers.md)), livrée sur sa propre branche.

## État existant conservé

- Modèle, schémas de validation et routes de consultation, création, modification et annulation : [modèle Atelier](../../backend/app/models/ateliers.py), [schémas](../../backend/app/schemas/ateliers.py), [routes](../../backend/app/api/routes/ateliers.py).
- Validation de disponibilité du formateur, de la langue, du niveau, de la date, de la capacité et de la salle : [service ateliers](../../backend/app/services/ateliers.py).
- Formulaire admin qui affiche les erreurs de l'API et permet de corriger les champs : [AtelierPanel.tsx](../../frontend/src/components/admin/ateliers/AtelierPanel.tsx).

## Changements US56

- Contrôle explicite du rôle administrateur, en plus de `workshops:manage`.
- Verrouillage de la ligne du formateur pendant la vérification des chevauchements et l'écriture, pour sérialiser les créations et modifications concurrentes de ce formateur.
- D-AT-4 : nouvelle colonne `reservation.annulee_par`, clé étrangère vers `utilisateur` qui passe à NULL si l'utilisateur est supprimé (migration `20261209_res_annulee_par`). Elle est renseignée par `annuler_reservation` (l'apprenant) et par `annuler_atelier(..., id_auteur=...)` (l'administrateur connecté).
- La migration suit directement `20261201_certif_formateur`, la tête de `develop`. Celle de l'US58 (`20261209_res_abonnement_null`) se place après elle.

## Fichiers de tests

- [Tests API ateliers](../../backend/tests/test_ateliers_api.py)
- [Tests service ateliers](../../backend/tests/test_ateliers_service.py)
- [Tests du back-office](../../frontend/src/components/admin/ateliers/__tests__/AteliersView.test.tsx)

## Validation (2026-12-09, sur `develop` + US56 seule)

- `pytest` backend complet avec couverture : vert, 95,84 % (seuil 70 %). Il couvre les règles 1 (chevauchement formateur, y compris deux créations concurrentes) et 5 (capacité jamais sous le nombre de confirmées), le refus pour un formateur même doté de `workshops:manage`, et la trace de l'auteur et de la date d'annulation (par l'administrateur et par l'apprenant, avec un second appel qui n'écrase pas la trace).
- `ruff check` et `ruff format --check` (0.8.4) : réussis sur les fichiers modifiés.
- Jest `src/components/admin/ateliers` : 8 tests réussis.

Aucune route DELETE physique ni fonctionnalité d'une autre User Story n'a été ajoutée.
