import { act, renderHook } from "@testing-library/react";
import { useAteliersFiltres } from "@/hooks/useAteliers";

const replace = jest.fn();
let recherche = "";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  usePathname: () => "/espace/admin/ateliers",
  useSearchParams: () => new URLSearchParams(recherche),
}));

beforeEach(() => {
  replace.mockClear();
  recherche = "";
});

describe("useAteliersFiltres : filtres gardés dans l'URL", () => {
  it("lit le statut (choix fermé) et la langue (code libre)", () => {
    recherche = "statut=COMPLET&langue=zh&page=2&taille=20";
    const { result } = renderHook(() => useAteliersFiltres());
    expect(result.current.filtres).toEqual({ statut: "COMPLET", codeLangue: "zh", page: 2, taille: 20 });
  });

  it("ignore un statut inconnu", () => {
    recherche = "statut=FERME";
    const { result } = renderHook(() => useAteliersFiltres());
    expect(result.current.filtres).toEqual({ statut: null, codeLangue: null, page: 1, taille: 10 });
  });

  it("écrit la langue sous ?langue= et revient à la première page", () => {
    recherche = "page=3";
    const { result } = renderHook(() => useAteliersFiltres());
    act(() => result.current.setFiltres({ codeLangue: "en" }));
    expect(replace).toHaveBeenCalledWith("/espace/admin/ateliers?langue=en", { scroll: false });
  });
});
