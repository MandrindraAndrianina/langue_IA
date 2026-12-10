import { ApiError, HTTP_STATUS } from "@/lib/api-client";
import type { Atelier, AtelierPayload, AteliersFiltres, PersonneAtelier, StatutAtelier } from "@/types/atelier";
import type { Paginated } from "@/types/pagination";
import { delay } from "./delay";
import { formateursMock } from "./formateurs.mock";
import { languesMock } from "./langues.mock";

/*
 * Ateliers simulés (NEXT_PUBLIC_MODE=demo), modifiés en mémoire jusqu'au rechargement de la page. Les principales
 * règles du backend sont reproduites avec les mêmes messages, pour que le formulaire se comporte comme en réel :
 * capacité 8 à 10, salle obligatoire, niveau ouvert pour la langue, formateur actif qui enseigne la langue et libre
 * sur le créneau, atelier avec inscrits limité au titre, à la description, à la salle et à la capacité.
 */

const UNE_MINUTE = 60_000;
const UN_JOUR = 24 * 60 * UNE_MINUTE;

interface LigneAtelier extends Omit<Atelier, "fin" | "placesRestantes" | "inscrits"> {
  inscrits: PersonneAtelier[];
}

const PRENOMS = ["Rova", "Tahina", "Miora", "Fitia", "Njaka", "Hasina", "Ony", "Lalaina", "Toky", "Volana"];
const NOMS = ["RAKOTO", "RABE", "RASOA", "RANDRIA", "RAZAFY", "RAJAONA", "RANAIVO", "RAHARISON", "RASOLO", "RAKOTOBE"];

const inscritsSimules = (nombre: number, decalage: number): PersonneAtelier[] =>
  Array.from({ length: nombre }, (_, i) => ({
    idUser: 500 + decalage * 10 + i,
    prenom: PRENOMS[(i + decalage) % PRENOMS.length],
    nom: NOMS[(i * 3 + decalage) % NOMS.length],
  }));

/** Date à `jours` d'aujourd'hui, à l'heure UTC donnée (13 h UTC = 16 h à Antananarivo). */
function dateRelative(jours: number, heureUtc: number): string {
  const date = new Date(Date.now() + jours * UN_JOUR);
  date.setUTCHours(heureUtc, 0, 0, 0);
  return date.toISOString();
}

const HERY = { idUser: 2, prenom: "Hery", nom: "RANDRIA" };
const MIALY = { idUser: 22, prenom: "Mialy", nom: "RAKOTO" };
const LOVA = { idUser: 21, prenom: "Lova", nom: "RABE" };
const TIANA = { idUser: 23, prenom: "Tiana", nom: "ANDRIAMANANA" };
const HAJA = { idUser: 26, prenom: "Haja", nom: "RAMANANTSOA" };

const FRANCAIS = { code: "fr", libelle: "Français" };
const ANGLAIS = { code: "en", libelle: "Anglais" };
const MANDARIN = { code: "zh", libelle: "Mandarin" };
const ITALIEN = { code: "it", libelle: "Italien" };

const ATELIERS: LigneAtelier[] = [
  {
    idAtelier: 1, titre: "Conversation débutants", description: "Se présenter et échanger sur le quotidien.",
    dateHeure: dateRelative(2, 6), duree: 120, salle: "S001", statut: "OUVERT", capaciteMax: 10,
    langue: FRANCAIS, niveau: { code: "A1", libelle: "Débutant" }, formateur: HERY, inscrits: inscritsSimules(8, 1),
  },
  {
    idAtelier: 2, titre: "Grammaire en situation", description: "Réviser les temps du passé en racontant.",
    dateHeure: dateRelative(3, 11), duree: 120, salle: "S002", statut: "COMPLET", capaciteMax: 10,
    langue: ANGLAIS, niveau: { code: "B1", libelle: "Intermédiaire" }, formateur: MIALY, inscrits: inscritsSimules(10, 2),
  },
  {
    idAtelier: 3, titre: "Initiation aux caractères", description: "Lire et prononcer les caractères du quotidien.",
    dateHeure: dateRelative(4, 7), duree: 120, salle: "S003", statut: "OUVERT", capaciteMax: 8,
    langue: MANDARIN, niveau: { code: "HSK 1", libelle: "Mandarin – débutant" }, formateur: LOVA, inscrits: inscritsSimules(5, 3),
  },
  {
    idAtelier: 4, titre: "Préparation DELF", description: "Simulation de l'épreuve de production orale.",
    dateHeure: dateRelative(7, 6), duree: 150, salle: "S004", statut: "OUVERT", capaciteMax: 9,
    langue: FRANCAIS, niveau: { code: "B2", libelle: "Intermédiaire avancé" }, formateur: HERY, inscrits: inscritsSimules(3, 4),
  },
  {
    idAtelier: 5, titre: "Cinéma italien", description: "Discuter d'extraits de films et de leurs personnages.",
    dateHeure: dateRelative(5, 13), duree: 120, salle: "S005", statut: "ANNULE", capaciteMax: 10,
    langue: ITALIEN, niveau: { code: "B2", libelle: "Intermédiaire avancé" }, formateur: TIANA, inscrits: [],
  },
  {
    idAtelier: 6, titre: "Small talk au travail", description: "Engager une conversation avec des collègues.",
    dateHeure: dateRelative(9, 13), duree: 90, salle: "S006", statut: "OUVERT", capaciteMax: 8,
    langue: ANGLAIS, niveau: { code: "A2", libelle: "Élémentaire" }, formateur: MIALY, inscrits: [],
  },
  {
    idAtelier: 7, titre: "Débat d'actualité", description: "Défendre un point de vue et nuancer.",
    dateHeure: dateRelative(-3, 13), duree: 90, salle: "S001", statut: "COMPLET", capaciteMax: 8,
    langue: FRANCAIS, niveau: { code: "C1", libelle: "Avancé" }, formateur: HAJA, inscrits: inscritsSimules(8, 7),
  },
];

