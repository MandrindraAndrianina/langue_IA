import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import MesAteliersView from "@/components/apprenant/ateliers/MesAteliersView";
import { ApiError } from "@/lib/api-client";
import { reservationsService } from "@/services/reservations.service";
import { afficher } from "@/test/rendu-avec-query";
import { dansHeures, detail, reservation } from "@/test/reservations";

jest.mock("@/services/reservations.service", () => ({
  reservationsService: { catalogue: jest.fn(), detail: jest.fn(), reserver: jest.fn(), annuler: jest.fn(), mesReservations: jest.fn() },
}));

const service = reservationsService as jest.Mocked<typeof reservationsService>;

const PROCHE = reservation(1, dansHeures(10)); // moins de 24 h : trop tard pour annuler (D-AT-6)
const LOIN = reservation(2, dansHeures(96));
const PASSEE = reservation(3, dansHeures(-48));
const ANNULEE = reservation(4, dansHeures(120), {
  statut: "ANNULEE",
  dateAnnulation: dansHeures(-1),
});

beforeEach(() => {
  jest.clearAllMocks();
  service.mesReservations.mockImplementation(async ({ aVenir }) => (aVenir ? [PROCHE, LOIN] : [LOIN, PROCHE, PASSEE, ANNULEE]));
});

const ligne = (titre: string) => screen.getByText(titre).closest("tr")!;

describe("Mes ateliers (apprenant)", () => {
  it("onglets À venir et Historique avec leurs nombres ; l'historique contient passées et annulées", async () => {
    afficher(<MesAteliersView />);
    expect(await screen.findByRole("tab", { name: "À venir (2)" })).toHaveAttribute("aria-selected", "true");
    expect(within(ligne("Atelier 1")).getByText("Hery RANDRIA")).toBeInTheDocument();
    expect(within(ligne("Atelier 1")).getByText("Confirmée")).toBeInTheDocument();

    fireEvent.click(await screen.findByRole("tab", { name: "Historique (2)" }));
    expect(screen.getByText("Atelier 4")).toBeInTheDocument();
    expect(screen.getByText("Atelier 3")).toBeInTheDocument();
    expect(screen.queryByText("Atelier 2")).not.toBeInTheDocument();
    expect(within(ligne("Atelier 4")).getByText("Annulée")).toBeInTheDocument();
    // Ni l'atelier passé ni la réservation annulée ne peuvent être annulés
    expect(within(ligne("Atelier 3")).queryByRole("button", { name: /Annuler/ })).not.toBeInTheDocument();
    expect(service.mesReservations).toHaveBeenCalledWith({ aVenir: true, limite: 50 });
    expect(service.mesReservations).toHaveBeenCalledWith({ aVenir: false, limite: 50 });
  });

  it("à moins de 24 h : pas d'action Annuler, le délai est expliqué (D-AT-6)", async () => {
    afficher(<MesAteliersView />);
    const proche = within(await waitFor(() => ligne("Atelier 1")));
    expect(proche.getByText("Annulation impossible à moins de 24 h")).toBeInTheDocument();
    expect(proche.queryByRole("button", { name: /Annuler/ })).not.toBeInTheDocument();
    expect(within(ligne("Atelier 2")).queryByText("Annulation impossible à moins de 24 h")).not.toBeInTheDocument();
  });

  it("refus du backend (délai dépassé entre-temps) : le message s'affiche dans la confirmation", async () => {
    service.annuler.mockRejectedValue(
      new ApiError(409, "Conflit", "L'annulation n'est plus possible à moins de 24 h du début de l'atelier."),
    );
    afficher(<MesAteliersView />);
    fireEvent.click(within(await waitFor(() => ligne("Atelier 2"))).getByRole("button", { name: /Annuler/ }));
    const dialogue = within(await screen.findByRole("dialog", { name: "Annuler la réservation ?" }));
    fireEvent.click(dialogue.getByRole("button", { name: "Annuler la réservation" }));

    expect(
      await dialogue.findByText("L'annulation n'est plus possible à moins de 24 h du début de l'atelier."),
    ).toBeInTheDocument();
  });

  it("annulation sans abonnement : n'annonce aucune restitution de quota", async () => {
    service.annuler.mockResolvedValue({ reservation: { ...LOIN, statut: "ANNULEE" }, quotaRestitue: null });
    afficher(<MesAteliersView />);
    fireEvent.click(within(await waitFor(() => ligne("Atelier 2"))).getByRole("button", { name: /Annuler/ }));
    const dialogue = within(await screen.findByRole("dialog", { name: "Annuler la réservation ?" }));
    expect(dialogue.getByText(/Confirmez-vous l'annulation/)).toBeInTheDocument();

    fireEvent.click(dialogue.getByRole("button", { name: "Annuler la réservation" }));

    expect(await screen.findByText("Réservation annulée.")).toBeInTheDocument();
  });

  it("annulation à plus de 24 h : l'atelier est recrédité", async () => {
    service.annuler.mockResolvedValue({ reservation: { ...LOIN, statut: "ANNULEE" }, quotaRestitue: true });
    afficher(<MesAteliersView />);
    fireEvent.click(within(await waitFor(() => ligne("Atelier 2"))).getByRole("button", { name: /Annuler/ }));
    const dialogue = within(await screen.findByRole("dialog", { name: "Annuler la réservation ?" }));
    expect(dialogue.getByText(/Confirmez-vous l'annulation/)).toBeInTheDocument();
    fireEvent.click(dialogue.getByRole("button", { name: "Annuler la réservation" }));
    expect(await screen.findByText(/L'atelier vous est recrédité sur votre abonnement/)).toBeInTheDocument();
  });

  it("affiche le détail d'un atelier réservé", async () => {
    service.detail.mockResolvedValue(detail({ idAtelier: 1, titre: "Atelier 1", maReservation: { idReservation: 1, statut: "CONFIRMEE" }, reservable: false, raisonNonReservable: "DOUBLE_RESERVATION" }));
    afficher(<MesAteliersView />);
    fireEvent.click(within(await waitFor(() => ligne("Atelier 1"))).getByRole("button", { name: /Détail/ }));
    const panneau = within(await screen.findByRole("dialog", { name: "Détail de l'atelier" }));
    expect(await panneau.findByText("Votre réservation :")).toBeInTheDocument();
    expect(panneau.queryByRole("button", { name: /Réserver/ })).not.toBeInTheDocument();
    expect(service.detail).toHaveBeenCalledWith(1);
  });

  it("aucun atelier à venir : lien vers les ateliers proposés", async () => {
    service.mesReservations.mockResolvedValue([]);
    afficher(<MesAteliersView />);
    expect(await screen.findByText("Vous n'avez aucun atelier à venir.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Voir les ateliers proposés" })).toHaveAttribute("href", "/espace/apprenant/ateliers/reserver");
  });
});
