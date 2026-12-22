import { ApiError, SERVER_UNREACHABLE } from "../api/client";
import { useSimControl } from "../api/queries";
import { Button } from "./Button";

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
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-control bg-mist p-3 text-sm">
      <p className="min-w-0 flex-1 basis-56 text-forest">
        {WHAT_THE_STORY_SHOWS[action]} Reset demo at the bottom brings the story back.
      </p>
      <Button disabled={control.isPending} onClick={() => control.mutate({ kind: "live" })}>
        {control.isPending ? "Switching to Live mode…" : "Try it in Live mode"}
      </Button>
      {control.error !== null && (
        <p role="alert" className="basis-full text-brick">
          {control.error instanceof ApiError ? control.error.message : SERVER_UNREACHABLE}
        </p>
      )}
    </div>
  );
}
