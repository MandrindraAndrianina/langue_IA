import { annulationHorsDelai, estAVenir, historique, peutAnnuler, raisonNonReservable } from "@/lib/reservation";
import { ROUTES } from "@/lib/routes";
import type { Reservation } from "@/types/atelier";

const MAINTENANT = Date.parse("2026-11-26T10:00:00Z");

function reservation(id: number, dateHeure: string, statut: Reservation["statut"] = "CONFIRMEE"): Reservation {
  return {
    idReservation: id,
    idAtelier: id,
    statut,
    dateReservation: "2026-11-20T08:00:00Z",
    dateAnnulation: statut === "ANNULEE" ? "2026-11-21T08:00:00Z" : null,
    atelier: {
      idAtelier: id,
      titre: `Atelier ${id}`,
      dateHeure,
      fin: dateHeure,
      duree: 60,
      salle: "Salle 1",
      statut: "OUVERT",
      langue: { code: "en", libelle: "Anglais" },
      niveau: { code: "B1", libelle: "Intermédiaire" },
      formateur: { idUser: 12, prenom: "Hery", nom: "RANDRIA" },
    },
  };
}

const FUTURE = reservation(1, "2026-11-28T13:00:00Z");
const PASSEE = reservation(2, "2026-11-20T13:00:00Z");
const ANNULEE_FUTURE = reservation(3, "2026-12-01T13:00:00Z", "ANNULEE");
const ANCIENNE = reservation(4, "2026-10-01T13:00:00Z");

describe("classement des réservations", () => {
  it("à venir : confirmée et non commencée", () => {
    expect(estAVenir(FUTURE, MAINTENANT)).toBe(true);
    expect(estAVenir(PASSEE, MAINTENANT)).toBe(false);
    expect(estAVenir(ANNULEE_FUTURE, MAINTENANT)).toBe(false);
    expect(estAVenir(FUTURE, Date.parse(FUTURE.atelier.dateHeure))).toBe(false);
  });

  it("historique : passées et annulées, les plus récentes d'abord", () => {
    expect(historique([ANCIENNE, FUTURE, PASSEE, ANNULEE_FUTURE], MAINTENANT).map((r) => r.idReservation)).toEqual([3, 2, 4]);
  });

  it("seule une réservation confirmée à plus de 24 h peut être annulée", () => {
    expect(peutAnnuler(FUTURE, MAINTENANT)).toBe(true);
    expect(peutAnnuler(ANNULEE_FUTURE, MAINTENANT)).toBe(false);
    expect(peutAnnuler(PASSEE, MAINTENANT)).toBe(false);
  });
});

describe("délai d'annulation (D-AT-6 : 24 h)", () => {
  const DEMAIN_MEME_HEURE = reservation(5, "2026-11-27T10:00:00Z");
  it("24 h pile : encore annulable ; une seconde de moins : trop tard", () => {
    expect(peutAnnuler(DEMAIN_MEME_HEURE, MAINTENANT)).toBe(true);
    expect(peutAnnuler(DEMAIN_MEME_HEURE, MAINTENANT + 1000)).toBe(false);
  });

  it("hors délai : à venir mais à moins de 24 h ; jamais pour une réservation annulée ou passée", () => {
    expect(annulationHorsDelai(DEMAIN_MEME_HEURE, MAINTENANT + 1000)).toBe(true);
    expect(annulationHorsDelai(DEMAIN_MEME_HEURE, MAINTENANT)).toBe(false);
    expect(annulationHorsDelai(ANNULEE_FUTURE, MAINTENANT)).toBe(false);
    expect(annulationHorsDelai(PASSEE, MAINTENANT)).toBe(false);
  });
});

describe("raisons de non-réservation", () => {
  it("message du backend, avec un lien vers le test quand le niveau est inconnu", () => {
    expect(raisonNonReservable("ATELIER_COMPLET")).toEqual({ message: "Cet atelier est complet." });
    expect(raisonNonReservable("NIVEAU_INCONNU").action).toEqual({
      libelle: "Passer le test",
      href: ROUTES.apprenant.testDiagnostic.demarrage,
    });
  });

  it("code inconnu : message générique, jamais le code technique", () => {
    expect(raisonNonReservable("NOUVELLE_REGLE").message).toBe("Cet atelier ne peut pas être réservé pour le moment.");
  });
});
