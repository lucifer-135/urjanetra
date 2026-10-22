import { AboutDialog } from "./AboutDialog";

/** The notice under the top bar on every screen. It has no close button on purpose. */
export function SimulatedNotice() {
  return (
    <p role="note" className="border-b border-rule px-4 py-2 text-sm text-lichen md:px-8">
      <span className="font-medium text-forest">Simulated data.</span> Every number on this page
      comes from the plant simulator, not from a real factory. <AboutDialog />
    </p>
  );
}
