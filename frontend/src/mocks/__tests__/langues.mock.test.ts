import { languesMock } from "@/mocks/langues.mock";

const TOUTES = { recherche: "", page: 1, taille: 50 };

describe("languesMock", () => {
  it("recherche sans tenir compte des accents", async () => {
    expect((await languesMock.lister({ ...TOUTES, recherche: "coreen" })).items.map((l) => l.libelle)).toEqual(["Coréen"]);
  });

  it("crée, modifie puis supprime une langue", async () => {
    const creee = await languesMock.creer({ code: "sw", libelle: "Swahili", idNiveaux: [1, 2], certifications: ["KPT"] });
    expect(creee).toMatchObject({ code: "sw", libelle: "Swahili" });
    expect(creee.niveaux.map((n) => n.code)).toEqual(["A1", "A2"]);
    expect(creee.certifications.map((c) => c.libelle)).toEqual(["KPT"]);

    const modifiee = await languesMock.modifier(creee.idLangue, { libelle: "Kiswahili" });
    expect(modifiee).toMatchObject({ code: "sw", libelle: "Kiswahili" });
    // Sans idNiveaux ni certifications, les listes restent celles d'avant
    expect(modifiee.niveaux).toHaveLength(2);
    expect(modifiee.certifications).toHaveLength(1);

    const niveauxChanges = await languesMock.modifier(creee.idLangue, { idNiveaux: [3] });
    expect(niveauxChanges.niveaux.map((n) => n.code)).toEqual(["B1"]);

    await languesMock.supprimer(creee.idLangue);
    expect((await languesMock.lister({ ...TOUTES, recherche: "swahili" })).total).toBe(0);
  });

  it("chaque langue n'ouvre que ses propres niveaux (association LangueNiveau)", async () => {
    const { items } = await languesMock.lister(TOUTES);
    const codes = (libelle: string) => items.find((l) => l.libelle === libelle)?.niveaux.map((n) => n.code);
    expect(codes("Mandarin")).toEqual(["HSK 1", "HSK 2"]);
    expect(codes("Français")).toEqual(["A1", "A2", "B1", "B2", "C1", "C2"]);
    expect(codes("Coréen")).toEqual([]);
  });

  it("remplace les certifications : un libellé déjà présent garde son identifiant, les doublons sont fusionnés", async () => {
    const { items } = await languesMock.lister({ ...TOUTES, recherche: "francais" });
    const delf = items[0].certifications.find((c) => c.libelle === "DELF");
    const modifiee = await languesMock.modifier(1, { certifications: ["  delf ", "DELF", "DELF Pro"] });
    // Le libellé existant est conservé tel qu'enregistré, avec son identifiant
    expect(modifiee.certifications).toEqual([delf, expect.objectContaining({ libelle: "DELF Pro" })]);
  });

  it("refuse un code déjà utilisé (409) et la suppression d'une langue utilisée (409)", async () => {
    await expect(languesMock.creer({ code: "fr", libelle: "Autre", idNiveaux: [], certifications: [] })).rejects.toMatchObject({ status: 409 });
    await expect(languesMock.supprimer(1)).rejects.toMatchObject({ status: 409 });
  });
});
