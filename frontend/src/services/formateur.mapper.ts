import { toTypeContrat } from "@/lib/formateur";
import type { Formateur } from "@/types/formateur";
import { toLangue, type LangueDto } from "./langue.mapper";
import { toUtilisateur, type UtilisateurDto } from "./utilisateur.mapper";

/* Classe « Formateur » au format de l'API : Utilisateur + ses attributs propres et sa langue enseignée. */

export interface FormateurDto extends UtilisateurDto {
  role: "FORMATEUR";
  type_contrat: string | null;
  certifications: string | null;
  langue_enseignee: LangueDto | null;
}

export const toFormateur = (dto: FormateurDto): Formateur => ({
  ...toUtilisateur(dto),
  role: "FORMATEUR",
  typeContrat: toTypeContrat(dto.type_contrat),
  certifications: dto.certifications,
  langueEnseignee: dto.langue_enseignee ? toLangue(dto.langue_enseignee) : null,
});
