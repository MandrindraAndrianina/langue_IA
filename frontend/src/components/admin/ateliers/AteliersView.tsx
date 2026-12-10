"use client";
import { CalendarDays, Loader2, SearchX } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import Alert from "@/components/ui/Alert";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import PaginationFooter from "@/components/ui/PaginationFooter";
import Toast from "@/components/ui/Toast";
import { useAnnulerAtelier, useAteliers, useAteliersFiltres } from "@/hooks/useAteliers";
import { getErrorMessage } from "@/lib/api-client";
import { formatJourAtelier } from "@/lib/atelier";
import { nombreDePages } from "@/lib/pagination";
import type { Atelier } from "@/types/atelier";
import AtelierPanel from "./AtelierPanel";
import AteliersFilters from "./AteliersFilters";
import AteliersTable, { type ActionAtelier } from "./AteliersTable";
import InscritsPanel from "@/components/ateliers/InscritsPanel";

type ActionEnCours = { type: "creer" } | { type: ActionAtelier; atelier: Atelier } | null;

/**
 * Page « Gestion des ateliers » (administrateur) : liste filtrée et paginée, création, modification,
 * consultation des inscrits et annulation. Les règles de gestion sont appliquées par le backend.
 */
export default function AteliersView() {
  const { filtres, setFiltres } = useAteliersFiltres();
  const liste = useAteliers(filtres);
  const data = liste.data;
  const totalPages = data ? nombreDePages(data.total, data.taille) : 1;

  const [action, setAction] = useState<ActionEnCours>(null);
  const [toast, setToast] = useState<string | null>(null);
  const fermerToast = useCallback(() => setToast(null), []);
  const fermer = useCallback(() => setAction(null), []);
  const annuler = useAnnulerAtelier();

  // Page demandée au-delà de la dernière (lien ancien, filtre…) : retour à la dernière page
  useEffect(() => {
    if (data && !liste.isPlaceholderData && filtres.page > totalPages) setFiltres({ page: totalPages });
  }, [data, liste.isPlaceholderData, filtres.page, totalPages, setFiltres]);

  function ouvrir(next: ActionEnCours) {
    annuler.reset();
    setAction(next);
  }

  function confirmer(message: string) {
    setAction(null);
    setToast(message);
  }

  const panneau = action?.type === "creer" || action?.type === "modifier" || action?.type === "inscrits";

  return (
    <div className="mx-auto max-w-7xl">
      {toast && <Toast onClose={fermerToast}>{toast}</Toast>}

      <div className="mb-8 flex items-start gap-4">
        <CalendarDays size={36} className="mt-1 shrink-0 text-primary" aria-hidden />
        <div>
          <h1>Gestion des ateliers</h1>
          <p className="mt-1 text-base text-content-secondary">
            Planifiez les ateliers de conversation et suivez les inscriptions de toute la plateforme.
          </p>
        </div>
      </div>

      <div className={panneau ? "lg:grid lg:grid-cols-[minmax(0,1fr)_26rem] lg:items-start lg:gap-6" : ""}>
        <div className="min-w-0">
          <AteliersFilters filtres={filtres} onChange={setFiltres} onCreer={() => ouvrir({ type: "creer" })} />

          <section aria-label="Liste des ateliers" aria-busy={liste.isFetching} className="card mt-6 p-0">
            {liste.isError ? (
              <div className="p-6">
                <Alert>{getErrorMessage(liste.error)}</Alert>
              </div>
            ) : !data ? (
              <div className="flex justify-center py-20 text-content-secondary">
                <Loader2 className="animate-spin" aria-label="Chargement des ateliers" />
              </div>
            ) : data.items.length === 0 ? (
              <div className="flex flex-col items-center px-6 py-16 text-center text-content-secondary">
                <SearchX size={36} className="text-primary" aria-hidden />
                <p className="mt-3 font-medium text-content">Aucun atelier ne correspond à ces filtres.</p>
                <p className="mt-1">Modifiez le statut ou la langue, ou créez un atelier.</p>
              </div>
            ) : (
              <div className={`transition-opacity ${liste.isPlaceholderData ? "opacity-60" : ""}`}>
                <AteliersTable ateliers={data.items} onAction={(type, atelier) => ouvrir({ type, atelier })} />
              </div>
            )}

            {data && data.total > 0 && (
              <PaginationFooter
                data={data}
                element="atelier"
                onPage={(page) => setFiltres({ page })}
                onTaille={(taille) => setFiltres({ taille })}
              />
            )}
          </section>
        </div>

        {(action?.type === "creer" || action?.type === "modifier") && (
          <AtelierPanel
            // key : le formulaire repart des données de l'atelier choisi
            key={action.type === "modifier" ? action.atelier.idAtelier : "nouveau"}
            atelier={action.type === "modifier" ? action.atelier : null}
            onClose={fermer}
            onSaved={(a) =>
              confirmer(
                action.type === "creer"
                  ? `L'atelier « ${a.titre} » a été créé pour le ${formatJourAtelier(a.dateHeure)}.`
                  : `L'atelier « ${a.titre} » a été mis à jour.`,
              )
            }
          />
        )}

        {action?.type === "inscrits" && <InscritsPanel key={action.atelier.idAtelier} atelier={action.atelier} onClose={fermer} />}
      </div>

      {action?.type === "annuler" && (
        <ConfirmDialog
          title="Annuler l'atelier ?"
          description={
            <>
              <strong className="text-content">{action.atelier.titre}</strong> ({formatJourAtelier(action.atelier.dateHeure)}) sera
              annulé définitivement.{" "}
              {messageInscrits(action.atelier.inscrits)}
            </>
          }
          confirmLabel="Annuler l'atelier"
          pending={annuler.isPending}
          error={annuler.isError ? getErrorMessage(annuler.error) : null}
          onClose={fermer}
          onConfirm={() =>
            annuler.mutate(action.atelier.idAtelier, {
              onSuccess: (a) => confirmer(`L'atelier « ${a.titre} » a été annulé.`),
            })
          }
        />
      )}
    </div>
  );
}

/** Conséquence de l'annulation pour les inscrits (R7 : quota restitué quel que soit le délai). */
function messageInscrits(inscrits: number): string {
  if (inscrits === 0) return "Aucun apprenant n'est inscrit.";
  if (inscrits === 1) return "La réservation confirmée sera annulée et le quota d'atelier restitué à l'apprenant.";
  return `Les ${inscrits} réservations confirmées seront annulées et le quota d'atelier restitué aux apprenants.`;
}
