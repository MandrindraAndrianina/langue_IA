import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import AteliersView from "@/components/admin/ateliers/AteliersView";
import { formatPlageHoraire, versSaisieCentre } from "@/lib/atelier";
import { ApiError } from "@/lib/api-client";
import { ateliersService } from "@/services/ateliers.service";
import { afficher } from "@/test/rendu-avec-query";
import type { Atelier } from "@/types/atelier";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace: jest.fn() }),
  usePathname: () => "/espace/admin/ateliers",
  useSearchParams: () => new URLSearchParams(),
}));

jest.mock("@/services/ateliers.service", () => ({
  ateliersService: { lister: jest.fn(), creer: jest.fn(), modifier: jest.fn(), annuler: jest.fn(), inscrits: jest.fn() },
}));

jest.mock("@/services/langues.service", () => ({
  languesService: {
    lister: jest.fn().mockResolvedValue({
      items: [
        {
          idLangue: 2,
          code: "en",
          libelle: "Anglais",
          niveaux: [
            { idNiveau: 3, code: "B1", libelle: "Intermédiaire" },
            { idNiveau: 4, code: "B2", libelle: "Intermédiaire avancé" },
          ],
        },
        { idLangue: 3, code: "zh", libelle: "Mandarin", niveaux: [{ idNiveau: 7, code: "HSK 1", libelle: "Mandarin – débutant" }] },
      ],
      total: 2,
      page: 1,
      taille: 50,
    }),
  },
}));

jest.mock("@/services/formateurs.service", () => ({
  formateursService: {
    lister: jest.fn().mockResolvedValue({
      items: [
        { idUser: 12, prenom: "Hery", nom: "RANDRIA", statut: "ACTIF", langueEnseignee: { idLangue: 2, code: "en", libelle: "Anglais" } },
        { idUser: 13, prenom: "Li", nom: "CHEN", statut: "ACTIF", langueEnseignee: { idLangue: 3, code: "zh", libelle: "Mandarin" } },
      ],
      total: 2,
      page: 1,
      taille: 50,
    }),
  },
}));

const service = ateliersService as jest.Mocked<typeof ateliersService>;

const dansJours = (jours: number) => new Date(Date.now() + jours * 86_400_000).toISOString().replace(/\.\d{3}Z$/, ".000Z");

function atelier(champs: Partial<Atelier>): Atelier {
  const dateHeure = dansJours(3);
  return {
    idAtelier: 1,
    titre: "Small talk",
    description: "Conversation simple.",
    dateHeure,
    fin: new Date(Date.parse(dateHeure) + 90 * 60_000).toISOString(),
    duree: 90,
    salle: "Salle Ivato",
    statut: "OUVERT",
    capaciteMax: 10,
    placesRestantes: 2,
    inscrits: 8,
    langue: { code: "en", libelle: "Anglais" },
    niveau: { code: "B1", libelle: "Intermédiaire" },
    formateur: { idUser: 12, prenom: "Hery", nom: "RANDRIA" },
    ...champs,
  };
}

const OUVERT = atelier({});
const VIDE = atelier({ idAtelier: 2, titre: "Débat", inscrits: 0, placesRestantes: 10 });
const ANNULE = atelier({ idAtelier: 3, titre: "Cinéma", statut: "ANNULE", inscrits: 0, placesRestantes: 10 });

beforeEach(() => {
  jest.clearAllMocks();
  service.lister.mockResolvedValue({ items: [OUVERT, VIDE, ANNULE], total: 3, page: 1, taille: 10 });
});

const ligne = (titre: string) => screen.getByText(titre).closest("tr")!;

