import { useQuery } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import type { RetrofitDto, SolarOptionDto, UpgradesDto } from "../api/types";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { PanelSkeleton } from "../components/Skeleton";
import { formatInr, formatKwh, formatPlantDate, plantMidnight } from "../lib/format";

const DEFAULT_KWP = 200;
const MONTHS_PER_YEAR = 12;

/** Equipment retrofits and rooftop solar, priced from the plant's own meters (PRD.md F24). */
export function UpgradesPage() {
  const simQuery = useSim();
  const sim = simQuery.data;
  const upgrades = useQuery({
    ...clockQuery(sim, "upgrades"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/upgrades", { query: { as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? upgrades.error;
  if (error !== null) return <LoadError error={error} />;
  if (sim === undefined || upgrades.data === undefined) return <PanelSkeleton label="Loading" />;

  return (
    <div className="space-y-10">
      <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
        Upgrade options
      </h1>
      <Retrofits upgrades={upgrades.data} />
      <Solar upgrades={upgrades.data} asOf={sim.now_ts} />
    </div>
  );
}

function Retrofits({ upgrades }: { upgrades: UpgradesDto }) {
  return (
    <section aria-labelledby="retrofits" className="space-y-3">
      <h2 id="retrofits" className="font-display text-[21px] leading-7 font-semibold">
        Equipment upgrades
      </h2>
      <p className="max-w-[72ch] text-lichen">
        Each upgrade saves a share of the energy its machines used in the last {upgrades.days} days
        ({period(upgrades)}), at the price the plant paid for that energy. The yearly figures scale
        those days up to a year.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-sm">
          <caption className="sr-only">Equipment upgrades and payback</caption>
          <thead className="text-left text-lichen">
            <tr className="border-b border-rule">
              <th scope="col" className="py-2 font-medium">
                Upgrade
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                Energy saved per year
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                Money saved per year
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                Cost
              </th>
              <th scope="col" className="py-2 text-right font-medium">
                Payback
              </th>
            </tr>
          </thead>
          <tbody>
            {upgrades.retrofits.map((option: RetrofitDto) => (
              <tr key={option.code} className="border-b border-rule">
                <th scope="row" className="py-2 pr-4 text-left font-normal">
                  {option.name}
                </th>
                <td className="py-2 text-right">{formatKwh(option.saving_kwh_per_year)}</td>
                <td className="py-2 text-right">{formatInr(option.saving_inr_per_year)}</td>
                <td className="py-2 text-right">{formatInr(option.cost_inr)}</td>
                <td className="py-2 text-right">{formatPayback(option.payback_years)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="flex max-w-[80ch] flex-wrap items-center gap-2 text-sm text-lichen">
        <ProvenanceChip kind="projected" />
        Costs and saving shares are team assumptions from typical published ranges, for a first
        look. Ask suppliers for quotes before deciding.
      </p>
    </section>
  );
}

function Solar({ upgrades, asOf }: { upgrades: UpgradesDto; asOf: number }) {
  const kwpId = useId();
  const batteryId = useId();
  const [kwpText, setKwpText] = useState(String(DEFAULT_KWP));
  const [batteryText, setBatteryText] = useState("0");
  const [sizes, setSizes] = useState<{ kwp: number; batteryKwh: number } | null>(null);
  const kwp = Number(kwpText);
  const batteryKwh = Number(batteryText);
  const valid =
    kwpText.trim() !== "" &&
    batteryText.trim() !== "" &&
    Number.isFinite(kwp) &&
    Number.isFinite(batteryKwh) &&
    kwp >= 0 &&
    batteryKwh >= 0 &&
    kwp + batteryKwh > 0;

  const result = useQuery({
    queryKey: ["upgrades-solar", asOf, sizes],
    enabled: sizes !== null,
    queryFn: () =>
      apiGet("/api/upgrades/solar", {
        query: { kwp: sizes?.kwp ?? 0, battery_kwh: sizes?.batteryKwh ?? 0, as_of: asOf },
      }),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) setSizes({ kwp, batteryKwh });
  }

  const field =
    "min-h-11 w-36 rounded-control border border-rule bg-paper px-2 hover:border-lichen";
  return (
    <section aria-labelledby="solar" className="space-y-3">
      <h2 id="solar" className="font-display text-[21px] leading-7 font-semibold">
        Rooftop solar and a battery
      </h2>
      <p className="max-w-[72ch] text-lichen">
        UrjaNetra replays the plant's own load, 15 minutes at a time, with solar power and a battery
        added. The battery stores spare solar power and cheap solar-hour power, and gives it back in
        peak hours.
      </p>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor={kwpId} className="block text-sm text-lichen">
            Solar array, kWp
          </label>
          <input
            id={kwpId}
            type="number"
            min={0}
            max={5000}
            step="any"
            inputMode="decimal"
            value={kwpText}
            onChange={(event) => setKwpText(event.target.value)}
            className={field}
          />
        </div>
        <div>
          <label htmlFor={batteryId} className="block text-sm text-lichen">
            Battery, kWh
          </label>
          <input
            id={batteryId}
            type="number"
            min={0}
            max={20000}
            step="any"
            inputMode="decimal"
            value={batteryText}
            onChange={(event) => setBatteryText(event.target.value)}
            className={field}
          />
        </div>
        <button
          type="submit"
          disabled={!valid || result.isFetching}
          className="min-h-11 rounded-control bg-field px-4 font-medium text-paper disabled:opacity-50 not-disabled:hover:bg-forest"
        >
          Calculate
        </button>
      </form>
      {result.error !== null && <LoadError error={result.error} />}
      {result.data !== undefined && <SolarResult result={result.data} />}
      <p className="max-w-[80ch] text-sm text-lichen">
        An average sunny day gives {upgrades.solar.kwh_per_kwp_per_day} kWh per kWp; weather and
        seasons are not modelled. Solar power the plant cannot use or store is lost, because export
        rules differ by state. Prices: {formatInr(upgrades.solar.cost_inr_per_kwp)} per kWp of solar
        and {formatInr(upgrades.battery.cost_inr_per_kwh)} per kWh of battery, which are team
        assumptions.
      </p>
    </section>
  );
}

function SolarResult({ result }: { result: SolarOptionDto }) {
  const figures = [
    { label: "Saving per year", value: formatInr(result.saving_inr_per_year) },
    { label: "Investment", value: formatInr(result.investment_inr) },
    { label: "Simple payback", value: formatPayback(result.payback_years) },
    { label: "CO₂ avoided per year", value: `${Math.round(result.co2_t_per_year)} t` },
  ];
  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 md:grid-cols-4">
        {figures.map((figure) => (
          <div key={figure.label}>
            <dt className="text-sm text-lichen">{figure.label}</dt>
            <dd className="font-display text-[24px] leading-8 font-semibold">{figure.value}</dd>
          </div>
        ))}
      </dl>
      <ul className="max-w-[80ch] list-disc space-y-1 pl-5">
        <li>
          Energy bought from the grid in these days: {formatKwh(result.grid_kwh_before)} without
          solar, {formatKwh(result.grid_kwh_after)} with it.
        </li>
        <li>
          Energy bought in peak hours: {formatKwh(result.peak_kwh_before)} without solar,{" "}
          {formatKwh(result.peak_kwh_after)} with it.
        </li>
        <li>
          The array would make {formatKwh(result.solar_kwh)}, of which the plant would use{" "}
          {formatKwh(result.solar_used_kwh)}.
        </li>
      </ul>
    </div>
  );
}

function period(upgrades: UpgradesDto): string {
  const from = formatPlantDate(plantMidnight(upgrades.from_date)).split(" ").slice(1).join(" ");
  const to = formatPlantDate(plantMidnight(upgrades.to_date)).split(" ").slice(1).join(" ");
  return `${from} to ${to}`;
}

/** Under a year in months, otherwise years with one decimal; nothing saved, no payback. */
function formatPayback(years: number | null): string {
  if (years === null) return "No saving";
  if (years < 1) {
    const months = Math.max(1, Math.round(years * MONTHS_PER_YEAR));
    return `${months} ${months === 1 ? "month" : "months"}`;
  }
  return `${years.toFixed(1)} years`;
}

function LoadError({ error }: { error: Error }) {
  return (
    <p
      role="alert"
      className="max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
    >
      {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
    </p>
  );
}