let prochainId = ATELIERS.length + 1;

const enAtelier = ({ inscrits, ...ligne }: LigneAtelier): Atelier => ({
  ...ligne,
  fin: new Date(Date.parse(ligne.dateHeure) + ligne.duree * UNE_MINUTE).toISOString(),
  placesRestantes: Math.max(ligne.capaciteMax - inscrits.length, 0),
  inscrits: inscrits.length,
});

const refus = (status: number, detail: string) => new ApiError(status, detail, detail);

function trouver(idAtelier: number): LigneAtelier {
  const atelier = ATELIERS.find((a) => a.idAtelier === idAtelier);
  if (!atelier) throw refus(404, "Atelier introuvable.");
  return atelier;
}

/** Statut calculé comme par le backend : COMPLET à capacité atteinte, OUVERT sinon ; ANNULE est définitif. */
const statutSelonPlaces = (ligne: LigneAtelier): StatutAtelier =>
  ligne.statut === "ANNULE" ? "ANNULE" : ligne.inscrits.length >= ligne.capaciteMax ? "COMPLET" : "OUVERT";

const debut = (ligne: Pick<LigneAtelier, "dateHeure">) => Date.parse(ligne.dateHeure);
const finDe = (ligne: Pick<LigneAtelier, "dateHeure" | "duree">) => debut(ligne) + ligne.duree * UNE_MINUTE;

/** Vérifications communes à la création et à la modification, sur l'atelier tel qu'il serait enregistré. */
async function verifier(candidat: LigneAtelier): Promise<void> {
  if (candidat.capaciteMax < 8 || candidat.capaciteMax > 10 || candidat.capaciteMax < candidat.inscrits.length) {
    throw refus(
      422,
      "La capacité doit être comprise entre 8 et 10 places, sans descendre sous le nombre d'inscrits.",
    );
  }
  if (!candidat.salle.trim()) throw refus(422, "La salle est obligatoire.");
  if (debut(candidat) <= Date.now()) throw refus(HTTP_STATUS.CONFLICT, "Cet atelier a déjà commencé ou est passé.");

  const langues = await languesMock.lister({ recherche: "", page: 1, taille: 50 });
  const langue = langues.items.find((l) => l.code === candidat.langue.code);
  if (!langue) throw refus(422, "Langue inconnue.");
  if (!langue.niveaux.some((n) => n.code === candidat.niveau.code)) {
    throw refus(422, "Ce niveau n'est pas proposé pour cette langue.");
  }

  const formateurs = await formateursMock.lister({ recherche: "", statut: "ACTIF", page: 1, taille: 50 });
  const formateur = formateurs.items.find((f) => f.idUser === candidat.formateur.idUser);
  if (!formateur) throw refus(422, "Formateur introuvable ou inactif.");
  if (formateur.langueEnseignee?.code !== candidat.langue.code) {
    throw refus(422, "Ce formateur n'enseigne pas la langue de l'atelier.");
  }
  const occupe = ATELIERS.some(
    (a) =>
      a.idAtelier !== candidat.idAtelier &&
      a.statut !== "ANNULE" &&
      a.formateur.idUser === candidat.formateur.idUser &&
      debut(candidat) < finDe(a) &&
      debut(a) < finDe(candidat),
  );
  if (occupe) throw refus(HTTP_STATUS.CONFLICT, "Ce formateur anime déjà un atelier sur ce créneau.");

  candidat.langue = { code: langue.code, libelle: langue.libelle };
  candidat.niveau = { code: candidat.niveau.code, libelle: langue.niveaux.find((n) => n.code === candidat.niveau.code)!.libelle };
  candidat.formateur = { idUser: formateur.idUser, prenom: formateur.prenom, nom: formateur.nom };
}

