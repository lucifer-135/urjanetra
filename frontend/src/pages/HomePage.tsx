import * as Dialog from "@radix-ui/react-dialog";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  BadgeCheck,
  ClipboardCheck,
  Cog,
  Gauge,
  HardHat,
  Lightbulb,
  PiggyBank,
  Wallet,
  X,
  type LucideIcon,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import { useRole, type Role } from "../app/role";
import { BentoCard } from "../components/BentoCard";
import { CountUp } from "../components/CountUp";
import { Reveal } from "../components/Reveal";
import { Skeleton } from "../components/Skeleton";
import { formatInr, formatSec } from "../lib/format";
import { machineHealthSummary } from "../lib/machines";

const STEPS: { icon: LucideIcon; title: string; text: string }[] = [
  {
    icon: Activity,
    title: "Measure",
    text: "Meters on each machine send their power readings every minute.",
  },
  {
    icon: Lightbulb,
    title: "Recommend",
    text: "UrjaNetra finds waste and suggests a change, such as moving heats into solar hours.",
  },
  {
    icon: BadgeCheck,
    title: "Verify",
    text: "Each saving is checked against an adjusted baseline before it is counted.",
  },
];

const STARTS: { role: Role; icon: LucideIcon; title: string; text: string; to: string }[] = [
  {
    role: "owner",
    icon: Wallet,
    title: "I am the owner",
    text: "See the money saved this month and the proof behind it.",
    to: "/overview",
  },
  {
    role: "supervisor",
    icon: ClipboardCheck,
    title: "I am the supervisor",
    text: "Decide on recommended changes and plan the next day's melting.",
    to: "/approvals",
  },
  {
    role: "operator",
    icon: HardHat,
    title: "I am an operator",
    text: "Read the instructions sent to you on WhatsApp.",
    to: "/alerts",
  },
];

/** The front door (DESIGN.md section 8.0): what UrjaNetra does, the plant now, and where to start. */
export function HomePage() {
  return (
    <div className="space-y-12 md:space-y-16">
      <section aria-labelledby="home-title" className="max-w-3xl">
        <h1
          id="home-title"
          className="font-display text-[36px] leading-[44px] font-semibold md:text-[48px] md:leading-[56px]"
        >
          Use less energy per tonne, and prove it.
        </h1>
        <p className="mt-4 max-w-[60ch] text-lg text-lichen">
          UrjaNetra is an energy co-pilot for small foundries. It watches every meter, suggests
          changes that save money, and checks each saving before it counts.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <StartDialog />
          <a
            href="#how"
            className="inline-flex min-h-11 items-center rounded-control border border-rule bg-paper px-5 font-medium text-forest hover:border-lichen hover:bg-mist"
          >
            How it works
          </a>
        </div>
      </section>

      <PlantSnapshot />

      <Reveal>
        <section id="how" aria-labelledby="how-title" className="scroll-mt-24">
          <h2 id="how-title" className="font-display text-[24px] leading-8 font-semibold">
            How it works
          </h2>
          <ol className="mt-4 grid gap-4 md:grid-cols-3 md:gap-6">
            {STEPS.map((step, index) => (
              <li
                key={step.title}
                className="rounded-panel border border-rule bg-paper p-5 shadow-card md:p-6"
              >
                <span className="flex items-center gap-3">
                  <span
                    aria-hidden
                    className="flex size-10 items-center justify-center rounded-full bg-field-tint text-field"
                  >
                    <step.icon size={20} />
                  </span>
                  <span className="font-display text-[21px] leading-7 font-semibold">
                    <span className="sr-only">Step {index + 1}: </span>
                    {step.title}
                  </span>
                </span>
                <p className="mt-3 text-lichen">{step.text}</p>
              </li>
            ))}
          </ol>
        </section>
      </Reveal>

      <Reveal>
        <StartByRole />
      </Reveal>
    </div>
  );
}

