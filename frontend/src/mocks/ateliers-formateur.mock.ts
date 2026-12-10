import type { AteliersFormateur } from "@/types/atelier";
import { ateliersMock } from "./ateliers.mock";

/*
 * Ateliers du formateur de démonstration (formateur@digitheque.mg, Hery RANDRIA, id 2 dans les mocks), tirés du
 * mock d'administration : une création ou une réservation simulée y apparaît aussi.
 */
const ID_FORMATEUR_DEMO = 2;

export const ateliersFormateurMock = {
  async mesAteliers(): Promise<AteliersFormateur> {
    const { items } = await ateliersMock.lister({ statut: null, codeLangue: null, page: 1, taille: 1000 });
    const siens = items.filter((a) => a.formateur.idUser === ID_FORMATEUR_DEMO);
    const maintenant = Date.now();
    const debut = (a: { dateHeure: string }) => Date.parse(a.dateHeure);
    return {
      aVenir: siens.filter((a) => debut(a) > maintenant).sort((a, b) => debut(a) - debut(b)),
      passes: siens.filter((a) => debut(a) <= maintenant).sort((a, b) => debut(b) - debut(a)),
    };
  },
};
