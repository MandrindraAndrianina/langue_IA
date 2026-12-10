import { ApiError, HTTP_STATUS } from "@/lib/api-client";
import { normaliserEspaces } from "@/lib/saisie";
import type { Certification, LangueAvecNiveaux, LangueGeree, LanguePayload, LanguesFiltres } from "@/types/langue";
import type { Paginated } from "@/types/pagination";
import { delay } from "./delay";
import { niveauxParIds } from "./niveaux.mock";

/* Catalogue des langues simulé, modifié en mémoire jusqu'au rechargement de la page. */

const LANGUES: LangueGeree[] = [
  { idLangue: 1, code: "fr", libelle: "Français" },
  { idLangue: 2, code: "en", libelle: "Anglais" },
  { idLangue: 3, code: "zh", libelle: "Mandarin" },
  { idLangue: 4, code: "it", libelle: "Italien" },
  { idLangue: 5, code: "de", libelle: "Allemand" },
  { idLangue: 6, code: "es", libelle: "Espagnol" },
  { idLangue: 7, code: "pt", libelle: "Portugais" },
  { idLangue: 8, code: "ja", libelle: "Japonais" },
  { idLangue: 9, code: "ko", libelle: "Coréen" },
  { idLangue: 10, code: "ar", libelle: "Arabe" },
  { idLangue: 11, code: "ru", libelle: "Russe" },
  { idLangue: 12, code: "mg", libelle: "Malgache" },
];

/** Langues utilisées par les formules simulées : la suppression est refusée (comme le ferait le backend). */
const LANGUES_UTILISEES = new Set(["fr", "en", "zh", "it", "de"]);

/** Association LangueNiveau : les niveaux CECRL (1 à 6) pour les langues européennes, HSK (7, 8) pour le mandarin. */
const CECRL = [1, 2, 3, 4, 5, 6];
const NIVEAUX_PAR_LANGUE = new Map<number, number[]>([
  [1, CECRL],
  [2, CECRL],
  [3, [7, 8]],
  [4, CECRL],
  [5, [1, 2, 3, 4]],
]);

/** Certifications par langue (Langue 1 — 0..* Certification) ; les autres langues n'en ont pas encore. */
let prochainIdCertification = 1;
const certifications = (...libelles: string[]): Certification[] =>
  libelles.map((libelle) => ({ idCertification: prochainIdCertification++, libelle }));
const CERTIFICATIONS_PAR_LANGUE = new Map<number, Certification[]>([
  [1, certifications("DALF", "DELF", "TCF")],
  [2, certifications("Cambridge English", "IELTS", "TOEFL", "TOEIC")],
  [3, certifications("HSK")],
  [4, certifications("CELI", "CILS")],
  [5, certifications("Goethe-Zertifikat", "TestDaF")],
]);

/** Libellé sans espaces en trop, comparé sans tenir compte de la casse (comme le backend). */
const cle = (libelle: string) => normaliserEspaces(libelle).toLocaleLowerCase("fr");

/** Remplace la liste : un libellé déjà présent garde son identifiant, les doublons sont fusionnés. */
function remplacerCertifications(idLangue: number, libelles: string[]) {
  const actuelles = new Map((CERTIFICATIONS_PAR_LANGUE.get(idLangue) ?? []).map((c) => [cle(c.libelle), c]));
  const suivantes = new Map<string, Certification>();
  for (const libelle of libelles) {
    const nettoye = normaliserEspaces(libelle);
    if (!suivantes.has(cle(nettoye))) {
      suivantes.set(cle(nettoye), actuelles.get(cle(nettoye)) ?? { idCertification: prochainIdCertification++, libelle: nettoye });
    }
  }
  CERTIFICATIONS_PAR_LANGUE.set(idLangue, [...suivantes.values()]);
}

const avecNiveaux = (langue: LangueGeree): LangueAvecNiveaux => ({
  ...langue,
  niveaux: niveauxParIds(NIVEAUX_PAR_LANGUE.get(langue.idLangue) ?? []),
  certifications: [...(CERTIFICATIONS_PAR_LANGUE.get(langue.idLangue) ?? [])].sort((a, b) =>
    a.libelle.localeCompare(b.libelle, "fr"),
  ),
});

/** Langues du catalogue simulé, dans l'ordre des identifiants donnés (inconnus ignorés). */
export const languesParIds = (ids: number[]): LangueGeree[] =>
  ids.flatMap((id) => LANGUES.filter((l) => l.idLangue === id));

let prochainId = LANGUES.length + 1;

const normaliser = (texte: string) => texte.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

function verifierCodeLibre(code: string | undefined, idLangue?: number) {
  if (code && LANGUES.some((l) => l.code === code && l.idLangue !== idLangue)) {
    throw new ApiError(HTTP_STATUS.CONFLICT, "Language code already exists", "Language code already exists");
  }
}

function trouver(idLangue: number): number {
  const index = LANGUES.findIndex((l) => l.idLangue === idLangue);
  if (index === -1) throw new ApiError(404, "Language not found", "Langue introuvable.");
  return index;
}

export const languesMock = {
  async lister({ recherche, page, taille }: LanguesFiltres): Promise<Paginated<LangueAvecNiveaux>> {
    await delay(300);
    const terme = normaliser(recherche.trim());
    const resultats = LANGUES.filter((l) => !terme || normaliser(`${l.libelle} ${l.code}`).includes(terme));
    return { items: resultats.slice((page - 1) * taille, page * taille).map(avecNiveaux), total: resultats.length, page, taille };
  },

  async creer({ idNiveaux, certifications: libelles, ...champs }: Required<LanguePayload>): Promise<LangueAvecNiveaux> {
    await delay(500);
    verifierCodeLibre(champs.code);
    const langue: LangueGeree = { idLangue: prochainId++, ...champs };
    LANGUES.push(langue);
    NIVEAUX_PAR_LANGUE.set(langue.idLangue, idNiveaux);
    remplacerCertifications(langue.idLangue, libelles);
    return avecNiveaux(langue);
  },

  async modifier(idLangue: number, { idNiveaux, certifications: libelles, ...champs }: LanguePayload): Promise<LangueAvecNiveaux> {
    await delay(500);
    const index = trouver(idLangue);
    verifierCodeLibre(champs.code, idLangue);
    const changements = Object.fromEntries(Object.entries(champs).filter(([, v]) => v !== undefined));
    LANGUES[index] = { ...LANGUES[index], ...changements };
    if (idNiveaux) NIVEAUX_PAR_LANGUE.set(idLangue, idNiveaux);
    if (libelles) remplacerCertifications(idLangue, libelles);
    return avecNiveaux(LANGUES[index]);
  },

  async supprimer(idLangue: number): Promise<void> {
    await delay(500);
    const index = trouver(idLangue);
    if (LANGUES_UTILISEES.has(LANGUES[index].code)) {
      throw new ApiError(HTTP_STATUS.CONFLICT, "Language in use", "Language in use");
    }
    LANGUES.splice(index, 1);
    NIVEAUX_PAR_LANGUE.delete(idLangue);
    CERTIFICATIONS_PAR_LANGUE.delete(idLangue);
  },
};
