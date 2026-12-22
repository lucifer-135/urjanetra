import { Check } from "lucide-react";
import type { MarginDto } from "../api/types";

const SLOT_MINUTES = 15;

type LimitText = { name: string; value: string; margin: string };

/** Each hard limit of a plan, with the smallest margin left on it and when (DESIGN.md 8.5). */
export function LimitMargins({ margins, heats }: { margins: MarginDto[]; heats: number }) {
  return (
    <div>
      <table className="w-full text-sm">
        <caption className="sr-only">Limits and smallest margins</caption>
        <thead className="text-left text-lichen">
          <tr className="border-b border-rule">
            <th className="py-2 font-medium">Limit</th>
            <th className="py-2 text-right font-medium">Value</th>
            <th className="py-2 text-right font-medium">Smallest margin</th>
          </tr>
        </thead>
        <tbody>
          {margins.map((margin) => {
            const text = describe(margin);
            return (
              <tr key={margin.limit} className="border-b border-rule">
                <th scope="row" className="py-2 text-left font-normal">
                  {text.name}
                </th>
                <td className="py-2 text-right">{text.value}</td>
                <td className="py-2 text-right">{text.margin}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="mt-3 flex items-center gap-2 text-sm">
        <Check aria-hidden size={18} className="shrink-0 text-field" />
        All {heats} heats finish by midnight.
      </p>
    </div>
  );
}

function describe(margin: MarginDto): LimitText {
  const at = slotTime(margin.at_slot);
  if (margin.limit === "demand_limit_kw") {
    return {
      name: "Demand limit",
      value: `${margin.value.toLocaleString("en-IN")} kW`,
      margin: `${Math.round(margin.smallest_margin)} kW left at ${at}`,
    };
  }
  if (margin.limit === "demand_response_kw") {
    return {
      name: "Demand-response request",
      value: `${margin.value.toLocaleString("en-IN")} kW`,
      margin: `${Math.round(margin.smallest_margin)} kW left at ${at}`,
    };
  }
  if (margin.limit === "mould_store_t") {
    return {
      name: "Mould store",
      value: `${margin.value.toFixed(1)} t`,
      margin: `${margin.smallest_margin.toFixed(1)} t left at ${at}`,
    };
  }
  const crew = /^crew_shift_(\w+)$/.exec(margin.limit);
  if (crew !== null) {
    return {
      name: `Crew in shift ${crew[1]}`,
      value: `${margin.value} heats`,
      margin: `${margin.smallest_margin} left`,
    };
  }
  return {
    name: margin.limit.replaceAll("_", " "),
    value: String(margin.value),
    margin: `${margin.smallest_margin} left at ${at}`,
  };
}

/** A plan slot (15 minutes from midnight) as plant time: slot 43 is 10:45. */
function slotTime(slot: number): string {
  const minutes = slot * SLOT_MINUTES;
  const hours = String(Math.floor(minutes / 60)).padStart(2, "0");
  return `${hours}:${String(minutes % 60).padStart(2, "0")}`;
}
