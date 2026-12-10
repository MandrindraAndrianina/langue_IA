import { screen, within } from "@testing-library/react";
import SyntheseErreursView from "@/components/formateur/synthese/SyntheseErreursView";
import { NAVIGATION } from "@/lib/navigation";
import { ROUTES } from "@/lib/routes";
import { ERREURS_SIMULEES } from "@/mocks/synthese-erreurs-formateur.mock";
import { bilansFormateurService } from "@/services/bilan.service";
import { afficher } from "@/test/rendu-avec-query";
import type { BilanFormateur } from "@/types/bilan";

// US52-FE : les trois erreurs simulées de la classe. US158 : les bilans réels des langues du formateur.
jest.mock("@/services/bilan.service", () => ({
  bilanSessionService: { creer: jest.fn() },
  bilansFormateurService: { bilansFormateur: jest.fn() },
}));

const listerBilans = bilansFormateurService.bilansFormateur as jest.Mock;

const BILAN: BilanFormateur = {
  idBilan: 12,
  idParcours: 3,
  codeLangue: "fr",
  niveau: "B1",
  dateCreation: "2026-12-08T17:30:00Z",
  prenomApprenant: "Rova",
  nomApprenant: "RAKOTO",
  erreurs: [
    {
      titre: "Accord du participe passé",
      domaine: "Conjugaison",
      exemple: "« j'ai acheter des pommes »",
      conseil: "Relisez le participe passé des verbes en -er.",
    },
  ],
};

beforeEach(() => {
  listerBilans.mockReset();
});

describe("US52-FE — synthèse des erreurs (formateur)", () => {
  it("affiche les trois erreurs récurrentes simulées avec exemple et conseil", () => {
    listerBilans.mockResolvedValue([]);
    afficher(<SyntheseErreursView />);
    const section = screen.getByRole("region", { name: "Les trois erreurs les plus fréquentes" });
    expect(within(section).getAllByRole("listitem")).toHaveLength(3);
    for (const erreur of ERREURS_SIMULEES.slice(0, 3)) {
      expect(within(section).getByRole("heading", { name: erreur.titre })).toBeInTheDocument();
      expect(within(section).getByText(erreur.conseil, { exact: false })).toBeInTheDocument();
    }
  });

  it("étiquette la synthèse comme simulée", () => {
    listerBilans.mockResolvedValue([]);
    afficher(<SyntheseErreursView />);
    expect(screen.getByTestId("synthese-simulee")).toHaveTextContent("Synthèse simulée");
  });

  it("charge les bilans réels du formateur au montage", async () => {
    listerBilans.mockResolvedValue([BILAN]);
    afficher(<SyntheseErreursView />);
    expect(screen.getByText("Chargement des bilans…")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Accord du participe passé" })).toBeInTheDocument();
    expect(screen.getByText(/Rova RAKOTO/)).toBeInTheDocument();
    expect(listerBilans).toHaveBeenCalledTimes(1);
  });

  it("indique quand aucun bilan n'est disponible", async () => {
    listerBilans.mockResolvedValue([]);
    afficher(<SyntheseErreursView />);
    expect(await screen.findByText("Aucun bilan de session pour le moment.")).toBeInTheDocument();
  });

  it("signale une erreur de chargement sans masquer la synthèse simulée", async () => {
    listerBilans.mockRejectedValue(new Error("panne réseau"));
    afficher(<SyntheseErreursView />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Le bilan des sessions");
    expect(screen.getByTestId("synthese-simulee")).toBeInTheDocument();
  });

  it("est accessible depuis le menu formateur", () => {
    const entree = NAVIGATION.FORMATEUR.find((item) => item.href === ROUTES.formateur.syntheseErreurs);
    expect(entree).toMatchObject({ label: "Synthèse des erreurs" });
    expect(entree?.bientot).toBeUndefined();
  });
});
