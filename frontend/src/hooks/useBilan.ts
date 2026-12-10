"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { bilanSessionService, bilansFormateurService } from "@/services/bilan.service";
import type { MessageChatbot } from "@/types/parcours-personnalise";
import { queryKeys } from "./queryKeys";

/**
 * Bilan de fin de session (US158) : la synthèse IA peut prendre plusieurs dizaines de secondes.
 * Une panne n'est pas remontée à l'apprenant : la conversation reste utilisable.
 */
export function useBilanSession(idParcours: number) {
  return useMutation({
    mutationFn: (historique: MessageChatbot[]) => bilanSessionService.creer(idParcours, historique),
  });
}

/** Bilans récents des apprenants de la langue enseignée par le formateur connecté. */
export function useBilansFormateur() {
  return useQuery({ queryKey: queryKeys.bilansFormateur, queryFn: bilansFormateurService.bilansFormateur });
}
