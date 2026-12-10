import { ApiError } from "@/lib/api-client";
import { DELAI_ANNULATION_MS } from "@/lib/reservation";
import type {
  AnnulationReservation,
  Atelier,
  AtelierDetail,
  AtelierResume,
  CatalogueFiltres,
  Reservation,
} from "@/types/atelier";
import type { Paginated } from "@/types/pagination";
import { ateliersMock, atelierSimule, desinscrireSimule, inscrireSimule } from "./ateliers.mock";
import { delay } from "./delay";

/*
 * Réservations simulées de l'apprenant de démonstration (NEXT_PUBLIC_MODE=demo), en mémoire jusqu'au rechargement.
 * Les ateliers sont ceux du mock d'administration : réserver ou annuler y met les places à jour. Les règles du
 * backend sont reproduites pour les règles pédagogiques et de capacité ; l'abonnement et le quota sont reportés.
 */

const APPRENANT = { idUser: 1, prenom: "Rova", nom: "RAKOTO" };
/** Niveau courant simulé par langue (dernier test de positionnement) ; aucune autre langue n'a été évaluée. */
const NIVEAUX: Record<string, string> = { fr: "B1", en: "B2" };
const ECHELLE = ["A1", "A2", "B1", "B2", "C1", "C2"];
const UNE_MINUTE = 60_000;

const MESSAGE_DELAI_ANNULATION = "L'annulation n'est plus possible à moins de 24 h du début de l'atelier.";

const RESERVATIONS: Reservation[] = [];
let prochainId = 1;

/** Message et statut HTTP de chaque refus, identiques au backend. */
const REFUS: Record<string, [number, string]> = {
  ATELIER_NON_OUVERT: [409, "Cet atelier a été annulé."],
  ATELIER_PASSE: [409, "Cet atelier a déjà commencé ou est passé."],
  NIVEAU_INCONNU: [422, "Passez le test de positionnement."],
  NIVEAU_INSUFFISANT: [422, "Votre niveau dans cette langue est inférieur au niveau requis."],
  DOUBLE_RESERVATION: [409, "Vous avez déjà réservé cet atelier."],
  CHEVAUCHEMENT_APPRENANT: [409, "Vous avez déjà un atelier réservé sur ce créneau."],
  ATELIER_COMPLET: [409, "Cet atelier est complet."],
};

const refus = (code: string) => {
  const [status, detail] = REFUS[code];
  return new ApiError(status, detail, detail);
};

const resume = ({ description: _d, capaciteMax: _c, placesRestantes: _p, inscrits: _i, ...atelier }: Atelier): AtelierResume =>
  atelier;

const fin = (a: Pick<Atelier, "dateHeure" | "duree">) => Date.parse(a.dateHeure) + a.duree * UNE_MINUTE;

/** Réservations à jour des ateliers (annulés par l'administration entre-temps : réservation annulée). */
function actualiser(): Reservation[] {
  for (const r of RESERVATIONS) {
    r.atelier = resume(atelierSimule(r.idAtelier));
    if (r.statut === "CONFIRMEE" && r.atelier.statut === "ANNULE") {
      r.statut = "ANNULEE";
      r.dateAnnulation = new Date().toISOString();
    }
  }
  return RESERVATIONS;
}

/** Première règle qui empêche de réserver, dans l'ordre du backend ; null si réservable. */
function raisonNonReservable(atelier: Atelier): string | null {
  if (atelier.statut === "ANNULE") return "ATELIER_NON_OUVERT";
  if (Date.parse(atelier.dateHeure) <= Date.now()) return "ATELIER_PASSE";
  const niveau = NIVEAUX[atelier.langue.code];
  if (!niveau || !ECHELLE.includes(atelier.niveau.code)) return "NIVEAU_INCONNU";
  if (ECHELLE.indexOf(niveau) < ECHELLE.indexOf(atelier.niveau.code)) return "NIVEAU_INSUFFISANT";
  const actives = actualiser().filter((r) => r.statut === "CONFIRMEE");
  if (actives.some((r) => r.idAtelier === atelier.idAtelier)) return "DOUBLE_RESERVATION";
  if (actives.some((r) => Date.parse(atelier.dateHeure) < fin(r.atelier) && Date.parse(r.atelier.dateHeure) < fin(atelier))) {
    return "CHEVAUCHEMENT_APPRENANT";
  }
  if (atelier.placesRestantes <= 0) return "ATELIER_COMPLET";
  return null;
}

