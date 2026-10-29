import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { simQueryKey, usePlant, useSim } from "../api/queries";
import type { AlertDto } from "../api/types";
import { useRole } from "../app/role";
import { ChatPreview } from "../components/ChatPreview";
import { alertTypeName, LANGUAGE_NAMES, replyText } from "../lib/alerts";
import { formatPlantDate, formatPlantTime } from "../lib/format";
import { SortableHeader } from "../components/SortableHeader";
import { useTableSort } from "../lib/sort";

export function AlertsPage() {
  const simQuery = useSim();
  const plant = usePlant();
  const { role } = useRole();
  const sim = simQuery.data;
  const log = useQuery({
    queryKey: simQueryKey(sim, "alerts", "log"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/alerts", { query: { as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? log.error;
  return (
    <div>
      <h1 className="font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
        Alerts
      </h1>
      <p className="mt-2 max-w-[72ch] text-lichen">
        What each person receives on WhatsApp. Choose a role at the top to see their messages, and
        reply as they would.
      </p>
      {error !== null ? (
        <p
          role="alert"
          className="mt-6 max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
        >
          {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
        </p>
      ) : sim === undefined ? (
        <div
          aria-busy="true"
          aria-label="Loading alerts"
          className="mt-6 h-[780px] max-w-[390px] rounded-device shimmer"
        />
      ) : (
        <div className="mt-6 grid gap-8 lg:grid-cols-[390px_minmax(0,1fr)]">
          {/* Keyed by role, so another role's phone opens in that person's own language. */}
          <ChatPreview key={role} sim={sim} role={role} plantName={plant.data?.name ?? ""} />
          <AlertLog alerts={log.data} />
        </div>
      )}
    </div>
  );
}

function AlertLog({ alerts }: { alerts: AlertDto[] | undefined }) {
  const { rows, sort, toggle } = useTableSort(alerts ?? [], {
    time: (alert) => alert.sent_ts,
    type: (alert) => alertTypeName(alert.alert_type),
    recipient: (alert) => roleName(alert.recipient_role),
    language: (alert) => LANGUAGE_NAMES[alert.sent_language],
    reply: (alert) => replyText(alert),
  });
  const header = { sort, onSort: toggle, className: "px-2 py-2" };
  return (
    <section aria-labelledby="alert-log" className="min-w-0">
      <h2 id="alert-log" className="font-display text-[21px] leading-7 font-semibold">
        Alert log
      </h2>
      <p className="mt-1 text-sm text-lichen">Every message sent so far, newest first.</p>
      {alerts === undefined ? (
        <div
          aria-busy="true"
          aria-label="Loading the alert log"
          className="mt-3 h-96 rounded-panel shimmer"
        />
      ) : alerts.length === 0 ? (
        <p className="mt-3 max-w-[72ch] text-lichen">No alerts have been sent yet.</p>
      ) : (
        <div
          // Focusable, so the log scrolls with the keyboard too.
          tabIndex={0}
          role="region"
          aria-label="Alert log table"
          className="mt-3 max-h-[780px] overflow-auto rounded-panel border border-rule bg-paper shadow-card"
        >
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-paper">
              <tr className="border-b border-rule text-lichen">
                <SortableHeader label="Time" sortKey="time" {...header} />
                <SortableHeader label="Type" sortKey="type" {...header} />
                <SortableHeader label="Recipient" sortKey="recipient" {...header} />
                <SortableHeader label="Language" sortKey="language" {...header} />
                <SortableHeader label="Reply" sortKey="reply" {...header} />
              </tr>
            </thead>
            <tbody>
              {rows.map((alert) => (
                <tr key={alert.id} className="border-b border-rule last:border-b-0">
                  <td className="px-2 py-2 align-top">
                    <span className="block">{formatPlantDate(alert.sent_ts)}</span>
                    <span className="text-lichen tabular-nums">
                      {formatPlantTime(alert.sent_ts)}
                    </span>
                  </td>
                  <td className="px-2 py-2 align-top">{alertTypeName(alert.alert_type)}</td>
                  <td className="px-2 py-2 align-top">{roleName(alert.recipient_role)}</td>
                  <td className="px-2 py-2 align-top">{LANGUAGE_NAMES[alert.sent_language]}</td>
                  <td
                    className={`px-2 py-2 align-top ${alert.reply_code === null ? "text-lichen" : ""}`}
                  >
                    {replyText(alert)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/** "maintenance" reads "Maintenance": the log names every recipient, not only the three roles. */
function roleName(role: string): string {
  return role.charAt(0).toUpperCase() + role.slice(1);
}
