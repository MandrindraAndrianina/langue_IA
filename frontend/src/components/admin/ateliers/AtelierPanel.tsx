"use client";
import { CalendarDays, Info, Save } from "lucide-react";
import Alert from "@/components/ui/Alert";
import Button from "@/components/ui/Button";
import FormField from "@/components/ui/FormField";
import Input from "@/components/ui/Input";
import Select from "@/components/ui/Select";
import SidePanel from "@/components/ui/SidePanel";
import { useCreerAtelier, useFormateursActifs, useModifierAtelier } from "@/hooks/useAteliers";
import { useForm } from "@/hooks/useForm";
import { useLanguesChoix } from "@/hooks/useLangues";
import { getErrorMessage } from "@/lib/api-client";
import {
  CAPACITES_ATELIER,
  DESCRIPTION_MAX,
  DUREE_MAX,
  DUREE_MIN,
  SALLE_MAX,
  STATUT_ATELIER_LABELS,
  TITRE_MAX,
  aDesInscrits,
  formateursDeLangue,
  nomPersonne,
  toAtelierFormValues,
  toAtelierPayload,
} from "@/lib/atelier";
import { pluriel } from "@/lib/format";
import { validateAtelier } from "@/lib/validation/atelier";
import type { Atelier, AtelierFormValues } from "@/types/atelier";

const CAPACITE_OPTIONS = CAPACITES_ATELIER.map((c) => ({ value: String(c), label: `${c} places` }));

interface AtelierPanelProps {
  /** null : création d'un nouvel atelier. */
  atelier: Atelier | null;
  onClose: () => void;
  onSaved: (atelier: Atelier) => void;
}

/**
 * Création ou modification d'un atelier. Le statut n'est pas saisi : le backend le calcule (Complet quand toutes
 * les places sont prises). Avec des inscrits, seuls l'intitulé, la description, la salle et la capacité restent
 * modifiables : les autres champs sont grisés.
 */
