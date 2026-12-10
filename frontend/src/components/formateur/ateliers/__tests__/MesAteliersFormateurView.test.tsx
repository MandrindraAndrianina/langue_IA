import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import MesAteliersFormateurView from "@/components/formateur/ateliers/MesAteliersFormateurView";
import { ateliersService } from "@/services/ateliers.service";
import { ateliersFormateurService } from "@/services/ateliers-formateur.service";
import { detail } from "@/test/reservations";
import { afficher } from "@/test/rendu-avec-query";

jest.mock("@/services/ateliers-formateur.service", () => ({ ateliersFormateurService: { mesAteliers: jest.fn() } }));
jest.mock("@/services/ateliers.service", () => ({ ateliersService: { inscrits: jest.fn() } }));

const mesAteliers = ateliersFormateurService.mesAteliers as jest.Mock;
const inscrits = ateliersService.inscrits as jest.Mock;

const DEBATS = detail({ idAtelier: 1, titre: "Débat d'actualité", salle: "Salle Ivato", inscrits: 8, capaciteMax: 8, statut: "COMPLET" });
const DELF = detail({ idAtelier: 2, titre: "Préparation DELF", salle: "Salle Isoraka", inscrits: 3, capaciteMax: 10 });
const PASSE = detail({ idAtelier: 3, titre: "Raconter un voyage", inscrits: 6, dateHeure: "2026-01-10T13:00:00Z" });

beforeEach(() => {
  jest.clearAllMocks();
  mesAteliers.mockResolvedValue({ aVenir: [DEBATS, DELF], passes: [PASSE] });
});

const ligne = (titre: string) => screen.getByText(titre).closest("tr")!;

describe("Mes ateliers (formateur)", () => {
  it("onglets À venir / Passés avec leurs nombres ; inscrits sur la capacité et statut", async () => {
    afficher(<MesAteliersFormateurView />);
    expect(await screen.findByRole("tab", { name: "À venir (2)" })).toHaveAttribute("aria-selected", "true");
    expect(within(ligne("Débat d'actualité")).getByText("8 / 8")).toBeInTheDocument();
    expect(within(ligne("Débat d'actualité")).getByText("Complet")).toBeInTheDocument();
    expect(screen.queryByText("Raconter un voyage")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "Passés (1)" }));
    expect(screen.getByText("Raconter un voyage")).toBeInTheDocument();
  });

  it("recherche (sans accents) et filtre de statut appliqués localement", async () => {
    afficher(<MesAteliersFormateurView />);
    await screen.findByText("Préparation DELF");

    fireEvent.change(screen.getByLabelText("Filtrer par statut"), { target: { value: "COMPLET" } });
    expect(screen.queryByText("Préparation DELF")).not.toBeInTheDocument();
    expect(screen.getByText("Débat d'actualité")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Filtrer par statut"), { target: { value: "" } });
    fireEvent.change(screen.getByRole("searchbox", { name: "Rechercher un atelier" }), { target: { value: "preparation" } });
    await waitFor(() => expect(screen.queryByText("Débat d'actualité")).not.toBeInTheDocument());
    expect(screen.getByText("Préparation DELF")).toBeInTheDocument();
    expect(mesAteliers).toHaveBeenCalledTimes(1); // aucun nouvel appel au backend
  });

  it("liste les inscrits d'un atelier (nom et prénom)", async () => {
    inscrits.mockResolvedValue([{ idUser: 7, prenom: "Rova", nom: "RAKOTO" }]);
    afficher(<MesAteliersFormateurView />);
    fireEvent.click(within(await waitFor(() => ligne("Préparation DELF"))).getByRole("button", { name: /Inscrits/ }));
    const panneau = within(await screen.findByRole("dialog", { name: "Inscrits" }));
    expect(await panneau.findByText("Rova RAKOTO")).toBeInTheDocument();
    expect(inscrits).toHaveBeenCalledWith(2);
  });

  it("affiche le détail sans nouvelle requête", async () => {
    afficher(<MesAteliersFormateurView />);
    fireEvent.click(within(await waitFor(() => ligne("Préparation DELF"))).getByRole("button", { name: /Détail/ }));
    const panneau = within(await screen.findByRole("dialog", { name: "Détail de l'atelier" }));
    expect(panneau.getByText("Salle Isoraka")).toBeInTheDocument();
    expect(panneau.getByText("3 / 10")).toBeInTheDocument();
  });

  it("aucun atelier à venir", async () => {
    mesAteliers.mockResolvedValue({ aVenir: [], passes: [] });
    afficher(<MesAteliersFormateurView />);
    expect(await screen.findByText("Aucun atelier à venir ne vous est attribué.")).toBeInTheDocument();
  });
});
