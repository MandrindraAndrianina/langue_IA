"use client";
import { useQuery } from "@tanstack/react-query";
import { ateliersFormateurService } from "@/services/ateliers-formateur.service";
import { queryKeys } from "./queryKeys";

/** Ateliers du formateur connecté, à venir et passés (ses inscrits : useInscritsAtelier). */
export function useMesAteliersFormateur() {
  return useQuery({
    queryKey: queryKeys.ateliersFormateur,
    queryFn: () => ateliersFormateurService.mesAteliers(),
  });
}