/** Applique un payload sur une ligne (les libellés sont complétés par verifier). */
const appliquer = (ligne: LigneAtelier, p: AtelierPayload): LigneAtelier => ({
  ...ligne,
  titre: p.titre?.trim() ?? ligne.titre,
  description: p.description?.trim() ?? ligne.description,
  dateHeure: p.dateHeure ? new Date(p.dateHeure).toISOString() : ligne.dateHeure,
  duree: p.duree ?? ligne.duree,
  capaciteMax: p.capaciteMax ?? ligne.capaciteMax,
  salle: p.salle?.trim() ?? ligne.salle,
  langue: p.codeLangue ? { code: p.codeLangue, libelle: "" } : ligne.langue,
  niveau: p.codeNiveau ? { code: p.codeNiveau, libelle: "" } : ligne.niveau,
  formateur: p.idFormateur ? { idUser: p.idFormateur, prenom: "", nom: "" } : ligne.formateur,
});

const CHAMPS_LIBRES_AVEC_INSCRITS = new Set<keyof AtelierPayload>(["titre", "description", "salle", "capaciteMax"]);

export const ateliersMock = {
  async lister({ statut, codeLangue, page, taille }: AteliersFiltres): Promise<Paginated<Atelier>> {
    await delay(300);
    const resultats = ATELIERS.filter((a) => (!statut || a.statut === statut) && (!codeLangue || a.langue.code === codeLangue)).sort(
      (a, b) => debut(a) - debut(b) || a.idAtelier - b.idAtelier,
    );
    return { items: resultats.slice((page - 1) * taille, page * taille).map(enAtelier), total: resultats.length, page, taille };
  },

  async creer(payload: AtelierPayload): Promise<Atelier> {
    await delay(500);
    const vide: LigneAtelier = {
      idAtelier: prochainId,
      titre: "",
      description: "",
      dateHeure: new Date(0).toISOString(),
      duree: 60,
      salle: "",
      statut: "OUVERT",
      capaciteMax: 8,
      langue: { code: "", libelle: "" },
      niveau: { code: "", libelle: "" },
      formateur: { idUser: 0, prenom: "", nom: "" },
      inscrits: [],
    };
    const atelier = appliquer(vide, payload);
    await verifier(atelier);
    prochainId += 1;
    ATELIERS.push(atelier);
    return enAtelier(atelier);
  },

  async modifier(idAtelier: number, payload: AtelierPayload): Promise<Atelier> {
    await delay(500);
    const actuel = trouver(idAtelier);
    if (actuel.statut === "ANNULE") throw refus(HTTP_STATUS.CONFLICT, "Cet atelier a été annulé.");
    if (debut(actuel) <= Date.now()) throw refus(HTTP_STATUS.CONFLICT, "Cet atelier a déjà commencé ou est passé.");
    const champs = (Object.keys(payload) as (keyof AtelierPayload)[]).filter((c) => payload[c] !== undefined);
    if (actuel.inscrits.length > 0 && champs.some((c) => !CHAMPS_LIBRES_AVEC_INSCRITS.has(c))) {
      throw refus(
        HTTP_STATUS.CONFLICT,
        "Cet atelier a des inscrits : seuls le titre, la description, la salle et la capacité sont modifiables.",
      );
    }
    const candidat = appliquer(actuel, payload);
    await verifier(candidat);
    candidat.statut = statutSelonPlaces(candidat);
    ATELIERS[ATELIERS.indexOf(actuel)] = candidat;
    return enAtelier(candidat);
  },

  /** Annulation définitive et idempotente ; les inscrits sont libérés (leur quota est restitué). */
  async annuler(idAtelier: number): Promise<Atelier> {
    await delay(500);
    const atelier = trouver(idAtelier);
    if (atelier.statut !== "ANNULE") {
      if (debut(atelier) <= Date.now()) throw refus(HTTP_STATUS.CONFLICT, "Cet atelier a déjà commencé ou est passé.");
      atelier.statut = "ANNULE";
      atelier.inscrits = [];
    }
    return enAtelier(atelier);
  },

  async inscrits(idAtelier: number): Promise<PersonneAtelier[]> {
    await delay(300);
    return [...trouver(idAtelier).inscrits].sort((a, b) => a.nom.localeCompare(b.nom, "fr") || a.prenom.localeCompare(b.prenom, "fr"));
  },
};

/* Accès partagés avec le mock des réservations (côté apprenant) : mêmes ateliers, places mises à jour. */

/** Atelier simulé par identifiant (404 s'il n'existe pas). */
export const atelierSimule = (idAtelier: number): Atelier => enAtelier(trouver(idAtelier));

/** Ajoute un inscrit ; l'atelier passe COMPLET à la dernière place. */
export function inscrireSimule(idAtelier: number, personne: PersonneAtelier): Atelier {
  const ligne = trouver(idAtelier);
  ligne.inscrits = [...ligne.inscrits, personne];
  ligne.statut = statutSelonPlaces(ligne);
  return enAtelier(ligne);
}

/** Retire un inscrit ; un atelier COMPLET redevient OUVERT. */
export function desinscrireSimule(idAtelier: number, idUser: number): Atelier {
  const ligne = trouver(idAtelier);
  ligne.inscrits = ligne.inscrits.filter((p) => p.idUser !== idUser);
  ligne.statut = statutSelonPlaces(ligne);
  return enAtelier(ligne);
}
