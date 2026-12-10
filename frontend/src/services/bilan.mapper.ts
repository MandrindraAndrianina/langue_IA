/*
 * Contrat du bilan de fin de session (champs en snake_case renvoyés par le backend)
 * et conversion vers les types du frontend. Voir docs/api/contrat-frontend.md, section « Bilan de session ».
 */
import type { BilanFormateur, BilanSession, ErreurRecurrenteBilan } from "@/types/bilan";

/** Erreur récurrente telle que renvoyée par le backend. */
export interface ErreurRecurrenteBilanDto {
  titre: string;
  domaine: string;
  exemple: string;
  conseil: string;
}

/** Réponse de POST /parcours/{id_parcours}/bilan. */
export interface BilanSessionDto {
  id_bilan: number;
  id_parcours: number | null;
  code_langue: string;
  niveau: string;
  date_creation: string;
  erreurs: ErreurRecurrenteBilanDto[];
}

/** Élément de GET /formateurs/bilans. */
export interface BilanFormateurDto extends BilanSessionDto {
  prenom_apprenant: string;
  nom_apprenant: string;
}

export function toErreurRecurrenteBilan(dto: ErreurRecurrenteBilanDto): ErreurRecurrenteBilan {
  return { titre: dto.titre, domaine: dto.domaine, exemple: dto.exemple, conseil: dto.conseil };
}

export function toBilanSession(dto: BilanSessionDto): BilanSession {
  return {
    idBilan: dto.id_bilan,
    idParcours: dto.id_parcours,
    codeLangue: dto.code_langue,
    niveau: dto.niveau,
    dateCreation: dto.date_creation,
    erreurs: dto.erreurs.map(toErreurRecurrenteBilan),
  };
}

export function toBilanFormateur(dto: BilanFormateurDto): BilanFormateur {
  return {
    ...toBilanSession(dto),
    prenomApprenant: dto.prenom_apprenant,
    nomApprenant: dto.nom_apprenant,
  };
}
