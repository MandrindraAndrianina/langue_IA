import type { Metadata } from "next";
import MesAteliersFormateurView from "@/components/formateur/ateliers/MesAteliersFormateurView";

export const metadata: Metadata = { title: "Mes ateliers – Digithèque" };

export default function MesAteliersFormateurPage() {
  return <MesAteliersFormateurView />;
}
