import { act, renderHook } from "@testing-library/react";
import { useCatalogueFiltres } from "@/hooks/useReservations";

const replace = jest.fn();
let recherche = "";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  usePathname: () => "/espace/apprenant/ateliers/reserver",
  useSearchParams: () => new URLSearchParams(recherche),
}));

beforeEach(() => {
  replace.mockClear();
  recherche = "";
});

describe("useCatalogueFiltres : langue et niveau gardés dans l'URL", () => {
  it("lit la langue et le niveau (codes libres)", () => {
    recherche = "langue=zh&niveau=HSK%201";
    const { result } = renderHook(() => useCatalogueFiltres());
    expect(result.current.filtres).toEqual({ codeLangue: "zh", codeNiveau: "HSK 1", page: 1, taille: 10 });
  });

  it("écrit le niveau sous ?niveau= et revient à la première page", () => {
    recherche = "langue=en&page=2";
    const { result } = renderHook(() => useCatalogueFiltres());
    act(() => result.current.setFiltres({ codeNiveau: "B1" }));
    expect(replace).toHaveBeenCalledWith("/espace/apprenant/ateliers/reserver?langue=en&niveau=B1", { scroll: false });
  });
});
