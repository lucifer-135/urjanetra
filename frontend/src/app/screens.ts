import {
  CalendarClock,
  ClipboardCheck,
  Cog,
  Flame,
  House,
  LayoutDashboard,
  MessageSquare,
  PiggyBank,
  Wrench,
  Zap,
  type LucideIcon,
} from "lucide-react";
import type { Role } from "./role";

/** The menu groups, so a first-time visitor sees what each screen is for (DESIGN.md section 6). */
export type ScreenGroup = "See" | "Decide" | "Results";

export type Screen = {
  path: string;
  label: string;
  icon: LucideIcon;
  group: ScreenGroup;
  /** One line on what the screen is for: under the menu item and under the page title. */
  hint: string;
};

export const HOME: Omit<Screen, "group"> = {
  path: "/",
  label: "Home",
  icon: House,
  hint: "What UrjaNetra does and where to start.",
};

export const SCREEN_GROUPS: readonly ScreenGroup[] = ["See", "Decide", "Results"];

export const SCREENS: readonly Screen[] = [
  {
    path: "/overview",
    label: "Overview",
    icon: LayoutDashboard,
    group: "See",
    hint: "This week's energy, savings and decisions at a glance.",
  },
  {
    path: "/energy",
    label: "Energy",
    icon: Zap,
    group: "See",
    hint: "Where the plant's power goes, machine by machine.",
  },
  {
    path: "/furnace",
    label: "Furnace",
    icon: Flame,
    group: "See",
    hint: "How long each heat held metal, and the energy it used.",
  },
  {
    path: "/machines",
    label: "Machines",
    icon: Cog,
    group: "See",
    hint: "Motor health and early warnings before a breakdown.",
  },
  {
    path: "/approvals",
    label: "Approvals",
    icon: ClipboardCheck,
    group: "Decide",
    hint: "Recommended changes waiting for a decision.",
  },
  {
    path: "/melting-plan",
    label: "Melting plan",
    icon: CalendarClock,
    group: "Decide",
    hint: "The next day's heats moved into cheaper hours.",
  },
  {
    path: "/upgrades",
    label: "Upgrades",
    icon: Wrench,
    group: "Decide",
    hint: "Equipment upgrades and rooftop solar, priced from this plant's meters.",
  },
  {
    path: "/savings",
    label: "Savings",
    icon: PiggyBank,
    group: "Results",
    hint: "Savings checked against the adjusted baseline before they count.",
  },
  {
    path: "/alerts",
    label: "Alerts",
    icon: MessageSquare,
    group: "Results",
    hint: "The WhatsApp messages each person receives, and their replies.",
  },
];

/**
 * The screens each person uses most, in order: first in the menu under "For you", and the phone
 * tabs after Home. The others stay one tap away, under their groups or under More.
 */
export const ROLE_SCREENS: Record<Role, readonly string[]> = {
  owner: ["/overview", "/savings", "/upgrades"],
  supervisor: ["/approvals", "/melting-plan", "/energy"],
  operator: ["/alerts", "/furnace", "/machines"],
};

/** A role's own screens, in the order of `ROLE_SCREENS`. */
export function roleScreens(role: Role): Screen[] {
  return ROLE_SCREENS[role].flatMap((path) => SCREENS.filter((screen) => screen.path === path));
}

/** The printable reports: reached from Savings, and listed in search and breadcrumbs. */
export const REPORTS = [
  {
    path: "/reports/savings",
    label: "Verified savings report",
    parent: "/savings",
    hint: "A printable month of verified savings.",
  },
  {
    path: "/reports/carbon",
    label: "Carbon report",
    parent: "/savings",
    hint: "A printable month of energy, emissions and carbon avoided.",
  },
  {
    path: "/reports/adeetie",
    label: "Energy-efficiency loan pack",
    parent: "/savings",
    hint: "Verified savings and upgrade costs for an ADEETIE loan application.",
  },
] as const;
