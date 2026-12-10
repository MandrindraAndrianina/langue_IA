import { configureApiClient } from "@/lib/api-client";
import { mockBilanService, httpBilanService } from "@/services/bilan.service";
import { fetchCall, mockFetch } from "@/test/fetch-mock";

jest.mock("@/mocks/delay", () => ({ delay: () => Promise.resolve() }));

const API = "http://localhost:8000/api/v1";

const BILAN_DTO = {
  id_bilan: 12,
  id_parcours: 3,
  code_langue: "fr",
  niveau: "B1",
  date_creation: "2026-12-08T17:30:00Z",
  erreurs: [
    { titre: "Accord", domaine: "Conjugaison", exemple: "j'ai acheter", conseil: "Relisez le participe." },
  ],
};

beforeEach(() => {
  configureApiClient({ getToken: () => "jwt-123", onUnauthorized: jest.fn() });
});

describe("httpBilanService", () => {
  it("creer : POST /parcours/{id}/bilan avec l'historique récent et conversion snake_case", async () => {
    const fetchMock = mockFetch({ status: 201, body: BILAN_DTO });

    const bilan = await httpBilanService.creer(3, [
      { role: "assistant", contenu: "Bonjour !" },
      { role: "apprenant", contenu: "J'ai acheter des pommes." },
    ]);

    const { url, init, body } = fetchCall(fetchMock);
    expect([url, init.method]).toEqual([`${API}/parcours/3/bilan`, "POST"]);
    expect(body).toEqual({
      historique: [
        { role: "assistant", contenu: "Bonjour !" },
        { role: "apprenant", contenu: "J'ai acheter des pommes." },
      ],
    });
    expect(bilan).toEqual({
      idBilan: 12,
      idParcours: 3,
      codeLangue: "fr",
      niveau: "B1",
      dateCreation: "2026-12-08T17:30:00Z",
      erreurs: [{ titre: "Accord", domaine: "Conjugaison", exemple: "j'ai acheter", conseil: "Relisez le participe." }],
    });
  });

  it("creer : ne transmet que les 20 derniers tours de parole", async () => {
    const fetchMock = mockFetch({ status: 201, body: BILAN_DTO });
    const historique = Array.from({ length: 25 }, (_, index) => ({ role: "apprenant" as const, contenu: `m${index}` }));

    await httpBilanService.creer(3, historique);

    expect(fetchCall(fetchMock).body).toEqual({ historique: historique.slice(-20) });
  });

  it("bilansFormateur : GET /formateurs/bilans et ajout du nom de l'apprenant", async () => {
    const fetchMock = mockFetch({ body: [{ ...BILAN_DTO, prenom_apprenant: "Rova", nom_apprenant: "RAKOTO" }] });

    const bilans = await httpBilanService.bilansFormateur();

    expect(fetchCall(fetchMock).url).toBe(`${API}/formateurs/bilans`);
    expect(bilans).toEqual([
      {
        idBilan: 12,
        idParcours: 3,
        codeLangue: "fr",
        niveau: "B1",
        dateCreation: "2026-12-08T17:30:00Z",
        erreurs: [{ titre: "Accord", domaine: "Conjugaison", exemple: "j'ai acheter", conseil: "Relisez le participe." }],
        prenomApprenant: "Rova",
        nomApprenant: "RAKOTO",
      },
    ]);
  });
});

describe("mockBilanService", () => {
  it("creer : renvoie un bilan déterministe pour le parcours simulé", async () => {
    const bilan = await mockBilanService.creer(7, [{ role: "apprenant", contenu: "Bonjour" }]);

    expect(bilan.idParcours).toBe(7);
    expect(bilan.erreurs.length).toBeGreaterThan(0);
    expect(bilan.erreurs.length).toBeLessThanOrEqual(3);
  });

  it("bilansFormateur : la session simulée apparaît en tête chez le formateur", async () => {
    const bilan = await mockBilanService.creer(7, [{ role: "apprenant", contenu: "Bonjour" }]);

    const bilans = await mockBilanService.bilansFormateur();

    expect(bilans[0]).toMatchObject({
      idBilan: bilan.idBilan,
      idParcours: 7,
      codeLangue: "fr",
      niveau: "B1",
      prenomApprenant: "Rova",
      nomApprenant: "RAKOTO",
    });
    expect(bilans[0].erreurs).toEqual(bilan.erreurs);
  });
});
