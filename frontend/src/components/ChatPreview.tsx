import { useQuery } from "@tanstack/react-query";
import { useCallback, useState, type ReactNode } from "react";
import { ApiError, apiGet, SERVER_UNREACHABLE } from "../api/client";
import { simQueryKey, useAlertReply } from "../api/queries";
import type { AlertDto, SimStatusDto } from "../api/types";
import { ROLE_NAMES, type Role } from "../app/role";
import {
  dashboardDecision,
  LANGUAGE_NAMES,
  REPLY_CODES,
  REPLY_LABELS,
  type MessageLanguage,
  type ReplyCode,
} from "../lib/alerts";
import { formatPlantDate, formatPlantTime } from "../lib/format";
import { Button } from "./Button";
import { DecisionDialog } from "./DecisionDialog";
import { Segmented } from "./Segmented";
import { Toast } from "./Toast";
import { Skeleton } from "./Skeleton";
import { LiveModeOffer } from "./LiveModeOffer";

// Operators read their messages in Hindi; the supervisor and the owner read English (D16).
const SENT_LANGUAGE: Record<Role, MessageLanguage> = {
  owner: "en",
  supervisor: "en",
  operator: "hi",
};
const LANGUAGES: readonly { value: MessageLanguage; label: string }[] = [
  { value: "en", label: LANGUAGE_NAMES.en },
  { value: "hi", label: LANGUAGE_NAMES.hi },
];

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
  // A request already decided on the dashboard needs no reply, so it does not hide an older one.
  const latestWithReplies = messages.findLast(
    (alert) => alert.reply_kind !== "none" && dashboardDecision(alert) === null,
  );
  const waiting = latestWithReplies?.reply_code === null ? latestWithReplies : undefined;
  const replyError = reply.error === null ? null : messageOf(reply.error);

  return (
    <div>
      <figure className="w-full max-w-[390px]">
        {/* No taller than the room between the top bar and the demo dock, so the newest message and
            its reply buttons are in view without scrolling the page. */}
        <div className="flex h-[clamp(440px,calc(100dvh-22rem),780px)] flex-col overflow-hidden rounded-device border-8 border-forest bg-mist">
          <div className="flex items-center justify-between gap-3 bg-forest px-3 pt-1 pb-2 text-sm text-paper">
            <div className="min-w-0">
              <p className="truncate font-display text-base font-semibold">UrjaNetra alerts</p>
              <p className="truncate text-paper/80">{plantName}</p>
            </div>
            <Segmented
              legend="Message language"
              options={LANGUAGES}
              value={language}
              onChange={setLanguage}
            />
          </div>
          <div
            // Focusable, so the conversation scrolls with the keyboard too.
            tabIndex={0}
            role="region"
            aria-label="Conversation"
            // Like a phone, the conversation opens at its newest message. A reversed list scrolls
            // from its end, so that message stays in view while the text grows, as it does when
            // the web font arrives, and a reader who scrolled up keeps their place.
            className="flex flex-1 flex-col-reverse overflow-y-auto px-3 py-4"
          >
            {/* The margin keeps a short conversation at the top. */}
            <div className="mb-auto">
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
  const decided = dashboardDecision(alert);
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
      {decided !== null && (
        <p className="mx-auto w-fit rounded-chip bg-field-tint px-2 py-1 text-xs text-forest">
          {decided}. No reply is needed.
        </p>
      )}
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
          <Button
            key={code}
            variant={code === "1" ? "primary" : "secondary"}
            disabled={story || pending}
            onClick={() => onReply(code)}
            className="text-left"
          >
            {`${code} ${REPLY_LABELS[kind][code]}`}
          </Button>
        ))}
      </div>
      {/* Story mode replays the story's own outcomes; a reply changes the plant, so it needs
          Live mode, as a decision on the Approvals screen does. */}
      {story && <LiveModeOffer action="reply" />}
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
