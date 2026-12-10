"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef } from "react";
import { TAILLES_PAGE } from "@/lib/pagination";

/** Critères communs à toutes les listes paginées. */
export interface FiltresListe {
  recherche: string;
  /** Numéro de page, à partir de 1. */
  page: number;
  taille: number;
}

/** Critère libre : valeur non vide et courte (au plus 20 caractères). */
const estValeurLibre = (valeur: string | null): valeur is string => Boolean(valeur && valeur.length <= 20);

/** Lit un entier positif dans l'URL, sinon la valeur par défaut. */
function entier(value: string | null, defaut: number): number {
  const n = Number(value);
  return Number.isInteger(n) && n > 0 ? n : defaut;
}

/**
 * Filtres d'une liste gardés dans l'URL (?recherche=&page=&taille=&<critère>=) : la liste filtrée
 * se partage par lien et survit à un rechargement. replace() plutôt que push() : pas d'entrée
 * d'historique par frappe.
 *
 * `criteres` : critères à choix fermé (ex. { role: ["APPRENANT", …] }), null quand absents ou inconnus.
 * Une liste `null` accepte toute valeur courte (ex. un code de langue géré par l'administrateur : { langue: null }).
 * Il doit être une constante (définie hors du composant).
 */
export function useFiltresUrl<C extends string>(criteres: Record<C, readonly string[] | null>) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();

  type Filtres = FiltresListe & Record<C, string | null>;

  const filtres = useMemo(() => {
    const taille = entier(params.get("taille"), TAILLES_PAGE[0]);
    const choix = Object.fromEntries(
      Object.entries<readonly string[] | null>(criteres).map(([cle, valeurs]) => {
        const valeur = params.get(cle);
        const acceptee = valeurs === null ? estValeurLibre(valeur) : valeur !== null && valeurs.includes(valeur);
        return [cle, acceptee ? valeur : null];
      }),
    ) as Record<C, string | null>;
    return {
      recherche: params.get("recherche") ?? "",
      page: entier(params.get("page"), 1),
      taille: (TAILLES_PAGE as readonly number[]).includes(taille) ? taille : TAILLES_PAGE[0],
      ...choix,
    } as Filtres;
  }, [params, criteres]);

  const filtresRef = useRef(filtres);
  useEffect(() => {
    filtresRef.current = filtres;
  }, [filtres]);

  /** Changer un critère de recherche ramène à la première page. */
  const setFiltres = useCallback(
    (changes: Partial<Filtres>) => {
      const next: Filtres = { ...filtresRef.current, page: 1, ...changes };
      filtresRef.current = next;
      const query = new URLSearchParams();
      if (next.recherche) query.set("recherche", next.recherche);
      for (const cle of Object.keys(criteres) as C[]) {
        if (next[cle]) query.set(cle, next[cle] as string);
      }
      if (next.page > 1) query.set("page", String(next.page));
      if (next.taille !== TAILLES_PAGE[0]) query.set("taille", String(next.taille));
      const search = query.toString();
      router.replace(search ? `${pathname}?${search}` : pathname, { scroll: false });
    },
    [criteres, pathname, router],
  );

  return { filtres, setFiltres };
}
