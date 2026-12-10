import Badge from "@/components/ui/Badge";
import { STATUT_RESERVATION_LABELS } from "@/lib/reservation";
import type { StatutReservation } from "@/types/atelier";

/** Statut d'une réservation, en nuances de la couleur principale (pas de couleur par statut). */
const STYLES: Record<StatutReservation, { tone: "soft" | "muted"; dot: string }> = {
  CONFIRMEE: { tone: "soft", dot: "bg-primary" },
  EN_ATTENTE: { tone: "muted", dot: "border-2 border-content-secondary bg-transparent" },
  ANNULEE: { tone: "muted", dot: "bg-content-secondary" },
};

export default function ReservationStatutBadge({ statut }: { statut: StatutReservation }) {
  const { tone, dot } = STYLES[statut];
  return (
    <Badge tone={tone} dot={dot}>
      {STATUT_RESERVATION_LABELS[statut]}
    </Badge>
  );
}
