import type { Atelier, AtelierFormValues, AtelierPayload, StatutAtelier } from "@/types/atelier";
import type { Formateur } from "@/types/formateur";

/*
 * Règles d'affichage et de saisie des ateliers. Les règles métier restent au backend (capacité, chevauchements,
 * niveau ouvert pour la langue…) : ici, seulement ce qu'il faut pour guider l'administrateur avant l'envoi.
 */

export const STATUT_ATELIER_LABELS: Record<StatutAtelier, string> = {
  OUVERT: "Ouvert",
  COMPLET: "Complet",
  ANNULE: "Annulé",
};

export const STATUTS_ATELIER = Object.keys(STATUT_ATELIER_LABELS) as StatutAtelier[];

/** Capacité d'un atelier de conversation en petit groupe (R14). */
export const CAPACITES_ATELIER = [8, 9, 10] as const;
export const DUREE_MIN = 15;
export const DUREE_MAX = 600;
export const TITRE_MAX = 150;
export const DESCRIPTION_MAX = 5000;
export const SALLE_MAX = 100;

/*
 * Heures du centre : Antananarivo, UTC+3 toute l'année (pas d'heure d'été). Le backend stocke en UTC ; l'affichage
 * et la saisie se font dans le fuseau du centre, quel que soit celui du navigateur.
 */
export const FUSEAU_CENTRE = "Indian/Antananarivo";
const DECALAGE_CENTRE = "+03:00";

const formatJour = new Intl.DateTimeFormat("fr-FR", {
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: FUSEAU_CENTRE,
});
const formatHeure = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit", timeZone: FUSEAU_CENTRE });

/** « 2026-10-14T06:00:00Z » → « mer. 14 oct. 2026 » (heure du centre). */
export const formatJourAtelier = (iso: string): string => formatJour.format(new Date(iso));

/** « 09:00 – 11:00 » (heure du centre). */
export const formatPlageHoraire = (debut: string, fin: string): string =>
  `${formatHeure.format(new Date(debut))} – ${formatHeure.format(new Date(fin))}`;

/** ISO (UTC) → valeur d'un <input type="datetime-local"> dans le fuseau du centre : « 2026-10-14T09:00 ». */
export function versSaisieCentre(iso: string): string {
  const parties = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
      timeZone: FUSEAU_CENTRE,
    })
      .formatToParts(new Date(iso))
      .map((p) => [p.type, p.value]),
  );
  return `${parties.year}-${parties.month}-${parties.day}T${parties.hour}:${parties.minute}`;
}

/** Saisie « 2026-10-14T09:00 » (heure du centre) → ISO avec fuseau « 2026-10-14T09:00:00+03:00 ». */
export const depuisSaisieCentre = (saisie: string): string => `${saisie}:00${DECALAGE_CENTRE}`;

/** Un atelier annulé, ou déjà commencé, n'est plus ni modifiable ni annulable. */
export const estModifiable = (atelier: Atelier, maintenant = Date.now()): boolean =>
  atelier.statut !== "ANNULE" && Date.parse(atelier.dateHeure) > maintenant;

/** Avec des inscrits, le backend n'accepte plus que titre, description, salle et capacité. */
export const aDesInscrits = (atelier: Atelier | null): boolean => (atelier?.inscrits ?? 0) > 0;

export const nomPersonne = (f: { prenom: string; nom: string }): string => `${f.prenom} ${f.nom}`;

/** Formateurs actifs dont la langue enseignée est celle de l'atelier (R2), triés par nom ; tous si aucune langue n'est choisie. */
export const formateursDeLangue = (formateurs: Formateur[], codeLangue: string): Formateur[] =>
  formateurs
    .filter((f) => f.statut === "ACTIF" && (!codeLangue || f.langueEnseignee?.code === codeLangue))
    .sort((a, b) => a.nom.localeCompare(b.nom, "fr") || a.prenom.localeCompare(b.prenom, "fr"));

export const toAtelierFormValues = (atelier: Atelier | null): AtelierFormValues =>
  atelier
    ? {
        titre: atelier.titre,
        description: atelier.description,
        codeLangue: atelier.langue.code,
        codeNiveau: atelier.niveau.code,
        dateHeure: versSaisieCentre(atelier.dateHeure),
        duree: String(atelier.duree),
        capaciteMax: String(atelier.capaciteMax),
        salle: atelier.salle,
        idFormateur: String(atelier.formateur.idUser),
      }
    : {
        titre: "",
        description: "",
        codeLangue: "",
        codeNiveau: "",
        dateHeure: "",
        duree: "90",
        capaciteMax: String(CAPACITES_ATELIER[0]),
        salle: "",
        idFormateur: "",
      };

const normaliser = (texte: string) => texte.trim().replace(/\s+/g, " ");

/** Toutes les valeurs du formulaire, converties au format du payload. */
function payloadComplet(v: AtelierFormValues): Required<AtelierPayload> {
  return {
    titre: normaliser(v.titre),
    description: v.description.trim(),
    dateHeure: depuisSaisieCentre(v.dateHeure),
    duree: Number(v.duree),
    capaciteMax: Number(v.capaciteMax),
    salle: normaliser(v.salle),
    idFormateur: Number(v.idFormateur),
    codeLangue: v.codeLangue,
    codeNiveau: v.codeNiveau,
  };
}

/**
 * Création : tous les champs. Modification : seulement les champs changés, car le backend refuse tout champ
 * verrouillé envoyé pour un atelier qui a des inscrits, même inchangé.
 */
export function toAtelierPayload(values: AtelierFormValues, atelier: Atelier | null): AtelierPayload {
  const complet = payloadComplet(values);
  if (!atelier) return complet;
  const initial = payloadComplet(toAtelierFormValues(atelier));
  return Object.fromEntries(
    (Object.keys(complet) as (keyof AtelierPayload)[])
      .filter((champ) => complet[champ] !== initial[champ])
      .map((champ) => [champ, complet[champ]]),
  ) as AtelierPayload;
}

const sansAccents = (texte: string) => texte.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

/**
 * Filtre local d'une liste déjà complète (ateliers du formateur) : intitulé, langue ou salle contenant le texte,
 * sans tenir compte des accents ni de la casse, et statut.
 */
export function filtrerAteliers(ateliers: Atelier[], recherche: string, statut: StatutAtelier | null): Atelier[] {
  const terme = sansAccents(recherche.trim());
  return ateliers.filter(
    (a) => (!statut || a.statut === statut) && (!terme || sansAccents(`${a.titre} ${a.langue.libelle} ${a.salle}`).includes(terme)),
  );
}
