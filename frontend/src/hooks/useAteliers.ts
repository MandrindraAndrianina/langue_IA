"use client";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useMemo } from "react";
import { STATUTS_ATELIER } from "@/lib/atelier";
import { ateliersService } from "@/services/ateliers.service";
import { formateursService } from "@/services/formateurs.service";
import type { AtelierPayload, AteliersFiltres, StatutAtelier } from "@/types/atelier";
import type { FormateursFiltres } from "@/types/formateur";
import { queryKeys } from "./queryKeys";
import { useFiltresUrl } from "./useFiltresUrl";

/* Administration des ateliers : liste, création, modification, annulation et inscrits. */

/** Page d'ateliers ; la page précédente reste affichée pendant le chargement de la suivante. */
export function useAteliers(filtres: AteliersFiltres) {
  return useQuery({
    queryKey: queryKeys.ateliers(filtres),
    queryFn: () => ateliersService.lister(filtres),
    placeholderData: keepPreviousData,
  });
}

// Le statut est un choix fermé ; la langue est un code géré par l'administrateur (critère libre)
const CRITERES = { statut: STATUTS_ATELIER, langue: null };

/** Filtres de la liste, gardés dans l'URL (?statut=&langue=&page=&taille=). */
export function useAteliersFiltres() {
  const { filtres, setFiltres } = useFiltresUrl(CRITERES);
  const ateliersFiltres = useMemo<AteliersFiltres>(
    () => ({ statut: filtres.statut as StatutAtelier | null, codeLangue: filtres.langue, page: filtres.page, taille: filtres.taille }),
    [filtres],
  );
  const setAteliersFiltres = useCallback(
    ({ codeLangue, ...autres }: Partial<AteliersFiltres>) =>
      setFiltres({ ...autres, ...(codeLangue !== undefined && { langue: codeLangue }) }),
    [setFiltres],
  );
  return { filtres: ateliersFiltres, setFiltres: setAteliersFiltres };
}

/** Après une modification : la liste, les inscrits et le compteur « ateliers programmés » du tableau de bord. */
function useRechargerAteliers() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.ateliersTous }),
      queryClient.invalidateQueries({ queryKey: queryKeys.statistiquesAdmin }),
    ]);
}

export function useCreerAtelier() {
  const recharger = useRechargerAteliers();
  return useMutation({ mutationFn: ateliersService.creer, onSuccess: recharger });
}

export function useModifierAtelier() {
  const recharger = useRechargerAteliers();
  return useMutation({
    mutationFn: ({ idAtelier, payload }: { idAtelier: number; payload: AtelierPayload }) =>
      ateliersService.modifier(idAtelier, payload),
    onSuccess: recharger,
  });
}

export function useAnnulerAtelier() {
  const recharger = useRechargerAteliers();
  return useMutation({ mutationFn: ateliersService.annuler, onSuccess: recharger });
}

/** Inscrits confirmés d'un atelier (administrateur, ou formateur de l'atelier) ; aucune requête sans atelier choisi. */
export function useInscritsAtelier(idAtelier: number | null) {
  return useQuery({
    queryKey: queryKeys.inscritsAtelier(idAtelier ?? 0),
    queryFn: () => ateliersService.inscrits(idAtelier!),
    enabled: idAtelier !== null,
  });
}

/** Formateurs actifs (50 au plus, taille maximale d'une page du backend), pour le choix du formateur d'un atelier. */
const FORMATEURS_ACTIFS: FormateursFiltres = { recherche: "", statut: "ACTIF", page: 1, taille: 50 };

export function useFormateursActifs() {
  return useQuery({
    queryKey: queryKeys.formateurs(FORMATEURS_ACTIFS),
    queryFn: () => formateursService.lister(FORMATEURS_ACTIFS),
    select: (page) => page.items,
  });
}
