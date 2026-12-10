import type {
  AnnulationReservation,
  AteliersFormateur,
  Atelier,
  AtelierDetail,
  AtelierPayload,
  AtelierResume,
  PersonneAtelier,
  Reservation,
  StatutAtelier,
  StatutReservation,
} from "@/types/atelier";

/* Classe « Atelier » au format de l'API (snake_case) et conversions vers les types du frontend. */

export interface PersonneAtelierDto {
  id_user: number;
  nom: string;
  prenom: string;
}

export interface AtelierDto {
  id_atelier: number;
  titre: string;
  description: string;
  date_heure: string;
  fin: string;
  duree: number;
  salle: string;
  statut: StatutAtelier;
  capacite_max: number;
  places_restantes: number;
  langue: { code: string; libelle: string };
  niveau: { code: string; libelle: string };
  formateur: PersonneAtelierDto;
}

export const toPersonneAtelier = (dto: PersonneAtelierDto): PersonneAtelier => ({
  idUser: dto.id_user,
  nom: dto.nom,
  prenom: dto.prenom,
});

export const toAtelier = (dto: AtelierDto): Atelier => ({
  idAtelier: dto.id_atelier,
  titre: dto.titre,
  description: dto.description,
  dateHeure: dto.date_heure,
  fin: dto.fin,
  duree: dto.duree,
  salle: dto.salle,
  statut: dto.statut,
  capaciteMax: dto.capacite_max,
  placesRestantes: dto.places_restantes,
  inscrits: Math.max(dto.capacite_max - dto.places_restantes, 0),
  langue: { code: dto.langue.code, libelle: dto.langue.libelle },
  niveau: { code: dto.niveau.code, libelle: dto.niveau.libelle },
  formateur: toPersonneAtelier(dto.formateur),
});

/** Corps de POST / PATCH /ateliers : snake_case, seuls les champs fournis. */
export const toAtelierBody = (payload: AtelierPayload): Record<string, unknown> =>
  Object.fromEntries(
    Object.entries({
      titre: payload.titre,
      description: payload.description,
      date_heure: payload.dateHeure,
      duree: payload.duree,
      capacite_max: payload.capaciteMax,
      salle: payload.salle,
      id_formateur: payload.idFormateur,
      code_langue: payload.codeLangue,
      code_niveau: payload.codeNiveau,
    }).filter(([, valeur]) => valeur !== undefined),
  );

/* Côté apprenant : résumé d'atelier dans une réservation, réservation et détail avec « ma réservation ». */

export type AtelierResumeDto = Pick<
  AtelierDto,
  "id_atelier" | "titre" | "date_heure" | "fin" | "duree" | "salle" | "statut" | "langue" | "niveau" | "formateur"
>;

export interface ReservationDto {
  id_reservation: number;
  id_atelier: number;
  statut: StatutReservation;
  date_reservation: string;
  date_annulation: string | null;
  atelier: AtelierResumeDto;
}

export interface AtelierDetailDto extends AtelierDto {
  ma_reservation: { id_reservation: number; statut: StatutReservation } | null;
  /** null pour un rôle autre qu'apprenant (la page apprenant reçoit toujours un booléen). */
  reservable: boolean | null;
  raison_non_reservable: string | null;
}

export interface AnnulationDto {
  reservation: ReservationDto;
  quota_restitue: boolean | null;
}

export const toAtelierResume = (dto: AtelierResumeDto): AtelierResume => ({
  idAtelier: dto.id_atelier,
  titre: dto.titre,
  dateHeure: dto.date_heure,
  fin: dto.fin,
  duree: dto.duree,
  salle: dto.salle,
  statut: dto.statut,
  langue: { code: dto.langue.code, libelle: dto.langue.libelle },
  niveau: { code: dto.niveau.code, libelle: dto.niveau.libelle },
  formateur: toPersonneAtelier(dto.formateur),
});

export const toReservation = (dto: ReservationDto): Reservation => ({
  idReservation: dto.id_reservation,
  idAtelier: dto.id_atelier,
  statut: dto.statut,
  dateReservation: dto.date_reservation,
  dateAnnulation: dto.date_annulation,
  atelier: toAtelierResume(dto.atelier),
});

export const toAtelierDetail = (dto: AtelierDetailDto): AtelierDetail => ({
  ...toAtelier(dto),
  maReservation: dto.ma_reservation && { idReservation: dto.ma_reservation.id_reservation, statut: dto.ma_reservation.statut },
  reservable: dto.reservable ?? false,
  raisonNonReservable: dto.raison_non_reservable,
});

export const toAnnulation = (dto: AnnulationDto): AnnulationReservation => ({
  reservation: toReservation(dto.reservation),
  quotaRestitue: dto.quota_restitue,
});

/* Côté formateur : GET /formateur/ateliers. */

export interface AteliersFormateurDto {
  a_venir: (AtelierDto & { nombre_inscrits: number })[];
  passes: (AtelierDto & { nombre_inscrits: number })[];
}

const toAtelierFormateur = (dto: AtelierDto & { nombre_inscrits: number }): Atelier => ({
  ...toAtelier(dto),
  inscrits: dto.nombre_inscrits,
});

export const toAteliersFormateur = (dto: AteliersFormateurDto): AteliersFormateur => ({
  aVenir: dto.a_venir.map(toAtelierFormateur),
  passes: dto.passes.map(toAtelierFormateur),
});
