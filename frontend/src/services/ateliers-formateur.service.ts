import { apiRequest } from "@/lib/api-client";
import { API_MOCK } from "@/lib/env";
import { ateliersFormateurMock } from "@/mocks/ateliers-formateur.mock";
import type { AteliersFormateur } from "@/types/atelier";
import { toAteliersFormateur, type AteliersFormateurDto } from "./atelier.mapper";
import { ENDPOINTS } from "./endpoints";

/*
 * Ateliers du formateur connecté (rôle FORMATEUR, vérifié par le backend) : il ne voit que ceux qu'il anime.
 * Ses inscrits se lisent avec ateliersService.inscrits (GET /ateliers/{id}/inscrits, ouvert à son formateur).
 */

export const httpAteliersFormateurService = {
  async mesAteliers(): Promise<AteliersFormateur> {
    return toAteliersFormateur(await apiRequest<AteliersFormateurDto>(ENDPOINTS.ateliers.duFormateur));
  },
};

/** Données simulées tant que NEXT_PUBLIC_MODE=demo (voir .env.development). */
export const ateliersFormateurService: typeof httpAteliersFormateurService = API_MOCK
  ? ateliersFormateurMock
  : httpAteliersFormateurService;
