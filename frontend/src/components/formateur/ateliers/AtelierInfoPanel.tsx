import { CalendarDays } from "lucide-react";
import AtelierStatutBadge from "@/components/ateliers/AtelierStatutBadge";
import SidePanel from "@/components/ui/SidePanel";
import { formatJourAtelier, formatPlageHoraire } from "@/lib/atelier";
import type { Atelier } from "@/types/atelier";

/** Détail d'un atelier animé par le formateur (données déjà chargées avec la liste : aucune requête). */
export default function AtelierInfoPanel({ atelier, onClose }: { atelier: Atelier; onClose: () => void }) {
  const lignes: [string, string][] = [
    ["Date", formatJourAtelier(atelier.dateHeure)],
    ["Horaire", `${formatPlageHoraire(atelier.dateHeure, atelier.fin)} (heure d'Antananarivo)`],
    ["Durée", `${atelier.duree} min`],
    ["Salle", atelier.salle],
    ["Langue", atelier.langue.libelle],
    ["Niveau requis", `${atelier.niveau.code} – ${atelier.niveau.libelle}`],
    ["Inscrits", `${atelier.inscrits} / ${atelier.capaciteMax}`],
  ];
  return (
    <SidePanel title="Détail de l'atelier" icon={CalendarDays} onClose={onClose}>
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-h4 font-semibold text-content">{atelier.titre}</h3>
        <AtelierStatutBadge statut={atelier.statut} />
      </div>
      <p className="mt-2 whitespace-pre-line text-content-secondary">{atelier.description}</p>
      <dl className="mt-4 divide-y divide-border rounded-btn border border-border">
        {lignes.map(([terme, valeur]) => (
          <div key={terme} className="flex justify-between gap-4 px-4 py-2.5">
            <dt className="text-content-secondary">{terme}</dt>
            <dd className="text-right font-medium text-content">{valeur}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-small text-content-secondary">
        La planification (date, salle, capacité) est gérée par l&apos;administration du centre.
      </p>
    </SidePanel>
  );
}
