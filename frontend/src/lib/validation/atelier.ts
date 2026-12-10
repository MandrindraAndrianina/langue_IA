import {
  CAPACITES_ATELIER,
  DESCRIPTION_MAX,
  DUREE_MAX,
  DUREE_MIN,
  SALLE_MAX,
  TITRE_MAX,
  depuisSaisieCentre,
} from "@/lib/atelier";
import type { AtelierFormValues } from "@/types/atelier";
import type { FieldErrors } from "@/types/form";
import { compact } from "./auth";

const texteRequis = (valeur: string, max: number, vide: string, long: string): string | undefined => {
  const texte = valeur.trim();
  if (!texte) return vide;
  return texte.length > max ? long : undefined;
};

function validerDate(saisie: string, maintenant: number): string | undefined {
  if (!saisie) return "Choisissez la date et l'heure de début.";
  const debut = Date.parse(depuisSaisieCentre(saisie));
  if (Number.isNaN(debut)) return "Date invalide.";
  return debut <= maintenant ? "La date doit être à venir." : undefined;
}

function validerDuree(saisie: string): string | undefined {
  const duree = Number(saisie);
  return Number.isInteger(duree) && duree >= DUREE_MIN && duree <= DUREE_MAX
    ? undefined
    : `La durée doit être comprise entre ${DUREE_MIN} et ${DUREE_MAX} minutes.`;
}

/**
 * Contrôles avant envoi, alignés sur le backend. `dateVerrouillee` : la date d'un atelier qui a des inscrits n'est
 * plus modifiable, elle n'est donc pas revalidée (elle peut être proche mais reste à venir).
 */
export function validateAtelier(
  values: AtelierFormValues,
  { dateVerrouillee = false, maintenant = Date.now() }: { dateVerrouillee?: boolean; maintenant?: number } = {},
): FieldErrors<AtelierFormValues> {
  return compact<AtelierFormValues>({
    titre: texteRequis(values.titre, TITRE_MAX, "Saisissez l'intitulé de l'atelier.", `L'intitulé ne doit pas dépasser ${TITRE_MAX} caractères.`),
    description: texteRequis(
      values.description,
      DESCRIPTION_MAX,
      "Décrivez le déroulé de l'atelier.",
      `La description ne doit pas dépasser ${DESCRIPTION_MAX} caractères.`,
    ),
    codeLangue: values.codeLangue ? undefined : "Choisissez la langue de l'atelier.",
    codeNiveau: values.codeNiveau ? undefined : "Choisissez le niveau requis.",
    dateHeure: dateVerrouillee ? undefined : validerDate(values.dateHeure, maintenant),
    duree: validerDuree(values.duree),
    capaciteMax: (CAPACITES_ATELIER as readonly number[]).includes(Number(values.capaciteMax))
      ? undefined
      : "La capacité doit être de 8, 9 ou 10 places.",
    salle: texteRequis(values.salle, SALLE_MAX, "Indiquez la salle.", `La salle ne doit pas dépasser ${SALLE_MAX} caractères.`),
    idFormateur: values.idFormateur ? undefined : "Choisissez le formateur.",
  });
}
