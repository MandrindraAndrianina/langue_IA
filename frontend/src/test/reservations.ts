import type { AtelierDetail, Reservation } from "@/types/atelier";

/* Données communes aux tests des écrans « Mes ateliers » et « Réserver un atelier ». */

export const dansHeures = (heures: number) => new Date(Date.now() + heures * 3_600_000).toISOString();

export function reservation(id: number, debut: string, champs: Partial<Reservation> = {}): Reservation {
  return {
    idReservation: id,
    idAtelier: id,
    statut: "CONFIRMEE",
    dateReservation: "2026-11-20T08:00:00Z",
    dateAnnulation: null,
    atelier: {
      idAtelier: id,
      titre: `Atelier ${id}`,
      dateHeure: debut,
      fin: new Date(Date.parse(debut) + 90 * 60_000).toISOString(),
      duree: 90,
      salle: "Salle Ivato",
      statut: "OUVERT",
      langue: { code: "en", libelle: "Anglais" },
      niveau: { code: "B1", libelle: "Intermédiaire" },
      formateur: { idUser: 12, prenom: "Hery", nom: "RANDRIA" },
    },
    ...champs,
  };
}

export function detail(champs: Partial<AtelierDetail> = {}): AtelierDetail {
  const r = reservation(6, dansHeures(72));
  return {
    ...r.atelier,
    description: "Engager une conversation simple.",
    capaciteMax: 8,
    placesRestantes: 5,
    inscrits: 3,
    maReservation: null,
    reservable: true,
    raisonNonReservable: null,
    ...champs,
  };
}
