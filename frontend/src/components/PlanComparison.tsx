import type { PlannedHeatDto, SchedulePlanDto } from "../api/types";
import { planSummary, plannedHeat, type Segment, type StripHeat } from "../lib/dayStrip";
import { formatInr, formatPct, plantMidnight } from "../lib/format";
import { DayStrip } from "./DayStrip";

type PlanComparisonProps = {
  plan: SchedulePlanDto;
  segments: Segment[];
  nowTs: number;
};

/** The usual pattern and the proposed plan on two day strips, then their cost and shares. */
export function PlanComparison({ plan, segments, nowTs }: PlanComparisonProps) {
  const dayStart = plantMidnight(plan.plan_date);
  const usual = asStrip(plan.habit_heats);
  const proposed = asStrip(plan.heats);
  const saving = plan.habit_cost_inr - plan.plan_cost_inr;
  const feasible = plan.status !== "infeasible";

  return (
    <div className="space-y-6">
      <section>
        <h2 className="mb-2 font-medium">Usual pattern</h2>
        <DayStrip
          heats={usual}
          segments={segments}
          dayStartTs={dayStart}
          nowTs={nowTs}
          summary={planSummary("Usual pattern", usual, segments)}
        />
      </section>
      {feasible && (
        <section>
          <h2 className="mb-2 font-medium">Proposed plan</h2>
          <DayStrip
            heats={proposed}
            segments={segments}
            dayStartTs={dayStart}
            nowTs={nowTs}
            summary={planSummary("Proposed plan", proposed, segments)}
          />
        </section>
      )}
      {feasible && (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[480px] text-sm">
            <caption className="sr-only">Usual pattern and proposed plan</caption>
            <thead className="text-left text-lichen">
              <tr className="border-b border-rule">
                <th className="py-2 font-medium">
                  <span className="sr-only">Measure</span>
                </th>
                <th className="py-2 text-right font-medium">Usual pattern</th>
                <th className="py-2 text-right font-medium">Proposed plan</th>
                <th className="py-2 text-right font-medium">Difference</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-rule">
                <th scope="row" className="py-2 text-left font-normal">
                  Energy cost
                </th>
                <td className="py-2 text-right">{formatInr(plan.habit_cost_inr)}</td>
                <td className="py-2 text-right">{formatInr(plan.plan_cost_inr)}</td>
                <td className="py-2 text-right">
                  {saving >= 0 ? `${formatInr(saving)} less` : `${formatInr(-saving)} more`}
                </td>
              </tr>
              <tr className="border-b border-rule">
                <th scope="row" className="py-2 text-left font-normal">
                  Peak-hour share
                </th>
                <td className="py-2 text-right">{formatPct(plan.habit_shares.peak)}</td>
                <td className="py-2 text-right">{formatPct(plan.shares.peak)}</td>
                <td />
              </tr>
              <tr className="border-b border-rule">
                <th scope="row" className="py-2 text-left font-normal">
                  Solar-hour share
                </th>
                <td className="py-2 text-right">{formatPct(plan.habit_shares.solar)}</td>
                <td className="py-2 text-right">{formatPct(plan.shares.solar)}</td>
                <td />
              </tr>
            </tbody>
          </table>
          <p className="mt-2 text-sm text-lichen">
            Shares of furnace energy. Costs at the Time-of-Day tariff. Simulated.
          </p>
        </div>
      )}
    </div>
  );
}

// Both strips describe whole plans, so their heats are drawn filled, not as heats to come.
function asStrip(heats: PlannedHeatDto[]): StripHeat[] {
  return heats.map((heat) => ({ ...plannedHeat(heat), planned: false }));
}
