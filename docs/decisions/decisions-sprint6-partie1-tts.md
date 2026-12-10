# Décisions Sprint 6, partie 1 : synthèse vocale (TTS) pour le chat

**Projet :** La Digithèque, Centre Langues IA
**Document :** fiche de validation des décisions D-TTS-1 à D-TTS-5
**Préparé et validé par :** ANDRIAMIHAJA Ainanirina Fanatenana (chef technique)
**Date de validation :** 04 / 12 / 2026
**Mise à jour :** 05 / 12 / 2026
**Base de validation :** décisions validées par le chef technique. Le Product Owner est informé à son retour ; cette information n'est pas bloquante et ne vaut pas ratification de sa part.

> **Session de validation du 05/12/2026** : les décisions D-TTS-1 à D-TTS-5 sont validées par le chef
> technique. Les précisions de D-TTS-3 et les décisions complémentaires (numéros US163 à US169, socle T2/T3
> inclus dans le lot) sont consignées ci-dessous. Le Product Owner, indisponible, sera informé à son retour ;
> il n'est pas marqué comme validateur ou signataire.

---

## 1. Pourquoi ce document

Le lot « synthèse vocale » permet à l'apprenant d'écouter la réponse de l'agent Chatbot. Les décisions
**D-TTS-1 à D-TTS-4** sont désormais marquées **VALIDÉE** ; la décision **D-TTS-5** est validée mais reste
optionnelle.

**Modification apportée par le chef technique :** la lecture vocale de la réponse de l'agent est **automatique**
et peut être **arrêtée par un bouton** (D-TTS-3). Les autres décisions sont validées telles que recommandées.

---

## 2. Tableau de synthèse

| Réf. | Décision | Décision retenue | Responsable(s) | Bloque le code ? | Statut |
|---|---|---|---|---|---|
| D-TTS-1 | Service de synthèse | Google Cloud TTS pour les tests et le MVP ; Piper comme option locale à évaluer | Product Owner, expert IA | Oui | `VALIDÉE` (04/12/2026) |
| D-TTS-2 | Langues du MVP | Les cinq langues, sous réserve de qualité validée à l'écoute | Product Owner, référent pédagogique | Oui | `VALIDÉE` (04/12/2026) |
| D-TTS-3 | Déclenchement | **Lecture automatique** de la réponse de l'agent, **arrêtable par un bouton** | Product Owner | Oui | `VALIDÉE AVEC MODIFICATION` (04/12/2026 ; précisions du 05/12/2026) |
| D-TTS-4 | Diffusion | Audio complet après génération, pas de streaming | Expert IA | Oui | `VALIDÉE` (04/12/2026) |
| D-TTS-5 | Cache | Cache facultatif dans Redis, quelques heures, sans donnée personnelle | Product Owner, backend | Non | `VALIDÉE` (04/12/2026 ; durée provisoire) |

---

## 3. Fiches de décision

### D-TTS-1 : Service de synthèse vocale

**Question.** Quel service transforme le texte de l'agent en audio ?

| Option | Avantages | Inconvénients |
|---|---|---|
| Google Cloud TTS | Simple à brancher, qualité correcte, plusieurs langues | Payant au volume ; le texte de l'agent est envoyé à un tiers ; conditions d'usage de l'audio à vérifier |
| Piper (local) | Gratuit, aucune donnée ne sort du serveur | Qualité variable selon la langue, mandarin à risque ; calcul et maintenance à prévoir |

**Décision.** Google Cloud TTS pour les tests et le MVP. Piper reste une option locale à évaluer.

**Conséquences.**
- Un adaptateur Google Cloud TTS est développé derrière une interface commune (`ClientTTS`). Changer de fournisseur plus tard ne touche pas le backend.
- La clé d'accès n'existe que dans le service IA, lue dans les variables d'environnement.
- Seul le texte de l'agent est envoyé, jamais celui de l'apprenant. Adresses électroniques et numéros de téléphone sont masqués avant envoi.

**Points à vérifier avant le développement de l'adaptateur (T3), non bloquants pour la validation.**
- [ ] Noms exacts des voix par langue (documentation officielle)
- [ ] Qualité des voix en mandarin
- [ ] Conditions d'utilisation de la sortie audio pour la démonstration et le mémoire
- [ ] Tarif du jour (page tarifaire officielle)

- **Responsable(s)** : Product Owner, expert IA
- **Statut** : `VALIDÉE`
- **Validée par** : ANDRIAMIHAJA Ainanirina Fanatenana (chef technique) **Date** : 04/12/2026
- **Modification** : Aucune

---