function trouverReservation(idReservation: number): Reservation {
  const reservation = actualiser().find((r) => r.idReservation === idReservation);
  if (!reservation) throw new ApiError(404, "Réservation introuvable.", "Réservation introuvable.");
  return reservation;
}

export const reservationsMock = {
  async catalogue({ codeLangue, codeNiveau, page, taille }: CatalogueFiltres): Promise<Paginated<Atelier>> {
    const { items } = await ateliersMock.lister({ statut: "OUVERT", codeLangue, page: 1, taille: 1000 });
    const resultats = items.filter((a) => Date.parse(a.dateHeure) > Date.now() && (!codeNiveau || a.niveau.code === codeNiveau));
    return { items: resultats.slice((page - 1) * taille, page * taille), total: resultats.length, page, taille };
  },

  async detail(idAtelier: number): Promise<AtelierDetail> {
    await delay(300);
    const atelier = atelierSimule(idAtelier);
    const active = actualiser().find((r) => r.idAtelier === idAtelier && r.statut !== "ANNULEE");
    const raison = raisonNonReservable(atelier);
    return {
      ...atelier,
      maReservation: active ? { idReservation: active.idReservation, statut: active.statut } : null,
      reservable: raison === null,
      raisonNonReservable: raison,
    };
  },

  async reserver(idAtelier: number): Promise<Reservation> {
    await delay(500);
    const raison = raisonNonReservable(atelierSimule(idAtelier));
    if (raison) throw refus(raison);
    const atelier = inscrireSimule(idAtelier, APPRENANT);
    const reservation: Reservation = {
      idReservation: prochainId++,
      idAtelier,
      statut: "CONFIRMEE",
      dateReservation: new Date().toISOString(),
      dateAnnulation: null,
      atelier: resume(atelier),
    };
    RESERVATIONS.push(reservation);
    return { ...reservation };
  },

  async annuler(idReservation: number): Promise<AnnulationReservation> {
    await delay(500);
    const reservation = trouverReservation(idReservation);
    const maintenant = Date.now();
    if (reservation.statut !== "CONFIRMEE") {
      throw new ApiError(409, "Cette réservation ne peut plus être annulée.", "Cette réservation ne peut plus être annulée.");
    }
    // D-AT-6 : même délai et même message que le backend
    if (Date.parse(reservation.atelier.dateHeure) - maintenant < DELAI_ANNULATION_MS) {
      throw new ApiError(409, MESSAGE_DELAI_ANNULATION, MESSAGE_DELAI_ANNULATION);
    }
    reservation.statut = "ANNULEE";
    reservation.dateAnnulation = new Date(maintenant).toISOString();
    reservation.atelier = resume(desinscrireSimule(reservation.idAtelier, APPRENANT.idUser));
    return {
      reservation: { ...reservation },
      quotaRestitue: null,
    };
  },

  async mesReservations({ aVenir, limite }: { aVenir: boolean; limite: number }): Promise<Reservation[]> {
    await delay(300);
    const toutes = actualiser().map((r) => ({ ...r }));
    const debut = (r: Reservation) => Date.parse(r.atelier.dateHeure);
    const liste = aVenir
      ? toutes.filter((r) => r.statut === "CONFIRMEE" && debut(r) > Date.now()).sort((a, b) => debut(a) - debut(b))
      : toutes.sort((a, b) => debut(b) - debut(a));
    return liste.slice(0, limite);
  },
};