describe("Gestion des ateliers (administrateur)", () => {
  it("affiche les ateliers : horaire et salle, places, statut ; un atelier annulé n'est plus modifiable", async () => {
    afficher(<AteliersView />);
    const premiere = within(await waitFor(() => ligne("Small talk")));
    expect(premiere.getByText(`${formatPlageHoraire(OUVERT.dateHeure, OUVERT.fin)} · Salle Ivato`)).toBeInTheDocument();
    expect(premiere.getByText("8 / 10")).toBeInTheDocument();
    expect(premiere.getByText("Hery RANDRIA")).toBeInTheDocument();
    expect(premiere.getByText("Ouvert")).toBeInTheDocument();

    const annule = within(ligne("Cinéma"));
    expect(annule.getByText("Annulé")).toBeInTheDocument();
    expect(annule.getByRole("button", { name: /Modifier/ })).toBeDisabled();
    expect(annule.getByRole("button", { name: /Annuler/ })).toBeDisabled();
    expect(service.lister).toHaveBeenCalledWith({ statut: null, codeLangue: null, page: 1, taille: 10 });
  });

  it("crée un atelier : niveaux de la langue, formateurs qui l'enseignent, envoi en heure du centre", async () => {
    service.creer.mockResolvedValue(VIDE);
    afficher(<AteliersView />);
    fireEvent.click(await screen.findByRole("button", { name: /Créer un atelier/ }));

    const panneau = within(await screen.findByRole("dialog", { name: "Créer un atelier" }));
    fireEvent.change(panneau.getByLabelText("Intitulé *"), { target: { value: "Débat" } });
    fireEvent.change(panneau.getByLabelText("Description *"), { target: { value: "Défendre un point de vue." } });
    await waitFor(() => expect(panneau.getByRole("option", { name: "Anglais" })).toBeInTheDocument());
    fireEvent.change(panneau.getByLabelText("Langue *"), { target: { value: "en" } });
    expect(panneau.queryByRole("option", { name: /HSK/ })).not.toBeInTheDocument();
    fireEvent.change(panneau.getByLabelText("Niveau requis *"), { target: { value: "B2" } });
    await waitFor(() => expect(panneau.getByRole("option", { name: "Hery RANDRIA" })).toBeInTheDocument());
    expect(panneau.queryByRole("option", { name: "Li CHEN" })).not.toBeInTheDocument();
    fireEvent.change(panneau.getByLabelText("Formateur *"), { target: { value: "12" } });
    const date = versSaisieCentre(dansJours(10));
    fireEvent.change(panneau.getByLabelText("Date et heure de début *"), { target: { value: date } });
    fireEvent.change(panneau.getByLabelText("Salle *"), { target: { value: "Salle 2" } });
    fireEvent.click(panneau.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() => expect(service.creer).toHaveBeenCalled());
    expect(service.creer.mock.calls[0][0]).toEqual({
      titre: "Débat",
      description: "Défendre un point de vue.",
      dateHeure: `${date}:00+03:00`,
      duree: 90,
      capaciteMax: 8,
      salle: "Salle 2",
      idFormateur: 12,
      codeLangue: "en",
      codeNiveau: "B2",
    });
    expect(await screen.findByText(/L'atelier « Débat » a été créé/)).toBeInTheDocument();
  });

  it("refuse l'envoi d'un formulaire incomplet", async () => {
    afficher(<AteliersView />);
    fireEvent.click(await screen.findByRole("button", { name: /Créer un atelier/ }));
    const panneau = within(await screen.findByRole("dialog", { name: "Créer un atelier" }));
    fireEvent.click(panneau.getByRole("button", { name: "Enregistrer" }));
    expect(await panneau.findByText("Saisissez l'intitulé de l'atelier.")).toBeInTheDocument();
    expect(panneau.getByText("Indiquez la salle.")).toBeInTheDocument();
    expect(service.creer).not.toHaveBeenCalled();
  });

  it("avec des inscrits : date, langue et formateur grisés, seuls les champs changés sont envoyés", async () => {
    service.modifier.mockResolvedValue({ ...OUVERT, salle: "Salle 4" });
    afficher(<AteliersView />);
    fireEvent.click(within(await waitFor(() => ligne("Small talk"))).getByRole("button", { name: /Modifier/ }));

    const panneau = within(await screen.findByRole("dialog", { name: "Modifier l'atelier" }));
    expect(panneau.getByText(/8 apprenants inscrits/)).toBeInTheDocument();
    expect(panneau.getByLabelText("Date et heure de début *")).toBeDisabled();
    expect(panneau.getByLabelText("Langue *")).toBeDisabled();
    expect(panneau.getByLabelText("Formateur *")).toBeDisabled();
    fireEvent.change(panneau.getByLabelText("Salle *"), { target: { value: "Salle 4" } });
    fireEvent.click(panneau.getByRole("button", { name: "Enregistrer" }));

    await waitFor(() => expect(service.modifier).toHaveBeenCalledWith(1, { salle: "Salle 4" }));
  });

  it("affiche le conflit de disponibilité et permet de réessayer après correction", async () => {
    service.modifier
      .mockRejectedValueOnce(
        new ApiError(409, "Conflit de disponibilité", "Ce formateur anime déjà un atelier sur ce créneau."),
      )
      .mockResolvedValue({ ...OUVERT, duree: 120 });
    afficher(<AteliersView />);
    fireEvent.click(within(await waitFor(() => ligne("Débat"))).getByRole("button", { name: /Modifier/ }));
    const panneau = within(await screen.findByRole("dialog", { name: "Modifier l'atelier" }));
    fireEvent.change(panneau.getByLabelText("Durée (minutes) *"), { target: { value: "120" } });
    fireEvent.click(panneau.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(service.modifier).toHaveBeenCalledWith(2, { duree: 120 }));
    expect(await panneau.findByText("Ce formateur anime déjà un atelier sur ce créneau.")).toBeInTheDocument();

    fireEvent.change(panneau.getByLabelText("Durée (minutes) *"), { target: { value: "60" } });
    fireEvent.click(panneau.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(service.modifier).toHaveBeenNthCalledWith(2, 2, { duree: 60 }));
  });

  it("annule un atelier après confirmation, en annonçant les réservations annulées", async () => {
    service.annuler.mockResolvedValue({ ...OUVERT, statut: "ANNULE" });
    afficher(<AteliersView />);
    fireEvent.click(within(await waitFor(() => ligne("Small talk"))).getByRole("button", { name: /Annuler/ }));

    const dialogue = within(await screen.findByRole("dialog", { name: "Annuler l'atelier ?" }));
    expect(dialogue.getByText(/Les 8 réservations confirmées seront annulées/)).toBeInTheDocument();
    fireEvent.click(dialogue.getByRole("button", { name: "Annuler l'atelier" }));

    await waitFor(() => expect(service.annuler).toHaveBeenCalledWith(1, expect.anything()));
    expect(await screen.findByText("L'atelier « Small talk » a été annulé.")).toBeInTheDocument();
  });

  it("liste les inscrits d'un atelier", async () => {
    service.inscrits.mockResolvedValue([
      { idUser: 7, prenom: "Rova", nom: "RAKOTO" },
      { idUser: 8, prenom: "Tahina", nom: "RABE" },
    ]);
    afficher(<AteliersView />);
    fireEvent.click(within(await waitFor(() => ligne("Small talk"))).getByRole("button", { name: /Inscrits/ }));

    const panneau = within(await screen.findByRole("dialog", { name: "Inscrits" }));
    expect(await panneau.findByText("Rova RAKOTO")).toBeInTheDocument();
    expect(panneau.getByText("Tahina RABE")).toBeInTheDocument();
    expect(panneau.getByText("2 inscrits sur 10 places")).toBeInTheDocument();
    expect(service.inscrits).toHaveBeenCalledWith(1);
  });

  it("indique qu'aucun atelier ne correspond aux filtres", async () => {
    service.lister.mockResolvedValue({ items: [], total: 0, page: 1, taille: 10 });
    afficher(<AteliersView />);
    expect(await screen.findByText("Aucun atelier ne correspond à ces filtres.")).toBeInTheDocument();
  });
});
