import { Ban, FileText } from "lucide-react";
import ActionsLigne from "@/components/ui/ActionsLigne";
import Avatar from "@/components/ui/Avatar";
import { formatJourAtelier, formatPlageHoraire, nomPersonne } from "@/lib/atelier";
import { annulationHorsDelai, peutAnnuler } from "@/lib/reservation";
import type { Reservation } from "@/types/atelier";
import ReservationStatutBadge from "./ReservationStatutBadge";

export type ActionReservation = "detail" | "annuler";

const COLONNES = ["Atelier", "Date et heure", "Formateur", "Ma réservation"];

interface ReservationsTableProps {
  reservations: Reservation[];
  onAction: (action: ActionReservation, reservation: Reservation) => void;
}

/** Réservations de l'apprenant ; l'annulation n'est proposée que pour un atelier à venir. */
export default function ReservationsTable({ reservations, onAction }: ReservationsTableProps) {
  return (
    // Défilement horizontal du tableau seul sur petit écran
    <div className="overflow-x-auto">
      <table className="w-full min-w-[52rem] text-left">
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
          {reservations.map((r) => {
            const { atelier } = r;
            return (
              <tr key={r.idReservation} className="border-b border-border last:border-0 hover:bg-background/60">
                <td className="px-4 py-3">
                  <p className="font-semibold text-content">{atelier.titre}</p>
                  <p className="mt-0.5 flex items-center gap-2 text-small text-content-secondary">
                    {atelier.langue.libelle}
                    <span title={atelier.niveau.libelle} className="rounded-full bg-background px-2 py-0.5 font-medium text-content ring-1 ring-inset ring-border">
                      {atelier.niveau.code}
                    </span>
                  </p>
                </td>
                <td className="whitespace-nowrap px-4 py-3">
                  <p className="text-content">{formatJourAtelier(atelier.dateHeure)}</p>
                  <p className="text-small text-content-secondary">
                    {formatPlageHoraire(atelier.dateHeure, atelier.fin)} · {atelier.salle}
                  </p>
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-2.5">
                    <Avatar prenom={atelier.formateur.prenom} nom={atelier.formateur.nom} size={32} />
                    <span className="whitespace-nowrap text-content">{nomPersonne(atelier.formateur)}</span>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <ReservationStatutBadge statut={r.statut} />
                  {atelier.statut === "ANNULE" && (
                    <p className="mt-1 text-small text-content-secondary">Atelier annulé par le centre</p>
                  )}
                  {annulationHorsDelai(r) && (
                    <p className="mt-1 text-small text-content-secondary">Annulation impossible à moins de 24 h</p>
                  )}
                </td>
                <td className="px-4 py-3">
                  <ActionsLigne
                    label={`Actions pour l'atelier ${atelier.titre}`}
                    actions={[
                      { label: "Détail", icon: FileText, onSelect: () => onAction("detail", r) },
                      ...(peutAnnuler(r)
                        ? [{ label: "Annuler", icon: Ban, danger: true, onSelect: () => onAction("annuler", r) }]
                        : []),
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
