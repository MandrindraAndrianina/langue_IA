"use client";
import { CalendarDays, CalendarX, CircleDot, FileText, Info, Loader2, UsersRound } from "lucide-react";
import { useCallback, useState } from "react";
import AtelierStatutBadge from "@/components/ateliers/AtelierStatutBadge";
import InscritsPanel from "@/components/ateliers/InscritsPanel";
import ActionsLigne from "@/components/ui/ActionsLigne";
import Alert from "@/components/ui/Alert";
import FilterSelect from "@/components/ui/FilterSelect";
import SearchField from "@/components/ui/SearchField";
import { useMesAteliersFormateur } from "@/hooks/useAteliersFormateur";
import { getErrorMessage } from "@/lib/api-client";
import { filtrerAteliers, formatJourAtelier, formatPlageHoraire, STATUT_ATELIER_LABELS, STATUTS_ATELIER } from "@/lib/atelier";
import type { Atelier, StatutAtelier } from "@/types/atelier";
import AtelierInfoPanel from "./AtelierInfoPanel";

type Onglet = "aVenir" | "passes";
type Panneau = { type: "inscrits" | "detail"; atelier: Atelier } | null;

const ONGLETS: { id: Onglet; libelle: string }[] = [
  { id: "aVenir", libelle: "À venir" },
  { id: "passes", libelle: "Passés" },
];

const STATUT_OPTIONS = STATUTS_ATELIER.map((statut) => ({ value: statut, label: STATUT_ATELIER_LABELS[statut] }));

/**
 * « Mes ateliers » du formateur : les ateliers qu'il anime, à venir et passés, avec leurs inscrits. Le backend
 * renvoie toute la liste : la recherche et le filtre de statut s'appliquent donc dans le navigateur.
 */
export default function MesAteliersFormateurView() {
  const ateliers = useMesAteliersFormateur();
  const [onglet, setOnglet] = useState<Onglet>("aVenir");
  const [recherche, setRecherche] = useState("");
  const [statut, setStatut] = useState<StatutAtelier | null>(null);
  const [panneau, setPanneau] = useState<Panneau>(null);
  const fermer = useCallback(() => setPanneau(null), []);

  const liste = ateliers.data ? filtrerAteliers(ateliers.data[onglet], recherche, statut) : undefined;

  return (
    <div className="mx-auto max-w-7xl">
      <div className="mb-6 flex items-start gap-4">
        <CalendarDays size={36} className="mt-1 shrink-0 text-primary" aria-hidden />
        <div>
          <h1>Mes ateliers</h1>
          <p className="mt-1 text-base text-content-secondary">Les ateliers que vous animez, avec la liste de leurs inscrits.</p>
        </div>
      </div>

      <p className="flex items-start gap-2 rounded-btn border border-border bg-surface px-4 py-3 text-content-secondary">
        <Info size={18} className="mt-0.5 shrink-0" aria-hidden />
        Vous voyez uniquement les ateliers dont vous êtes le formateur. Leur planification est gérée par l&apos;administration.
      </p>

      <div role="tablist" aria-label="Mes ateliers" className="mt-6 flex gap-6 border-b border-border">
        {ONGLETS.map(({ id, libelle }) => {
          const actif = onglet === id;
          const nombre = ateliers.data?.[id].length;
          return (
            <button
              key={id}
              type="button"
              role="tab"
              id={`onglet-${id}`}
              aria-selected={actif}
              aria-controls="panneau-ateliers"
              onClick={() => setOnglet(id)}
              className={`-mb-px border-b-2 px-1 pb-3 font-semibold transition-colors ${
                actif ? "border-primary text-primary" : "border-transparent text-content-secondary hover:text-content"
              }`}
            >
              {libelle}
              {nombre !== undefined && ` (${nombre})`}
            </button>
          );
        })}
      </div>

      <div className={panneau ? "lg:grid lg:grid-cols-[minmax(0,1fr)_26rem] lg:items-start lg:gap-6" : ""}>
        <div className="min-w-0">
          <div role="search" className="card mt-6 flex flex-col gap-3 p-4 sm:p-5 md:flex-row md:items-center">
            <div className="md:flex-1">
              <SearchField label="Rechercher un atelier" value={recherche} onSearch={setRecherche} />
            </div>
            <FilterSelect
              icon={CircleDot}
              prefix="Statut :"
              label="Filtrer par statut"
              allLabel="Tous"
              value={statut}
              options={STATUT_OPTIONS}
              onChange={setStatut}
            />
          </div>

          <section
            id="panneau-ateliers"
            role="tabpanel"
            aria-labelledby={`onglet-${onglet}`}
            aria-busy={ateliers.isFetching}
            className="card mt-6 p-0"
          >
            {ateliers.isError ? (
              <div className="p-6">
                <Alert>{getErrorMessage(ateliers.error)}</Alert>
              </div>
            ) : !liste ? (
              <div className="flex justify-center py-20 text-content-secondary">
                <Loader2 className="animate-spin" aria-label="Chargement de vos ateliers" />
              </div>
            ) : liste.length === 0 ? (
              <div className="flex flex-col items-center px-6 py-16 text-center text-content-secondary">
                <CalendarX size={36} className="text-primary" aria-hidden />
                <p className="mt-3 font-medium text-content">
                  {recherche || statut
                    ? "Aucun atelier ne correspond à votre recherche."
                    : onglet === "aVenir"
                      ? "Aucun atelier à venir ne vous est attribué."
                      : "Vous n'avez pas encore animé d'atelier."}
                </p>
              </div>
            ) : (
              <AteliersFormateurTable ateliers={liste} onOuvrir={(type, atelier) => setPanneau({ type, atelier })} />
            )}
          </section>
        </div>

        {panneau?.type === "inscrits" && <InscritsPanel key={panneau.atelier.idAtelier} atelier={panneau.atelier} onClose={fermer} />}
        {panneau?.type === "detail" && <AtelierInfoPanel key={panneau.atelier.idAtelier} atelier={panneau.atelier} onClose={fermer} />}
      </div>
    </div>
  );
}

