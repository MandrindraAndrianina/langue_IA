"use client";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useMemo } from "react";
import { reservationsService } from "@/services/reservations.service";
import type { CatalogueFiltres } from "@/types/atelier";
import { queryKeys } from "./queryKeys";
import { useFiltresUrl } from "./useFiltresUrl";

/* Ateliers côté apprenant : « Mes ateliers », catalogue, détail, réservation et annulation. */

/** Le backend renvoie au plus 50 réservations par appel. */
const LIMITE = 50;

/** aVenir : réservations confirmées à venir ; sinon toutes (l'historique en est déduit, voir lib/reservation). */
export function useMesReservations(aVenir: boolean) {
  return useQuery({
    queryKey: queryKeys.mesReservations(aVenir),
    queryFn: () => reservationsService.mesReservations({ aVenir, limite: LIMITE }),
  });
}

export function useCatalogueAteliers(filtres: CatalogueFiltres) {
  return useQuery({
    queryKey: queryKeys.catalogueAteliers(filtres),
    queryFn: () => reservationsService.catalogue(filtres),
    placeholderData: keepPreviousData,
  });
}

// Langue et niveau sont des codes gérés par l'administrateur (critères libres)
const CRITERES = { langue: null, niveau: null };

/** Filtres du catalogue, gardés dans l'URL (?langue=&niveau=&page=&taille=). */
export function useCatalogueFiltres() {
  const { filtres, setFiltres } = useFiltresUrl(CRITERES);
  const catalogueFiltres = useMemo<CatalogueFiltres>(
    () => ({ codeLangue: filtres.langue, codeNiveau: filtres.niveau, page: filtres.page, taille: filtres.taille }),
    [filtres],
  );
  const setCatalogueFiltres = useCallback(
    ({ codeLangue, codeNiveau, ...autres }: Partial<CatalogueFiltres>) =>
      setFiltres({
        ...autres,
        ...(codeLangue !== undefined && { langue: codeLangue }),
        ...(codeNiveau !== undefined && { niveau: codeNiveau }),
      }),
    [setFiltres],
  );
  return { filtres: catalogueFiltres, setFiltres: setCatalogueFiltres };
}

/** Détail d'un atelier pour l'apprenant ; aucune requête tant qu'aucun atelier n'est choisi. */
export function useDetailAtelier(idAtelier: number | null) {
  return useQuery({
    queryKey: queryKeys.detailAtelier(idAtelier ?? 0),
    queryFn: () => reservationsService.detail(idAtelier!),
    enabled: idAtelier !== null,
  });
}

/** Après une réservation ou une annulation : mes réservations, et les places des ateliers (catalogue, détail). */
function useRechargerReservations() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.reservationsToutes }),
      queryClient.invalidateQueries({ queryKey: queryKeys.ateliersTous }),
    ]);
}

export function useReserverAtelier() {
  const recharger = useRechargerReservations();
  return useMutation({ mutationFn: reservationsService.reserver, onSuccess: recharger });
}

export function useAnnulerReservation() {
  const recharger = useRechargerReservations();
  return useMutation({ mutationFn: reservationsService.annuler, onSuccess: recharger });
}
