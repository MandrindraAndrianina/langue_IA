import { CircleDot, Globe, Plus } from "lucide-react";
import FilterSelect from "@/components/ui/FilterSelect";
import { useLanguesChoix } from "@/hooks/useLangues";
import { STATUT_ATELIER_LABELS, STATUTS_ATELIER } from "@/lib/atelier";
import type { AteliersFiltres } from "@/types/atelier";

const STATUT_OPTIONS = STATUTS_ATELIER.map((statut) => ({ value: statut, label: STATUT_ATELIER_LABELS[statut] }));

interface AteliersFiltersProps {
  filtres: AteliersFiltres;
  onChange: (changes: Partial<AteliersFiltres>) => void;
  onCreer: () => void;
}

/** Filtres par statut et par langue, et bouton de création (le backend ne propose pas de recherche texte). */
export default function AteliersFilters({ filtres, onChange, onCreer }: AteliersFiltersProps) {
  const langues = useLanguesChoix();
  const langueOptions = (langues.data ?? []).map((l) => ({ value: l.code, label: l.libelle }));

  return (
    <div className="card flex flex-col gap-3 p-4 sm:p-5 md:flex-row md:flex-wrap md:items-center">
      <div role="search" className="flex flex-col gap-3 md:flex-1 md:flex-row md:items-center">
        <FilterSelect
          icon={CircleDot}
          prefix="Statut :"
          label="Filtrer par statut"
          allLabel="Tous"
          value={filtres.statut}
          options={STATUT_OPTIONS}
          onChange={(statut) => onChange({ statut })}
        />
        <FilterSelect
          icon={Globe}
          prefix="Langue :"
          label="Filtrer par langue"
          allLabel="Toutes"
          value={filtres.codeLangue}
          options={langueOptions}
          onChange={(codeLangue) => onChange({ codeLangue })}
        />
      </div>
      <button type="button" onClick={onCreer} className="btn-primary whitespace-nowrap">
        <Plus size={18} aria-hidden />
        Créer un atelier
      </button>
    </div>
  );
}
