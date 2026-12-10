import { formateursMock } from "@/mocks/formateurs.mock";

const TOUS = { recherche: "", statut: null, page: 1, taille: 50 };

const NOUVEAU = {
  prenom: "Lova",
  nom: "RAKOTONIRINA",
  email: "lova.rakotonirina@exemple.com",
  telephone: null,
  typeContrat: "CDD" as const,
  certifications: null,
  idLangue: 3,
};

describe("formateursMock", () => {
  it("recherche sans tenir compte des accents, et filtre par statut", async () => {
    expect((await formateursMock.lister({ ...TOUS, recherche: "RANDRIA" })).items.map((f) => f.email)).toEqual(["formateur@digitheque.mg"]);
    const inactifs = await formateursMock.lister({ ...TOUS, statut: "INACTIF" });
    expect(inactifs.items.every((f) => f.statut === "INACTIF")).toBe(true);
    expect(inactifs.total).toBeGreaterThan(0);
  });

  it("crée, modifie puis désactive un formateur", async () => {
    const cree = await formateursMock.creer(NOUVEAU);
    expect(cree).toMatchObject({ role: "FORMATEUR", statut: "ACTIF", typeContrat: "CDD" });
    // Une seule langue enseignée
    expect(cree.langueEnseignee).toEqual({ idLangue: 3, code: "zh", libelle: "Mandarin" });

    const modifie = await formateursMock.modifier(cree.idUser, { typeContrat: "CDI", idLangue: 2 });
    expect(modifie.typeContrat).toBe("CDI");
    expect(modifie.langueEnseignee?.code).toBe("en");
    expect(modifie.prenom).toBe("Lova");

    const desactive = await formateursMock.modifier(cree.idUser, { statut: "INACTIF" });
    expect(desactive.statut).toBe("INACTIF");
  });

  it("chaque formateur enseigne une seule langue ; un compte devenu formateur n'en a pas encore", async () => {
    const { items } = await formateursMock.lister(TOUS);
    expect(items.find((f) => f.email === "formateur@digitheque.mg")?.langueEnseignee?.code).toBe("fr");
    expect(items.find((f) => f.nom === "RAJAONA")?.langueEnseignee).toBeNull();
  });

  it("refuse un e-mail déjà utilisé (409)", async () => {
    await expect(formateursMock.creer({ ...NOUVEAU, email: "formateur@digitheque.mg" })).rejects.toMatchObject({ status: 409 });
  });
});
