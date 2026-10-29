export type LiveState = "live" | "story" | "offline";

const WORDS: Record<LiveState, string> = {
  live: "Live data",
  story: "Story replay",
  offline: "Server unreachable",
};
// Below 1280 px one word is shown, so the plant name in the top bar keeps its room.
const SHORT_WORDS: Record<LiveState, string> = {
  live: "Live",
  story: "Replay",
  offline: "Offline",
};
const DOT_COLORS: Record<LiveState, string> = {
  live: "bg-field motion-safe:animate-live-pulse",
  story: "bg-lichen",
  offline: "bg-brick",
};

/**
 * Whether the screens show live data (DESIGN.md section 6). The words carry the meaning; the dot
 * is a second cue, and it pulses only in Live mode and not for viewers who ask for less motion.
 */
export function LiveStatus({ state, className = "" }: { state: LiveState; className?: string }) {
  return (
    <span
      role="status"
      className={`shrink-0 items-center gap-2 text-sm whitespace-nowrap print:hidden ${
        state === "offline" ? "font-medium text-brick" : "text-lichen"
      } ${className || "inline-flex"}`}
    >
      <span
        aria-hidden
        data-testid="live-dot"
        className={`size-2.5 shrink-0 rounded-full ${DOT_COLORS[state]}`}
      />
      <span className="xl:hidden">{SHORT_WORDS[state]}</span>
      <span className="hidden xl:inline">{WORDS[state]}</span>
    </span>
  );
}
