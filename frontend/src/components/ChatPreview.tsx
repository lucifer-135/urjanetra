import { useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { simQueryKey, useAlertReply } from "../api/queries";
import type { AlertDto, SimStatusDto } from "../api/types";
import { ROLE_NAMES, type Role } from "../app/role";
import {
  LANGUAGE_NAMES,
  REPLY_CODES,
  REPLY_LABELS,
  type MessageLanguage,
  type ReplyCode,
} from "../lib/alerts";
import { formatPlantDate, formatPlantTime } from "../lib/format";
import { DecisionDialog } from "./DecisionDialog";
import { Toast } from "./Toast";
import { Skeleton } from "./Skeleton";

// Operators read their messages in Hindi; the supervisor and the owner read English (D16).
const SENT_LANGUAGE: Record<Role, MessageLanguage> = {
  owner: "en",
  supervisor: "en",
  operator: "hi",
};
const LANGUAGES: readonly MessageLanguage[] = ["en", "hi"];

type ChatPreviewProps = { sim: SimStatusDto; role: Role; plantName: string };

/**
 * The WhatsApp-style conversation one role receives, with numbered reply buttons under the
 * message that is waiting for a reply. The language switch changes only the message text.
 */
export function ChatPreview({ sim, role, plantName }: ChatPreviewProps) {
  const [language, setLanguage] = useState<MessageLanguage>(SENT_LANGUAGE[role]);
  const conversation = useQuery({
    queryKey: simQueryKey(sim, "alerts", role, language),
    queryFn: () => apiGet("/api/alerts", { query: { as_of: sim.now_ts, role, lang: language } }),
    // Switching the language keeps the old bubbles until the new text arrives.
    placeholderData: (previous) => previous,
  });
  const reply = useAlertReply();
  const [rejecting, setRejecting] = useState<AlertDto | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const clearToast = useCallback(() => setToast(null), []);
  const messagesRef = useRef<HTMLDivElement>(null);
  const languageName = useId();

  // Like a phone, the conversation opens at its newest message.
  useEffect(() => {
    const messages = messagesRef.current;
    if (messages !== null) messages.scrollTop = messages.scrollHeight;
  }, [conversation.data]);

  function send(alert: AlertDto, code: ReplyCode, reason?: string) {
    reply.mutate(
      { alertId: alert.id, code, reason },
      {
        onSuccess: (result) => {
          setRejecting(null);
          setToast(result.message);
        },
      },
    );
  }

  // The API lists the newest first; a chat reads from the oldest down.
  const messages = [...(conversation.data ?? [])].reverse();
  const latestWithReplies = messages.findLast((alert) => alert.reply_kind !== "none");
  const waiting = latestWithReplies?.reply_code === null ? latestWithReplies : undefined;
  const replyError = reply.error === null ? null : messageOf(reply.error);

  return (
    <div>
      <fieldset className="mb-3 flex items-center gap-3">
        <legend className="float-left mr-3 text-sm text-lichen">Message language</legend>
        <div className="flex rounded-control border border-rule bg-paper p-0.5">
          {LANGUAGES.map((option) => (
            <label
              key={option}
              className="flex min-h-11 cursor-pointer items-center rounded-control px-4 text-sm font-medium text-forest has-checked:bg-forest has-checked:text-paper has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-forest not-has-checked:hover:bg-mist"
            >
              <input
                type="radio"
                name={languageName}
                value={option}
                checked={language === option}
                onChange={() => setLanguage(option)}
                className="sr-only"
              />
              {LANGUAGE_NAMES[option]}
            </label>
          ))}
        </div>
      </fieldset>
      <figure className="w-full max-w-[390px]">
        <div className="flex h-[640px] flex-col overflow-hidden rounded-device border-8 border-forest bg-mist md:h-[780px]">
          <div className="bg-forest px-4 pt-2 pb-3 text-paper">
            <p className="font-display text-base font-semibold">UrjaNetra alerts</p>
            <p className="text-sm text-paper/80">{plantName}</p>
          </div>
          <div
            ref={messagesRef}
            // Focusable, so the conversation scrolls with the keyboard too.
            tabIndex={0}
            role="region"
            aria-label="Conversation"
            className="flex-1 overflow-y-auto px-3 py-4"
          >
            {conversation.error !== null ? (
              <p role="alert" className="text-brick">
                {messageOf(conversation.error)}
              </p>
            ) : conversation.data === undefined ? (
              <div aria-busy="true" aria-label="Loading the messages" className="space-y-3">
                <Skeleton className="h-24 w-4/5 rounded-panel" />
                <Skeleton className="h-24 w-4/5 rounded-panel" />
              </div>
            ) : messages.length === 0 ? (
              <p className="text-sm text-lichen">
                No alerts have been sent to the {ROLE_NAMES[role]} yet.
              </p>
            ) : (
              <ol aria-label={`Messages to the ${ROLE_NAMES[role]}`} className="space-y-3">
                {messages.map((alert, index) => (
                  <MessageItem
                    key={alert.id}
                    alert={alert}
                    newDate={
                      index === 0 ||
                      formatPlantDate(messages[index - 1].sent_ts) !==
                        formatPlantDate(alert.sent_ts)
                    }
                    replies={
                      alert === waiting && alert.reply_kind !== "none" ? (
                        <ReplyButtons
                          kind={alert.reply_kind}
                          story={sim.mode === "story"}
                          pending={reply.isPending}
                          error={rejecting === null ? replyError : null}
                          onReply={(code) => {
                            if (alert.reply_kind === "approval" && code === "2") {
                              reply.reset();
                              setRejecting(alert);
                            } else {
                              send(alert, code);
                            }
                          }}
                        />
                      ) : null
                    }
                  />
                ))}
              </ol>
            )}
          </div>
        </div>
        <figcaption className="mt-3 max-w-[72ch] text-sm text-lichen">
          This is a preview of the WhatsApp message. No real message was sent.
        </figcaption>
      </figure>
      <DecisionDialog
        open={rejecting !== null}
        onOpenChange={(open) => {
          if (!open) setRejecting(null);
        }}
        title="Reply 2: Reject"
        description={replyError ?? undefined}
        reasonLabel="Why are you rejecting this? The reason is sent with your reply and saved in the history."
        confirmLabel="Reject"
        pending={reply.isPending}
        onConfirm={(reason) => {
          if (rejecting !== null) send(rejecting, "2", reason ?? undefined);
        }}
      />
      <Toast message={toast} onDone={clearToast} />
    </div>
  );
}

type MessageItemProps = { alert: AlertDto; newDate: boolean; replies: ReactNode };

function MessageItem({ alert, newDate, replies }: MessageItemProps) {
  return (
    <li className="space-y-3">
      {newDate && (
        <p className="mx-auto w-fit rounded-chip bg-paper/80 px-2 py-0.5 text-xs text-lichen">
          {formatPlantDate(alert.sent_ts)}
        </p>
      )}
      <div className="mr-8 rounded-panel rounded-tl-chip border border-rule bg-paper px-3 py-2 shadow-card">
        <p lang={alert.language} className="whitespace-pre-line">
          {alert.body}
        </p>
        <p className="mt-1 text-right text-xs text-lichen">{formatPlantTime(alert.sent_ts)}</p>
      </div>
      {replies}
      {alert.reply_code !== null && alert.reply_kind !== "none" && (
        <div className="ml-auto w-fit min-w-24 rounded-panel rounded-tr-chip bg-field-tint px-3 py-2">
          <p className="text-base font-semibold">
            <span className="sr-only">Reply </span>
            {alert.reply_code}
          </p>
          <p className="text-xs text-lichen">
            {REPLY_LABELS[alert.reply_kind][alert.reply_code]}
            {alert.reply_ts !== null && `, ${formatPlantTime(alert.reply_ts)}`}
          </p>
        </div>
      )}
    </li>
  );
}

type ReplyButtonsProps = {
  kind: "approval" | "operator";
  story: boolean;
  pending: boolean;
  error: string | null;
  onReply: (code: ReplyCode) => void;
};

function ReplyButtons({ kind, story, pending, error, onReply }: ReplyButtonsProps) {
  return (
    <div className="mr-8 space-y-2">
      <div role="group" aria-label="Reply" className="grid gap-1">
        {REPLY_CODES.map((code) => (
          <button
            key={code}
            type="button"
            disabled={story || pending}
            onClick={() => onReply(code)}
            className="min-h-11 rounded-control border border-rule bg-paper px-3 text-left font-medium text-forest disabled:cursor-not-allowed disabled:opacity-50 not-disabled:hover:border-lichen not-disabled:hover:bg-mist"
          >
            {`${code} ${REPLY_LABELS[kind][code]}`}
          </button>
        ))}
      </div>
      {/* Story mode replays the story's own outcomes; a reply changes the plant, so it needs
          Live mode, as a decision on the Approvals screen does. */}
      {story && (
        <p className="text-sm text-lichen">
          The story shows its own replies. Switch to Live mode to reply.
        </p>
      )}
      {error !== null && (
        <p role="alert" className="text-sm text-brick">
          {error}
        </p>
      )}
    </div>
  );
}

function messageOf(error: Error): string {
  return error instanceof ApiError ? error.message : SERVER_UNREACHABLE;
}
