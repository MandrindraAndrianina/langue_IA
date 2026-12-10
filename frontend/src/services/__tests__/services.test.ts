import { ApiError, configureApiClient } from "@/lib/api-client";
import { httpAteliersService } from "@/services/ateliers.service";
import { httpAteliersFormateurService } from "@/services/ateliers-formateur.service";
import { httpReservationsService } from "@/services/reservations.service";
import { httpFormateursService } from "@/services/formateurs.service";
import { httpLanguesService } from "@/services/langues.service";
import { httpNiveauxService } from "@/services/niveaux.service";
import { httpTableauDeBordService } from "@/services/tableau-de-bord.service";
import { httpUtilisateursService } from "@/services/utilisateurs.service";
import { fetchCall, mockFetch } from "@/test/fetch-mock";

/*
 * Contrat avec le backend (docs/api/contrat-frontend.md) : chaque service appelle la bonne route,
 * envoie les champs en snake_case et convertit la réponse vers les types du frontend.
 */

const API = "http://localhost:8000/api/v1";

const UTILISATEUR_DTO = {
  id_user: 7,
  nom: "RAKOTO",
  prenom: "Rova",
  email: "rova@exemple.com",
  telephone: "+261 34 12 345 67",
  role: "APPRENANT",
  statut: "ACTIF",
  date_inscription: "2025-01-12T10:00:00Z",
};

const UTILISATEUR = {
  idUser: 7,
  nom: "RAKOTO",
  prenom: "Rova",
  email: "rova@exemple.com",
  telephone: "+261 34 12 345 67",
  role: "APPRENANT",
  statut: "ACTIF",
  dateInscription: "2025-01-12T10:00:00Z",
  photoUrl: null,
};

beforeEach(() => {
  configureApiClient({ getToken: () => "jwt-123", onUnauthorized: jest.fn() });
});

describe("utilisateursService", () => {
  it("lister : GET /users avec pagination, recherche et rôle", async () => {
    const fetchMock = mockFetch({ body: { items: [UTILISATEUR_DTO], total: 31, page: 2, page_size: 10 } });

    const page = await httpUtilisateursService.lister({ recherche: " rova ", role: "APPRENANT", page: 2, taille: 10 });

    expect(fetchCall(fetchMock).url).toBe(`${API}/users?page=2&page_size=10&search=rova&role=APPRENANT`);
    expect(page).toEqual({ items: [UTILISATEUR], total: 31, page: 2, taille: 10 });
  });

  it("lister : sans recherche ni rôle, seuls les paramètres de pagination sont envoyés", async () => {
    const fetchMock = mockFetch({ body: { items: [], total: 0, page: 1, page_size: 20 } });
    await httpUtilisateursService.lister({ recherche: "", role: null, page: 1, taille: 20 });
    expect(fetchCall(fetchMock).url).toBe(`${API}/users?page=1&page_size=20`);
  });
});

