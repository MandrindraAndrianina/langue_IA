import type { Metadata } from "next";
import { Suspense } from "react";
import AteliersView from "@/components/admin/ateliers/AteliersView";

export const metadata: Metadata = { title: "Gestion des ateliers – Digithèque" };

export default function AteliersPage() {
  // Les filtres sont lus dans l'URL (useSearchParams), ce qui demande une frontière Suspense
  return (
    <Suspense>
      <AteliersView />
    </Suspense>
  );
}
