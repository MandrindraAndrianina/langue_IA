import type { Metadata } from "next";
import { Suspense } from "react";
import CatalogueView from "@/components/apprenant/ateliers/CatalogueView";

export const metadata: Metadata = { title: "Réserver un atelier – Digithèque" };

export default function ReserverAtelierPage() {
  // Les filtres sont lus dans l'URL (useSearchParams), ce qui demande une frontière Suspense
  return (
    <Suspense>
      <CatalogueView />
    </Suspense>
  );
}
