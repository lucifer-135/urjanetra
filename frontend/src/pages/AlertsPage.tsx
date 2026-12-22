import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { apiGet } from "../api/client";
import { clockQuery, usePlant, useSim } from "../api/queries";
import type { AlertDto } from "../api/types";
import { ROLE_NAMES, useRole, type Role } from "../app/role";
import { ChatPreview } from "../components/ChatPreview";
import { LoadError } from "../components/LoadError";
import { OperatorTasks } from "../components/OperatorTasks";
import { PageHeader } from "../components/PageHeader";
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
    ...clockQuery(sim, "alerts", "log"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/alerts", { query: { as_of: sim?.now_ts } }),
  });

  const error = simQuery.error ?? log.error;
  return (
    <div>
      <PageHeader
        title="Alerts"
        description="The WhatsApp messages each person receives. Change the role at the top to reply as someone else."
      />
      {error !== null ? (
        <LoadError error={error} />
      ) : sim === undefined ? (
        <div
          aria-busy="true"
          aria-label="Loading alerts"
          className="h-[clamp(440px,calc(100dvh-22rem),780px)] max-w-[390px] rounded-device shimmer"
        />
      ) : (
        <>
          {role === "operator" && <OperatorTasks sim={sim} />}
          <div className="grid grid-cols-1 gap-8 lg:grid-cols-[390px_minmax(0,1fr)]">
            {/* Keyed by role, so another role's phone opens in that person's own language. */}
            <ChatPreview key={role} sim={sim} role={role} plantName={plant.data?.name ?? ""} />
            <AlertLog alerts={log.data} role={role} />
          </div>
        </>
      )}
    </div>
  );
}

function AlertLog({ alerts, role }: { alerts: AlertDto[] | undefined; role: Role }) {
  // The viewer's own messages first; everyone's are one tick away.
  const [everyone, setEveryone] = useState(false);
  const shown = (alerts ?? []).filter((alert) => everyone || alert.recipient_role === role);
  const { rows, sort, toggle } = useTableSort(shown, {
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
      <p className="mt-1 text-sm text-lichen">
        {everyone
          ? "Every message sent so far, newest first."
          : `Messages sent to the ${ROLE_NAMES[role]}, newest first.`}
      </p>
      <label className="mt-2 flex min-h-11 w-fit cursor-pointer items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={everyone}
          onChange={(event) => setEveryone(event.target.checked)}
          className="size-4 accent-forest"
        />
        Show messages to everyone
      </label>
      {alerts === undefined ? (
        <div
          aria-busy="true"
          aria-label="Loading the alert log"
          className="mt-3 h-96 rounded-panel shimmer"
        />
      ) : shown.length === 0 ? (
        <p className="mt-3 max-w-[72ch] text-lichen">
          {everyone
            ? "No alerts have been sent yet."
            : `No messages have been sent to the ${ROLE_NAMES[role]} yet.`}
        </p>
      ) : (
        <div
          // Focusable, so the log scrolls with the keyboard too.
          tabIndex={0}
          role="region"
          aria-label="Alert log table"
          className="mt-3 max-h-[max(420px,calc(100dvh-29rem))] overflow-auto rounded-panel border border-rule bg-paper shadow-card"
        >
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 z-10 bg-paper">
              <tr className="border-b border-rule text-lichen">
                <SortableHeader label="Time" sortKey="time" {...header} />
                <SortableHeader label="Type" sortKey="type" {...header} />
                <SortableHeader
                  label="Recipient"
                  sortKey="recipient"
                  {...header}
                  className={`px-2 py-2 ${everyone ? "" : "max-sm:hidden"}`}
                />
                <SortableHeader
                  label="Language"
                  sortKey="language"
                  {...header}
                  className="px-2 py-2 max-sm:hidden"
                />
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
                  <td className={`px-2 py-2 align-top ${everyone ? "" : "max-sm:hidden"}`}>
                    {roleName(alert.recipient_role)}
                  </td>
                  <td className="px-2 py-2 align-top max-sm:hidden">
                    {LANGUAGE_NAMES[alert.sent_language]}
                  </td>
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