describe("utilisateursService.modifier", () => {
  it("PATCH /users/{id} avec les seuls champs fournis", async () => {
    const fetchMock = mockFetch({ body: { ...UTILISATEUR_DTO, role: "FORMATEUR" } });

    const modifie = await httpUtilisateursService.modifier(7, { prenom: "Rova", role: "FORMATEUR", telephone: null, email: undefined });

    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/users/7`, "PATCH"]);
    expect(body).toEqual({ prenom: "Rova", role: "FORMATEUR", telephone: null });
    expect(modifie.role).toBe("FORMATEUR");
  });

  it("désactive un compte avec { statut: INACTIF }", async () => {
    const fetchMock = mockFetch({ body: { ...UTILISATEUR_DTO, statut: "INACTIF" } });
    await expect(httpUtilisateursService.modifier(7, { statut: "INACTIF" })).resolves.toMatchObject({ statut: "INACTIF" });
    expect(fetchCall(fetchMock).body).toEqual({ statut: "INACTIF" });
  });
});

describe("languesService", () => {
  // Association LangueNiveau : chaque langue arrive avec ses niveaux ouverts, et avec ses certifications
  const LANGUE_DTO = {
    id_langue: 3,
    code: "zh",
    libelle: "Mandarin",
    niveaux: [{ id_niveau: 7, code: "HSK 1", libelle: "Débutant" }],
    certifications: [{ id_certification: 5, libelle: "HSK" }],
  };
  const LANGUE = {
    idLangue: 3,
    code: "zh",
    libelle: "Mandarin",
    niveaux: [{ idNiveau: 7, code: "HSK 1", libelle: "Débutant" }],
    certifications: [{ idCertification: 5, libelle: "HSK" }],
  };

  it("lister : GET /langues avec pagination et recherche, niveaux compris", async () => {
    const fetchMock = mockFetch({ body: { items: [LANGUE_DTO], total: 12, page: 1, page_size: 10 } });
    await expect(httpLanguesService.lister({ recherche: "man", page: 1, taille: 10 })).resolves.toEqual({
      items: [LANGUE],
      total: 12,
      page: 1,
      taille: 10,
    });
    expect(fetchCall(fetchMock).url).toBe(`${API}/langues?page=1&page_size=10&search=man`);
  });

  it("creer : POST /langues avec les niveaux ouverts (id_niveaux) et les certifications (libellés)", async () => {
    const fetchMock = mockFetch({ status: 201, body: LANGUE_DTO });
    await expect(
      httpLanguesService.creer({ code: "zh", libelle: "Mandarin", idNiveaux: [7], certifications: ["HSK"] }),
    ).resolves.toEqual(LANGUE);
    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/langues`, "POST"]);
    expect(body).toEqual({ code: "zh", libelle: "Mandarin", id_niveaux: [7], certifications: ["HSK"] });
  });

  it("lister : les certifications sont triées par libellé", async () => {
    const certifications = [
      { id_certification: 2, libelle: "TOEIC" },
      { id_certification: 1, libelle: "IELTS" },
    ];
    mockFetch({ body: { items: [{ ...LANGUE_DTO, certifications }], total: 1, page: 1, page_size: 10 } });
    const { items } = await httpLanguesService.lister({ recherche: "", page: 1, taille: 10 });
    expect(items[0].certifications.map((c) => c.libelle)).toEqual(["IELTS", "TOEIC"]);
  });

  it("modifier : PATCH /langues/{id} remplace la liste des certifications", async () => {
    const fetchMock = mockFetch({ body: LANGUE_DTO });
    await httpLanguesService.modifier(3, { certifications: ["HSK", "HSKK"] });
    expect(fetchCall(fetchMock).body).toEqual({ certifications: ["HSK", "HSKK"] });
  });

  it("modifier : PATCH /langues/{id} remplace la liste des niveaux", async () => {
    const fetchMock = mockFetch({ body: { ...LANGUE_DTO, niveaux: [] } });
    await expect(httpLanguesService.modifier(3, { idNiveaux: [] })).resolves.toMatchObject({ niveaux: [] });
    expect(fetchCall(fetchMock).body).toEqual({ id_niveaux: [] });
  });

  it("modifier : PATCH /langues/{id} avec les seuls champs fournis", async () => {
    const fetchMock = mockFetch({ body: { ...LANGUE_DTO, libelle: "Chinois" } });
    await expect(httpLanguesService.modifier(3, { libelle: "Chinois", code: undefined })).resolves.toMatchObject({ libelle: "Chinois" });
    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method, body]).toEqual([`${API}/langues/3`, "PATCH", { libelle: "Chinois" }]);
  });

  it("supprimer : DELETE /langues/{id}", async () => {
    const fetchMock = mockFetch({ status: 204 });
    await httpLanguesService.supprimer(3);
    const { url, init } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/langues/3`, "DELETE"]);
  });
});

describe("formateursService", () => {
  // Utilisateur de rôle FORMATEUR + table Formateur, avec sa seule langue enseignée (formateur.id_langue)
  const FORMATEUR_DTO = {
    ...UTILISATEUR_DTO,
    role: "FORMATEUR",
    type_contrat: "CDD",
    certifications: null,
    langue_enseignee: { id_langue: 3, code: "zh", libelle: "Mandarin" },
  };
  const FORMATEUR = {
    ...UTILISATEUR,
    role: "FORMATEUR",
    typeContrat: "CDD",
    certifications: null,
    langueEnseignee: { idLangue: 3, code: "zh", libelle: "Mandarin" },
  };

  it("lister : GET /formateurs avec pagination, recherche et statut", async () => {
    const fetchMock = mockFetch({ body: { items: [FORMATEUR_DTO], total: 12, page: 2, page_size: 10 } });
    await expect(httpFormateursService.lister({ recherche: " rova ", statut: "INACTIF", page: 2, taille: 10 })).resolves.toEqual({
      items: [FORMATEUR],
      total: 12,
      page: 2,
      taille: 10,
    });
    expect(fetchCall(fetchMock).url).toBe(`${API}/formateurs?page=2&page_size=10&search=rova&statut=INACTIF`);
  });

  it("lister : un compte devenu formateur sans langue choisie a langueEnseignee null", async () => {
    mockFetch({ body: { items: [{ ...FORMATEUR_DTO, langue_enseignee: null }], total: 1, page: 1, page_size: 10 } });
    const { items } = await httpFormateursService.lister({ recherche: "", statut: null, page: 1, taille: 10 });
    expect(items[0].langueEnseignee).toBeNull();
  });

  it("lister : un type de contrat inconnu est ramené à null", async () => {
    mockFetch({ body: { items: [{ ...FORMATEUR_DTO, type_contrat: "Stage" }], total: 1, page: 1, page_size: 10 } });
    const { items } = await httpFormateursService.lister({ recherche: "", statut: null, page: 1, taille: 10 });
    expect(items[0].typeContrat).toBeNull();
  });

  it("creer : POST /formateurs en snake_case, langue par identifiant (id_langue)", async () => {
    const fetchMock = mockFetch({ status: 201, body: FORMATEUR_DTO });
    await expect(
      httpFormateursService.creer({
        prenom: "Rova",
        nom: "RAKOTO",
        email: "rova@exemple.com",
        telephone: null,
        typeContrat: "CDD",
        certifications: null,
        idLangue: 3,
      }),
    ).resolves.toEqual(FORMATEUR);
    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/formateurs`, "POST"]);
    expect(body).toEqual({
      prenom: "Rova",
      nom: "RAKOTO",
      email: "rova@exemple.com",
      telephone: null,
      type_contrat: "CDD",
      certifications: null,
      id_langue: 3,
    });
  });

  it("modifier : PATCH /formateurs/{id} avec les seuls champs fournis (désactivation)", async () => {
    const fetchMock = mockFetch({ body: { ...FORMATEUR_DTO, statut: "INACTIF" } });
    await expect(httpFormateursService.modifier(7, { statut: "INACTIF" })).resolves.toMatchObject({ statut: "INACTIF" });
    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method, body]).toEqual([`${API}/formateurs/7`, "PATCH", { statut: "INACTIF" }]);
  });
});

