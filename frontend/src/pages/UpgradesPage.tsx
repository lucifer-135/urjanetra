import { useQuery } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import { apiGet } from "../api/client";
import { clockQuery, useSim } from "../api/queries";
import type { RetrofitDto, SolarOptionDto, UpgradesDto } from "../api/types";
import { Button } from "../components/Button";
import { LoadError } from "../components/LoadError";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { ProvenanceChip } from "../components/ProvenanceChip";
import { PanelSkeleton, Skeleton } from "../components/Skeleton";
import { formatInr, formatKwh, formatPlantDate, plantMidnight } from "../lib/format";

const DEFAULT_KWP = 200;
// The API's own limits (backend api/routers/upgrades.py).
const MAX_KWP = 5000;
const MAX_BATTERY_KWH = 20000;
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
  return (
    <div>
      <PageHeader title="Upgrade options" />
      {error !== null ? (
        <LoadError error={error} />
      ) : sim === undefined || upgrades.data === undefined ? (
        <PanelSkeleton label="Loading" />
      ) : (
        <div className="space-y-6">
          <Retrofits upgrades={upgrades.data} />
          <Solar upgrades={upgrades.data} asOf={sim.now_ts} />
        </div>
      )}
    </div>
  );
}

/** The quickest payback first; an upgrade that saves nothing comes last. */
function byPayback(retrofits: RetrofitDto[]): RetrofitDto[] {
  const years = (option: RetrofitDto) => option.payback_years ?? Number.POSITIVE_INFINITY;
  return [...retrofits].sort((a, b) => years(a) - years(b));
}

