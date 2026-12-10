"use client";

import { useBilansFormateur } from "@/hooks/useBilan";
import { formatDateCourte } from "@/lib/date";
import { libelleLangue } from "@/lib/languages";
import { messageErreurParcours } from "@/lib/parcours-personnalise";
import { ERREURS_SIMULEES, type ErreurRecurrente } from "@/mocks/synthese-erreurs-formateur.mock";

/**
 * US52-FE — Page formateur : les trois erreurs récurrentes de la classe (données simulées).
 * US158 — Section « Bilan réel des sessions » : bilans enregistrés pour les langues enseignées par le formateur.
 */
export default function SyntheseErreursView({ erreurs = ERREURS_SIMULEES }: { erreurs?: ErreurRecurrente[] }) {
  const bilans = useBilansFormateur();

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header>
        <p className="eyebrow">Espace formateur</p>
        <h1 className="mt-2">Synthèse des erreurs</h1>
        <p role="note" data-testid="synthese-simulee" className="mt-3 inline-block rounded-full bg-warning/15 px-3 py-1 text-small font-semibold text-warning-dark">
          Synthèse simulée
        </p>
      </header>

      <section aria-labelledby="titre-erreurs" className="space-y-4">
        <h2 id="titre-erreurs" className="text-h3 text-content">Les trois erreurs les plus fréquentes</h2>
        <ol className="space-y-4">
          {erreurs.slice(0, 3).map((erreur, index) => (
            <li key={erreur.id} className="card">
              <p className="text-small text-content-secondary">
                {index + 1}. {erreur.domaine} · {erreur.apprenantsConcernes} apprenant{erreur.apprenantsConcernes > 1 ? "s" : ""} concerné{erreur.apprenantsConcernes > 1 ? "s" : ""}
              </p>
              <h3 className="mt-1 text-h3 text-content">{erreur.titre}</h3>
              <p className="mt-2 text-content">
                <span className="font-semibold">Exemple :</span> {erreur.exemple}
              </p>
              <p className="mt-2 text-content">
                <span className="font-semibold">Conseil :</span> {erreur.conseil}
              </p>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="titre-bilan-reel" className="space-y-4">
        <h2 id="titre-bilan-reel" className="text-h3 text-content">Bilan réel des sessions</h2>
        <p className="text-small text-content-secondary">
          Erreurs récurrentes relevées par le professeur IA à la fin des sessions de conversation, pour les langues
          que vous enseignez.
        </p>

        {bilans.isPending && <p className="text-content-secondary">Chargement des bilans…</p>}
        {bilans.isError && (
          <p role="alert" className="msg-error">
            {messageErreurParcours(bilans.error, "Le bilan des sessions")}
          </p>
        )}
        {bilans.isSuccess && bilans.data.length === 0 && (
          <p className="text-content-secondary">Aucun bilan de session pour le moment.</p>
        )}
        {bilans.isSuccess && bilans.data.length > 0 && (
          <ul className="space-y-4">
            {bilans.data.map((bilan) => (
              <li key={bilan.idBilan} className="card">
                <p className="text-small text-content-secondary">
                  {bilan.prenomApprenant} {bilan.nomApprenant} · {libelleLangue(bilan.codeLangue)} · {bilan.niveau} ·{" "}
                  <time dateTime={bilan.dateCreation}>{formatDateCourte(bilan.dateCreation)}</time>
                </p>
                {bilan.erreurs.length === 0 ? (
                  <p className="mt-2 text-content">Aucune erreur récurrente relevée dans cette session.</p>
                ) : (
                  <ol className="mt-2 space-y-3">
                    {bilan.erreurs.map((erreur, index) => (
                      <li key={`${bilan.idBilan}-${index}`}>
                        <h3 className="text-h3 text-content">{erreur.titre}</h3>
                        <p className="text-small text-content-secondary">{erreur.domaine}</p>
                        <p className="mt-1 text-content">
                          <span className="font-semibold">Exemple :</span> {erreur.exemple}
                        </p>
                        <p className="mt-1 text-content">
                          <span className="font-semibold">Conseil :</span> {erreur.conseil}
                        </p>
                      </li>
                    ))}
                  </ol>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
