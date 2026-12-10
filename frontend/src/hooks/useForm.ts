"use client";
import { useState, type FormEvent } from "react";
import type { FieldErrors, Validator } from "@/types/form";

interface UseFormOptions<T> {
  initialValues: T;
  validate: Validator<T>;
  onSubmit: (values: T) => void;
  /** Pendant une soumission en cours, les envois suivants sont ignorés (un clic = une requête). */
  submitting?: boolean;
}

/** Place le focus (et donc fait défiler la page) sur le premier champ marqué aria-invalid. */
function focusFirstInvalidField(form: HTMLFormElement) {
  // Attend l'affichage des erreurs, qui pose les attributs aria-invalid
  requestAnimationFrame(() => {
    const invalid = form.querySelector<HTMLElement>('[aria-invalid="true"]');
    // Pour un groupe (fieldset), on cible son premier contrôle interactif
    const target = invalid?.matches("fieldset") ? invalid.querySelector<HTMLElement>("input, button") : invalid;
    target?.focus();
  });
}

/**
 * État de formulaire minimal : valeurs, erreurs et soumission.
 * Les erreurs n'apparaissent qu'après une première tentative d'envoi, puis sont recalculées à chaque frappe.
 * En cas d'erreur au moment de l'envoi, le premier champ invalide reçoit le focus.
 */
export function useForm<T extends object>({ initialValues, validate, onSubmit, submitting = false }: UseFormOptions<T>) {
  const [values, setValues] = useState<T>(initialValues);
  const [errors, setErrors] = useState<FieldErrors<T>>({});
  const [submitted, setSubmitted] = useState(false);

  /** Change plusieurs champs d'un coup (des appels successifs à setField dans un même événement s'écraseraient). */
  function setFields(changes: Partial<T>) {
    const next = { ...values, ...changes };
    setValues(next);
    if (submitted) setErrors(validate(next));
  }

  function setField<K extends keyof T>(name: K, value: T[K]) {
    setFields({ [name]: value } as unknown as Partial<T>);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    setSubmitted(true);
    const nextErrors = validate(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length === 0) onSubmit(values);
    else focusFirstInvalidField(event.currentTarget);
  }

  /** Revient aux valeurs données (ou initiales) et efface les erreurs. */
  function reset(next: T = initialValues) {
    setValues(next);
    setErrors({});
    setSubmitted(false);
  }

  return { values, errors, setField, setFields, handleSubmit, reset };
}
