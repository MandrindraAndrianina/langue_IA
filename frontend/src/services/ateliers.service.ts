import { apiRequest } from "@/lib/api-client";
import { API_MOCK } from "@/lib/env";
import { ateliersMock } from "@/mocks/ateliers.mock";
import type { Atelier, AtelierPayload, AteliersFiltres, PersonneAtelier } from "@/types/atelier";
import type { Paginated } from "@/types/pagination";
import { toAtelier, toAtelierBody, toPersonneAtelier, type AtelierDto, type PersonneAtelierDto } from "./atelier.mapper";
import { ENDPOINTS } from "./endpoints";

/*
 * Administration des ateliers (permission workshops:manage, vérifiée par le backend). Les règles (capacité 8 à 10,
 * formateur qui enseigne la langue et libre sur le créneau, niveau ouvert pour la langue…) sont appliquées par le
 * backend : en cas de refus, son message en français est dans ApiError.detail.
 */

interface PageDto<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export const httpAteliersService = {
  /** Du plus proche au plus lointain. */
  async lister({ statut, codeLangue, page, taille }: AteliersFiltres): Promise<Paginated<Atelier>> {
    const dto = await apiRequest<PageDto<AtelierDto>>(ENDPOINTS.ateliers.liste, {
      query: { page, page_size: taille, statut, code_langue: codeLangue },
    });
    return { items: dto.items.map(toAtelier), total: dto.total, page: dto.page, taille: dto.page_size };
  },

  async creer(payload: AtelierPayload): Promise<Atelier> {
    return toAtelier(
      await apiRequest<AtelierDto>(ENDPOINTS.ateliers.liste, { method: "POST", body: toAtelierBody(payload) }),
    );
  },

  /** PATCH partiel. Avec des inscrits, seuls titre, description, salle et capacité sont acceptés. */
  async modifier(idAtelier: number, payload: AtelierPayload): Promise<Atelier> {
    return toAtelier(
      await apiRequest<AtelierDto>(ENDPOINTS.ateliers.atelier(idAtelier), { method: "PATCH", body: toAtelierBody(payload) }),
    );
  },

  /** Annule l'atelier (définitif) ; ses réservations confirmées sont annulées et leur quota restitué. */
  async annuler(idAtelier: number): Promise<Atelier> {
    return toAtelier(await apiRequest<AtelierDto>(ENDPOINTS.ateliers.annuler(idAtelier), { method: "POST" }));
  },

  /** Apprenants dont la réservation est confirmée (nom et prénom seulement). */
  async inscrits(idAtelier: number): Promise<PersonneAtelier[]> {
    const dto = await apiRequest<PersonneAtelierDto[]>(ENDPOINTS.ateliers.inscrits(idAtelier));
    return dto.map(toPersonneAtelier);
  },
};

/** Données simulées tant que NEXT_PUBLIC_MODE=demo (voir .env.development). */
export const ateliersService: typeof httpAteliersService = API_MOCK ? ateliersMock : httpAteliersService;
