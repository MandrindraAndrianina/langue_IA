import {
  aDesInscrits,
  filtrerAteliers,
  depuisSaisieCentre,
  estModifiable,
  formateursDeLangue,
  formatJourAtelier,
  formatPlageHoraire,
  toAtelierFormValues,
  toAtelierPayload,
  versSaisieCentre,
} from "@/lib/atelier";
import { validateAtelier } from "@/lib/validation/atelier";
import type { Atelier } from "@/types/atelier";
import type { Formateur } from "@/types/formateur";

const ATELIER: Atelier = {
  idAtelier: 3,
  titre: "Small talk",
  description: "Conversation simple.",
  dateHeure: "2026-10-14T06:00:00Z", // 09:00 à Antananarivo
  fin: "2026-10-14T08:00:00Z",
  duree: 120,
  salle: "Salle Ivato",
  statut: "OUVERT",
  capaciteMax: 10,
  placesRestantes: 10,
  inscrits: 0,
  langue: { code: "en", libelle: "Anglais" },
  niveau: { code: "B1", libelle: "Intermédiaire" },
  formateur: { idUser: 12, prenom: "Hery", nom: "RANDRIA" },
};

describe("heures du centre (Antananarivo, UTC+3), quel que soit le fuseau du navigateur", () => {
  it("affiche le jour et la plage horaire", () => {
    expect(formatJourAtelier(ATELIER.dateHeure)).toBe("mer. 14 oct. 2026");
    expect(formatPlageHoraire(ATELIER.dateHeure, ATELIER.fin)).toBe("09:00 – 11:00");
  });

  it("convertit entre ISO (UTC) et saisie datetime-local", () => {
    expect(versSaisieCentre("2026-10-14T21:30:00Z")).toBe("2026-10-15T00:30");
    expect(depuisSaisieCentre("2026-10-14T09:00")).toBe("2026-10-14T09:00:00+03:00");
    expect(Date.parse(depuisSaisieCentre(versSaisieCentre(ATELIER.dateHeure)))).toBe(Date.parse(ATELIER.dateHeure));
  });
});

describe("règles d'affichage", () => {
  const avant = Date.parse("2026-10-13T00:00:00Z");

  it("un atelier annulé ou commencé n'est plus modifiable", () => {
    expect(estModifiable(ATELIER, avant)).toBe(true);
    expect(estModifiable({ ...ATELIER, statut: "ANNULE" }, avant)).toBe(false);
    expect(estModifiable(ATELIER, Date.parse(ATELIER.dateHeure))).toBe(false);
  });

  it("inscrits", () => {
    expect(aDesInscrits(null)).toBe(false);
    expect(aDesInscrits({ ...ATELIER, inscrits: 2 })).toBe(true);
  });

  it("formateurs actifs dont la langue enseignée est celle de l'atelier, triés par nom", () => {
    const formateur = (idUser: number, nom: string, code: string | null, statut: Formateur["statut"] = "ACTIF") =>
      ({ idUser, nom, prenom: "X", statut, langueEnseignee: code && { idLangue: 0, code, libelle: code } }) as unknown as Formateur;
    const liste = [
      formateur(1, "RABE", "en"),
      formateur(2, "ANDRY", "en"),
      formateur(3, "BE", "fr"),
      formateur(4, "AA", "en", "INACTIF"),
      formateur(5, "SANS", null),
    ];
    expect(formateursDeLangue(liste, "en").map((f) => f.idUser)).toEqual([2, 1]);
    expect(formateursDeLangue(liste, "").map((f) => f.idUser)).toEqual([2, 3, 1, 5]);
  });
});

describe("payload", () => {
  it("création : tous les champs convertis", () => {
    const valeurs = { ...toAtelierFormValues(null), titre: " Jeux  de rôle ", description: "Déroulé.", codeLangue: "en", codeNiveau: "B1", dateHeure: "2026-10-20T16:00", salle: " Salle 2 ", idFormateur: "12" };
    expect(toAtelierPayload(valeurs, null)).toEqual({
      titre: "Jeux de rôle",
      description: "Déroulé.",
      dateHeure: "2026-10-20T16:00:00+03:00",
      duree: 90,
      capaciteMax: 8,
      salle: "Salle 2",
      idFormateur: 12,
      codeLangue: "en",
      codeNiveau: "B1",
    });
  });

  it("modification : seulement les champs changés (le backend refuse un champ verrouillé même inchangé)", () => {
    const valeurs = { ...toAtelierFormValues(ATELIER), salle: "Salle 4", capaciteMax: "8" };
    expect(toAtelierPayload(valeurs, ATELIER)).toEqual({ salle: "Salle 4", capaciteMax: 8 });
    expect(toAtelierPayload(toAtelierFormValues(ATELIER), ATELIER)).toEqual({});
  });
});

describe("validateAtelier", () => {
  const maintenant = Date.parse("2026-10-01T00:00:00Z");
  const valide = { ...toAtelierFormValues(ATELIER) };

  it("accepte un atelier complet et à venir", () => {
    expect(validateAtelier(valide, { maintenant })).toEqual({});
  });

  it("signale chaque champ obligatoire", () => {
    const vide = toAtelierFormValues(null);
    expect(Object.keys(validateAtelier({ ...vide, duree: "", capaciteMax: "" }, { maintenant })).sort()).toEqual(
      ["capaciteMax", "codeLangue", "codeNiveau", "dateHeure", "description", "duree", "idFormateur", "salle", "titre"].sort(),
    );
  });

  it.each([
    [{ capaciteMax: "11" }, "capaciteMax"],
    [{ duree: "10" }, "duree"],
    [{ duree: "601" }, "duree"],
    [{ duree: "45.5" }, "duree"],
    [{ salle: "   " }, "salle"],
    [{ titre: "x".repeat(151) }, "titre"],
    [{ dateHeure: "2026-09-30T10:00" }, "dateHeure"],
  ])("refuse %j", (changement, champ) => {
    expect(validateAtelier({ ...valide, ...changement }, { maintenant })).toHaveProperty(champ);
  });

  it("ne revalide pas une date verrouillée (atelier avec inscrits)", () => {
    expect(validateAtelier({ ...valide, dateHeure: "2026-09-30T10:00" }, { maintenant, dateVerrouillee: true })).toEqual({});
  });
});

describe("filtrerAteliers (liste du formateur, filtrée localement)", () => {
  const liste = [
    ATELIER,
    { ...ATELIER, idAtelier: 4, titre: "Préparation DELF", langue: { code: "fr", libelle: "Français" }, statut: "COMPLET" as const },
  ];

  it("recherche sans accents ni casse dans l'intitulé, la langue ou la salle", () => {
    expect(filtrerAteliers(liste, "preparation", null).map((a) => a.idAtelier)).toEqual([4]);
    expect(filtrerAteliers(liste, "FRANÇAIS", null).map((a) => a.idAtelier)).toEqual([4]);
    expect(filtrerAteliers(liste, "ivato", null)).toHaveLength(2);
  });

  it("filtre par statut", () => {
    expect(filtrerAteliers(liste, "", "COMPLET").map((a) => a.idAtelier)).toEqual([4]);
    expect(filtrerAteliers(liste, "  ", null)).toHaveLength(2);
  });
});
