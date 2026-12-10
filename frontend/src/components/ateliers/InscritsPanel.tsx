"use client";
import { Loader2, UsersRound } from "lucide-react";
import Alert from "@/components/ui/Alert";
import Avatar from "@/components/ui/Avatar";
import SidePanel from "@/components/ui/SidePanel";
import { useInscritsAtelier } from "@/hooks/useAteliers";
import { getErrorMessage } from "@/lib/api-client";
import { formatJourAtelier, formatPlageHoraire, nomPersonne } from "@/lib/atelier";
import { pluriel } from "@/lib/format";
import type { Atelier } from "@/types/atelier";

/** Apprenants dont la réservation est confirmée (nom et prénom seulement : le backend n'expose pas l'e-mail). */
export default function InscritsPanel({ atelier, onClose }: { atelier: Atelier; onClose: () => void }) {
  const inscrits = useInscritsAtelier(atelier.idAtelier);

  return (
    <SidePanel title="Inscrits" icon={UsersRound} onClose={onClose}>
      <p className="font-semibold text-content">{atelier.titre}</p>
      <p className="text-small text-content-secondary">
        {formatJourAtelier(atelier.dateHeure)} · {formatPlageHoraire(atelier.dateHeure, atelier.fin)} · {atelier.salle}
      </p>

      {inscrits.isError ? (
        <Alert className="mt-4">{getErrorMessage(inscrits.error)}</Alert>
      ) : !inscrits.data ? (
        <div className="flex justify-center py-10 text-content-secondary">
          <Loader2 className="animate-spin" aria-label="Chargement des inscrits" />
        </div>
      ) : inscrits.data.length === 0 ? (
        <p className="mt-6 text-content-secondary">Aucune réservation confirmée pour cet atelier.</p>
      ) : (
        <>
          <p className="mt-6 text-small text-content-secondary">
            {pluriel(inscrits.data.length, "inscrit")} sur {atelier.capaciteMax} places
          </p>
          <ul className="mt-2 divide-y divide-border rounded-btn border border-border">
            {inscrits.data.map((p) => (
              <li key={p.idUser} className="flex items-center gap-3 px-4 py-2.5">
                <Avatar prenom={p.prenom} nom={p.nom} size={32} />
                <span className="text-content">{nomPersonne(p)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </SidePanel>
  );
}
