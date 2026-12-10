import { ateliersFormateurMock } from "@/mocks/ateliers-formateur.mock";

describe("ateliersFormateurMock", () => {
  it("seulement les ateliers du formateur de démonstration (id 2), à venir puis passés, bien triés", async () => {
    const { aVenir, passes } = await ateliersFormateurMock.mesAteliers();
    const tous = [...aVenir, ...passes];
    expect(tous.length).toBeGreaterThan(0);
    expect(tous.every((a) => a.formateur.idUser === 2)).toBe(true);
    const debuts = aVenir.map((a) => Date.parse(a.dateHeure));
    expect(debuts).toEqual([...debuts].sort((a, b) => a - b));
    expect(aVenir.every((a) => Date.parse(a.dateHeure) > Date.now())).toBe(true);
  });
});