describe("ateliersService", () => {
  const ATELIER_DTO = {
    id_atelier: 3,
    titre: "Small talk au quotidien",
    description: "Engager une conversation simple.",
    date_heure: "2026-12-03T13:00:00Z",
    fin: "2026-12-03T14:30:00Z",
    duree: 90,
    salle: "Salle Ivato",
    statut: "OUVERT",
    capacite_max: 8,
    places_restantes: 5,
    langue: { code: "en", libelle: "Anglais" },
    niveau: { code: "B1", libelle: "Intermédiaire" },
    formateur: { id_user: 12, nom: "RANDRIA", prenom: "Hery" },
  };
  const ATELIER = {
    idAtelier: 3,
    titre: "Small talk au quotidien",
    description: "Engager une conversation simple.",
    dateHeure: "2026-12-03T13:00:00Z",
    fin: "2026-12-03T14:30:00Z",
    duree: 90,
    salle: "Salle Ivato",
    statut: "OUVERT",
    capaciteMax: 8,
    placesRestantes: 5,
    inscrits: 3,
    langue: { code: "en", libelle: "Anglais" },
    niveau: { code: "B1", libelle: "Intermédiaire" },
    formateur: { idUser: 12, nom: "RANDRIA", prenom: "Hery" },
  };

  it("lister : GET /ateliers avec pagination, statut et code_langue ; inscrits = capacité − places restantes", async () => {
    const fetchMock = mockFetch({ body: { items: [ATELIER_DTO], total: 11, page: 2, page_size: 10 } });
    const page = await httpAteliersService.lister({ statut: "OUVERT", codeLangue: "en", page: 2, taille: 10 });
    expect(fetchCall(fetchMock).url).toBe(`${API}/ateliers?page=2&page_size=10&statut=OUVERT&code_langue=en`);
    expect(page).toEqual({ items: [ATELIER], total: 11, page: 2, taille: 10 });
  });

  it("lister : sans filtre, seuls les paramètres de pagination sont envoyés", async () => {
    const fetchMock = mockFetch({ body: { items: [], total: 0, page: 1, page_size: 20 } });
    await httpAteliersService.lister({ statut: null, codeLangue: null, page: 1, taille: 20 });
    expect(fetchCall(fetchMock).url).toBe(`${API}/ateliers?page=1&page_size=20`);
  });

  it("creer : POST /ateliers en snake_case, sans statut", async () => {
    const fetchMock = mockFetch({ status: 201, body: ATELIER_DTO });
    await expect(
      httpAteliersService.creer({
        titre: "Small talk au quotidien",
        description: "Engager une conversation simple.",
        dateHeure: "2026-12-03T13:00:00.000Z",
        duree: 90,
        capaciteMax: 8,
        salle: "Salle Ivato",
        idFormateur: 12,
        codeLangue: "en",
        codeNiveau: "B1",
      }),
    ).resolves.toEqual(ATELIER);
    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/ateliers`, "POST"]);
    expect(body).toEqual({
      titre: "Small talk au quotidien",
      description: "Engager une conversation simple.",
      date_heure: "2026-12-03T13:00:00.000Z",
      duree: 90,
      capacite_max: 8,
      salle: "Salle Ivato",
      id_formateur: 12,
      code_langue: "en",
      code_niveau: "B1",
    });
  });

  it("modifier : PATCH /ateliers/{id} avec les seuls champs fournis", async () => {
    const fetchMock = mockFetch({ body: { ...ATELIER_DTO, salle: "Salle 4" } });
    await expect(httpAteliersService.modifier(3, { salle: "Salle 4" })).resolves.toMatchObject({ salle: "Salle 4" });
    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method, body]).toEqual([`${API}/ateliers/3`, "PATCH", { salle: "Salle 4" }]);
  });

  it("annuler : POST /ateliers/{id}/annuler", async () => {
    const fetchMock = mockFetch({ body: { ...ATELIER_DTO, statut: "ANNULE", places_restantes: 8 } });
    await expect(httpAteliersService.annuler(3)).resolves.toMatchObject({ statut: "ANNULE", inscrits: 0 });
    const { url, init } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/ateliers/3/annuler`, "POST"]);
  });

  it("inscrits : GET /ateliers/{id}/inscrits, identité sans e-mail", async () => {
    const fetchMock = mockFetch({ body: [{ id_user: 7, nom: "RAKOTO", prenom: "Rova" }] });
    await expect(httpAteliersService.inscrits(3)).resolves.toEqual([{ idUser: 7, nom: "RAKOTO", prenom: "Rova" }]);
    expect(fetchCall(fetchMock).url).toBe(`${API}/ateliers/3/inscrits`);
  });

  it("refus métier : le message du backend (detail) est conservé", async () => {
    mockFetch({ status: 409, body: { detail: "Ce formateur anime déjà un atelier sur ce créneau.", code: "CHEVAUCHEMENT_FORMATEUR" } });
    const erreur = await httpAteliersService.creer({ titre: "X" }).catch((e: unknown) => e);
    expect(erreur).toBeInstanceOf(ApiError);
    expect(erreur).toMatchObject({ status: 409, detail: "Ce formateur anime déjà un atelier sur ce créneau." });
  });
});

