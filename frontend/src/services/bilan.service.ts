/*
 * Bilan de fin de session (US158) : le backend appelle le service IA puis enregistre le bilan.
 * - `creer` : fin de la session de conversation de l'apprenant (PARCOURS_MOCK suit le parcours simulé) ;
 * - `bilansFormateur` : bilans de la langue enseignée par le formateur connecté (API_MOCK pour la démonstration).
 */
import { apiRequest } from "@/lib/api-client";
import { API_MOCK, PARCOURS_MOCK } from "@/lib/env";
import { bilanSessionDemo, BILANS_DEMO } from "@/mocks/bilan.mock";
import { delay } from "@/mocks/delay";
import type { BilanFormateur, BilanSession } from "@/types/bilan";
import type { MessageChatbot } from "@/types/parcours-personnalise";
import { ENDPOINTS } from "./endpoints";
import { toBilanFormateur, toBilanSession, type BilanFormateurDto, type BilanSessionDto } from "./bilan.mapper";
import { DELAI_IA_MS, HISTORIQUE_CHATBOT_MAX } from "./parcours-personnalise.service";

export interface BilanService {
  /** Synthétiser puis enregistrer le bilan d'une session de conversation. */
  creer(idParcours: number, historique: MessageChatbot[]): Promise<BilanSession>;
  /** Bilans récents des apprenants de la langue enseignée par le formateur connecté. */
  bilansFormateur(): Promise<BilanFormateur[]>;
}

/** Le service IA ne reçoit que les derniers tours de parole (ia-service/app/schemas/chatbot.py). */
const corpsBilan = (historique: MessageChatbot[]) => ({
  historique: historique.slice(-HISTORIQUE_CHATBOT_MAX),
});

export const httpBilanService: BilanService = {
  async creer(idParcours, historique) {
    const dto = await apiRequest<BilanSessionDto>(ENDPOINTS.parcours.bilan(idParcours), {
      method: "POST",
      body: corpsBilan(historique),
      timeoutMs: DELAI_IA_MS,
    });
    return toBilanSession(dto);
  },
  async bilansFormateur() {
    const dto = await apiRequest<BilanFormateurDto[]>(ENDPOINTS.formateursBilans);
    return dto.map(toBilanFormateur);
  },
};

export const mockBilanService: BilanService = {
  async creer(idParcours) {
    await delay(300);
    return bilanSessionDemo(idParcours);
  },
  async bilansFormateur() {
    await delay(300);
    return BILANS_DEMO;
  },
};

/** Fin de session : suit le parcours simulé, qui n'a pas d'identifiant réel côté backend. */
export const bilanSessionService = PARCOURS_MOCK ? mockBilanService : httpBilanService;
/** Page formateur : démonstration seulement quand toute l'API est simulée. */
export const bilansFormateurService = API_MOCK ? mockBilanService : httpBilanService;
