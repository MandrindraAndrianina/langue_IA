# US57 — Vérification de la disponibilité des ateliers

## Périmètre

Le système vérifie la disponibilité d'un atelier avant toute réservation (places, capacité, unicité, droits d'accès) afin d'éviter les conflits. Couche : back (service de disponibilité).

## Décisions actées avec le PO (US57-ST1, 2026-12-10)

- **D-AT-2 — Capacité atteinte** : pas de liste d'attente. Réserver un atelier complet est refusé avec une erreur **409** `ATELIER_COMPLET`. Le statut de réservation `EN_ATTENTE` reste réservé à une future liste d'attente, reportée.
- **D-AT-3 — Pas de quota avant le Sprint 9** : la réservation ne dépend ni d'un abonnement ni d'un quota. Aucun abonnement n'est imputé (`reservation.id_abonnement` devient nullable) et les codes `ABONNEMENT_INACTIF`, `QUOTA_EPUISE`, `LANGUE_NON_INCLUSE` et `HORS_PERIODE_ABONNEMENT` ne sont plus renvoyés. Ce retrait, d'abord préparé pour l'US58, est livré par l'US57.
- **Cloisonnement par rôle** : réponse **403** pour tout accès hors périmètre de rôle (réservation et « mes réservations » réservées à l'apprenant ; gestion des ateliers réservée à l'administrateur ; inscrits d'un atelier visibles par son formateur et par l'administrateur seulement).
- **Exception justifiée** : la réservation d'un autre apprenant renvoie **404** `RESERVATION_INTROUVABLE`, et non 403, pour ne pas révéler son existence (pratique OWASP).

## Règles de disponibilité appliquées

Ordre des contrôles avant une réservation ([services/ateliers.py](../../backend/app/services/ateliers.py), `_verifier_reservation`) :

1. L'atelier n'est pas annulé (`ATELIER_NON_OUVERT`) et n'a pas commencé (`ATELIER_PASSE`).
2. Le niveau de l'apprenant atteint le niveau requis (`NIVEAU_INCONNU`, `NIVEAU_INSUFFISANT`).
3. Unicité : pas déjà de réservation active sur cet atelier (409 `DOUBLE_RESERVATION`), avec en dernier filet l'index unique partiel `uq_reservation_active`. L'apprenant n'a pas non plus d'atelier qui chevauche celui-ci (409 `CHEVAUCHEMENT_APPRENANT`).
4. Places : le nombre de réservations confirmées est inférieur à la capacité (409 `ATELIER_COMPLET`).

Concurrence : la ligne de l'atelier est verrouillée pendant la réservation et l'annulation (pas de sur-réservation), et celle de l'apprenant pendant ses réservations (pas de doublon ni de chevauchement entre deux requêtes simultanées).

## Changements US57

- **Statut calculé (ST2)** : la nouvelle règle pure `statut_disponibilite` ([regles_ateliers.py](../../backend/app/services/regles_ateliers.py)) calcule `OUVERT`, `COMPLET` ou `ANNULE` à partir de la capacité et des réservations confirmées. Les réponses `AtelierOut` (liste, détail, administration, espace formateur) l'utilisent avec `places_restantes`. Le statut enregistré reste mis à jour à chaque réservation, annulation ou modification de capacité (il sert au filtre `statut`), mais l'API ne dépend plus de lui. Aucun schéma d'entrée n'accepte le statut.
- **Pas de quota (D-AT-3)** : réservation sans abonnement. Migration `20261209_res_abonnement_null` (`reservation.id_abonnement` nullable, placée après `20261210_presence`) ; `quota_restitue` vaut `null` pour une réservation sans abonnement. Côté frontend : messages d'annulation et mock de démonstration sans quota.
- **Unicité (ST3) et cloisonnement (ST4)** : les règles existaient déjà ; elles sont maintenant couvertes de bout en bout par des tests API.
- Contrat frontend mis à jour (règles de la section « Ateliers et réservations »).

## Matrice d'accès (ST4)

| Route | Apprenant | Formateur | Administrateur |
|---|---|---|---|
| `GET /ateliers`, `GET /ateliers/{id}` | ✅ | ✅ | ✅ |
| `POST /ateliers`, `PATCH /ateliers/{id}`, `POST /ateliers/{id}/annuler` | 403 | 403 (même avec `workshops:manage`) | ✅ |
| `POST /ateliers/{id}/reservations`, `GET /reservations/mes` | ✅ | 403 | 403 |
| `POST /reservations/{id}/annuler` | ✅ la sienne ; 404 pour celle d'un autre | 403 | 403 |
| `GET /formateur/ateliers` | 403 | ✅ les siens | 403 |
| `GET /ateliers/{id}/inscrits` | 403 | ✅ ses ateliers ; 403 sinon | ✅ |

Sans jeton : 401.

## Tests (ST5)

- Règle pure : `TestStatutDisponibilite` ([test_regles_ateliers.py](../../backend/tests/test_regles_ateliers.py)).
- API, `TestDisponibilite` ([test_ateliers_api.py](../../backend/tests/test_ateliers_api.py)) :
  - le statut est COMPLET même s'il est resté OUVERT en base, et la réservation est alors refusée en 409 ;
  - les places restantes suivent les réservations et les annulations ;
  - une double réservation active donne 409 sans créer de ligne ;
  - le cloisonnement par rôle donne bien 403.
- Service : réservation sans abonnement ni quota, un atelier complet rouvert quand on augmente sa capacité, concurrence ([test_ateliers_service.py](../../backend/tests/test_ateliers_service.py)).
- Frontend : `MesAteliersView` et le mock de réservation, sans quota.
- Migration : le test de réversibilité de l'US65 ([test_presence_ateliers.py](../../backend/tests/test_presence_ateliers.py)) rattache un abonnement à sa réservation avant le downgrade. Il traverse désormais `20261209_res_abonnement_null`, qui refuse à juste titre de rétablir `NOT NULL` tant qu'une réservation n'a pas d'abonnement.
