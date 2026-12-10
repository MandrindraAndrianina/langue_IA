import { apiRequest } from "@/lib/api-client";
import { API_MOCK } from "@/lib/env";
import { reservationsMock } from "@/mocks/reservations.mock";
import type { AnnulationReservation, Atelier, AtelierDetail, CatalogueFiltres, Reservation } from "@/types/atelier";
import type { Paginated } from "@/types/pagination";
import {
  toAnnulation,
  toAtelier,
  toAtelierDetail,
  toReservation,
  type AnnulationDto,
  type AtelierDetailDto,
  type AtelierDto,
  type ReservationDto,
} from "./atelier.mapper";
import { ENDPOINTS } from "./endpoints";

/*
 * Ateliers côté apprenant : catalogue, détail, réservation et « Mes ateliers ». Le backend vérifie les règles
 * pédagogiques et la disponibilité ; en cas de refus, son message est dans ApiError.detail.
 */

interface PageDto<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export const httpReservationsService = {
  /** Ateliers ouverts qui n'ont pas encore commencé, du plus proche au plus lointain. */
  async catalogue({ codeLangue, codeNiveau, page, taille }: CatalogueFiltres): Promise<Paginated<Atelier>> {
    const dto = await apiRequest<PageDto<AtelierDto>>(ENDPOINTS.ateliers.liste, {
      query: {
        page,
        page_size: taille,
        statut: "OUVERT",
        a_partir_du: new Date().toISOString(),
        code_langue: codeLangue,
        code_niveau: codeNiveau,
      },
    });
    return { items: dto.items.map(toAtelier), total: dto.total, page: dto.page, taille: dto.page_size };
  },

  /** Détail, avec la réservation de l'apprenant et la raison pour laquelle il ne peut pas réserver. */
  async detail(idAtelier: number): Promise<AtelierDetail> {
    return toAtelierDetail(await apiRequest<AtelierDetailDto>(ENDPOINTS.ateliers.atelier(idAtelier)));
  },

  /** Réservation immédiatement confirmée (pas de liste d'attente). */
  async reserver(idAtelier: number): Promise<Reservation> {
    return toReservation(await apiRequest<ReservationDto>(ENDPOINTS.ateliers.reserver(idAtelier), { method: "POST" }));
  },

  /** Annulation au plus tard 24 h avant le début (D-AT-6) ; au-delà, refus 409 avec le message du backend. */
  async annuler(idReservation: number): Promise<AnnulationReservation> {
    return toAnnulation(
      await apiRequest<AnnulationDto>(ENDPOINTS.ateliers.reservation(idReservation), { method: "DELETE" }),
    );
  },

  /**
   * aVenir : réservations confirmées des ateliers à venir, les plus proches d'abord.
   * Sinon : toutes les réservations (passées, annulées comprises), les plus récentes d'abord.
   */
  async mesReservations({ aVenir, limite }: { aVenir: boolean; limite: number }): Promise<Reservation[]> {
    const dto = await apiRequest<ReservationDto[]>(ENDPOINTS.ateliers.mesReservations, {
      query: { a_venir: aVenir, limite },
    });
    return dto.map(toReservation);
  },
};

/** Données simulées tant que NEXT_PUBLIC_MODE=demo (voir .env.development). */
export const reservationsService: typeof httpReservationsService = API_MOCK ? reservationsMock : httpReservationsService;
