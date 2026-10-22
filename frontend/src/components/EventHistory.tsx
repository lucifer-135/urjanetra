import type { AuditEventDto } from "../api/types";
import { formatPlantDate, formatPlantTime } from "../lib/format";
import { eventDescription } from "../lib/recommendations";

/** Every event for an item: when, who, what happened and the reason (DESIGN.md section 9). */
export function EventHistory({ events }: { events: AuditEventDto[] }) {
  return (
    <ol aria-label="History" className="space-y-2 text-sm">
      {events.map((event) => {
        const reason = event.payload.reason;
        return (
          <li key={event.id} className="border-l-2 border-rule pl-3">
            <p>
              <span className="text-lichen">
                {formatPlantDate(event.ts_sim)}, {formatPlantTime(event.ts_sim)} ·{" "}
                {event.actor_name}
              </span>{" "}
              <span className="font-medium">{eventDescription(event)}</span>
            </p>
            {typeof reason === "string" && reason !== "" && <p>Reason: {reason}</p>}
          </li>
        );
      })}
    </ol>
  );
}