describe("reservationsService (apprenant)", () => {
  const RESUME_DTO = {
    id_atelier: 3,
    titre: "Small talk",
    date_heure: "2026-12-03T13:00:00Z",
    fin: "2026-12-03T14:30:00Z",
    duree: 90,
    salle: "Salle Ivato",
    statut: "OUVERT",
    langue: { code: "en", libelle: "Anglais" },
    niveau: { code: "B1", libelle: "Intermédiaire" },
    formateur: { id_user: 12, nom: "RANDRIA", prenom: "Hery" },
  };
  const RESERVATION_DTO = {
    id_reservation: 41,
    id_atelier: 3,
    statut: "CONFIRMEE",
    date_reservation: "2026-11-26T08:15:00Z",
    date_annulation: null,
    atelier: RESUME_DTO,
  };
  const RESERVATION = {
    idReservation: 41,
    idAtelier: 3,
    statut: "CONFIRMEE",
    dateReservation: "2026-11-26T08:15:00Z",
    dateAnnulation: null,
    atelier: {
      idAtelier: 3,
      titre: "Small talk",
      dateHeure: "2026-12-03T13:00:00Z",
      fin: "2026-12-03T14:30:00Z",
      duree: 90,
      salle: "Salle Ivato",
      statut: "OUVERT",
      langue: { code: "en", libelle: "Anglais" },
      niveau: { code: "B1", libelle: "Intermédiaire" },
      formateur: { idUser: 12, nom: "RANDRIA", prenom: "Hery" },
    },
  };

  afterEach(() => jest.useRealTimers());

  it("catalogue : ateliers OUVERTS à partir de maintenant, filtrés par langue et niveau", async () => {
    jest.useFakeTimers().setSystemTime(new Date("2026-11-26T10:00:00Z"));
    const fetchMock = mockFetch({ body: { items: [], total: 0, page: 1, page_size: 10 } });
    await httpReservationsService.catalogue({ codeLangue: "en", codeNiveau: "B1", page: 1, taille: 10 });
    expect(fetchCall(fetchMock).url).toBe(
      `${API}/ateliers?page=1&page_size=10&statut=OUVERT&a_partir_du=2026-11-26T10%3A00%3A00.000Z&code_langue=en&code_niveau=B1`,
    );
  });

  it("detail : réservation de l'apprenant et raison de non-réservation", async () => {
    const fetchMock = mockFetch({
      body: {
        ...RESUME_DTO,
        description: "Conversation.",
        capacite_max: 8,
        places_restantes: 7,
        ma_reservation: { id_reservation: 41, statut: "CONFIRMEE" },
        reservable: false,
        raison_non_reservable: "DOUBLE_RESERVATION",
      },
    });
    const detail = await httpReservationsService.detail(3);
    expect(fetchCall(fetchMock).url).toBe(`${API}/ateliers/3`);
    expect(detail).toMatchObject({
      inscrits: 1,
      maReservation: { idReservation: 41, statut: "CONFIRMEE" },
      reservable: false,
      raisonNonReservable: "DOUBLE_RESERVATION",
    });
  });

  it("reserver : POST /ateliers/{id}/reservations, corps vide", async () => {
    const fetchMock = mockFetch({ status: 201, body: RESERVATION_DTO });
    await expect(httpReservationsService.reserver(3)).resolves.toEqual(RESERVATION);
    const { url, init } = fetchCall(fetchMock);
    expect([url, init.method, init.body]).toEqual([`${API}/ateliers/3/reservations`, "POST", undefined]);
  });

  it("annuler : DELETE /reservations/{id}, quota restitué ou non", async () => {
    const fetchMock = mockFetch({
      body: {
        reservation: { ...RESERVATION_DTO, statut: "ANNULEE", date_annulation: "2026-11-27T08:00:00Z" },
        quota_restitue: false,
      },
    });
    const annulation = await httpReservationsService.annuler(41);
    const { url, init } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/reservations/41`, "DELETE"]);
    expect(annulation).toMatchObject({ quotaRestitue: false, reservation: { statut: "ANNULEE", dateAnnulation: "2026-11-27T08:00:00Z" } });
  });

  it("mesReservations : GET /reservations/mes avec a_venir et limite", async () => {
    const fetchMock = mockFetch({ body: [RESERVATION_DTO] });
    await expect(httpReservationsService.mesReservations({ aVenir: false, limite: 50 })).resolves.toEqual([RESERVATION]);
    expect(fetchCall(fetchMock).url).toBe(`${API}/reservations/mes?a_venir=false&limite=50`);
  });
});

describe("ateliersFormateurService", () => {
  it("mesAteliers : GET /formateur/ateliers, à venir et passés, inscrits = nombre_inscrits", async () => {
    const atelier = {
      id_atelier: 3,
      titre: "Small talk",
      description: "Conversation.",
      date_heure: "2026-12-03T13:00:00Z",
      fin: "2026-12-03T14:30:00Z",
      duree: 90,
      salle: "Salle Ivato",
      statut: "OUVERT",
      capacite_max: 8,
      places_restantes: 5,
      langue: { code: "en", libelle: "Anglais" },
      niveau: { code: "B1", libelle: "Intermédiaire" },
      formateur: { id_user: 12, nom: "RANDRIA", prenom: "Hery" },
      nombre_inscrits: 3,
    };
    const fetchMock = mockFetch({ body: { a_venir: [atelier], passes: [] } });
    const resultat = await httpAteliersFormateurService.mesAteliers();
    expect(fetchCall(fetchMock).url).toBe(`${API}/formateur/ateliers`);
    expect(resultat.passes).toEqual([]);
    expect(resultat.aVenir[0]).toMatchObject({ idAtelier: 3, inscrits: 3, capaciteMax: 8, formateur: { idUser: 12 } });
  });
});

describe("niveauxService", () => {
  const NIVEAU_DTO = { id_niveau: 9, code: "HSK 3", libelle: "Mandarin – intermédiaire" };
  const NIVEAU = { idNiveau: 9, code: "HSK 3", libelle: "Mandarin – intermédiaire" };

  it("lister : GET /niveaux (liste complète, sans pagination)", async () => {
    const fetchMock = mockFetch({ body: [NIVEAU_DTO] });
    await expect(httpNiveauxService.lister()).resolves.toEqual([NIVEAU]);
    expect(fetchCall(fetchMock).url).toBe(`${API}/niveaux`);
  });

  it("creer : POST /niveaux", async () => {
    const fetchMock = mockFetch({ status: 201, body: NIVEAU_DTO });
    await expect(httpNiveauxService.creer({ code: "HSK 3", libelle: "Mandarin – intermédiaire" })).resolves.toEqual(NIVEAU);
    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method, body]).toEqual([`${API}/niveaux`, "POST", { code: "HSK 3", libelle: "Mandarin – intermédiaire" }]);
  });

  it("modifier : PATCH /niveaux/{id}", async () => {
    const fetchMock = mockFetch({ body: NIVEAU_DTO });
    await httpNiveauxService.modifier(9, { code: "HSK 3", libelle: "Mandarin – intermédiaire" });
    const { url, init } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/niveaux/9`, "PATCH"]);
  });

  it("supprimer : DELETE /niveaux/{id}", async () => {
    const fetchMock = mockFetch({ status: 204 });
    await httpNiveauxService.supprimer(9);
    const { url, init } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/niveaux/9`, "DELETE"]);
  });
});

describe("tableauDeBordService", () => {
  it("consulterStatistiques : GET /admin/statistiques, avec les classes Apprenant, Langue, Abonnement et Formule", async () => {
    const APPRENANT_DTO = { ...UTILISATEUR_DTO, date_naissance: "2000-05-01", pays: null, ville: "Antananarivo", objectif: null };
    const LANGUE_DTO = { id_langue: 2, code: "en", libelle: "Anglais" };
    const fetchMock = mockFetch({
      body: {
        totaux: { utilisateurs: 248, apprenants: 186, formateurs: 42, ateliers_programmes: 18 },
        apprenants_par_langue: [{ langue: LANGUE_DTO, apprenants: 48 }],
        dernieres_inscriptions: [
          {
            apprenant: APPRENANT_DTO,
            langues: [LANGUE_DTO],
            abonnement: {
              id_abonnement: 12,
              date_debut: "2026-10-01",
              date_fin: "2027-01-01",
              statut: "ACTIF",
              quota_heures: 12,
              quota_ateliers: 3,
              formule: {
                id_formule: 2,
                libelle: "Luxe",
                prix_mensuel: 100000,
                duree_mois: 3,
                quota_heures: 12,
                quota_ateliers: 3,
                langues: [{ code: "en", libelle: "Anglais" }],
              },
            },
          },
          { apprenant: { ...APPRENANT_DTO, id_user: 8 }, langues: [], abonnement: null },
        ],
      },
    });

    const stats = await httpTableauDeBordService.consulterStatistiques();

    const { url, init, headers } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/admin/statistiques`, "GET"]);
    expect(headers.Authorization).toBe("Bearer jwt-123");

    const APPRENANT = { ...UTILISATEUR, dateNaissance: "2000-05-01", pays: null, ville: "Antananarivo", objectif: null };
    const LANGUE = { idLangue: 2, code: "en", libelle: "Anglais" };
    expect(stats).toEqual({
      totaux: { utilisateurs: 248, apprenants: 186, formateurs: 42, ateliersProgrammes: 18 },
      apprenantsParLangue: [{ langue: LANGUE, apprenants: 48 }],
      dernieresInscriptions: [
        {
          apprenant: APPRENANT,
          langues: [LANGUE],
          abonnement: {
            idAbonnement: 12,
            dateDebut: "2026-10-01",
            dateFin: "2027-01-01",
            statut: "ACTIF",
            quotaHeures: 12,
            quotaAteliers: 3,
            formule: { idFormule: 2, libelle: "Luxe", prixMensuel: 100000, dureeMois: 3, quotaHeures: 12, quotaAteliers: 3, langues: ["en"] },
          },
        },
        { apprenant: { ...APPRENANT, idUser: 8 }, langues: [], abonnement: null },
      ],
    });
  });

  it("inscriptions : GET /admin/statistiques/inscriptions?jours=", async () => {
    const fetchMock = mockFetch({ body: [{ date: "2026-10-14", nombre: 4 }] });

    const points = await httpTableauDeBordService.inscriptions(7);

    expect(fetchCall(fetchMock).url).toBe(`${API}/admin/statistiques/inscriptions?jours=7`);
    expect(points).toEqual([{ date: "2026-10-14", nombre: 4 }]);
  });
});
