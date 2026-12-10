import { Ban, Pencil, UsersRound } from "lucide-react";
import ActionsLigne from "@/components/ui/ActionsLigne";
import Avatar from "@/components/ui/Avatar";
import { estModifiable, formatJourAtelier, formatPlageHoraire, nomPersonne } from "@/lib/atelier";
import type { Atelier } from "@/types/atelier";
import AtelierStatutBadge from "@/components/ateliers/AtelierStatutBadge";

export type ActionAtelier = "modifier" | "inscrits" | "annuler";

const COLONNES = ["Atelier", "Date et heure", "Formateur", "Places", "Statut"];

const RAISON_NON_MODIFIABLE = "Atelier annulé ou déjà commencé";

interface AteliersTableProps {
  ateliers: Atelier[];
  onAction: (action: ActionAtelier, atelier: Atelier) => void;
}

export default function AteliersTable({ ateliers, onAction }: AteliersTableProps) {
  return (
    // Défilement horizontal du tableau seul sur petit écran
    <div className="overflow-x-auto">
      <table className="w-full min-w-[60rem] text-left">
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
            const modifiable = estModifiable(a);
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
                  <div className="flex items-center gap-2.5">
                    <Avatar prenom={a.formateur.prenom} nom={a.formateur.nom} size={32} />
                    <span className="whitespace-nowrap text-content">{nomPersonne(a.formateur)}</span>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <Places inscrits={a.inscrits} capacite={a.capaciteMax} />
                </td>
                <td className="px-4 py-3">
                  <AtelierStatutBadge statut={a.statut} />
                </td>
                <td className="px-4 py-3">
                  <ActionsLigne
                    label={`Actions pour l'atelier ${a.titre}`}
                    actions={[
                      {
                        label: "Modifier",
                        icon: Pencil,
                        disabled: !modifiable,
                        title: RAISON_NON_MODIFIABLE,
                        onSelect: () => onAction("modifier", a),
                      },
                      { label: "Inscrits", icon: UsersRound, onSelect: () => onAction("inscrits", a) },
                      {
                        label: "Annuler",
                        icon: Ban,
                        danger: true,
                        disabled: !modifiable,
                        title: RAISON_NON_MODIFIABLE,
                        onSelect: () => onAction("annuler", a),
                      },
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

/** Places prises sur la capacité, avec une barre de remplissage (couleur principale seulement). */
function Places({ inscrits, capacite }: { inscrits: number; capacite: number }) {
  const pourcentage = capacite > 0 ? Math.min(100, Math.round((inscrits / capacite) * 100)) : 0;
  return (
    <div className="w-24">
      <p className="font-semibold text-content">
        {inscrits} / {capacite}
        <span className="sr-only"> places réservées</span>
      </p>
      <div className="mt-1.5 h-1.5 rounded-full bg-border" aria-hidden>
        <div className="h-full rounded-full bg-primary" style={{ width: `${pourcentage}%` }} />
      </div>
    </div>
  );
}
