"use client";
import { CalendarDays, CalendarX, Info, Loader2, Plus } from "lucide-react";
import Link from "next/link";
import { useCallback, useState } from "react";
import Alert from "@/components/ui/Alert";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import Toast from "@/components/ui/Toast";
import { useAnnulerReservation, useMesReservations } from "@/hooks/useReservations";
import { getErrorMessage } from "@/lib/api-client";
import { formatJourAtelier, formatPlageHoraire } from "@/lib/atelier";
import { historique } from "@/lib/reservation";
import { ROUTES } from "@/lib/routes";
import type { Reservation } from "@/types/atelier";
import AtelierDetailPanel from "./AtelierDetailPanel";
import ReservationsTable, { type ActionReservation } from "./ReservationsTable";

type Onglet = "a-venir" | "historique";
type ActionEnCours = { type: ActionReservation; reservation: Reservation } | null;

const ONGLETS: { id: Onglet; libelle: string }[] = [
  { id: "a-venir", libelle: "À venir" },
  { id: "historique", libelle: "Historique" },
];

/** « Mes ateliers » : réservations à venir et historique (ateliers passés, réservations annulées). */
export default function MesAteliersView() {
  const [onglet, setOnglet] = useState<Onglet>("a-venir");
  const aVenir = useMesReservations(true);
  const toutes = useMesReservations(false);
  const listes = { "a-venir": aVenir.data, historique: toutes.data && historique(toutes.data) };
  const requete = onglet === "a-venir" ? aVenir : toutes;
  const reservations = listes[onglet];

  const [action, setAction] = useState<ActionEnCours>(null);
  const [toast, setToast] = useState<string | null>(null);
  const fermerToast = useCallback(() => setToast(null), []);
  const fermer = useCallback(() => setAction(null), []);
  const annuler = useAnnulerReservation();

  function ouvrir(type: ActionReservation, reservation: Reservation) {
    annuler.reset();
    setAction({ type, reservation });
  }

  return (
    <div className="mx-auto max-w-7xl">
      {toast && <Toast onClose={fermerToast}>{toast}</Toast>}

      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-4">
          <CalendarDays size={36} className="mt-1 shrink-0 text-primary" aria-hidden />
          <div>
            <h1>Mes ateliers</h1>
            <p className="mt-1 text-base text-content-secondary">Les ateliers que vous avez réservés et leur statut.</p>
          </div>
        </div>
        <Link href={ROUTES.apprenant.reserverAtelier} className="btn-primary whitespace-nowrap">
          <Plus size={18} aria-hidden />
          Réserver un atelier
        </Link>
      </div>

      <p className="flex items-start gap-2 rounded-btn border border-border bg-surface px-4 py-3 text-content-secondary">
        <Info size={18} className="mt-0.5 shrink-0" aria-hidden />
        Seuls les ateliers que vous avez réservés s&apos;affichent ici. Une annulation au moins 24 h avant l&apos;atelier
        vous rend la place sur votre abonnement.
      </p>

      <div role="tablist" aria-label="Mes réservations" className="mt-6 flex gap-6 border-b border-border">
        {ONGLETS.map(({ id, libelle }) => {
          const actif = onglet === id;
          const nombre = listes[id]?.length;
          return (
            <button
              key={id}
              type="button"
              role="tab"
              id={`onglet-${id}`}
              aria-selected={actif}
              aria-controls="panneau-reservations"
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

      <div className={action?.type === "detail" ? "lg:grid lg:grid-cols-[minmax(0,1fr)_26rem] lg:items-start lg:gap-6" : ""}>
        <section
          id="panneau-reservations"
          role="tabpanel"
          aria-labelledby={`onglet-${onglet}`}
          aria-busy={requete.isFetching}
          className="card mt-6 min-w-0 p-0"
        >
          {requete.isError ? (
            <div className="p-6">
              <Alert>{getErrorMessage(requete.error)}</Alert>
            </div>
          ) : !reservations ? (
            <div className="flex justify-center py-20 text-content-secondary">
              <Loader2 className="animate-spin" aria-label="Chargement de vos réservations" />
            </div>
          ) : reservations.length === 0 ? (
            <ListeVide onglet={onglet} />
          ) : (
            <ReservationsTable reservations={reservations} onAction={ouvrir} />
          )}
        </section>

        {action?.type === "detail" && (
          <div className="mt-6">
            <AtelierDetailPanel key={action.reservation.idAtelier} idAtelier={action.reservation.idAtelier} onClose={fermer} />
          </div>
        )}
      </div>

      {action?.type === "annuler" && (
        <ConfirmDialog
          title="Annuler la réservation ?"
          description={<DescriptionAnnulation reservation={action.reservation} />}
          confirmLabel="Annuler la réservation"
          pending={annuler.isPending}
          error={annuler.isError ? getErrorMessage(annuler.error) : null}
          onClose={fermer}
          onConfirm={() =>
            annuler.mutate(action.reservation.idReservation, {
              onSuccess: ({ quotaRestitue }) => {
                setAction(null);
                let message = "Réservation annulée.";
                if (quotaRestitue === true) {
                  message = "Réservation annulée. L'atelier vous est recrédité sur votre abonnement.";
                } else if (quotaRestitue === false) {
                  message = "Réservation annulée. L'atelier reste décompté de votre abonnement (annulation à moins de 24 h).";
                }
                setToast(message);
              },
            })
          }
        />
      )}
    </div>
  );
}

function ListeVide({ onglet }: { onglet: Onglet }) {
  return (
    <div className="flex flex-col items-center px-6 py-16 text-center text-content-secondary">
      <CalendarX size={36} className="text-primary" aria-hidden />
      <p className="mt-3 font-medium text-content">
        {onglet === "a-venir" ? "Vous n'avez aucun atelier à venir." : "Aucun atelier passé ou annulé."}
      </p>
      {onglet === "a-venir" && (
        <Link href={ROUTES.apprenant.reserverAtelier} className="mt-2 font-semibold text-primary hover:underline">
          Voir les ateliers proposés
        </Link>
      )}
    </div>
  );
}

/** Affiche le récapitulatif avant confirmation, sans présumer du rattachement à un abonnement. */
function DescriptionAnnulation({ reservation }: { reservation: Reservation }) {
  const { atelier } = reservation;
  return (
    <>
      <strong className="text-content">{atelier.titre}</strong>, {formatJourAtelier(atelier.dateHeure)} (
      {formatPlageHoraire(atelier.dateHeure, atelier.fin)}). Confirmez-vous l&apos;annulation ?
    </>
  );
}
