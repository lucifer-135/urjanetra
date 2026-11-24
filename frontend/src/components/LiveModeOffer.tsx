import { ApiError, SERVER_UNREACHABLE } from "../api/client";
import { useSimControl } from "../api/queries";

const WHAT_THE_STORY_SHOWS = {
  decide: "The story shows its own decisions. To decide yourself, switch to Live mode.",
  reply: "The story shows its own replies. To reply yourself, switch to Live mode.",
} as const;

/**
 * Story mode replays the story's own decisions and replies, so the buttons beside this stay off.
 * The offer puts the way to try them where the visitor is looking, not only in the demo dock.
 */
export function LiveModeOffer({ action }: { action: keyof typeof WHAT_THE_STORY_SHOWS }) {
  const control = useSimControl();
  return (
    <div className="space-y-2 rounded-panel border border-rule bg-mist/60 p-3 text-sm">
      <p className="text-forest">
        {WHAT_THE_STORY_SHOWS[action]} Reset demo at the bottom brings the story back.
      </p>
      <button
        type="button"
        disabled={control.isPending}
        onClick={() => control.mutate({ kind: "live" })}
        className="min-h-11 rounded-control border border-forest bg-paper px-4 py-2 font-medium text-forest disabled:cursor-not-allowed disabled:opacity-50 not-disabled:hover:bg-mist"
      >
        {control.isPending ? "Switching to Live mode…" : "Try it in Live mode"}
      </button>
      {control.error !== null && (
        <p role="alert" className="text-brick">
          {control.error instanceof ApiError ? control.error.message : SERVER_UNREACHABLE}
        </p>
      )}
    </div>
  );
}
