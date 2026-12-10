/*
 * Paquetage Ateliers : Atelier de conversation en présentiel (8 à 10 places), animé par un Formateur,
 * dans une Langue, à un Niveau minimal requis. Contrat : docs/api/contrat-frontend.md, « Ateliers et réservations ».
 */

/** OUVERT et COMPLET sont calculés par le backend selon les places ; ANNULE est définitif. */
export type StatutAtelier = "OUVERT" | "COMPLET" | "ANNULE";

/** Langue ou niveau tel qu'affiché sur un atelier (code et libellé). */
export interface ReferenceAtelier {
  code: string;
  libelle: string;
}

/** Identité affichable d'un formateur ou d'un inscrit : jamais d'e-mail. */
export interface PersonneAtelier {
  idUser: number;
  nom: string;
  prenom: string;
}

export interface Atelier {
  idAtelier: number;
  titre: string;
  description: string;
  /** Début, ISO 8601 (UTC). */
  dateHeure: string;
  /** Fin calculée par le backend : début + durée. */
  fin: string;
  /** Durée en minutes. */
  duree: number;
  salle: string;
  statut: StatutAtelier;
  capaciteMax: number;
  placesRestantes: number;
  /** Réservations confirmées : capaciteMax − placesRestantes. */
  inscrits: number;
  langue: ReferenceAtelier;
  /** Niveau minimal requis pour réserver. */
  niveau: ReferenceAtelier;
  formateur: PersonneAtelier;
}

/** Critères de la liste d'administration (pas de recherche texte : le backend ne la propose pas). */
export interface AteliersFiltres {
  /** null : tous les statuts. */
  statut: StatutAtelier | null;
  /** Code de langue (« en ») ; null : toutes les langues. */
  codeLangue: string | null;
  page: number;
  taille: number;
}

/** Création, ou modification partielle (seuls les champs présents sont changés). Le statut n'est jamais envoyé. */
export interface AtelierPayload {
  titre?: string;
  description?: string;
  /** ISO 8601 avec fuseau. */
  dateHeure?: string;
  duree?: number;
  capaciteMax?: number;
  salle?: string;
  idFormateur?: number;
  codeLangue?: string;
  codeNiveau?: string;
}

/** Valeurs du formulaire « Créer / Modifier un atelier » (texte tant que l'utilisateur saisit). */
export interface AtelierFormValues {
  titre: string;
  description: string;
  codeLangue: string;
  codeNiveau: string;
  /** Champ datetime-local : « AAAA-MM-JJTHH:MM », en heure du centre (Antananarivo). */
  dateHeure: string;
  duree: string;
  capaciteMax: string;
  salle: string;
  /** Identifiant du formateur, vide tant qu'aucun n'est choisi. */
  idFormateur: string;
}

/* Côté apprenant : catalogue des ateliers à venir, réservation et « Mes ateliers ». */

/** EN_ATTENTE est réservé à une future liste d'attente : le backend ne l'utilise pas encore. */
export type StatutReservation = "CONFIRMEE" | "ANNULEE" | "EN_ATTENTE";

/** Atelier tel que résumé dans une réservation (sans description ni places). */
export type AtelierResume = Pick<
  Atelier,
  "idAtelier" | "titre" | "dateHeure" | "fin" | "duree" | "salle" | "statut" | "langue" | "niveau" | "formateur"
>;

export interface Reservation {
  idReservation: number;
  idAtelier: number;
  statut: StatutReservation;
  dateReservation: string;
  /** Renseignée seulement pour une réservation annulée. */
  dateAnnulation: string | null;
  atelier: AtelierResume;
}

/** Détail d'un atelier vu par l'apprenant connecté. */
export interface AtelierDetail extends Atelier {
  /** Sa réservation active sur cet atelier, s'il en a une. */
  maReservation: { idReservation: number; statut: StatutReservation } | null;
  reservable: boolean;
  /** Code de la règle qui empêche la réservation (« NIVEAU_INCONNU »…), null si réservable. */
  raisonNonReservable: string | null;
}

export interface AnnulationReservation {
  reservation: Reservation;
  /** Null si la réservation n'est pas associée à un abonnement. */
  quotaRestitue: boolean | null;
}

/** Critères du catalogue : ateliers ouverts à venir, filtrés par langue et par niveau requis. */
export interface CatalogueFiltres {
  codeLangue: string | null;
  codeNiveau: string | null;
  page: number;
  taille: number;
}

/* Côté formateur : ses ateliers, à venir et passés (le backend les renvoie tous, sans pagination). */

export interface AteliersFormateur {
  /** Du plus proche au plus lointain. */
  aVenir: Atelier[];
  /** Du plus récent au plus ancien. */
  passes: Atelier[];
}
