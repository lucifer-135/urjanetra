import * as Dialog from "@radix-ui/react-dialog";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  ClipboardCheck,
  Cog,
  Gauge,
  HardHat,
  PiggyBank,
  Wallet,
  X,
  type LucideIcon,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, usePlant, useSim } from "../api/queries";
import { planFor } from "../api/schedule";
import type { SimStatusDto } from "../api/types";
import { useRole, type Role } from "../app/role";
import { BentoCard } from "../components/BentoCard";
import { CountUp } from "../components/CountUp";
import { MeasurePicture, RecommendPicture, VerifyPicture } from "../components/HowItWorks";
import { LoadError } from "../components/LoadError";
import { PlanShift } from "../components/PlanShift";
import { Reveal } from "../components/Reveal";
import { Skeleton } from "../components/Skeleton";
import { tariffSegments } from "../lib/dayStrip";
import { formatInr, formatPlantDate, plantMidnight } from "../lib/format";
import { machineHealthSummary } from "../lib/machines";
import { defaultPlanDate } from "../lib/planDates";

const LEARNING_DAYS = 28;

const STEPS: { picture: () => ReactNode; title: string; text: string }[] = [
  {
    picture: MeasurePicture,
    title: "Measure",
    text: "Meters on each machine send their power readings every minute.",
  },
  {
    picture: RecommendPicture,
    title: "Recommend",
    text: "UrjaNetra finds waste and suggests a change, such as moving heats into solar hours.",
  },
  {
    picture: VerifyPicture,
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
    <div className="space-y-12 pt-2 md:space-y-16 md:pt-6">
      <div className="grid grid-cols-1 items-center gap-8 xl:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] xl:gap-12">
        <section aria-labelledby="home-title">
          <h1
            id="home-title"
            className="max-w-[16ch] font-display text-[34px] leading-[42px] font-semibold tracking-[-0.02em] text-balance md:text-[48px] md:leading-[56px]"
          >
            Use less energy per tonne, and prove it.
          </h1>
          <p className="mt-4 max-w-[52ch] text-lg text-lichen">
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
        <PlanPreview />
      </div>

      <PlantSnapshot />

      <Reveal>
        <section id="how" aria-labelledby="how-title" className="scroll-mt-24">
          <h2 id="how-title" className="font-display text-[24px] leading-8 font-semibold">
            How it works
          </h2>
          <ol className="mt-4 grid rounded-panel border border-rule bg-paper shadow-card max-md:divide-y md:grid-cols-3 md:divide-x divide-rule">
            {STEPS.map((step, index) => (
              <li key={step.title} className="p-5 md:p-6">
                <div aria-hidden className="h-24">
                  <step.picture />
                </div>
                <h3 className="mt-4 font-display text-[21px] leading-7 font-semibold">
                  <span className="sr-only">Step {index + 1}: </span>
                  {step.title}
                </h3>
                <p className="mt-1 max-w-[44ch] text-lichen">{step.text}</p>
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

/** The hero's picture: the melting plan nearest to the clock, moving out of peak hours. */
function PlanPreview() {
  const sim = useSim().data;
  const plant = usePlant().data;
  const date = sim === undefined ? null : defaultPlanDate(sim);
  const improving = sim?.phase === "improving";
  // The same key as the Melting plan screen, so opening it does not fetch the plan again.
  const plan = useQuery({
    ...clockQuery(sim, "schedule", date),
    enabled: improving && date !== null,
    queryFn: () => planFor(date ?? "", sim?.now_ts ?? 0),
  });

  const frame = "min-w-0 rounded-panel border border-rule bg-paper p-5 shadow-card md:p-6";
  if (sim === undefined || plant === undefined || (improving && plan.isPending)) {
    return <Skeleton className="h-[340px] rounded-panel" />;
  }
  if (plan.error !== null) return <LoadError error={plan.error} />;
  // An infeasible plan leaves the usual pattern in force, so there is nothing to move.
  if (plan.data === null || plan.data === undefined || plan.data.status === "infeasible") {
    return (
      <section aria-labelledby="preview-title" className={frame}>
        <NoPlanYet sim={sim} />
      </section>
    );
  }
  return (
    <section aria-labelledby="preview-title" className={frame}>
      <h2 id="preview-title" className="mb-3 font-medium">
        The same {plan.data.heats.length} heats, moved into cheaper hours
      </h2>
      <PlanShift
        key={plan.data.plan_date}
        plan={plan.data}
        segments={tariffSegments(plant.tariff_segments)}
      />
      <p className="mt-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-t border-rule pt-3 text-sm text-lichen">
        Furnaces F1 and F2, {formatPlantDate(plantMidnight(plan.data.plan_date))}
        <Link
          to="/melting-plan"
          className="inline-flex min-h-6 items-center gap-1 font-medium text-field hover:underline"
        >
          Open the melting plan
          <ArrowRight aria-hidden size={16} />
        </Link>
      </p>
    </section>
  );
}

/** Weeks 1 to 4 have no plans: the plant's normal pattern is still being learned. */
function NoPlanYet({ sim }: { sim: SimStatusDto }) {
  if (sim.phase !== "learning") {
    return (
      <>
        <h2 id="preview-title" className="font-medium">
          The next melting plan
        </h2>
        <p className="mt-2 max-w-[52ch] text-lichen">
          No melting plan has been made for the next working day yet. Plans are made at 18:00 the
          evening before.
        </p>
      </>
    );
  }
  return (
    <>
      <h2 id="preview-title" className="font-medium">
        Learning this plant's normal pattern
      </h2>
      <p className="mt-2 font-display text-[36px] leading-10 font-semibold">
        Day {sim.day} of {LEARNING_DAYS}
      </p>
      <div
        role="progressbar"
        aria-label="Learning phase"
        aria-valuemin={0}
        aria-valuemax={LEARNING_DAYS}
        aria-valuenow={sim.day}
        className="mt-4 h-3 overflow-hidden rounded-chip bg-field-tint"
      >
        <div
          className="h-full bg-field"
          style={{ width: `${Math.min(1, sim.day / LEARNING_DAYS) * 100}%` }}
        />
      </div>
      <p className="mt-4 max-w-[52ch] text-lichen">
        Four weeks of normal running become the baseline that every later saving is checked against.
        Melting plans start in week 5.
      </p>
    </>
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
      <div className="mt-4 grid grid-cols-2 gap-4 md:gap-6 xl:grid-cols-[1.4fr_1fr_1fr_1.2fr]">
        <BentoCard
          title="Verified saving"
          icon={PiggyBank}
          to="/savings"
          opens="Savings"
          tone="field"
          className="max-sm:col-span-2"
        >
          <Figure error={saving.error} value={saving.data}>
            {(summary) =>
              summary.counted_days === 0 ? (
                <p className="text-paper/85">Savings are verified from week 5.</p>
              ) : (
                <>
                  <p className="font-display text-[40px] leading-[44px] font-semibold tracking-[-0.01em]">
                    <CountUp
                      value={summary.energy_saving_inr + summary.tod_saving_inr}
                      format={formatInr}
                    />
                  </p>
                  <p className="mt-1 text-sm text-paper/85">
                    From {summary.counted_days} days that passed every check
                  </p>
                </>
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
                    <CountUp value={week.sec_plant} format={(sec) => String(Math.round(sec))} />
                  </BigNumber>
                  <p className="mt-1 text-sm text-lichen">kWh per tonne, this week so far</p>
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
        <BentoCard
          title="Machine health"
          icon={Cog}
          to="/machines"
          opens="Machines"
          className="max-sm:col-span-2"
        >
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
      <p className="rounded-control bg-paper text-brick">
        {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
      </p>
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
