import type { RouteObject } from "react-router";
import { TodayStrip } from "../components/TodayStrip";
import { AppShell, SCREENS } from "./AppShell";

// Each screen's page replaces its placeholder in Tasks 22-27.
export const appRoutes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: [
      ...SCREENS.map((screen) =>
        screen.path === "/"
          ? { index: true, element: <OverviewPlaceholder /> }
          : { path: screen.path.slice(1), element: <ScreenPlaceholder title={screen.label} /> },
      ),
      { path: "*", element: <NotFound /> },
    ],
  },
];

function ScreenPlaceholder({ title }: { title: string }) {
  return (
    <section>
      <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
        {title}
      </h1>
      <p className="mt-2 max-w-[72ch] text-lichen">This screen is not built yet.</p>
    </section>
  );
}

// Task 22 builds the Overview around this day strip.
function OverviewPlaceholder() {
  return (
    <>
      <ScreenPlaceholder title="Overview" />
      <section className="mt-8">
        <h2 className="mb-3 font-display text-[21px] leading-7 font-semibold">
          Today: tariff hours and furnace heats
        </h2>
        <TodayStrip />
      </section>
    </>
  );
}

function NotFound() {
  return (
    <section>
      <h1 className="font-display text-[24px] leading-8 font-semibold">Page not found</h1>
      <p className="mt-2 max-w-[72ch] text-lichen">
        There is no page at this address. Use the navigation to open a screen.
      </p>
    </section>
  );
}
