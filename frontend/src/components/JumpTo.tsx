import * as Dialog from "@radix-ui/react-dialog";
import { useQuery } from "@tanstack/react-query";
import { CornerDownLeft, Flame, Search, UserRound, type LucideIcon, FileText } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { useNavigate } from "react-router";
import { apiGet } from "../api/client";
import { simQueryKey, useSim } from "../api/queries";
import type { HeatDto } from "../api/types";
import { ROLE_NAMES, ROLES, useRole, type Role } from "../app/role";
import { HOME, REPORTS, SCREENS } from "../app/screens";
import { formatPlantDate, formatPlantTime } from "../lib/format";

const WEEK_S = 7 * 24 * 60 * 60;
const MAX_RESULTS = 8;

export type JumpTarget = {
  key: string;
  label: string;
  hint: string;
  icon: LucideIcon;
  /** Extra words the target is found by. */
  keywords: string;
} & ({ path: string } | { role: Role });

/** Everything the search can open: screens, reports, roles, then this week's heats. */
export function jumpTargets(query: string, heats: HeatDto[]): JumpTarget[] {
  const all: JumpTarget[] = [
    ...[HOME, ...SCREENS].map((screen) => ({
      key: screen.path,
      label: screen.label,
      hint: screen.hint,
      icon: screen.icon,
      keywords: "",
      path: screen.path,
    })),
    ...REPORTS.map((report) => ({
      key: report.path,
      label: report.label,
      hint: report.hint,
      icon: FileText,
      keywords: "print pdf",
      path: report.path,
    })),
    ...ROLES.map((role) => ({
      key: `role-${role}`,
      label: `View as ${ROLE_NAMES[role]}`,
      hint: "Change what the dashboard shows.",
      icon: UserRound,
      keywords: "role switch",
      role,
    })),
    ...heats.map((heat) => ({
      key: `heat-${heat.id}`,
      label: `Heat ${heat.id}`,
      hint: `${heat.furnace}, tapped ${formatPlantDate(heat.tap_ts)} at ${formatPlantTime(heat.tap_ts)}, held ${heat.hold_min} min`,
      icon: Flame,
      keywords: "furnace",
      path: `/furnace?heat=${heat.id}`,
    })),
  ];
  const words = query.trim().toLowerCase();
  if (words === "") return all.slice(0, MAX_RESULTS);
  // A match in the name ranks above a match in the hint, and a name that starts with the words
  // ranks first, so "machine" finds Machines before Energy's "machine by machine".
  const rank = (target: JumpTarget): number => {
    const label = target.label.toLowerCase();
    if (label.startsWith(words)) return 0;
    if (label.includes(words)) return 1;
    return `${target.hint} ${target.keywords}`.toLowerCase().includes(words) ? 2 : -1;
  };
  return all
    .map((target) => ({ target, score: rank(target) }))
    .filter(({ score }) => score >= 0)
    .sort((a, b) => a.score - b.score)
    .map(({ target }) => target)
    .slice(0, MAX_RESULTS);
}

/**
 * Jump to any screen, report, role or recent heat by typing (DESIGN.md section 6). It opens from
 * the top bar or with Ctrl+K (Cmd+K on a Mac). The input is a combobox: the arrow keys move
 * through the results, Enter opens one and Escape closes the box.
 */
export function JumpTo() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const navigate = useNavigate();
  const { setRole } = useRole();
  const sim = useSim().data;
  const listId = useId();
  const optionId = (index: number) => `${listId}-option-${index}`;

  const heats = useQuery({
    queryKey: simQueryKey(sim, "heats", "jump-to"),
    enabled: open && sim !== undefined,
    queryFn: () =>
      apiGet("/api/heats", {
        query: { from: (sim?.now_ts ?? 0) - WEEK_S, to: sim?.now_ts ?? 0, as_of: sim?.now_ts },
      }),
  });
  const results = jumpTargets(query, [...(heats.data ?? [])].reverse());

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const close = (next: boolean) => {
    setOpen(next);
    if (!next) {
      setQuery("");
      setActive(0);
    }
  };

  const choose = (target: JumpTarget | undefined) => {
    if (target === undefined) return;
    if ("role" in target) setRole(target.role);
    else void navigate(target.path);
    close(false);
  };

  return (
    <Dialog.Root open={open} onOpenChange={close}>
      <Dialog.Trigger className="flex min-h-11 items-center gap-2 rounded-control border border-rule bg-paper px-3 text-sm text-lichen hover:border-lichen hover:text-forest print:hidden">
        <Search aria-hidden size={16} />
        <span className="hidden whitespace-nowrap 2xl:inline">Jump to</span>
        <span className="sr-only 2xl:hidden">Jump to</span>
        <kbd className="hidden rounded-chip border border-rule px-1 text-xs whitespace-nowrap 2xl:inline">
          Ctrl K
        </kbd>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-forest/40 data-[state=closed]:animate-overlay-out data-[state=open]:animate-overlay-in" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed top-[12vh] left-1/2 z-50 w-[min(92vw,560px)] -translate-x-1/2 overflow-hidden rounded-panel border border-rule bg-paper shadow-overlay data-[state=closed]:animate-dialog-out data-[state=open]:animate-dialog-in"
        >
          <Dialog.Title className="sr-only">Jump to a screen</Dialog.Title>
          <div className="flex items-center gap-2 border-b border-rule px-4">
            <Search aria-hidden size={18} className="shrink-0 text-lichen" />
            <input
              role="combobox"
              aria-label="Jump to"
              aria-expanded="true"
              aria-controls={listId}
              aria-autocomplete="list"
              aria-activedescendant={results.length > 0 ? optionId(active) : undefined}
              autoComplete="off"
              placeholder="Type a screen, report, role or heat"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
                setActive(0);
              }}
              onKeyDown={(event) => {
                if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                  event.preventDefault();
                  const step = event.key === "ArrowDown" ? 1 : -1;
                  setActive(
                    (index) => (index + step + results.length) % Math.max(results.length, 1),
                  );
                } else if (event.key === "Enter") {
                  event.preventDefault();
                  choose(results[active]);
                }
              }}
              className="min-h-14 w-full bg-transparent text-base outline-none placeholder:text-lichen"
            />
          </div>
          <ul
            id={listId}
            role="listbox"
            aria-label="Results"
            className="max-h-[60vh] overflow-y-auto p-2"
          >
            {results.length === 0 && (
              <li className="px-3 py-6 text-center text-lichen">Nothing matches “{query}”.</li>
            )}
            {results.map((target, index) => (
              <li
                key={target.key}
                id={optionId(index)}
                role="option"
                aria-selected={index === active}
                onMouseMove={() => setActive(index)}
                onClick={() => choose(target)}
                className="flex cursor-pointer items-center gap-3 rounded-control px-3 py-2 aria-selected:bg-field-tint"
              >
                <target.icon aria-hidden size={18} className="shrink-0 text-field" />
                <span className="min-w-0 flex-1">
                  <span className="block font-medium">{target.label}</span>
                  <span className="block truncate text-sm text-lichen">{target.hint}</span>
                </span>
                {index === active && (
                  <CornerDownLeft aria-hidden size={16} className="shrink-0 text-lichen" />
                )}
              </li>
            ))}
          </ul>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