function Retrofits({ upgrades }: { upgrades: UpgradesDto }) {
  const longest = Math.max(...upgrades.retrofits.map((option) => option.payback_years ?? 0));
  return (
    <Panel
      title="Equipment upgrades"
      description={
        <>
          The quickest payback first. Each upgrade saves a share of the energy its machines used in
          the last {upgrades.days} days ({period(upgrades)}), at the price the plant paid for that
          energy. The yearly figures scale those days up to a year.
        </>
      }
    >
      <div className="overflow-x-auto">
        <table className="w-full text-sm sm:min-w-[680px] tabular-nums">
          <caption className="sr-only">Equipment upgrades and payback</caption>
          <thead className="text-left text-lichen">
            <tr className="border-b border-rule">
              <th scope="col" className="py-2 font-medium">
                Upgrade
              </th>
              <th scope="col" className="py-2 pl-3 text-right sm:pl-5 font-medium max-sm:hidden">
                Energy saved per year
              </th>
              <th scope="col" className="py-2 pl-3 text-right sm:pl-5 font-medium">
                Money saved per year
              </th>
              <th scope="col" className="py-2 pl-3 text-right sm:pl-5 font-medium max-sm:hidden">
                Cost
              </th>
              <th scope="col" className="py-2 pl-4 font-medium sm:w-1/4 sm:pl-8">
                Payback
              </th>
            </tr>
          </thead>
          <tbody>
            {byPayback(upgrades.retrofits).map((option) => (
              <tr key={option.code} className="border-b border-rule">
                <th scope="row" className="py-3 pr-4 text-left font-normal">
                  {option.name}
                  {/* A phone has room for three columns, so the cost stands under the name. */}
                  <span className="block text-lichen sm:hidden">
                    {formatInr(option.cost_inr)} to buy
                  </span>
                </th>
                <td className="py-2 pl-3 text-right sm:pl-5 max-sm:hidden">
                  {formatKwh(option.saving_kwh_per_year)}
                </td>
                <td className="py-2 pl-3 text-right sm:pl-5">
                  {formatInr(option.saving_inr_per_year)}
                </td>
                <td className="py-2 pl-3 text-right sm:pl-5 max-sm:hidden">
                  {formatInr(option.cost_inr)}
                </td>
                <td className="py-2 pl-4 sm:pl-8">
                  <span className="font-medium whitespace-nowrap">
                    {formatPayback(option.payback_years)}
                  </span>
                  {option.payback_years !== null && longest > 0 && (
                    <span aria-hidden className="mt-1 block h-1.5 rounded-chip bg-mist">
                      <span
                        className="block h-full rounded-chip bg-field"
                        style={{ width: `${(option.payback_years / longest) * 100}%` }}
                      />
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-4 flex max-w-[90ch] flex-wrap items-center gap-2 text-sm text-lichen">
        <ProvenanceChip kind="projected" />
        Costs and saving shares are team assumptions from typical published ranges, for a first
        look. Ask suppliers for quotes before deciding.
      </p>
    </Panel>
  );
}

function Solar({ upgrades, asOf }: { upgrades: UpgradesDto; asOf: number }) {
  const kwpId = useId();
  const batteryId = useId();
  const rangeId = useId();
  const [kwpText, setKwpText] = useState(String(DEFAULT_KWP));
  const [batteryText, setBatteryText] = useState("0");
  // The result for a typical array is there from the start, so the figures explain the form.
  const [sizes, setSizes] = useState({ kwp: DEFAULT_KWP, batteryKwh: 0 });
  const kwp = Number(kwpText);
  const batteryKwh = Number(batteryText);
  const valid =
    kwpText.trim() !== "" &&
    batteryText.trim() !== "" &&
    Number.isFinite(kwp) &&
    Number.isFinite(batteryKwh) &&
    kwp >= 0 &&
    kwp <= MAX_KWP &&
    batteryKwh >= 0 &&
    batteryKwh <= MAX_BATTERY_KWH &&
    kwp + batteryKwh > 0;

  const result = useQuery({
    queryKey: ["upgrades-solar", asOf, sizes],
    // While new sizes are calculated the last result stays, so the page does not jump.
    placeholderData: (previous) => previous,
    queryFn: () =>
      apiGet("/api/upgrades/solar", {
        query: { kwp: sizes.kwp, battery_kwh: sizes.batteryKwh, as_of: asOf },
      }),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) setSizes({ kwp, batteryKwh });
  }

  const field =
    "min-h-11 w-36 rounded-control border border-rule bg-paper px-2 hover:border-lichen";
  return (
    <Panel
      title="Rooftop solar and a battery"
      description="UrjaNetra replays the plant's own load, 15 minutes at a time, with solar power and a battery added. The battery stores spare solar power and cheap solar-hour power, and gives it back in peak hours."
    >
      <div className="space-y-5">
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor={kwpId} className="block text-sm text-lichen">
              Solar array, kWp
            </label>
            <input
              id={kwpId}
              type="number"
              min={0}
              max={MAX_KWP}
              step="any"
              inputMode="decimal"
              aria-invalid={!valid}
              aria-describedby={valid ? undefined : rangeId}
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
              max={MAX_BATTERY_KWH}
              step="any"
              inputMode="decimal"
              aria-invalid={!valid}
              aria-describedby={valid ? undefined : rangeId}
              value={batteryText}
              onChange={(event) => setBatteryText(event.target.value)}
              className={field}
            />
          </div>
          <Button type="submit" variant="primary" disabled={!valid || result.isFetching}>
            {result.isFetching ? "Calculating…" : "Calculate"}
          </Button>
          {!valid && (
            <p id={rangeId} role="status" className="basis-full text-sm text-brick">
              Enter 0 to {MAX_KWP.toLocaleString("en-IN")} kWp of solar and 0 to{" "}
              {formatKwh(MAX_BATTERY_KWH)} of battery, with at least one above 0.
            </p>
          )}
        </form>
        {result.error !== null && <LoadError error={result.error} />}
        {result.data !== undefined ? (
          <SolarResult result={result.data} />
        ) : (
          result.isFetching && <Skeleton className="h-40 rounded-control" />
        )}
        <p className="max-w-[80ch] text-sm text-lichen">
          An average sunny day gives {upgrades.solar.kwh_per_kwp_per_day} kWh per kWp; weather and
          seasons are not modelled. Solar power the plant cannot use or store is lost, because
          export rules differ by state. Prices: {formatInr(upgrades.solar.cost_inr_per_kwp)} per kWp
          of solar and {formatInr(upgrades.battery.cost_inr_per_kwh)} per kWh of battery, which are
          team assumptions.
        </p>
      </div>
    </Panel>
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
    <div className="space-y-5">
      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 md:grid-cols-4">
        {figures.map((figure) => (
          <div key={figure.label}>
            <dt className="text-sm text-lichen">{figure.label}</dt>
            <dd className="font-display text-[24px] leading-8 font-semibold">{figure.value}</dd>
          </div>
        ))}
      </dl>
      <div className="grid grid-cols-1 gap-x-12 gap-y-5 md:grid-cols-2">
        <BeforeAfter
          label="Energy bought from the grid"
          before={result.grid_kwh_before}
          after={result.grid_kwh_after}
        />
        <BeforeAfter
          label="Energy bought in peak hours"
          before={result.peak_kwh_before}
          after={result.peak_kwh_after}
        />
      </div>
      {result.solar_kwh > 0 && (
        <p>
          Over these days the array would make {formatKwh(result.solar_kwh)}, of which the plant
          would use {formatKwh(result.solar_used_kwh)}.
        </p>
      )}
    </div>
  );
}

/** Two bars on one scale: the plant as it is, and with the chosen sizes. */
function BeforeAfter({ label, before, after }: { label: string; before: number; after: number }) {
  const longest = Math.max(before, after);
  const rows = [
    { name: "Now", kwh: before, color: "bg-lichen" },
    { name: "With these sizes", kwh: after, color: "bg-field" },
  ];
  return (
    <div>
      <h3 className="font-medium">{label}</h3>
      <dl className="mt-2 space-y-2 text-sm tabular-nums">
        {rows.map((row) => (
          <div
            key={row.name}
            className="grid grid-cols-[7.5rem_minmax(0,1fr)_auto] items-center gap-x-3"
          >
            <dt className="text-lichen">{row.name}</dt>
            <dd className="order-last text-right">{formatKwh(row.kwh)}</dd>
            <dd aria-hidden className="h-3">
              <span
                className={`block h-full min-w-0.5 rounded-r-chip ${row.color}`}
                style={{ width: `${longest > 0 ? (row.kwh / longest) * 100 : 0}%` }}
              />
            </dd>
          </div>
        ))}
      </dl>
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
