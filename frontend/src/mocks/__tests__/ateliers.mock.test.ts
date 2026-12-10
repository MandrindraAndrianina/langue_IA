import { ateliersMock } from "@/mocks/ateliers.mock";
import type { AtelierPayload } from "@/types/atelier";

const TOUS = { statut: null, codeLangue: null, page: 1, taille: 50 };

const dansJours = (jours: number, heureUtc = 8) => {
  const date = new Date(Date.now() + jours * 24 * 3600_000);
  date.setUTCHours(heureUtc, 0, 0, 0);
  return date.toISOString();
};

// Hery RANDRIA (id 2) n'enseigne que le français dans le mock des formateurs
const NOUVEAU: AtelierPayload = {
  titre: "  Jeux de rôle  ",
  description: "Situations de la vie courante.",
  dateHeure: dansJours(20),
  duree: 90,
  capaciteMax: 9,
  salle: "S007",
  idFormateur: 2,
  codeLangue: "fr",
  codeNiveau: "B1",
};

describe("ateliersMock", () => {
  it("liste du plus proche au plus lointain, filtre par statut et par langue", async () => {
    const tous = await ateliersMock.lister(TOUS);
    const debuts = tous.items.map((a) => Date.parse(a.dateHeure));
    expect(debuts).toEqual([...debuts].sort((a, b) => a - b));
    expect((await ateliersMock.lister({ ...TOUS, statut: "ANNULE" })).items.every((a) => a.statut === "ANNULE")).toBe(true);
    expect((await ateliersMock.lister({ ...TOUS, codeLangue: "zh" })).items.every((a) => a.langue.code === "zh")).toBe(true);
  });

  it("calcule la fin, les places restantes et les inscrits", async () => {
    const [atelier] = (await ateliersMock.lister(TOUS)).items;
    expect(Date.parse(atelier.fin) - Date.parse(atelier.dateHeure)).toBe(atelier.duree * 60_000);
    expect(atelier.inscrits + atelier.placesRestantes).toBe(atelier.capaciteMax);
  });

  it("crée un atelier ouvert avec les libellés de la langue, du niveau et du formateur", async () => {
    const cree = await ateliersMock.creer(NOUVEAU);
    expect(cree).toMatchObject({
      titre: "Jeux de rôle",
      statut: "OUVERT",
      inscrits: 0,
      placesRestantes: 9,
      langue: { code: "fr", libelle: "Français" },
      niveau: { code: "B1", libelle: "Intermédiaire" },
      formateur: { idUser: 2, prenom: "Hery", nom: "RANDRIA" },
    });
  });

  it.each([
    [{ capaciteMax: 11 }, 422, "La capacité doit être comprise entre 8 et 10 places, sans descendre sous le nombre d'inscrits."],
    [{ salle: "   " }, 422, "La salle est obligatoire."],
    [{ codeNiveau: "HSK 1" }, 422, "Ce niveau n'est pas proposé pour cette langue."],
    [{ codeLangue: "zh", codeNiveau: "HSK 1" }, 422, "Ce formateur n'enseigne pas la langue de l'atelier."],
    [{ idFormateur: 24 }, 422, "Formateur introuvable ou inactif."],
    [{ dateHeure: dansJours(-1) }, 409, "Cet atelier a déjà commencé ou est passé."],
  ])("refuse %j comme le backend", async (changement, status, detail) => {
    await expect(ateliersMock.creer({ ...NOUVEAU, ...changement })).rejects.toMatchObject({ status, detail });
  });

  it("refuse un formateur déjà occupé sur le créneau", async () => {
    const premier = await ateliersMock.creer({ ...NOUVEAU, dateHeure: dansJours(30) });
    const chevauche = new Date(Date.parse(premier.dateHeure) + 30 * 60_000).toISOString();
    await expect(ateliersMock.creer({ ...NOUVEAU, dateHeure: chevauche })).rejects.toMatchObject({
      status: 409,
      detail: "Ce formateur anime déjà un atelier sur ce créneau.",
    });
  });

  it("avec des inscrits, seuls titre, description, salle et capacité sont modifiables", async () => {
    // Atelier 1 : 8 inscrits sur 10
    await expect(ateliersMock.modifier(1, { duree: 60 })).rejects.toMatchObject({ status: 409 });
    await expect(ateliersMock.modifier(1, { capaciteMax: 8 })).resolves.toMatchObject({ capaciteMax: 8, statut: "COMPLET" });
    await expect(ateliersMock.modifier(1, { capaciteMax: 10, salle: "Salle 2" })).resolves.toMatchObject({
      statut: "OUVERT",
      salle: "Salle 2",
    });
  });

  it("annule un atelier (idempotent) et libère ses inscrits", async () => {
    const annule = await ateliersMock.annuler(4);
    expect(annule).toMatchObject({ statut: "ANNULE", inscrits: 0 });
    await expect(ateliersMock.annuler(4)).resolves.toMatchObject({ statut: "ANNULE" });
    await expect(ateliersMock.inscrits(4)).resolves.toEqual([]);
    await expect(ateliersMock.modifier(4, { titre: "X" })).rejects.toMatchObject({ status: 409, detail: "Cet atelier a été annulé." });
  });

  it("liste les inscrits par nom, sans e-mail", async () => {
    const inscrits = await ateliersMock.inscrits(3);
    expect(inscrits).toHaveLength(5);
    expect(Object.keys(inscrits[0]).sort()).toEqual(["idUser", "nom", "prenom"]);
    const noms = inscrits.map((i) => i.nom);
    expect(noms).toEqual([...noms].sort((a, b) => a.localeCompare(b, "fr")));
  });

  it("atelier introuvable (404)", async () => {
    await expect(ateliersMock.inscrits(999)).rejects.toMatchObject({ status: 404 });
  });
});
