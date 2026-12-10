# US58 — Réservation d'un atelier par un apprenant

## Périmètre

En tant qu'apprenant, je réserve un atelier pour pratiquer l'oral, dans la limite de la capacité de la séance.

Route : `POST /api/v1/ateliers/{id_atelier}/reservations`, réservée au rôle `APPRENANT`, corps vide. Le serveur décide du statut, des dates et de l'association éventuelle à un abonnement ; le client ne les envoie jamais.

## Décisions appliquées

- **D-AT-2 (actée en US57)** : à capacité atteinte, la réservation est **refusée en 409** `ATELIER_COMPLET`. Il n'y a pas de liste d'attente, donc ni statut `en_attente` ni `rang_attente`. Le code `EN_ATTENTE` reste réservé pour plus tard.
- **D-AT-3 (livrée en US57)** : pas d'abonnement ni de quota exigés. Le retrait de l'abonnement, d'abord préparé ici, a été livré par l'US57.

## Comportement (US58-ST1 à ST3)

| Situation | Réponse |
|---|---|
| Place disponible et règles respectées | **201** : réservation `CONFIRMEE`, `date_reservation` enregistrée par le serveur. L'atelier passe `COMPLET` à la dernière place. |
| Atelier complet (capacité atteinte) | **409** `ATELIER_COMPLET`, aucune ligne créée |
| Atelier inexistant | **404** `ATELIER_INTROUVABLE` |
| Atelier annulé ou déjà commencé | **409** `ATELIER_NON_OUVERT` ou `ATELIER_PASSE` |
| Déjà réservé, ou créneau qui chevauche un autre atelier réservé | **409** `DOUBLE_RESERVATION` ou `CHEVAUCHEMENT_APPRENANT` (US57) |
| Niveau insuffisant ou inconnu | **422** `NIVEAU_INSUFFISANT` ou `NIVEAU_INCONNU` |
| Autre rôle qu'apprenant, ou sans jeton | **403**, ou **401** sans jeton |

Une place libérée par une annulation redevient immédiatement réservable.

### Concurrence (ST3)

Tout se fait dans une seule transaction ([services/ateliers.py](../../backend/app/services/ateliers.py), `reserver`) :

1. La ligne de l'atelier est verrouillée (`SELECT … FOR UPDATE`). Les réservations concurrentes d'un même atelier sont donc traitées l'une après l'autre, et le comptage des confirmées suivi de l'insertion ne peut pas être doublé.
2. La ligne de l'apprenant est verrouillée. Deux requêtes simultanées du même apprenant ne peuvent donc créer ni doublon ni chevauchement.
3. En dernier filet, l'index unique partiel `uq_reservation_active` sur (apprenant, atelier) protège contre un doublon actif.

Résultat : des appels simultanés ne dépassent jamais `capacite_max`.

## Tests (ST4)

Fichier [test_reservation_ateliers.py](../../backend/tests/test_reservation_ateliers.py) :

- **Réservation confirmée** : 201, statut `CONFIRMEE`, `date_reservation` au moment de l'appel, une place de moins.
- **Scénario BDD d'un atelier complet de 10 places** : étant donné 10 places réservées, quand je réserve, alors j'obtiens 409 `ATELIER_COMPLET`, aucune réservation n'est créée, aucune n'est mise `EN_ATTENTE`, et l'atelier affiche `COMPLET` avec 0 place.
- **Place libérée** : après l'annulation d'un inscrit, la réservation d'un autre apprenant est acceptée.
- **Erreurs** : 404 si l'atelier n'existe pas, 409 s'il est annulé ou déjà commencé.
- **Concurrence** : 12 apprenants réservent en même temps un atelier de 10 places. Il y a exactement 10 confirmations et 2 refus `ATELIER_COMPLET`, et l'atelier passe `COMPLET`. Le test est stable sur des passages répétés.

Ces tests complètent ceux qui existent déjà : la concurrence sur la dernière place et sur un même apprenant ([test_ateliers_service.py](../../backend/tests/test_ateliers_service.py)), ainsi que les droits et la disponibilité ([test_ateliers_api.py](../../backend/tests/test_ateliers_api.py)).
