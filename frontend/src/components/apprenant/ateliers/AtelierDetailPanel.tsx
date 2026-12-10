"use client";
import { CalendarCheck, CalendarDays, Loader2 } from "lucide-react";
import Link from "next/link";
import Alert from "@/components/ui/Alert";
import Button from "@/components/ui/Button";
import SidePanel from "@/components/ui/SidePanel";
import { useDetailAtelier, useReserverAtelier } from "@/hooks/useReservations";
import { getErrorMessage } from "@/lib/api-client";
import { formatJourAtelier, formatPlageHoraire, nomPersonne } from "@/lib/atelier";
import { pluriel } from "@/lib/format";
import { raisonNonReservable } from "@/lib/reservation";
import type { AtelierDetail, Reservation } from "@/types/atelier";
import ReservationStatutBadge from "./ReservationStatutBadge";

interface AtelierDetailPanelProps {
  idAtelier: number;
  onClose: () => void;
  /** Réservation confirmée depuis ce panneau. */
  onReserve?: (reservation: Reservation) => void;
}

/**
 * Détail d'un atelier pour l'apprenant. Le backend indique s'il peut le réserver ; sinon, la raison est expliquée
 * (avec un lien vers le test de positionnement quand son niveau dans la langue est inconnu).
 */
export default function AtelierDetailPanel({ idAtelier, onClose, onReserve }: AtelierDetailPanelProps) {
  const detail = useDetailAtelier(idAtelier);
  const reserver = useReserverAtelier();

  return (
    <SidePanel title="Détail de l'atelier" icon={CalendarDays} onClose={onClose} locked={reserver.isPending}>
      {detail.isError ? (
        <Alert>{getErrorMessage(detail.error)}</Alert>
      ) : !detail.data ? (
        <div className="flex justify-center py-10 text-content-secondary">
          <Loader2 className="animate-spin" aria-label="Chargement de l'atelier" />
        </div>
      ) : (
        <>
          <Informations atelier={detail.data} />
          {reserver.isError && <Alert className="mt-4">{getErrorMessage(reserver.error)}</Alert>}
          <Reservabilite
            atelier={detail.data}
            pending={reserver.isPending}
            onReserver={() => reserver.mutate(idAtelier, { onSuccess: onReserve })}
          />
        </>
      )}
    </SidePanel>
  );
}

function Informations({ atelier }: { atelier: AtelierDetail }) {
  const lignes: [string, string][] = [
    ["Date", formatJourAtelier(atelier.dateHeure)],
    ["Horaire", `${formatPlageHoraire(atelier.dateHeure, atelier.fin)} (heure d'Antananarivo)`],
    ["Salle", atelier.salle],
    ["Langue", atelier.langue.libelle],
    ["Niveau requis", `${atelier.niveau.code} – ${atelier.niveau.libelle}`],
    ["Formateur", nomPersonne(atelier.formateur)],
    ["Places", atelier.placesRestantes > 0 ? `${pluriel(atelier.placesRestantes, "place")} sur ${atelier.capaciteMax}` : "Complet"],
  ];
  return (
    <>
      <h3 className="text-h4 font-semibold text-content">{atelier.titre}</h3>
      <p className="mt-2 whitespace-pre-line text-content-secondary">{atelier.description}</p>
      <dl className="mt-4 divide-y divide-border rounded-btn border border-border">
        {lignes.map(([terme, valeur]) => (
          <div key={terme} className="flex justify-between gap-4 px-4 py-2.5">
            <dt className="text-content-secondary">{terme}</dt>
            <dd className="text-right font-medium text-content">{valeur}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}

interface ReservabiliteProps {
  atelier: AtelierDetail;
  pending: boolean;
  onReserver: () => void;
}

/** Sa réservation, le bouton de réservation, ou la raison pour laquelle il ne peut pas réserver. */
function Reservabilite({ atelier, pending, onReserver }: ReservabiliteProps) {
  if (atelier.maReservation) {
    return (
      <p className="mt-6 flex items-center gap-2 text-content">
        Votre réservation : <ReservationStatutBadge statut={atelier.maReservation.statut} />
      </p>
    );
  }
  if (atelier.reservable) {
    return (
      <Button type="button" className="mt-6 w-full" loading={pending} onClick={onReserver}>
        {!pending && <CalendarCheck size={18} aria-hidden />}
        Réserver ma place
      </Button>
    );
  }
  const raison = raisonNonReservable(atelier.raisonNonReservable ?? "");
  return (
    <div className="mt-6 rounded-btn border border-border bg-background px-4 py-3 text-content">
      <p>{raison.message}</p>
      {raison.action && (
        <Link href={raison.action.href} className="mt-2 inline-block font-semibold text-primary hover:underline">
          {raison.action.libelle}
        </Link>
      )}
    </div>
  );
}