export default function AtelierPanel({ atelier, onClose, onSaved }: AtelierPanelProps) {
  const creer = useCreerAtelier();
  const modifier = useModifierAtelier();
  const mutation = atelier ? modifier : creer;
  const verrouille = aDesInscrits(atelier);

  const langues = useLanguesChoix();
  const formateurs = useFormateursActifs();

  const form = useForm({
    initialValues: toAtelierFormValues(atelier),
    validate: (v) => validateAtelier(v, { dateVerrouillee: verrouille }),
    onSubmit: (v) => {
      const payload = toAtelierPayload(v, atelier);
      if (!atelier) creer.mutate(payload, { onSuccess: onSaved });
      else if (Object.keys(payload).length === 0) onClose();
      else modifier.mutate({ idAtelier: atelier.idAtelier, payload }, { onSuccess: onSaved });
    },
  });
  const { values, errors, handleSubmit } = form;

  /** Toute modification efface l'erreur renvoyée par le serveur. */
  const setField = <K extends keyof AtelierFormValues>(name: K, value: AtelierFormValues[K]) => {
    if (mutation.isError) mutation.reset();
    form.setField(name, value);
  };

  const langue = langues.data?.find((l) => l.code === values.codeLangue);
  const niveauOptions = (langue?.niveaux ?? [])
    .slice()
    .sort((a, b) => a.code.localeCompare(b.code, "fr"))
    .map((n) => ({ value: n.code, label: `${n.code} – ${n.libelle}` }));

  const formateurOptions = formateursDeLangue(formateurs.data ?? [], values.codeLangue).map((f) => ({
    value: String(f.idUser),
    label: nomPersonne(f),
  }));
  // Le formateur actuel reste affiché même s'il n'est plus proposé (compte désactivé, champ verrouillé…)
  if (atelier && !formateurOptions.some((o) => o.value === String(atelier.formateur.idUser))) {
    formateurOptions.unshift({ value: String(atelier.formateur.idUser), label: nomPersonne(atelier.formateur) });
  }

  /** Changer de langue retire, dans la même mise à jour, le niveau et le formateur qui ne lui correspondent plus. */
  function changerLangue(codeLangue: string) {
    if (mutation.isError) mutation.reset();
    const nouvelle = langues.data?.find((l) => l.code === codeLangue);
    const enseignants = formateursDeLangue(formateurs.data ?? [], codeLangue);
    form.setFields({
      codeLangue,
      ...(!nouvelle?.niveaux.some((n) => n.code === values.codeNiveau) && { codeNiveau: "" }),
      ...(!enseignants.some((f) => String(f.idUser) === values.idFormateur) && { idFormateur: "" }),
    });
  }

  return (
    <SidePanel
      title={atelier ? "Modifier l'atelier" : "Créer un atelier"}
      icon={CalendarDays}
      onClose={onClose}
      locked={mutation.isPending}
    >
      <form onSubmit={handleSubmit} noValidate>
        {mutation.isError && <Alert className="mt-4">{getErrorMessage(mutation.error)}</Alert>}
        {(langues.isError || formateurs.isError) && (
          <Alert className="mt-4">{getErrorMessage(langues.error ?? formateurs.error)}</Alert>
        )}
        {atelier && verrouille && (
          <Note>
            {pluriel(atelier.inscrits, "apprenant")} inscrit{atelier.inscrits > 1 ? "s" : ""} : seuls l&apos;intitulé, la
            description, la salle et la capacité (sans descendre sous ce nombre) sont modifiables.
          </Note>
        )}

        <FormField id="atelier-titre" label="Intitulé *" error={errors.titre}>
          {(field) => (
            <Input {...field} maxLength={TITRE_MAX} value={values.titre} onChange={(e) => setField("titre", e.target.value)} />
          )}
        </FormField>

        <FormField id="atelier-description" label="Description *" error={errors.description}>
          {({ invalid, ...field }) => (
            <textarea
              {...field}
              aria-invalid={invalid}
              rows={3}
              maxLength={DESCRIPTION_MAX}
              placeholder="Objectif et déroulé de l'atelier"
              className={`input resize-y ${invalid ? "input-error" : ""}`}
              value={values.description}
              onChange={(e) => setField("description", e.target.value)}
            />
          )}
        </FormField>

        <div className="grid gap-x-3 sm:grid-cols-2">
          <FormField id="atelier-langue" label="Langue *" error={errors.codeLangue}>
            {(field) => (
              <Select
                {...field}
                disabled={verrouille || !langues.data}
                placeholder="Choisir"
                options={(langues.data ?? []).map((l) => ({ value: l.code, label: l.libelle }))}
                value={values.codeLangue}
                onChange={(e) => changerLangue(e.target.value)}
              />
            )}
          </FormField>
          <FormField id="atelier-niveau" label="Niveau requis *" error={errors.codeNiveau}>
            {(field) => (
              <Select
                {...field}
                disabled={verrouille || !langue}
                placeholder={langue ? "Choisir" : "Langue d'abord"}
                options={niveauOptions}
                value={values.codeNiveau}
                onChange={(e) => setField("codeNiveau", e.target.value)}
              />
            )}
          </FormField>
        </div>

        <FormField
          id="atelier-date"
          label="Date et heure de début *"
          error={errors.dateHeure}
          hint="Heure d'Antananarivo."
        >
          {({ invalid, ...field }) => (
            <input
              {...field}
              type="datetime-local"
              aria-invalid={invalid}
              disabled={verrouille}
              className={`input disabled:opacity-60 ${invalid ? "input-error" : ""}`}
              value={values.dateHeure}
              onChange={(e) => setField("dateHeure", e.target.value)}
            />
          )}
        </FormField>

        <div className="grid gap-x-3 sm:grid-cols-2">
          <FormField id="atelier-duree" label="Durée (minutes) *" error={errors.duree}>
            {(field) => (
              <Input
                {...field}
                type="number"
                inputMode="numeric"
                min={DUREE_MIN}
                max={DUREE_MAX}
                step={15}
                disabled={verrouille}
                value={values.duree}
                onChange={(e) => setField("duree", e.target.value)}
              />
            )}
          </FormField>
          <FormField id="atelier-capacite" label="Capacité maximale *" error={errors.capaciteMax}>
            {(field) => (
              <Select
                {...field}
                options={CAPACITE_OPTIONS}
                value={values.capaciteMax}
                onChange={(e) => setField("capaciteMax", e.target.value)}
              />
            )}
          </FormField>
        </div>

        <FormField id="atelier-salle" label="Salle *" error={errors.salle}>
          {(field) => (
            <Input
              {...field}
              maxLength={SALLE_MAX}
              placeholder="Ex. : S001"
              value={values.salle}
              onChange={(e) => setField("salle", e.target.value)}
            />
          )}
        </FormField>

        <FormField
          id="atelier-formateur"
          label="Formateur *"
          error={errors.idFormateur}
          hint={values.codeLangue && !verrouille ? "Formateurs actifs qui enseignent cette langue." : undefined}
        >
          {(field) => (
            <Select
              {...field}
              disabled={verrouille || !formateurs.data}
              placeholder={formateurOptions.length ? "Choisir" : "Aucun formateur pour cette langue"}
              options={formateurOptions}
              value={values.idFormateur}
              onChange={(e) => setField("idFormateur", e.target.value)}
            />
          )}
        </FormField>

        {atelier && (
          <p className="mt-4 text-content">
            <span className="font-medium">Statut :</span> {STATUT_ATELIER_LABELS[atelier.statut]}
          </p>
        )}
        <Note>Le statut passe automatiquement à « Complet » quand la capacité est atteinte, puis redevient « Ouvert » si une place se libère.</Note>

        <div className="mt-6 grid grid-cols-2 gap-3">
          <Button type="button" variant="secondary" onClick={onClose} disabled={mutation.isPending}>
            Annuler
          </Button>
          <Button type="submit" loading={mutation.isPending}>
            {!mutation.isPending && <Save size={18} aria-hidden />}
            Enregistrer
          </Button>
        </div>
      </form>
    </SidePanel>
  );
}

/** Information neutre (sans couleur d'alerte). */
function Note({ children }: { children: React.ReactNode }) {
  return (
    <p className="mt-4 flex items-start gap-2 rounded-btn border border-border bg-background px-3.5 py-3 text-small text-content-secondary">
      <Info size={16} className="mt-0.5 shrink-0" aria-hidden />
      <span>{children}</span>
    </p>
  );
}