### D-TTS-2 : Langues de la voix au MVP

**Question.** Pour quelles langues la lecture audio est-elle proposée ?

**Décision.** Les cinq langues : anglais (`en-US`), français (`fr-FR`), allemand (`de-DE`), italien (`it-IT`), mandarin (`cmn-CN`), **sous réserve** que la qualité soit validée à l'écoute par un locuteur natif de chaque langue (grille d'écoute, tâche T7).

**Conséquences.**
- Une langue dont la qualité n'est pas validée est retirée du MVP : l'apprenant garde le texte seul pour cette langue.
- Le mandarin est le risque principal. Une écoute doit avoir lieu avant l'intégration.
- Le backend rejette toute langue hors de ces cinq (erreur 422).

- **Responsable(s)** : Product Owner, référent pédagogique
- **Statut** : `VALIDÉE`
- **Validée par** : ANDRIAMIHAJA Ainanirina Fanatenana (chef technique) **Date** : 04/12/2026
- **Modification** : Aucune

---

### D-TTS-3 : Déclenchement de la lecture (MODIFIÉE)

**Question.** L'audio se joue-t-il automatiquement ou à la demande ?

**Décision initiale (recommandation du document).** Bouton « écouter » à la demande, pas de lecture automatique.

**Décision retenue (modification du chef technique).** La réponse de l'agent est **lue automatiquement** dès qu'elle est affichée. L'apprenant peut **arrêter la lecture à tout moment avec un bouton**.

**Conséquences de la modification.**
- Chaque réponse de l'agent déclenche un appel de synthèse : le **coût augmente** avec le nombre de réponses, et non plus avec les seules demandes d'écoute. Le plafond de dépense et la longueur maximale deviennent plus importants.
- Le **cache (D-TTS-5, validée)** devient plus utile : une réponse déjà synthétisée n'est pas régénérée.
- Le bouton change de rôle : il devient un bouton **arrêter** pendant la lecture (et peut servir à **réécouter** une fois la lecture terminée).
- Les navigateurs peuvent bloquer la lecture automatique d'un son. Il faut tester le comportement sur les navigateurs visés et prévoir un repli : si la lecture est bloquée, le bouton « écouter » reste disponible.
- La **latence** compte davantage : l'apprenant attend la fin de la génération (D-TTS-4) avant d'entendre la réponse. Elle sera mesurée.
- La conversation écrite n'est jamais bloquée : le texte s'affiche d'abord, l'audio suit. En cas d'erreur de synthèse, un message clair apparaît, sans interrompre le chat.
- Le bouton et la lecture n'existent que si la synthèse est active (`TTS_FOURNISSEUR` différent de `desactive`).

**Précisions décidées le 05/12/2026 (T5).**
- Aucune lecture ni bouton au-delà de 500 caractères : le texte seul est affiché.
- L'apprenant peut désactiver la lecture automatique par un réglage.
- La lecture s'arrête à l'envoi d'un nouveau message.
- Aucune lecture automatique de l'historique déjà chargé : seules les nouvelles réponses sont lues.

- **Responsable** : Product Owner (information à son retour ; non bloquant)
- **Statut** : `VALIDÉE AVEC MODIFICATION`
- **Validée par** : ANDRIAMIHAJA Ainanirina Fanatenana (chef technique) **Date** : 04/12/2026 ; précisions du 05/12/2026
- **Modification** : Lecture automatique, arrêtable par un bouton ; précisions du 05/12/2026 ci-dessus.

---

### D-TTS-4 : Mode de diffusion de l'audio

**Question.** L'audio est-il diffusé au fil de la génération (streaming) ou une fois complet ?

**Décision.** Audio complet après génération (format MP3), sans streaming. Le streaming est reporté.

**Conséquences.**
- Le backend renvoie `audio/mpeg`, le navigateur le joue avec une balise audio.
- L'apprenant attend la fin de la génération avant le premier son. Avec 500 caractères au plus par requête, ce délai devrait rester acceptable ; il sera mesuré et l'objectif fixé après mesure. Avec la lecture automatique (D-TTS-3), cette mesure est prioritaire.
- Un délai maximal est imposé à l'appel au fournisseur. En cas de dépassement : erreur 503 et message clair.

- **Responsable** : Expert IA
- **Statut** : `VALIDÉE`
- **Validée par** : ANDRIAMIHAJA Ainanirina Fanatenana (chef technique) **Date** : 04/12/2026
- **Modification** : Aucune

---

### D-TTS-5 : Cache de l'audio (optionnelle)

**Question.** Garde-t-on l'audio généré pour éviter de le régénérer ?

