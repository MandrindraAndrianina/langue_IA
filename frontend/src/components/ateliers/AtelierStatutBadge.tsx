import Badge from "@/components/ui/Badge";
import { STATUT_ATELIER_LABELS } from "@/lib/atelier";
import type { StatutAtelier } from "@/types/atelier";

/** Statut d'un atelier, en nuances de la couleur principale (pas de couleur par statut). */
const STYLES: Record<StatutAtelier, { tone: "soft" | "medium" | "muted"; dot: string }> = {
  OUVERT: { tone: "soft", dot: "bg-primary" },
  COMPLET: { tone: "medium", dot: "border-2 border-primary bg-transparent" },
  ANNULE: { tone: "muted", dot: "bg-content-secondary" },
};

export default function AtelierStatutBadge({ statut }: { statut: StatutAtelier }) {
  const { tone, dot } = STYLES[statut];
  return (
    <Badge tone={tone} dot={dot}>
      {STATUT_ATELIER_LABELS[statut]}
    </Badge>
  );
}
