import * as Tooltip from "@radix-ui/react-tooltip";
import { Outlet } from "react-router";
import { usePlant, useSim } from "../api/queries";
import { DemoDock } from "../components/DemoDock";
import { JumpTo } from "../components/JumpTo";
import { LiveStatus } from "../components/LiveStatus";
import { RoleSwitcher } from "../components/RoleSwitcher";
import { SimulatedNotice } from "../components/SimulatedNotice";
import { TariffRibbon } from "../components/TariffRibbon";
import { tariffSegments } from "../lib/dayStrip";
import { formatSimClock, formatSimTime, plantMidnight } from "../lib/format";
import { PageGuide, PhoneTabBar, ScreenRail } from "./Navigation";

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
            <PageGuide />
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

function TopBar() {
  const sim = useSim();
  const plant = usePlant();
  const now = sim.data;
  const liveState = sim.isError ? "offline" : now?.mode === "live" ? "live" : "story";

  return (
    // One row needs about 840 px, and the screen rail can take 248 px of a tablet's width, so
    // the header wraps until xl, where the row fits beside the expanded rail.
    <header className="flex min-h-16 flex-wrap items-center gap-x-4 gap-y-2 border-b border-rule px-4 py-2 md:px-8 xl:flex-nowrap print:hidden">
      <div className="min-w-40 flex-1">
        <p className="truncate font-display text-base font-semibold">
          {plant.data?.name ?? <span className="inline-block h-4 w-36 rounded-chip shimmer" />}
        </p>
        <p className="truncate text-sm text-lichen">
          {now === undefined ? (
            <span className="inline-block h-3 w-56 rounded-chip shimmer" />
          ) : (
            <>
              {/* Phones get the short form, so the time is never cut off. */}
              <span className="sm:hidden">
                Day {now.day}, {formatSimTime(now.date, now.now_ts)}
              </span>
              <span className="hidden sm:inline">
                {formatSimClock(now.day, now.total_days, now.date, now.now_ts)}
              </span>
              {/* On phones the live status sits on this line, beside the time. */}
              <LiveStatus state={liveState} className="ml-2 inline-flex align-middle md:hidden" />
            </>
          )}
        </p>
      </div>
      {now !== undefined && plant.data !== undefined && (
        // Below xl the ribbon takes its own row under the plant name.
        <div className="order-last basis-full xl:order-none xl:basis-auto print:hidden">
          <TariffRibbon
            segments={tariffSegments(plant.data.tariff_segments)}
            nowMin={(now.now_ts - plantMidnight(now.date)) / 60}
          />
        </div>
      )}
      <LiveStatus state={liveState} className="hidden md:inline-flex" />
      <JumpTo />
      <div className="print:hidden">
        <RoleSwitcher />
      </div>
    </header>
  );
}
