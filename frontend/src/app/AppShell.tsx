import * as Tooltip from "@radix-ui/react-tooltip";
import {
  CalendarClock,
  ClipboardCheck,
  Cog,
  Ellipsis,
  Flame,
  LayoutDashboard,
  MessageSquare,
  PiggyBank,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router";
import { usePlant, useSim } from "../api/queries";
import { DemoDock } from "../components/DemoDock";
import { RoleSwitcher } from "../components/RoleSwitcher";
import { SimulatedNotice } from "../components/SimulatedNotice";
import { TariffRibbon } from "../components/TariffRibbon";
import { tariffSegments } from "../lib/dayStrip";
import { formatSimClock, formatSimDay, formatSimTime, plantMidnight } from "../lib/format";

type Screen = { path: string; label: string; icon: LucideIcon };

export const SCREENS: readonly Screen[] = [
  { path: "/", label: "Overview", icon: LayoutDashboard },
  { path: "/energy", label: "Energy", icon: Zap },
  { path: "/furnace", label: "Furnace", icon: Flame },
  { path: "/approvals", label: "Approvals", icon: ClipboardCheck },
  { path: "/melting-plan", label: "Melting plan", icon: CalendarClock },
  { path: "/machines", label: "Machines", icon: Cog },
  { path: "/savings", label: "Savings", icon: PiggyBank },
  { path: "/alerts", label: "Alerts", icon: MessageSquare },
];

// On phones the tab bar holds the owner's and operator's screens; the rest sit under "More".
const PHONE_TABS = new Set(["/", "/approvals", "/savings", "/alerts"]);

export function AppShell() {
  return (
    <Tooltip.Provider delayDuration={300}>
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-paper focus:p-2 print:hidden"
      >
        Skip to content
      </a>
      <div className="flex min-h-screen">
        <ScreenRail />
        <div className="flex min-w-0 flex-1 flex-col">
          <TopBar />
          <SimulatedNotice />
          <main
            id="content"
            className="mx-auto w-full max-w-[1360px] flex-1 px-4 pt-6 pb-36 md:px-8 md:pb-24 print:max-w-none print:p-0"
          >
            <Outlet />
          </main>
        </div>
      </div>
      <PhoneTabBar />
      {/* Printed reports leave out the navigation and the demo controls (DECISIONS.md D26). */}
      <div className="print:hidden">
        <DemoDock />
      </div>
    </Tooltip.Provider>
  );
}

function ScreenRail() {
  return (
    <nav
      aria-label="Screens"
      className="sticky top-0 hidden h-screen w-[72px] shrink-0 flex-col bg-forest text-paper md:flex xl:w-[232px] print:hidden"
    >
      <p className="flex h-16 items-center justify-center font-display text-base font-semibold xl:justify-start xl:px-6 xl:text-[21px]">
        UrjaNetra
      </p>
      <ul className="flex flex-col gap-1 px-2 xl:px-3">
        {SCREENS.map((screen) => (
          <li key={screen.path}>
            <Tooltip.Root>
              <Tooltip.Trigger asChild>
                {/* A plain className: the tooltip trigger merges classes as strings, so
                    NavLink's function form would be lost. NavLink marks the open screen with
                    aria-current, which the styles key on. */}
                <NavLink
                  to={screen.path}
                  end={screen.path === "/"}
                  className="flex h-11 items-center justify-center gap-3 rounded-control px-3 text-base text-paper/85 hover:bg-paper/10 focus-visible:outline-molten aria-[current=page]:bg-paper/15 aria-[current=page]:font-semibold aria-[current=page]:text-paper xl:justify-start"
                >
                  <screen.icon aria-hidden size={20} />
                  <span className="sr-only xl:not-sr-only">{screen.label}</span>
                </NavLink>
              </Tooltip.Trigger>
              <Tooltip.Portal>
                <Tooltip.Content
                  side="right"
                  sideOffset={8}
                  className="rounded-control bg-forest px-2 py-1 text-sm text-paper shadow-md xl:hidden data-[state=closed]:animate-overlay-out data-[state=delayed-open]:animate-pop-in data-[state=instant-open]:animate-pop-in"
                >
                  {screen.label}
                </Tooltip.Content>
              </Tooltip.Portal>
            </Tooltip.Root>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function TopBar() {
  const sim = useSim();
  const plant = usePlant();
  const now = sim.data;

  return (
    <header className="flex min-h-16 flex-wrap items-center gap-x-4 gap-y-2 border-b border-rule px-4 py-2 md:flex-nowrap md:px-8 print:hidden">
      <div className="min-w-0 flex-1">
        <p className="truncate font-display text-base font-semibold">
          {plant.data?.name ?? <span className="inline-block h-4 w-36 rounded-chip bg-rule" />}
        </p>
        <p className="truncate text-sm text-lichen">
          {now === undefined ? (
            <span className="inline-block h-3 w-56 rounded-chip bg-rule" />
          ) : (
            <>
              {/* Phones get the short form, so the time is never cut off. */}
              <span className="sm:hidden">
                {formatSimDay(now.day, now.total_days)}, {formatSimTime(now.date, now.now_ts)}
              </span>
              <span className="hidden sm:inline">
                {formatSimClock(now.day, now.total_days, now.date, now.now_ts)}
              </span>
            </>
          )}
        </p>
      </div>
      {now !== undefined && plant.data !== undefined && (
        // On phones the ribbon takes its own row under the plant name.
        <div className="order-last basis-full md:order-none md:basis-auto print:hidden">
          <TariffRibbon
            segments={tariffSegments(plant.data.tariff_segments)}
            nowMin={(now.now_ts - plantMidnight(now.date)) / 60}
          />
        </div>
      )}
      <div className="print:hidden">
        <RoleSwitcher />
      </div>
    </header>
  );
}

function PhoneTabBar() {
  const [moreOpen, setMoreOpen] = useState(false);
  const tabs = SCREENS.filter((screen) => PHONE_TABS.has(screen.path));
  const more = SCREENS.filter((screen) => !PHONE_TABS.has(screen.path));

  return (
    <nav
      aria-label="Screens on a phone"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-rule bg-paper md:hidden print:hidden"
    >
      {moreOpen && (
        <ul id="more-screens" className="border-b border-rule px-2 py-2">
          {more.map((screen) => (
            <li key={screen.path}>
              <NavLink
                to={screen.path}
                onClick={() => setMoreOpen(false)}
                className="flex h-11 items-center gap-3 rounded-control px-3 hover:bg-mist"
              >
                <screen.icon aria-hidden size={20} />
                {screen.label}
              </NavLink>
            </li>
          ))}
        </ul>
      )}
      <ul className="grid grid-cols-5">
        {tabs.map((screen) => (
          <li key={screen.path}>
            <NavLink
              to={screen.path}
              end={screen.path === "/"}
              onClick={() => setMoreOpen(false)}
              className={({ isActive }) =>
                `flex h-14 flex-col items-center justify-center gap-0.5 text-xs ${
                  isActive ? "font-semibold text-field" : "text-lichen hover:text-forest"
                }`
              }
            >
              <screen.icon aria-hidden size={20} />
              {screen.label}
            </NavLink>
          </li>
        ))}
        <li>
          <button
            type="button"
            aria-expanded={moreOpen}
            aria-controls="more-screens"
            onClick={() => setMoreOpen((open) => !open)}
            className="flex h-14 w-full flex-col items-center justify-center gap-0.5 text-xs text-lichen hover:text-forest"
          >
            <Ellipsis aria-hidden size={20} />
            More
          </button>
        </li>
      </ul>
    </nav>
  );
}
