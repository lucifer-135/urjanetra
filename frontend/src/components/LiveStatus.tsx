export type LiveState = "live" | "story" | "offline";

const WORDS: Record<LiveState, string> = {
  live: "Live data",
  story: "Story replay",
  offline: "Server unreachable",
};
// Phones get one word, so the plant name in the top bar keeps its room.
const SHORT_WORDS: Record<LiveState, string> = {
  live: "Live",
  story: "Replay",
  offline: "Offline",
};

const DOT_COLORS: Record<LiveState, string> = {
  live: "bg-status-live motion-safe:animate-live-pulse",
  story: "bg-status-watch",
  offline: "bg-status-critical",
};

/**
 * Whether the screens show live data (DESIGN.md section 6). The word carries the meaning, so the
 * dot is only a cue; it pulses only in Live mode and not for viewers who ask for less motion.
 */
export function LiveStatus({ state }: { state: LiveState }) {
  return (
    <p
      role="status"
      className={`flex items-center gap-2 text-sm whitespace-nowrap ${
        state === "offline" ? "font-medium text-status-critical" : "text-lichen"
      }`}
    >
      <span
        aria-hidden
        data-testid="live-dot"
        className={`size-2.5 shrink-0 rounded-full ${DOT_COLORS[state]}`}
      />
      <span className="sm:hidden">{SHORT_WORDS[state]}</span>
      <span className="hidden sm:inline">{WORDS[state]}</span>
    </p>
  );
}
