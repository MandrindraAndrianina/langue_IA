/*
 * Bilans de démonstration (NEXT_PUBLIC_API_MOCK / NEXT_PUBLIC_PARCOURS_MOCK) : aucune donnée réelle d'apprenant.
 * Le bilan créé en fin de session simulée est gardé en mémoire le temps de la session du navigateur.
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

/** Bilan créé par une session simulée : erreurs fixes, pour que l'écran reste déterministe. */
export function bilanSessionDemo(idParcours: number): BilanSession {
  dernierId += 1;
  return {
    idBilan: dernierId,
    idParcours,
    codeLangue: "fr",
    niveau: "B1",
    dateCreation: new Date().toISOString(),
    erreurs: ERREURS_BILAN_DEMO.slice(0, 2),
  };
}
