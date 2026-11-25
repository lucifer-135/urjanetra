import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { simQueryKey, useAlertReply } from "../api/queries";
import type { SimStatusDto } from "../api/types";
import { alertTypeName, awaitsReply, REPLY_CODES, REPLY_LABELS } from "../lib/alerts";
import { formatPlantDate, formatPlantTime } from "../lib/format";
import { LiveModeOffer } from "./LiveModeOffer";
import { Skeleton } from "./Skeleton";

/**
 * The operator's open instructions from the last day, each with its reply buttons, so the
 * operator does not have to find them in the conversation. The messages stay in Hindi, the
 * language they were sent in.
 */
export function OperatorTasks({ sim }: { sim: SimStatusDto }) {
  const titleId = useId();
  // The same query as the operator's conversation in Hindi, so the two share one request.
  const messages = useQuery({
    queryKey: simQueryKey(sim, "alerts", "operator", "hi"),
    queryFn: () =>
      apiGet("/api/alerts", { query: { as_of: sim.now_ts, role: "operator", lang: "hi" } }),
  });
  const reply = useAlertReply();
  const [answered, setAnswered] = useState<string | null>(null);
  const story = sim.mode === "story";
  const tasks = (messages.data ?? []).filter(
    (alert) => alert.reply_kind === "operator" && awaitsReply(alert, sim.now_ts),
  );

  return (
    <section
      aria-labelledby={titleId}
      className="mt-6 max-w-[72ch] rounded-panel border border-rule bg-paper p-5 shadow-card"
    >
      <h2 id={titleId} className="font-display text-[21px] leading-7 font-semibold">
        Your tasks
      </h2>
      <p className="mt-1 text-sm text-lichen">
        Instructions from the last 24 hours that wait for your reply. You can also reply on
        WhatsApp.
      </p>
      {messages.error !== null ? (
        <p role="alert" className="mt-3 text-brick">
          {messages.error instanceof ApiError ? messages.error.message : SERVER_UNREACHABLE}
        </p>
      ) : messages.data === undefined ? (
        <Skeleton className="mt-3 h-24 rounded-panel" />
      ) : tasks.length === 0 ? (
        <p className="mt-3 text-lichen">No tasks are waiting for your reply.</p>
      ) : (
        <ul className="mt-3 space-y-4">
          {tasks.map((task) => (
            <li key={task.id} className="border-t border-rule pt-3">
              <p className="text-sm text-lichen">
                {alertTypeName(task.alert_type)}, {formatPlantDate(task.sent_ts)},{" "}
                {formatPlantTime(task.sent_ts)}
              </p>
              <p lang={task.language} className="mt-1 whitespace-pre-line">
                {task.body}
              </p>
              <div role="group" aria-label="Reply" className="mt-2 flex flex-wrap gap-2">
                {REPLY_CODES.map((code) => (
                  <button
                    key={code}
                    type="button"
                    disabled={story || reply.isPending}
                    onClick={() =>
                      reply.mutate(
                        { alertId: task.id, code },
                        { onSuccess: (result) => setAnswered(result.message) },
                      )
                    }
                    className="min-h-11 rounded-control border border-rule bg-paper px-3 font-medium text-forest disabled:cursor-not-allowed disabled:opacity-50 not-disabled:hover:border-lichen not-disabled:hover:bg-mist"
                  >
                    {`${code} ${REPLY_LABELS.operator[code]}`}
                  </button>
                ))}
              </div>
            </li>
          ))}
        </ul>
      )}
      {story && tasks.length > 0 && (
        <div className="mt-3">
          <LiveModeOffer action="reply" />
        </div>
      )}
      {answered !== null && (
        <p role="status" className="mt-3 text-field">
          {answered}
        </p>
      )}
      {reply.error !== null && (
        <p role="alert" className="mt-3 text-brick">
          {reply.error instanceof ApiError ? reply.error.message : SERVER_UNREACHABLE}
        </p>
      )}
    </section>
  );
}
