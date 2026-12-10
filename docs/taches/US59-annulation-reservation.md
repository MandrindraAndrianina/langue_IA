# US59 — Annulation d'une réservation par l'apprenant

## Périmètre

En tant qu'apprenant, j'annule ma réservation pour libérer ma place au profit d'un autre inscrit.

Route : `DELETE /api/v1/reservations/{id_reservation}`, réservée au rôle `APPRENANT` et à la réservation qui lui appartient. L'ancienne route `POST /api/v1/reservations/{id_reservation}/annuler` reste un alias, avec le même comportement.

## Décisions actées avec le PO (US59-ST1, 2026-12-10)

- **D-AT-6 — Délai d'annulation : 24 h.** L'apprenant annule au plus tard 24 h avant le début de l'atelier, 24 h pile comprises. Au-delà, la demande est refusée en **409** `DELAI_ANNULATION_DEPASSE`, avec le message explicite « L'annulation n'est plus possible à moins de 24 h du début de l'atelier. ». Le délai est fixé dans `DELAI_ANNULATION` ([services/ateliers.py](../../backend/app/services/ateliers.py)) et repris dans `DELAI_ANNULATION_MS` ([lib/reservation.ts](../../frontend/src/lib/reservation.ts)).
- **Route** : `DELETE` est ajoutée conformément à l'US, et `POST …/annuler` est conservée pour ne rien casser. Le frontend utilise désormais `DELETE`.
- **ST4 — Repêchage depuis la liste d'attente : hors périmètre**, par cohérence avec D-AT-2 (US57 : pas de liste d'attente). La place libérée redevient immédiatement réservable par n'importe quel apprenant. Le repêchage par `rang_attente` avec délai de confirmation sera traité avec la liste d'attente.

## Comportement (ST2, ST3)

| Situation | Réponse |
|---|---|
| Réservation confirmée, au moins 24 h avant le début | **200** `{ reservation, quota_restitue }`. La réservation passe `ANNULEE`, avec `date_annulation` et `annulee_par` (D-AT-4) enregistrés. |
| Moins de 24 h avant le début, ou séance commencée | **409** `DELAI_ANNULATION_DEPASSE` (message explicite). La réservation reste `CONFIRMEE`. |
| Réservation déjà annulée | **409** `ANNULATION_IMPOSSIBLE` |
| Réservation inexistante ou appartenant à un autre apprenant | **404** `RESERVATION_INTROUVABLE` (son existence n'est pas révélée) |
| Formateur ou administrateur | **403** ; **401** sans jeton |

Libération de la place : dans la même transaction, avec la ligne de l'atelier verrouillée, le statut enregistré de l'atelier est remis à jour (`COMPLET` → `OUVERT`). `places_restantes` et le statut exposés sont recalculés à partir des réservations confirmées (US57).

## Frontend (cohérent avec l'existant)

- « Mes ateliers » ([ReservationsTable.tsx](../../frontend/src/components/apprenant/ateliers/ReservationsTable.tsx)) : l'action « Annuler » n'est proposée que pour une réservation confirmée à plus de 24 h du début. À moins de 24 h, la mention « Annulation impossible à moins de 24 h » apparaît sous le statut, dans le même style que « Atelier annulé par le centre ».
- Si le délai expire pendant que la confirmation est ouverte, le refus 409 du backend s'affiche dans la boîte de dialogue, comme les autres erreurs.
- Le service appelle `DELETE` ([reservations.service.ts](../../frontend/src/services/reservations.service.ts), [endpoints.ts](../../frontend/src/services/endpoints.ts)). Le mock de démonstration applique le même délai, avec le même message.
- `quotaSeraRestitue` et `DELAI_RESTITUTION_MS`, qui ne servaient plus depuis D-AT-3, sont remplacés par `peutAnnuler` (délai) et `annulationHorsDelai`.

## Tests (ST5)

- **Règle 3 (annulation et libération de la place)** : [test_annulation_reservation.py](../../backend/tests/test_annulation_reservation.py) vérifie :
  - le `DELETE` répond 200 et persiste le statut `ANNULEE`, la date et l'auteur ;
  - la place revient (8 places restantes) ;
  - un atelier complet redevient `OUVERT` et réservable ;
  - l'alias `POST` fonctionne toujours.
- **Règle 4 (délai D-AT-6)** :
  - refus 409 avec le message exact, sans modifier la réservation ;
  - bornes vérifiées : 25 h et 24 h pile acceptées ; 24 h moins une seconde, le début et la séance commencée refusés.
- **Refus** : déjà annulée (409), autre apprenant ou réservation inexistante (404), formateur ou administrateur (403), sans jeton (401).
- **Tests existants adaptés** ([test_ateliers_service.py](../../backend/tests/test_ateliers_service.py)) : une annulation à moins de 24 h est désormais refusée.
- **Frontend** :
  - `peutAnnuler` et `annulationHorsDelai`, bornes des 24 h ;
  - « Mes ateliers » : pas d'action « Annuler » et mention affichée à moins de 24 h, refus du backend affiché dans la confirmation ;
  - service `DELETE /reservations/{id}`.
