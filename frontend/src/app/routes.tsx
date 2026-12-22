import { lazy, Suspense, type ReactElement } from "react";
import { Link, type RouteObject } from "react-router";
import { AlertsPage } from "../pages/AlertsPage";
import { ApprovalsPage } from "../pages/ApprovalsPage";
import { MeltingPlanPage } from "../pages/MeltingPlanPage";
import { UpgradesPage } from "../pages/UpgradesPage";
import { HomePage } from "../pages/HomePage";
import { OverviewPage } from "../pages/OverviewPage";
import { AppShell } from "./AppShell";
import { SCREENS } from "./screens";
import { PanelSkeleton } from "../components/Skeleton";

// Each screen's page replaces its placeholder in Tasks 22-27.
// The chart pages load on first visit, so ECharts is not in the first download.
const EnergyPage = lazy(() =>
  import("../pages/EnergyPage").then((module) => ({ default: module.EnergyPage })),
);
const FurnacePage = lazy(() =>
  import("../pages/FurnacePage").then((module) => ({ default: module.FurnacePage })),
);
const MachinesPage = lazy(() =>
  import("../pages/MachinesPage").then((module) => ({ default: module.MachinesPage })),
);
const SavingsPage = lazy(() =>
  import("../pages/SavingsPage").then((module) => ({ default: module.SavingsPage })),
);
const SavingsReportPage = lazy(() =>
  import("../pages/SavingsReportPage").then((module) => ({ default: module.SavingsReportPage })),
);
const CarbonReportPage = lazy(() =>
  import("../pages/CarbonReportPage").then((module) => ({ default: module.CarbonReportPage })),
);
const AdeetieReportPage = lazy(() =>
  import("../pages/AdeetieReportPage").then((module) => ({ default: module.AdeetieReportPage })),
);

const PAGES: Record<string, ReactElement> = {
  "/energy": (
    <Suspense fallback={<PageLoading />}>
      <EnergyPage />
    </Suspense>
  ),
  "/furnace": (
    <Suspense fallback={<PageLoading />}>
      <FurnacePage />
    </Suspense>
  ),
  "/approvals": <ApprovalsPage />,
  "/melting-plan": <MeltingPlanPage />,
  "/upgrades": <UpgradesPage />,
  "/machines": (
    <Suspense fallback={<PageLoading />}>
      <MachinesPage />
    </Suspense>
  ),
  "/savings": (
    <Suspense fallback={<PageLoading />}>
      <SavingsPage />
    </Suspense>
  ),
  "/alerts": <AlertsPage />,
  "/overview": <OverviewPage />,
};

export const appRoutes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: [
      // Home is the front door; Overview moved to /overview on 29 Oct 2026 (DESIGN.md 8.0).
      { index: true, element: <HomePage /> },
      ...SCREENS.map((screen) => ({
        path: screen.path.slice(1),
        element: PAGES[screen.path] ?? <ScreenPlaceholder title={screen.label} />,
      })),
      // The printable reports are reached from the Savings screen, not the navigation.
      {
        path: "reports/savings",
        element: (
          <Suspense fallback={<PageLoading />}>
            <SavingsReportPage />
          </Suspense>
        ),
      },
      {
        path: "reports/carbon",
        element: (
          <Suspense fallback={<PageLoading />}>
            <CarbonReportPage />
          </Suspense>
        ),
      },
      {
        path: "reports/adeetie",
        element: (
          <Suspense fallback={<PageLoading />}>
            <AdeetieReportPage />
          </Suspense>
        ),
      },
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

function PageLoading() {
  return <PanelSkeleton label="Loading" />;
}

function NotFound() {
  return (
    <section>
      <h1 className="font-display text-[24px] leading-8 font-semibold">Page not found</h1>
      <p className="mt-2 max-w-[72ch] text-lichen">
        There is no page at this address. It may have moved, or the link may have a mistake in it.
      </p>
      <Link
        to="/"
        className="mt-4 inline-flex min-h-11 items-center rounded-control bg-field px-4 font-medium text-paper hover:bg-forest"
      >
        Go to Home
      </Link>
    </section>
  );
}
