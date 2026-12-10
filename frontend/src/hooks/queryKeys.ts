import type { FiltresContenus, TypeEntite } from "@/lib/contenus/types";
import type { AteliersFiltres, CatalogueFiltres } from "@/types/atelier";
import type { FormateursFiltres } from "@/types/formateur";
import type { LanguesFiltres } from "@/types/langue";
import type { PeriodeInscriptions } from "@/types/tableau-de-bord";
import type { UtilisateursFiltres } from "@/types/utilisateur";

/** Clés du cache React Query, en un seul endroit pour les lire et les invalider sans faute de frappe. */
export const queryKeys = {
  profil: ["profil"] as const,
  /** Préfixe commun à toutes les pages de la liste (pour les recharger toutes après une modification). */
  utilisateursTous: ["utilisateurs"] as const,
  utilisateurs: (filtres: UtilisateursFiltres) => ["utilisateurs", filtres] as const,
  languesToutes: ["langues"] as const,
  langues: (filtres: LanguesFiltres) => ["langues", filtres] as const,
  niveaux: ["niveaux"] as const,
  formateursTous: ["formateurs"] as const,
  formateurs: (filtres: FormateursFiltres) => ["formateurs", filtres] as const,
  /** Toutes les langues, pour les choisir dans un formulaire. */
  languesChoix: ["langues", "choix"] as const,
  /** Langues proposées sur l'écran d'accueil du test de positionnement. */
  languesDiagnostic: ["diagnostic", "langues"] as const,
  /** Tentative interrompue de l'apprenant connecté, à reprendre ou abandonner. */
  testInterrompu: ["diagnostic", "test-interrompu"] as const,
  /** Parcours en cours de l'apprenant connecté et exercices de ce parcours. */
  parcours: ["parcours", "en-cours"] as const,
  exercicesParcours: (idParcours: number) => ["parcours", idParcours, "exercices"] as const,
  leconParcours: (idParcours: number, numeroLecon: number) => ["parcours", idParcours, "lecon", numeroLecon] as const,
  /** Préfixe commun : tout le parcours est relu après une réponse (statuts, leçon atteinte, phase). */
  parcoursTout: ["parcours"] as const,
  /** Bilans de fin de session des langues du formateur connecté (US158). */
  bilansFormateur: ["bilans-formateur"] as const,
  statistiquesAdmin: ["statistiques-admin"] as const,
  /** Contenus pédagogiques du formateur (USPxx) : préfixe commun, relu en entier après chaque modification. */
  contenusTout: ["contenus"] as const,
  contenusLangues: ["contenus", "langues"] as const,
  /** Une langue et tous ses contenus (libellés, règles de validation). */
  contenusLangue: (code: string) => ["contenus", code, "tout"] as const,
  contenusListe: (code: string, type: TypeEntite, filtres: FiltresContenus) => ["contenus", code, type, filtres] as const,
  inscriptions: (jours: PeriodeInscriptions) => ["inscriptions", jours] as const,
  /** Ateliers : préfixe commun (liste et inscrits), relu après chaque création, modification ou annulation. */
  ateliersTous: ["ateliers"] as const,
  ateliers: (filtres: AteliersFiltres) => ["ateliers", filtres] as const,
  inscritsAtelier: (idAtelier: number) => ["ateliers", idAtelier, "inscrits"] as const,
  /** Côté apprenant : sous le préfixe « ateliers », pour que les places soient relues après une réservation. */
  catalogueAteliers: (filtres: CatalogueFiltres) => ["ateliers", "catalogue", filtres] as const,
  detailAtelier: (idAtelier: number) => ["ateliers", idAtelier, "detail"] as const,
  /** Ateliers du formateur connecté (sous le préfixe « ateliers »). */
  ateliersFormateur: ["ateliers", "formateur"] as const,
  /** Réservations de l'apprenant connecté (à venir, ou toutes). */
  reservationsToutes: ["reservations"] as const,
  mesReservations: (aVenir: boolean) => ["reservations", aVenir ? "a-venir" : "toutes"] as const,
};
