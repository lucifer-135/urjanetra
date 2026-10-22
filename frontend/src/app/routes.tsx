import type { ReactElement } from "react";
import type { RouteObject } from "react-router";
import { ApprovalsPage } from "../pages/ApprovalsPage";
import { OverviewPage } from "../pages/OverviewPage";
import { AppShell, SCREENS } from "./AppShell";

// Each screen's page replaces its placeholder in Tasks 22-27.
const PAGES: Record<string, ReactElement> = {
  "/approvals": <ApprovalsPage />,
};

export const appRoutes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: [
      ...SCREENS.map((screen) =>
        screen.path === "/"
          ? { index: true, element: <OverviewPage /> }
          : {
              path: screen.path.slice(1),
              element: PAGES[screen.path] ?? <ScreenPlaceholder title={screen.label} />,
            },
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
