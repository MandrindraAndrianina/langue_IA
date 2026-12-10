import type { Metadata } from "next";
import MesAteliersView from "@/components/apprenant/ateliers/MesAteliersView";

export const metadata: Metadata = { title: "Mes ateliers – Digithèque" };

export default function MesAteliersPage() {
  return <MesAteliersView />;
}
