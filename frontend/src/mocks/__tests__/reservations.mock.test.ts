import { ateliersMock } from "@/mocks/ateliers.mock";
import { reservationsMock } from "@/mocks/reservations.mock";

/*
 * Apprenant simulé : B1 en français, B2 en anglais, aucun test en mandarin ni en italien.
 * Ateliers du mock d'administration : 1 (fr A1, 8/10), 3 (zh HSK 1), 4 (fr B2), 6 (en A2, vide).
 */
const TOUS = { codeLangue: null, codeNiveau: null, page: 1, taille: 50 };

describe("reservationsMock", () => {
  it("catalogue : seulement les ateliers ouverts à venir, filtrables par niveau", async () => {
    const { items } = await reservationsMock.catalogue(TOUS);
    expect(items.length).toBeGreaterThan(0);
    expect(items.every((a) => a.statut === "OUVERT" && Date.parse(a.dateHeure) > Date.now())).toBe(true);
    const a2 = await reservationsMock.catalogue({ ...TOUS, codeNiveau: "A2" });
    expect(a2.items.every((a) => a.niveau.code === "A2")).toBe(true);
  });

  it("détail : raison de non-réservation selon le niveau", async () => {
    await expect(reservationsMock.detail(3)).resolves.toMatchObject({ reservable: false, raisonNonReservable: "NIVEAU_INCONNU" });
    await expect(reservationsMock.detail(4)).resolves.toMatchObject({ reservable: false, raisonNonReservable: "NIVEAU_INSUFFISANT" });
    await expect(reservationsMock.detail(6)).resolves.toMatchObject({ reservable: true, raisonNonReservable: null, maReservation: null });
  });

  it("réserve, refuse le doublon, met les places à jour puis annule sans abonnement associé", async () => {
    const reservation = await reservationsMock.reserver(6);
    expect(reservation).toMatchObject({ statut: "CONFIRMEE", atelier: { idAtelier: 6, formateur: { nom: "RAKOTO" } } });
    await expect(reservationsMock.reserver(6)).rejects.toMatchObject({ status: 409, detail: "Vous avez déjà réservé cet atelier." });
    const detail = await reservationsMock.detail(6);
    expect(detail).toMatchObject({ inscrits: 1, maReservation: { idReservation: reservation.idReservation }, raisonNonReservable: "DOUBLE_RESERVATION" });

    const aVenir = await reservationsMock.mesReservations({ aVenir: true, limite: 20 });
    expect(aVenir.map((r) => r.idAtelier)).toContain(6);

    const annulation = await reservationsMock.annuler(reservation.idReservation);
    expect(annulation).toMatchObject({ quotaRestitue: null, reservation: { statut: "ANNULEE" } });
    expect((await reservationsMock.detail(6)).inscrits).toBe(0);
    await expect(reservationsMock.annuler(reservation.idReservation)).rejects.toMatchObject({ status: 409 });

    const historique = await reservationsMock.mesReservations({ aVenir: false, limite: 20 });
    expect(historique.find((r) => r.idReservation === reservation.idReservation)?.statut).toBe("ANNULEE");
  });

  it("une réservation sur un atelier annulé par l'administration devient annulée", async () => {
    const reservation = await reservationsMock.reserver(1);
    await ateliersMock.annuler(1);
    const historique = await reservationsMock.mesReservations({ aVenir: false, limite: 20 });
    expect(historique.find((r) => r.idReservation === reservation.idReservation)).toMatchObject({
      statut: "ANNULEE",
      atelier: { statut: "ANNULE" },
    });
  });

  it("réservation introuvable (404)", async () => {
    await expect(reservationsMock.annuler(999)).rejects.toMatchObject({ status: 404 });
  });
});