const COLONNES = ["Atelier", "Date et heure", "Inscrits", "Statut"];

interface AteliersFormateurTableProps {
  ateliers: Atelier[];
  onOuvrir: (type: "inscrits" | "detail", atelier: Atelier) => void;
}

function AteliersFormateurTable({ ateliers, onOuvrir }: AteliersFormateurTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[48rem] text-left">
        <thead>
          <tr className="border-b border-border">
            {COLONNES.map((c) => (
              <th key={c} scope="col" className="whitespace-nowrap px-4 py-4 font-semibold text-content">
                {c}
              </th>
            ))}
            <th scope="col" className="px-4 py-4 text-center font-semibold text-content">
              Actions
            </th>
          </tr>
        </thead>
        <tbody>
          {ateliers.map((a) => {
            const remplissage = a.capaciteMax > 0 ? Math.min(100, Math.round((a.inscrits / a.capaciteMax) * 100)) : 0;
            return (
              <tr key={a.idAtelier} className="border-b border-border last:border-0 hover:bg-background/60">
                <td className="px-4 py-3">
                  <p className="font-semibold text-content">{a.titre}</p>
                  <p className="mt-0.5 flex items-center gap-2 text-small text-content-secondary">
                    {a.langue.libelle}
                    <span title={a.niveau.libelle} className="rounded-full bg-background px-2 py-0.5 font-medium text-content ring-1 ring-inset ring-border">
                      {a.niveau.code}
                    </span>
                  </p>
                </td>
                <td className="whitespace-nowrap px-4 py-3">
                  <p className="text-content">{formatJourAtelier(a.dateHeure)}</p>
                  <p className="text-small text-content-secondary">
                    {formatPlageHoraire(a.dateHeure, a.fin)} · {a.salle}
                  </p>
                </td>
                <td className="px-4 py-3">
                  <div className="w-24">
                    <p className="font-semibold text-content">
                      {a.inscrits} / {a.capaciteMax}
                      <span className="sr-only"> places réservées</span>
                    </p>
                    <div className="mt-1.5 h-1.5 rounded-full bg-border" aria-hidden>
                      <div className="h-full rounded-full bg-primary" style={{ width: `${remplissage}%` }} />
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <AtelierStatutBadge statut={a.statut} />
                </td>
                <td className="px-4 py-3">
                  <ActionsLigne
                    label={`Actions pour l'atelier ${a.titre}`}
                    actions={[
                      { label: "Inscrits", icon: UsersRound, onSelect: () => onOuvrir("inscrits", a) },
                      { label: "Détail", icon: FileText, onSelect: () => onOuvrir("detail", a) },
                    ]}
                  />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