/** The plant right now, at the simulated clock: four tiles that open their screens. */
function PlantSnapshot() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const asOf = sim?.now_ts;
  const saving = useQuery({
    ...clockQuery(sim, "mv-summary"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/mv/summary", { query: { as_of: asOf } }),
  });
  const kpis = useQuery({
    ...clockQuery(sim, "kpis", "week"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/kpis/summary", { query: { period: "week", as_of: asOf } }),
  });
  const waiting = useQuery({
    ...clockQuery(sim, "recommendations", "proposed"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/recommendations", { query: { status: "proposed", as_of: asOf } }),
  });
  const machines = useQuery({
    ...clockQuery(sim, "machines"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/machines", { query: { as_of: asOf } }),
  });

  return (
    <section aria-labelledby="snapshot-title">
      <h2 id="snapshot-title" className="font-display text-[24px] leading-8 font-semibold">
        The plant right now
      </h2>
      <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 md:gap-6 xl:grid-cols-4">
        <BentoCard title="Verified saving" icon={PiggyBank} to="/savings" opens="Savings">
          <Figure error={saving.error} value={saving.data}>
            {(summary) =>
              summary.counted_days === 0 ? (
                <p className="text-lichen">Savings are verified from week 5.</p>
              ) : (
                <BigNumber>
                  <CountUp
                    value={summary.energy_saving_inr + summary.tod_saving_inr}
                    format={formatInr}
                  />
                </BigNumber>
              )
            }
          </Figure>
        </BentoCard>
        <BentoCard title="Energy per tonne" icon={Gauge} to="/overview" opens="Overview">
          <Figure error={kpis.error} value={kpis.data}>
            {(week) =>
              week.sec_plant === null ? (
                <p className="text-lichen">No heats tapped this week yet.</p>
              ) : (
                <>
                  <BigNumber>
                    <CountUp value={week.sec_plant} format={formatSec} />
                  </BigNumber>
                  <p className="mt-1 text-sm text-lichen">This week so far</p>
                </>
              )
            }
          </Figure>
        </BentoCard>
        <BentoCard
          title="Decisions waiting"
          icon={ClipboardCheck}
          to="/approvals"
          opens="Approvals"
        >
          <Figure error={waiting.error} value={waiting.data}>
            {(list) => (
              <>
                <BigNumber>
                  <CountUp value={list.length} format={(count) => String(Math.round(count))} />
                </BigNumber>
                <p className="mt-1 text-sm text-lichen">
                  {list.length === 1 ? "recommendation" : "recommendations"} to decide
                </p>
              </>
            )}
          </Figure>
        </BentoCard>
        <BentoCard title="Machine health" icon={Cog} to="/machines" opens="Machines">
          <Figure error={machines.error} value={machines.data}>
            {(list) => {
              const health = machineHealthSummary(list);
              return (
                <p className={health.attention > 0 ? "font-medium text-brick" : ""}>
                  {health.text}
                </p>
              );
            }}
          </Figure>
        </BentoCard>
      </div>
    </section>
  );
}

/** A tile's value once loaded, a placeholder while it loads, or the reason it failed. */
function Figure<T>({
  error,
  value,
  children,
}: {
  error: Error | null;
  value: T | undefined;
  children: (value: T) => ReactNode;
}) {
  if (error !== null) {
    return (
      <p className="text-brick">{error instanceof ApiError ? error.message : SERVER_UNREACHABLE}</p>
    );
  }
  if (value === undefined) return <Skeleton className="h-11 w-40 rounded-control" />;
  return <>{children(value)}</>;
}

function BigNumber({ children }: { children: ReactNode }) {
  return <p className="font-display text-[36px] leading-10 font-semibold">{children}</p>;
}

/** "Choose where to start": the three doors float over the dimmed page, so the reader does not
 * lose their place. Esc, the close button or a click on the dimmed page closes it. */
function StartDialog() {
  const [open, setOpen] = useState(false);
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger className="inline-flex min-h-11 items-center gap-2 rounded-control bg-field px-5 font-medium text-paper hover:bg-forest">
        Choose where to start
        <ArrowRight aria-hidden size={18} />
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-forest/60 backdrop-blur-sm data-[state=closed]:animate-overlay-out data-[state=open]:animate-overlay-in" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[92vh] w-[min(92vw,1040px)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto p-1 focus:outline-none data-[state=closed]:animate-dialog-out data-[state=open]:animate-dialog-in">
          <div className="flex items-start justify-between gap-4">
            <div>
              <Dialog.Title className="font-display text-[24px] leading-8 font-semibold text-paper md:text-[28px] md:leading-9">
                Where would you like to start?
              </Dialog.Title>
              <Dialog.Description className="mt-1 text-paper/85">
                You can change who you are viewing as at any time, at the top.
              </Dialog.Description>
            </div>
            <Dialog.Close
              aria-label="Close"
              className="flex size-11 shrink-0 items-center justify-center rounded-full text-paper hover:bg-paper/15"
            >
              <X aria-hidden size={22} />
            </Dialog.Close>
          </div>
          <div className="mt-5">
            <RoleChoices onChoose={() => setOpen(false)} elevated />
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** The same three doors at the end of the page, for a reader who scrolls down. */
function StartByRole() {
  return (
    <section id="start" aria-labelledby="start-title" className="scroll-mt-24">
      <h2 id="start-title" className="font-display text-[24px] leading-8 font-semibold">
        Where would you like to start?
      </h2>
      <p className="mt-1 text-lichen">
        You can change who you are viewing as at any time, at the top.
      </p>
      <div className="mt-4">
        <RoleChoices />
      </div>
    </section>
  );
}

/** Three doors, one per role: each sets the role and opens that person's first screen. */
function RoleChoices({
  onChoose,
  elevated = false,
}: {
  onChoose?: () => void;
  /** Floating over the dimmed page, the cards need a stronger shadow to stand out. */
  elevated?: boolean;
}) {
  const { setRole } = useRole();
  const navigate = useNavigate();
  return (
    <ul className="grid gap-4 md:grid-cols-3 md:gap-6">
      {STARTS.map((start) => (
        <li key={start.role}>
          <button
            type="button"
            onClick={() => {
              setRole(start.role);
              onChoose?.();
              void navigate(start.to);
            }}
            className={`group flex h-full w-full flex-col rounded-panel border border-rule bg-paper p-5 text-left transition-[translate,box-shadow,border-color] hover:-translate-y-0.5 hover:border-lichen/40 hover:shadow-card-hover active:scale-100 md:p-6 ${elevated ? "shadow-overlay" : "shadow-card"}`}
          >
            <start.icon aria-hidden size={28} className="text-field" />
            <span className="mt-3 font-display text-[21px] leading-7 font-semibold">
              {start.title}
            </span>
            <span className="mt-1 flex-1 text-lichen">{start.text}</span>
            <span
              aria-hidden
              className="mt-4 flex items-center gap-1 text-sm font-medium text-field"
            >
              Start here
              <ArrowRight
                size={16}
                className="transition-[translate] group-hover:translate-x-0.5"
              />
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
