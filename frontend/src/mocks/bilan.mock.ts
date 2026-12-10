/*
 * Bilans de démonstration (NEXT_PUBLIC_API_MOCK / NEXT_PUBLIC_PARCOURS_MOCK) : aucune donnée réelle d'apprenant.
 * Le bilan créé en fin de session simulée est gardé en mémoire le temps de la session du navigateur et ajouté à la
 * liste du formateur simulé : la session qui vient de se terminer y apparaît sans rechargement de page.
 */
import type { BilanFormateur, BilanSession, ErreurRecurrenteBilan } from "@/types/bilan";

export const ERREURS_BILAN_DEMO: ErreurRecurrenteBilan[] = [
  {
    titre: "Accord du participe passé",
    domaine: "Conjugaison",
    exemple: "« j'ai acheter des pommes »",
    conseil: "Relisez le participe passé des verbes en -er : il s'accorde avec « avoir » seulement si le complément est placé avant.",
  },
  {
    titre: "Préposition de lieu",
    domaine: "Grammaire",
    exemple: "« je vais au marché » / « à la boulangerie »",
    conseil: "Distinguez « au », « à la » et « aux » selon le genre et le nombre du lieu.",
  },
  {
    titre: "Marque du pluriel",
    domaine: "Orthographe",
    exemple: "« des pomme »",
    conseil: "Vérifiez le pluriel des noms après « des », « les » et un adjectif numéral.",
  },
];

export const BILANS_DEMO: BilanFormateur[] = [
  {
    idBilan: 2,
    idParcours: 3,
    codeLangue: "fr",
    niveau: "B1",
    dateCreation: "2026-12-08T17:30:00Z",
    prenomApprenant: "Rova",
    nomApprenant: "RAKOTO",
    erreurs: ERREURS_BILAN_DEMO.slice(0, 2),
  },
  {
    idBilan: 1,
    idParcours: 7,
    codeLangue: "en",
    niveau: "A2",
    dateCreation: "2026-12-07T09:15:00Z",
    prenomApprenant: "Lina",
    nomApprenant: "ANDRIAN",
    erreurs: [ERREURS_BILAN_DEMO[2]],
  },
];

let dernierId = 100;

/** Identité de l'apprenant de démonstration (mêmes comptes que le seed backend). */
const APPRENANT_DEMO = { prenomApprenant: "Rova", nomApprenant: "RAKOTO" } as const;
/** Plafond de la liste en mémoire, pour un onglet de démonstration resté longtemps ouvert. */
const BILANS_DEMO_MAX = 10;

/**
 * Bilan créé par une session simulée : erreurs fixes, pour que l'écran reste déterministe.
 * Il est ajouté en tête des bilans du formateur simulé (français, B1).
 */
export function bilanSessionDemo(idParcours: number): BilanSession {
  dernierId += 1;
  const bilan: BilanSession = {
    idBilan: dernierId,
    idParcours,
    codeLangue: "fr",
    niveau: "B1",
    dateCreation: new Date().toISOString(),
    erreurs: ERREURS_BILAN_DEMO.slice(0, 2),
  };
  BILANS_DEMO.unshift({ ...bilan, ...APPRENANT_DEMO });
  BILANS_DEMO.splice(BILANS_DEMO_MAX);
  return bilan;
}
