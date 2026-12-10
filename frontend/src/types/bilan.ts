/*
 * Bilan de fin de session de conversation (US158) : synthèse par le professeur IA des erreurs récurrentes
 * relevées dans l'historique d'une session, enregistrée par le backend puis lue par le formateur.
 */

/** Erreur récurrente relevée par l'IA, avec un extrait de la session et un conseil concret. */
export interface ErreurRecurrenteBilan {
  titre: string;
  domaine: string;
  exemple: string;
  conseil: string;
}

/** Bilan enregistré pour une session de l'apprenant connecté. */
export interface BilanSession {
  idBilan: number;
  /** Parcours d'origine ; null si le parcours a été supprimé depuis. */
  idParcours: number | null;
  codeLangue: string;
  niveau: string;
  /** Date ISO 8601. */
  dateCreation: string;
  /** Trois erreurs au plus ; une liste vide signifie qu'aucune erreur nette n'a été relevée. */
  erreurs: ErreurRecurrenteBilan[];
}

/** Bilan tel que présenté au formateur, enrichi du nom de l'apprenant. */
export interface BilanFormateur extends BilanSession {
  prenomApprenant: string;
  nomApprenant: string;
}
