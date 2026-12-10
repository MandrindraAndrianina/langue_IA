import type { Certification, LangueAvecNiveaux, LangueGeree } from "@/types/langue";
import { toNiveau, type NiveauDto } from "./niveau.mapper";

/* Classe « Langue » (paquetage Pédagogie) au format de l'API, partagée par les services qui la renvoient. */

export interface LangueDto {
  id_langue: number;
  code: string;
  libelle: string;
}

export const toLangue = (dto: LangueDto): LangueGeree => ({
  idLangue: dto.id_langue,
  code: dto.code,
  libelle: dto.libelle,
});

export interface CertificationDto {
  id_certification: number;
  libelle: string;
}

const toCertification = (dto: CertificationDto): Certification => ({
  idCertification: dto.id_certification,
  libelle: dto.libelle,
});

/** Langue, ses niveaux (association LangueNiveau) et ses certifications. */
export interface LangueAvecNiveauxDto extends LangueDto {
  niveaux: NiveauDto[];
  certifications: CertificationDto[];
}

export const toLangueAvecNiveaux = (dto: LangueAvecNiveauxDto): LangueAvecNiveaux => ({
  ...toLangue(dto),
  niveaux: dto.niveaux.map(toNiveau),
  certifications: dto.certifications.map(toCertification).sort((a, b) => a.libelle.localeCompare(b.libelle, "fr")),
});
