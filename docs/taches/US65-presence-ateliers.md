# US65 — Tables des ateliers, des réservations et des présences

## Périmètre

Cette US persiste les données des ateliers, des réservations et du **suivi de participation**. Les tables `atelier` et `reservation` existent déjà (migrations `20261015_schema_initial`, `20261126_ateliers_reserv` et `20261209_res_annulee_par`) : elles sont conservées et vérifiées. La table `presence` est créée.

**Hors périmètre (décision PO du 2026-12-10)** : les ressources pédagogiques d'atelier, à savoir `ressource_atelier`, `exercice_atelier` et `tentative_atelier` (« section 2 bis », US65-ST2). Elles seront traitées plus tard.

## Schéma relationnel

```text
langue 1 ──── n atelier n ──── 1 niveau          (niveau requis, dans le référentiel de la langue)
                │  n
                │  └──── 1 formateur              (« animé par »)
                │ 1
                n
           reservation n ──── 1 apprenant
                │ 1  └─────── 1 abonnement        (rendu optionnel par l'US58)
                │
              0..1
            presence n ──── 0..1 utilisateur      (saisi_par : formateur qui a saisi)
```

### `atelier` (existante)

| Colonne | Type | Contraintes |
|---|---|---|
| `id_atelier` | SERIAL | PK |
| `titre`, `description` | VARCHAR(150), TEXT | non nuls |
| `date_heure` | TIMESTAMPTZ | début (UTC), indexé |
| `duree` | INTEGER | `ck_atelier_duree_positive` : > 0 (minutes) |
| `capacite_max` | INTEGER | `ck_atelier_capacite_8_10` : de 8 à 10 places (règle du centre, donc > 0) |
| `salle` | VARCHAR(100) | lieu en texte libre (D-AT-7), `ck_atelier_salle_non_vide` |
| `statut` | SMALLINT | `StatutAtelier` : OUVERT=1, COMPLET=2, ANNULE=3 |
| `id_langue` | FK `langue` | RESTRICT |
| `id_niveau` | FK `niveau` | RESTRICT (`fk_atelier_id_niveau_niveau`) : un niveau utilisé ne peut pas être supprimé |
| `id_formateur` | FK `formateur` | RESTRICT |

Index : `ix_atelier_formateur_date` (formateur, date), `ix_atelier_langue_niveau` (langue, niveau).

### `reservation` (existante)

| Colonne | Type | Contraintes |
|---|---|---|
| `id_reservation` | SERIAL | PK |
| `id_apprenant` | FK `apprenant` | CASCADE, indexé |
| `id_atelier` | FK `atelier` | RESTRICT, indexé |
| `id_abonnement` | FK `abonnement` | RESTRICT |
| `date_reservation` | TIMESTAMPTZ | `now()` par défaut |
| `date_annulation` | TIMESTAMPTZ | `ck_reservation_annulation_coherente` : renseignée si et seulement si le statut est ANNULEE ; `ck_reservation_dates_ordonnees` |
| `annulee_par` | FK `utilisateur` | SET NULL : auteur de l'annulation (US56, D-AT-4) |
| `statut` | SMALLINT | `StatutReservation` : CONFIRMEE=1, ANNULEE=2, EN_ATTENTE=3 |

Unicité d'une réservation active : l'index unique partiel `uq_reservation_active` porte sur (apprenant, atelier) quand le statut est différent d'ANNULEE. Une nouvelle réservation reste possible après une annulation.

### `presence` (créée, migration `20261210_presence`)

| Colonne | Type | Contraintes |
|---|---|---|
| `id_presence` | SERIAL | PK |
| `id_reservation` | FK `reservation` | **UNIQUE** (`presence_id_reservation_key`, une présence au plus par réservation), CASCADE |
| `statut_presence` | SMALLINT | `StatutPresence` : PRESENT=1, ABSENT=2, EXCUSE=3, NON_RENSEIGNE=4 (valeur par défaut) ; `ck_presence_statut_connu` |
| `date_saisie_presence` | TIMESTAMPTZ | date d'enregistrement de la présence, `now()` par défaut |
| `saisi_par` | FK `utilisateur` | formateur qui a enregistré la présence ; SET NULL ; indexé (`ix_presence_saisi_par`) |

Choix de modélisation :
- **Relation 1:1 avec la réservation.** L'atelier s'obtient par `reservation.id_atelier`, sans duplication de clé ni risque d'incohérence. Sans ligne de présence, la participation est considérée comme `NON_RENSEIGNE`.
- **Codes stockés en SMALLINT.** Comme pour les autres statuts, ils sont exposés en texte et ne doivent jamais changer ([enums.py](../../backend/app/models/enums.py)).
- **Effets des suppressions.** Supprimer une réservation supprime sa présence. Supprimer le compte de l'auteur de la saisie conserve la présence, avec `saisi_par` à NULL.

## Stockage

Aucune de ces tables ne stocke de fichier binaire, ni en base ni dans Redis : uniquement des identifiants, des statuts, des dates et du texte court.

## Fichiers

- Modèle : [ateliers.py](../../backend/app/models/ateliers.py) (`Presence`), [enums.py](../../backend/app/models/enums.py) (`StatutPresence`), [__init__.py](../../backend/app/models/__init__.py).
- Migration : [20261210_presence_ateliers.py](../../backend/alembic/versions/20261210_presence_ateliers.py), placée après `20261209_res_annulee_par`.
- Tests : [test_presence_ateliers.py](../../backend/tests/test_presence_ateliers.py).

## Tests (US65-ST3)

- Présence : valeurs par défaut, saisie par le formateur, une seule présence par réservation, statut inconnu refusé, réservation inconnue refusée, suppression en cascade avec la réservation, `saisi_par` mis à NULL à la suppression du compte.
- Intégrité des ateliers : un niveau utilisé ne peut pas être supprimé, une capacité de 0, 7 ou 11 est refusée, une seule réservation active par apprenant et par atelier.
- Migration : `downgrade` vers `20261209_res_annulee_par` retire `presence` sans toucher aux réservations ; `upgrade head` la recrée avec ses contraintes, ses clés étrangères et leurs règles de suppression.

## Validation (2026-12-10, sur `develop` + US56 + US65)

- `pytest` backend complet avec couverture : 574 tests réussis, couverture 95,85 % (seuil 70 %), dont les 13 tests de `test_presence_ateliers.py`.
- `alembic check` : le modèle `Presence` et la migration correspondent.
- `ruff check` et `ruff format --check` (0.8.4) : réussis.
