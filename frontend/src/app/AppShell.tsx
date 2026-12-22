import * as Tooltip from "@radix-ui/react-tooltip";
import { SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { Outlet, ScrollRestoration } from "react-router";
import { usePlant, useSim } from "../api/queries";
import { DemoDock } from "../components/DemoDock";
import { JumpTo } from "../components/JumpTo";
import { LiveStatus } from "../components/LiveStatus";
import { RoleSwitcher } from "../components/RoleSwitcher";
import { SimulatedNotice } from "../components/SimulatedNotice";
import { TariffRibbon } from "../components/TariffRibbon";
import { tariffSegments } from "../lib/dayStrip";
import { formatSimClock, formatSimTime, plantMidnight } from "../lib/format";
import { PageGuide, PhoneTabBar, ScreenRail, usePageTitle } from "./Navigation";

export function AppShell() {
  // On phones the demo controls are a sheet, opened from the clock in the top bar.
  const [demoOpen, setDemoOpen] = useState(false);
  usePageTitle();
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
          <TopBar onOpenDemo={() => setDemoOpen(true)} />
          <SimulatedNotice />
          <main
            id="content"
            className="mx-auto w-full max-w-[1360px] flex-1 px-4 pt-4 pb-24 md:px-8 md:pt-5 print:max-w-none print:p-0"
          >
            <PageGuide />
            <Outlet />
          </main>
        </div>
      </div>
      <PhoneTabBar />
      {/* Printed reports leave out the navigation and the demo controls (DECISIONS.md D26). */}
      <div className="print:hidden">
        <DemoDock sheetOpen={demoOpen} onSheetOpenChange={setDemoOpen} />
      </div>
      <ScrollRestoration />
    </Tooltip.Provider>
  );
}

/**
 * The plant, its clock, the tariff now, search and the role. It stays at the top while a page
 * scrolls, because every number below depends on the time and the role shown here.
 */
function TopBar({ onOpenDemo }: { onOpenDemo: () => void }) {
  const sim = useSim();
  const plant = usePlant();
  const now = sim.data;
  const liveState = sim.isError ? "offline" : now?.mode === "live" ? "live" : "story";
  const segments = plant.data === undefined ? [] : tariffSegments(plant.data.tariff_segments);
  const nowMin = now === undefined ? 0 : (now.now_ts - plantMidnight(now.date)) / 60;

  return (
    // The row needs about 900 px of its own width, whatever the menu beside it takes; with less,
    // the tariff ribbon moves to a row below.
    <header className="@container sticky top-0 z-30 border-b border-rule bg-paper print:hidden">
      <div className="flex min-h-14 flex-wrap items-center gap-x-4 px-4 pt-1.5 md:gap-y-2 md:px-8 md:pb-1.5 @[900px]:flex-nowrap">
        <div className="relative min-w-0 flex-1">
          <p className="truncate font-display text-base leading-5 font-semibold">
            {plant.data?.name ?? <span className="inline-block h-4 w-36 rounded-chip shimmer" />}
          </p>
          <p className="flex items-center gap-1.5 text-sm text-lichen">
            {now === undefined ? (
              <span className="inline-block h-3 w-44 rounded-chip shimmer" />
            ) : (
              <>
                {/* Phones get the short form, so the time is never cut off. */}
                <span className="truncate sm:hidden">
                  Day {now.day}, {formatSimTime(now.date, now.now_ts)}
                </span>
                <span className="hidden truncate sm:inline">
                  {formatSimClock(now.day, now.total_days, now.date, now.now_ts)}
                </span>
                <SlidersHorizontal aria-hidden size={14} className="shrink-0 md:hidden" />
              </>
            )}
          </p>
          {now !== undefined && (
            <button
              type="button"
              onClick={onOpenDemo}
              aria-label={`Day ${now.day}, ${formatSimTime(now.date, now.now_ts)}. Open the demo controls`}
              className="absolute -inset-x-2 -inset-y-1 rounded-control active:bg-forest/5 md:hidden"
            />
          )}
        </div>
        {now !== undefined && plant.data !== undefined && (
          <div className="order-last basis-full @[900px]:order-none @[900px]:basis-auto">
            <TariffRibbon segments={segments} nowMin={nowMin} />
          </div>
        )}
        <LiveStatus state={liveState} className="hidden sm:inline-flex" />
        {/* On phones only trouble is worth the room. */}
        {liveState === "offline" && (
          <LiveStatus state={liveState} className="sm:hidden inline-flex" />
        )}
        <JumpTo />
        <RoleSwitcher />
      </div>
    </header>
  );
}
