import { AboutDialog } from "./AboutDialog";

/** The notice under the top bar on every screen. It has no close button on purpose. */
export function SimulatedNotice() {
  return (
    <aside
      aria-label="Where the numbers come from"
      className="border-b border-rule bg-sun-band/25 px-4 py-1 text-sm text-lichen md:px-8"
    >
      <p role="note">
        <span className="font-medium text-forest">Simulated data.</span>{" "}
        {/* One line on a phone, where "About this demo" carries the rest. */}
        <span className="hidden sm:inline">
          Every number on this page comes from the plant simulator, not from a real factory.{" "}
        </span>
        <AboutDialog />
      </p>
    </aside>
  );
}
