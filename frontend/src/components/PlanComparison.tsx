import type { PlannedHeatDto, SchedulePlanDto } from "../api/types";
import { planSummary, plannedHeat, type Segment, type StripHeat } from "../lib/dayStrip";
import { formatInr, formatPct, plantMidnight } from "../lib/format";
import { DayStrip } from "./DayStrip";

/** The usual pattern above the proposed plan, on two day strips with one key. */
export function PlanStrips({
  plan,
  segments,
  nowTs,
}: {
  plan: SchedulePlanDto;
  segments: Segment[];
  nowTs: number;
}) {
  const dayStart = plantMidnight(plan.plan_date);
  const usual = asStrip(plan.habit_heats);
  const proposed = asStrip(plan.heats);
  const feasible = plan.status !== "infeasible";
  return (
    <div className="space-y-6">
      <div>
        <h3 className="mb-1 font-medium">Usual pattern</h3>
        <DayStrip
          heats={usual}
          segments={segments}
          dayStartTs={dayStart}
          nowTs={nowTs}
          legend={!feasible}
          summary={planSummary("Usual pattern", usual, segments)}
        />
      </div>
      {feasible && (
        <div>
          <h3 className="mb-1 font-medium">Proposed plan</h3>
          <DayStrip
            heats={proposed}
            segments={segments}
            dayStartTs={dayStart}
            nowTs={nowTs}
            summary={planSummary("Proposed plan", proposed, segments)}
          />
        </div>
      )}
    </div>
  );
}

/** What the plan costs against the usual pattern, and when its energy is used. */
export function PlanTable({ plan }: { plan: SchedulePlanDto }) {
  const saving = plan.habit_cost_inr - plan.plan_cost_inr;
  const rows = [
    {
      name: "Energy cost",
      usual: formatInr(plan.habit_cost_inr),
      proposed: formatInr(plan.plan_cost_inr),
      difference: saving >= 0 ? `${formatInr(saving)} less` : `${formatInr(-saving)} more`,
    },
    shareRow("Peak-hour share", plan.habit_shares.peak, plan.shares.peak),
    shareRow("Solar-hour share", plan.habit_shares.solar, plan.shares.solar),
  ];
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="sr-only">Usual pattern and proposed plan</caption>
          <thead className="text-left text-lichen">
            <tr className="border-b border-rule">
              <th className="py-2 font-medium">
                <span className="sr-only">Measure</span>
              </th>
              <th className="py-2 pl-3 text-right font-medium">Usual pattern</th>
              <th className="py-2 pl-3 text-right font-medium">Proposed plan</th>
              <th className="py-2 pl-3 text-right font-medium max-sm:hidden">Difference</th>
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {rows.map((row) => (
              <tr key={row.name} className="border-b border-rule">
                <th scope="row" className="py-2.5 text-left font-normal">
                  {row.name}
                </th>
                <td className="py-2.5 pl-3 text-right">{row.usual}</td>
                <td className="py-2.5 pl-3 text-right font-medium">{row.proposed}</td>
                <td className="py-2.5 pl-3 text-right max-sm:hidden">{row.difference}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-sm text-lichen">
        Shares of furnace energy. Costs at the Time-of-Day tariff. Simulated.
      </p>
    </div>
  );
}

/** Shares differ by percentage points, not by percent. */
function shareRow(name: string, usual: number, proposed: number) {
  const points = Math.abs((proposed - usual) * 100).toFixed(1);
  return {
    name,
    usual: formatPct(usual),
    proposed: formatPct(proposed),
    difference:
      points === "0.0" ? "Same" : `${points} points ${proposed < usual ? "less" : "more"}`,
  };
}

// Both strips describe whole plans, so their heats are drawn filled, not as heats to come.
function asStrip(heats: PlannedHeatDto[]): StripHeat[] {
  return heats.map((heat) => ({ ...plannedHeat(heat), planned: false }));
}
