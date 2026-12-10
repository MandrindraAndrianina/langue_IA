import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import CatalogueView from "@/components/apprenant/ateliers/CatalogueView";
import { ROUTES } from "@/lib/routes";
import { reservationsService } from "@/services/reservations.service";
import { afficher } from "@/test/rendu-avec-query";
import { detail, reservation } from "@/test/reservations";

const replace = jest.fn();

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  usePathname: () => "/espace/apprenant/ateliers/reserver",
  useSearchParams: () => new URLSearchParams("langue=en"),
}));

jest.mock("@/services/reservations.service", () => ({
  reservationsService: { catalogue: jest.fn(), detail: jest.fn(), reserver: jest.fn(), annuler: jest.fn(), mesReservations: jest.fn() },
}));

jest.mock("@/services/test-diagnostic.service", () => ({
  testDiagnosticService: {
    langues: jest.fn().mockResolvedValue([
      { code: "en", libelle: "Anglais", cadre: "CECRL", niveaux: ["A1", "A2", "B1", "B2"], nombreQuestions: 20, disponible: true },
      { code: "zh", libelle: "Mandarin", cadre: "HSK", niveaux: ["HSK 1", "HSK 2"], nombreQuestions: 20, disponible: true },
    ]),
  },
}));

const service = reservationsService as jest.Mocked<typeof reservationsService>;
const ATELIER = detail();

beforeEach(() => {
  jest.clearAllMocks();
  service.catalogue.mockResolvedValue({ items: [ATELIER], total: 1, page: 1, taille: 10 });
});

describe("Réserver un atelier (apprenant)", () => {
  it("liste les ateliers ouverts avec les places restantes ; niveaux de la langue choisie", async () => {
    afficher(<CatalogueView />);
    const ligne = within((await screen.findByText(ATELIER.titre)).closest("tr")!);
    expect(ligne.getByText("5 places sur 8")).toBeInTheDocument();
    expect(service.catalogue).toHaveBeenCalledWith({ codeLangue: "en", codeNiveau: null, page: 1, taille: 10 });

    const niveau = screen.getByLabelText("Filtrer par niveau requis");
    await waitFor(() => expect(within(niveau).getByRole("option", { name: "B2" })).toBeInTheDocument());
    expect(within(niveau).queryByRole("option", { name: "HSK 1" })).not.toBeInTheDocument();
    fireEvent.change(niveau, { target: { value: "B1" } });
    expect(replace).toHaveBeenCalledWith("/espace/apprenant/ateliers/reserver?langue=en&niveau=B1", { scroll: false });
  });

  it("réserve depuis le détail et confirme la réservation", async () => {
    service.detail.mockResolvedValue(ATELIER);
    service.reserver.mockResolvedValue(reservation(6, ATELIER.dateHeure, { atelier: { ...reservation(6, ATELIER.dateHeure).atelier, titre: ATELIER.titre } }));
    afficher(<CatalogueView />);
    fireEvent.click(await screen.findByRole("button", { name: /Voir et réserver/ }));

    const panneau = within(await screen.findByRole("dialog", { name: "Détail de l'atelier" }));
    expect(await panneau.findByText("Engager une conversation simple.")).toBeInTheDocument();
    fireEvent.click(panneau.getByRole("button", { name: /Réserver ma place/ }));

    await waitFor(() => expect(service.reserver).toHaveBeenCalledWith(6, expect.anything()));
    expect(await screen.findByText(/Votre place est réservée/)).toBeInTheDocument();
  });

  it("niveau inconnu : explique la raison et propose de passer le test, sans bouton de réservation", async () => {
    service.detail.mockResolvedValue(detail({ reservable: false, raisonNonReservable: "NIVEAU_INCONNU" }));
    afficher(<CatalogueView />);
    fireEvent.click(await screen.findByRole("button", { name: /Voir et réserver/ }));
    const panneau = within(await screen.findByRole("dialog", { name: "Détail de l'atelier" }));
    expect(await panneau.findByText(/Passez le test de positionnement/)).toBeInTheDocument();
    expect(panneau.getByRole("link", { name: "Passer le test" })).toHaveAttribute("href", ROUTES.apprenant.testDiagnostic.demarrage);
    expect(panneau.queryByRole("button", { name: /Réserver ma place/ })).not.toBeInTheDocument();
  });

  it("refus du backend au moment de réserver : message affiché dans le panneau", async () => {
    service.detail.mockResolvedValue(ATELIER);
    service.reserver.mockRejectedValue(Object.assign(new Error("complet"), { status: 409, detail: "Cet atelier est complet." }));
    afficher(<CatalogueView />);
    fireEvent.click(await screen.findByRole("button", { name: /Voir et réserver/ }));
    const panneau = within(await screen.findByRole("dialog", { name: "Détail de l'atelier" }));
    fireEvent.click(await panneau.findByRole("button", { name: /Réserver ma place/ }));
    expect(await panneau.findByRole("alert")).toBeInTheDocument();
  });

  it("aucun atelier ouvert pour ces filtres", async () => {
    service.catalogue.mockResolvedValue({ items: [], total: 0, page: 1, taille: 10 });
    afficher(<CatalogueView />);
    expect(await screen.findByText("Aucun atelier ouvert ne correspond à ces filtres.")).toBeInTheDocument();
  });
});
