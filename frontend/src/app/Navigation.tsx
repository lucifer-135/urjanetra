import * as Tooltip from "@radix-ui/react-tooltip";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, Ellipsis, Menu, PanelLeftClose } from "lucide-react";
import { useId, useState } from "react";
import { Link, NavLink, useLocation } from "react-router";
import { apiGet } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import { useRole } from "./role";
import { HOME, REPORTS, roleScreens, SCREEN_GROUPS, SCREENS, type Screen } from "./screens";

// The heading of the role's own screens, at the top of the menu.
const FOR_YOU = "For you";

/**
 * How many things wait on Approvals and Alerts, for the menu badges. The queries share their keys
 * with those screens, so opening a screen does not fetch twice.
 */
function useWaitingCounts(): Record<string, number> {
  const sim = useSim().data;
  const { role } = useRole();
  const waiting = useQuery({
    ...clockQuery(sim, "recommendations", "proposed"),
    enabled: sim !== undefined,
    queryFn: () =>
      apiGet("/api/recommendations", { query: { status: "proposed", as_of: sim?.now_ts } }),
  });
  const alerts = useQuery({
    ...clockQuery(sim, "alerts", "log"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/alerts", { query: { as_of: sim?.now_ts } }),
  });
  return {
    // Only the supervisor decides, so for the others the count is not work waiting on them.
    "/approvals": role === "supervisor" ? (waiting.data?.length ?? 0) : 0,
    "/alerts":
      sim === undefined
        ? 0
        : (alerts.data ?? []).filter((alert) => awaitsReply(alert, sim.now_ts)).length,
  };
}

// Older unanswered alerts are history, not work: the badge counts only the last day's.
const REPLY_WINDOW_S = 24 * 60 * 60;

export function awaitsReply(
  alert: { reply_kind: string; reply_code: string | null; sent_ts: number },
  nowTs: number,
): boolean {
  return (
    alert.reply_kind !== "none" &&
    alert.reply_code === null &&
    nowTs - alert.sent_ts <= REPLY_WINDOW_S
  );
}

function badgeWords(path: string, count: number): string {
  return path === "/alerts" ? `${count} waiting for a reply` : `${count} waiting`;
}

function Badge({ count, className = "" }: { count: number; className?: string }) {
  return (
    <span
      aria-hidden
      className={`inline-flex min-w-5 items-center justify-center rounded-full bg-molten px-1.5 text-xs leading-5 font-semibold text-forest ${className}`}
    >
      {count}
    </span>
  );
}

const RAIL_LINK =
  "group flex min-h-11 items-center gap-3 rounded-control px-3 py-1.5 text-base text-paper/85 hover:bg-paper/10 focus-visible:outline-molten aria-[current=page]:bg-paper/15 aria-[current=page]:text-paper";

const RAIL_KEY = "urjanetra.railExpanded";
const WIDE = "(min-width: 1280px)";

function storedRailChoice(): boolean | null {
  try {
    const stored = window.localStorage.getItem(RAIL_KEY);
    return stored === null ? null : stored === "true";
  } catch {
    // Storage can be blocked (private windows); the menu then follows the screen width.
    return null;
  }
}

/**
 * Whether the menu shows names and hints or icons only. The viewer's last choice wins; without
 * one, wide screens (1280 px and up) show the details.
 */
function useRailExpanded(): [boolean, (expanded: boolean) => void] {
  const [expanded, setExpanded] = useState(
    () =>
      storedRailChoice() ??
      (typeof window.matchMedia === "function" && window.matchMedia(WIDE).matches),
  );
  const choose = (next: boolean) => {
    setExpanded(next);
    try {
      window.localStorage.setItem(RAIL_KEY, String(next));
    } catch {
      // Not remembered across visits, but the menu still switches now.
    }
  };
  return [expanded, choose];
}

function RailItem({
  screen,
  count,
  expanded,
}: {
  screen: Omit<Screen, "group">;
  count: number;
  expanded: boolean;
}) {
  const hintId = useId();
  const link = (
    // A plain className: the tooltip trigger merges classes as strings, so NavLink's function
    // form would be lost. NavLink marks the open screen with aria-current.
    <NavLink
      to={screen.path}
      end={screen.path === HOME.path}
      aria-describedby={hintId}
      className={`${RAIL_LINK} ${expanded ? "justify-start" : "justify-center"}`}
    >
      <span className="relative shrink-0">
        <screen.icon aria-hidden size={20} />
        {count > 0 && !expanded && <Badge count={count} className="absolute -top-2 -right-3" />}
      </span>
      <span className={expanded ? "min-w-0 flex-1" : "sr-only"}>
        <span className="flex items-center justify-between gap-2 group-aria-[current=page]:font-semibold">
          {screen.label}
          {count > 0 && expanded && <Badge count={count} />}
        </span>
        <span id={hintId} className="block text-xs leading-4 text-paper/70">
          {screen.hint}
        </span>
        {count > 0 && <span className="sr-only">, {badgeWords(screen.path, count)}</span>}
      </span>
    </NavLink>
  );
  // With icons only, the name and hint appear in a tooltip.
  if (expanded) return <li>{link}</li>;
  return (
    <li>
      <Tooltip.Root>
        <Tooltip.Trigger asChild>{link}</Tooltip.Trigger>
        <Tooltip.Portal>
          <Tooltip.Content
            side="right"
            sideOffset={8}
            className="max-w-60 rounded-control bg-forest px-3 py-2 text-sm text-paper shadow-md data-[state=closed]:animate-overlay-out data-[state=delayed-open]:animate-pop-in data-[state=instant-open]:animate-pop-in"
          >
            <span className="block font-semibold">{screen.label}</span>
            <span className="block text-paper/80">{screen.hint}</span>
          </Tooltip.Content>
        </Tooltip.Portal>
      </Tooltip.Root>
    </li>
  );
}

/**
 * The desktop menu: Home, the viewer's own screens under "For you", then the other screens in
 * their three groups. The button at the top switches between names with hints and icons only.
 * Bottom padding keeps the last item above the demo dock, which is fixed to the bottom of the
 * window.
 */
export function ScreenRail() {
  const counts = useWaitingCounts();
  const [expanded, setExpanded] = useRailExpanded();
  const { role } = useRole();
  const own = roleScreens(role);
  const sections: { heading: string; screens: Screen[] }[] = [
    { heading: FOR_YOU, screens: own },
    ...SCREEN_GROUPS.map((group) => ({
      heading: group,
      screens: SCREENS.filter((screen) => screen.group === group && !own.includes(screen)),
    })),
  ].filter((section) => section.screens.length > 0);
  const pad = expanded ? "px-3" : "px-2";
  return (
    <nav
      aria-label="Screens"
      className={`sticky top-0 hidden h-screen shrink-0 flex-col overflow-y-auto bg-forest pb-20 text-paper transition-[width] md:flex print:hidden ${
        expanded ? "w-[248px]" : "w-[72px]"
      }`}
    >
      <div
        className={`flex h-16 shrink-0 items-center gap-2 ${expanded ? "px-3" : "justify-center"}`}
      >
        <button
          type="button"
          aria-expanded={expanded}
          aria-label={expanded ? "Show icons only" : "Show menu details"}
          onClick={() => setExpanded(!expanded)}
          className="flex size-11 shrink-0 items-center justify-center rounded-control text-paper/85 hover:bg-paper/10 hover:text-paper focus-visible:outline-molten"
        >
          {expanded ? <PanelLeftClose aria-hidden size={22} /> : <Menu aria-hidden size={22} />}
        </button>
        {expanded && (
          <Link
            to="/"
            className="font-display text-[21px] font-semibold focus-visible:outline-molten"
          >
            UrjaNetra
          </Link>
        )}
      </div>
      <ul className={`flex flex-col gap-1 ${pad}`}>
        <RailItem screen={HOME} count={0} expanded={expanded} />
      </ul>
      {sections.map(({ heading, screens }) => (
        <div key={heading} className={`mt-3 ${pad}`}>
          <h2
            className={`mb-1 border-t border-paper/15 pt-3 text-xs font-semibold text-paper/70 ${
              expanded ? "px-3 text-left" : "text-center"
            }`}
          >
            {heading}
          </h2>
          <ul className="flex flex-col gap-1">
            {screens.map((screen) => (
              <RailItem
                key={screen.path}
                screen={screen}
                count={counts[screen.path] ?? 0}
                expanded={expanded}
              />
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

/**
 * The phone menu: Home and the viewer's own screens as tabs, and "More" opening the other
 * screens with their hints. More counts what waits on the screens it holds.
 */
export function PhoneTabBar() {
  const [moreOpen, setMoreOpen] = useState(false);
  const counts = useWaitingCounts();
  const { role } = useRole();
  const own = roleScreens(role);
  const tabs: Omit<Screen, "group">[] = [HOME, ...own];
  const more = SCREENS.filter((screen) => !own.includes(screen));
  const waitingInMore = more.reduce((total, screen) => total + (counts[screen.path] ?? 0), 0);

  return (
    <nav
      aria-label="Screens on a phone"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-rule bg-paper md:hidden print:hidden"
    >
      {moreOpen && (
        <ul
          id="more-screens"
          className="max-h-[60vh] overflow-y-auto border-b border-rule px-2 py-2 motion-safe:animate-sheet-in"
        >
          {more.map((screen) => (
            <li key={screen.path}>
              <NavLink
                to={screen.path}
                onClick={() => setMoreOpen(false)}
                className="flex min-h-11 items-center gap-3 rounded-control px-3 py-2 hover:bg-mist aria-[current=page]:bg-field-tint"
              >
                <screen.icon aria-hidden size={20} className="shrink-0 text-field" />
                <span>
                  <span className="block font-medium">{screen.label}</span>
                  <span className="block text-sm text-lichen">{screen.hint}</span>
                </span>
              </NavLink>
            </li>
          ))}
        </ul>
      )}
      {/* Home, three screens of the role and More. */}
      <ul className="grid grid-cols-5">
        {tabs.map((screen) => {
          const count = counts[screen.path] ?? 0;
          return (
            <li key={screen.path}>
              <NavLink
                to={screen.path}
                end={screen.path === HOME.path}
                onClick={() => setMoreOpen(false)}
                className={({ isActive }) =>
                  `relative flex h-14 flex-col items-center justify-center gap-0.5 text-xs ${
                    isActive ? "font-semibold text-field" : "text-lichen hover:text-forest"
                  }`
                }
              >
                <span className="relative">
                  <screen.icon aria-hidden size={20} />
                  {count > 0 && <Badge count={count} className="absolute -top-2 -right-3" />}
                </span>
                {screen.label}
                {count > 0 && <span className="sr-only">, {badgeWords(screen.path, count)}</span>}
              </NavLink>
            </li>
          );
        })}
        <li>
          <button
            type="button"
            aria-expanded={moreOpen}
            aria-controls="more-screens"
            onClick={() => setMoreOpen((open) => !open)}
            className="flex h-14 w-full flex-col items-center justify-center gap-0.5 text-xs text-lichen hover:text-forest"
          >
            <span className="relative">
              <Ellipsis aria-hidden size={20} />
              {waitingInMore > 0 && (
                <Badge count={waitingInMore} className="absolute -top-2 -right-3" />
              )}
            </span>
            More
            {waitingInMore > 0 && <span className="sr-only">, {waitingInMore} waiting</span>}
          </button>
        </li>
      </ul>
    </nav>
  );
}

type Crumb = { label: string; path: string };

/** Where a page sits, from Home, and its one-line hint. Unknown paths have no trail. */
export function pageGuide(pathname: string): { crumbs: Crumb[]; hint: string } | null {
  const home = { label: HOME.label, path: HOME.path };
  const screen = SCREENS.find((candidate) => candidate.path === pathname);
  if (screen !== undefined) {
    return { crumbs: [home, { label: screen.label, path: screen.path }], hint: screen.hint };
  }
  const report = REPORTS.find((candidate) => candidate.path === pathname);
  const parent = SCREENS.find((candidate) => candidate.path === report?.parent);
  if (report !== undefined && parent !== undefined) {
    return {
      crumbs: [
        home,
        { label: parent.label, path: parent.path },
        { label: report.label, path: report.path },
      ],
      hint: report.hint,
    };
  }
  return null;
}

/** The breadcrumb trail and the "what is this screen" line above every page but Home. */
export function PageGuide() {
  const { pathname } = useLocation();
  const guide = pageGuide(pathname);
  if (guide === null) return null;
  const last = guide.crumbs.length - 1;
  return (
    <div className="mb-4 print:hidden">
      <nav aria-label="Breadcrumb">
        <ol className="flex flex-wrap items-center gap-1 text-sm text-lichen">
          {guide.crumbs.map((crumb, index) => (
            <li key={crumb.path} className="flex items-center gap-1">
              {index === last ? (
                <span aria-current="page" className="font-medium text-forest">
                  {crumb.label}
                </span>
              ) : (
                <>
                  <Link
                    to={crumb.path}
                    className="underline-offset-2 hover:text-forest hover:underline"
                  >
                    {crumb.label}
                  </Link>
                  <ChevronRight aria-hidden size={14} />
                </>
              )}
            </li>
          ))}
        </ol>
      </nav>
      <p className="mt-1 text-sm text-lichen">{guide.hint}</p>
    </div>
  );
}