**Décision.** Cache facultatif dans Redis, durée de quelques heures, sans donnée personnelle.

**Conséquences.**
- Clé de cache : identifiant du message, langue, voix. Aucune donnée personnelle.
- Expiration obligatoire ; persistance disque désactivée pour ces clés.
- Un message réécouté dans la même heure ne refait pas d'appel au fournisseur.
- Avec la lecture automatique (D-TTS-3), le cache réduit le coût des réécoutes.
- Cette décision ne bloque pas le démarrage du code. Elle correspond à la tâche T8 (optionnelle).
- La durée exacte reste à fixer.

- **Responsable(s)** : Product Owner, backend
- **Statut** : `VALIDÉE`
- **Validée par** : ANDRIAMIHAJA Ainanirina Fanatenana (chef technique) **Date** : 04/12/2026
- **Durée du cache** : à fixer (provisoire, quelques heures)
- **Modification** : Aucune

---

## 4. Décisions complémentaires du 05/12/2026

**Numéros US.** Les tâches du lot sont rattachées aux numéros **US163 à US169** :

| Tâche | Numéro US | Objet |
|---|---|---|
| T2 | US163 | Interface commune `ClientTTS` et adaptateur désactivé |
| T3 | US164 | Adaptateur Google Cloud TTS |
| T4 | US165 | Route backend de synthèse audio |
| T5 | US166 | Lecture automatique dans le chat (frontend) |
| T6 | US167 | Intégration backend → service IA |
| T7 | US168 | Grille d'écoute des voix |
| T8 | US169 | Cache Redis facultatif |

**Décisions techniques.**
- Le **socle T2/T3 est inclus dans le lot** : il précède T4 et n'est pas considéré comme déjà livré.
- Le **masquage des adresses électroniques et des numéros de téléphone** est réalisé dans le **backend**, avant l'appel au service IA, avec un re-contrôle après masquage.
- L'état de la synthèse est exposé au frontend par le champ **`synthese_active`** dans la réponse de chat.
- Le **réglage apprenant** de désactivation de la lecture automatique est stocké dans le **`localStorage`** (Zustand), sans migration PostgreSQL.
- La **voix** reste à `None` par défaut ; elle est dérivée de la langue par le service IA. Aucun nom de voix n'est inventé.
- **T8 (cache Redis)** est réalisé **après T4 à T6**. La durée du cache reste provisoire.
- Aucune lecture ni bouton au-delà de 500 caractères ; l'auto-lecture ne s'applique qu'aux nouvelles réponses.

---

## 5. Décision d'ensemble

Le démarrage du code (tâche T2) est autorisé : D-TTS-1 à D-TTS-4 sont toutes **VALIDÉES**.

| Condition | Atteinte ? |
|---|---|
| D-TTS-1 validée | ☑ (chef technique) |
| D-TTS-2 validée | ☑ (chef technique) |
| D-TTS-3 validée avec modification | ☑ (chef technique) |
| D-TTS-4 validée | ☑ (chef technique) |
| Ratification par les responsables (PO, expert IA, référent pédagogique) | ☐ — PO informé à son retour ; information non bloquante |
| Registre `docs/decisions/` mis à jour (statut, date, validateur) | ☑ |

**Autorisation de démarrer T2 donnée par :** ANDRIAMIHAJA Ainanirina Fanatenana (chef technique)  **Date :** 05 / 12 / 2026

---

## 6. Suivi après validation

1. ☑ Statut, date et validateur reportés dans `docs/decisions/`, en précisant que D-TTS-3 a été modifiée.
2. ☐ Informer le Product Owner à son retour ; conserver sa réponse en annexe. Cette information n'est pas bloquante.
3. ☑ Les points ouverts de D-TTS-3 ont été tranchés le 05/12/2026 (voir fiche D-TTS-3).
4. ☑ Numéros US163 à US169 attribués (voir section 4).
5. Lancer T2 : interface commune et adaptateur désactivé (`TTS_FOURNISSEUR=desactive` par défaut).
6. Lancer en parallèle la vérification des voix, nécessaire à T3.

---

## 7. Historique des modifications

| Date | Auteur | Modification |
|---|---|---|
| 04/12/2026 | Chef technique | Validation de D-TTS-1, 2, 4, 5 ; D-TTS-3 modifiée (lecture automatique, arrêtable par un bouton) |
| 05/12/2026 | Chef technique | Précisions de D-TTS-3 ; numéros US163 à US169 ; socle T2/T3 inclus ; décisions complémentaires (masquage backend, `synthese_active`, `localStorage`, `voix=None`, T8 après T4–T6) |
