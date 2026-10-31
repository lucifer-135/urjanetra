import * as Dialog from "@radix-ui/react-dialog";
import { Pause, Play, X } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { ApiError, SERVER_UNREACHABLE } from "../api/client";
import { useSim, useSimControl, type SimMove } from "../api/queries";
import type { SimStatusDto } from "../api/types";
import { formatSimDay } from "../lib/format";
import { DecisionDialog } from "./DecisionDialog";

// Play moves the story a day, or the live plant an hour, every 2 seconds.
const PLAY_STEP_MS = 2_000;
const PLAY_LIVE_MINUTES = 60;
// +1 day runs as 3-hour steps. One request for a whole day kept the hosted demo busy for half
// a minute with nothing moving. One-hour steps moved the screens every 3 seconds but took 80
// seconds in all there, because each step has a fixed cost and the open screens fetch their
// data again after every step.
const HOURS_PER_DAY = 24;
const HOURS_PER_DAY_STEP = 3;
// The scrubber seeks once the day has stopped changing, not on every day it passes.
const SCRUB_SETTLE_MS = 300;

const BUTTON =
  "min-h-11 shrink-0 rounded-control border border-rule bg-paper px-3 font-medium text-forest disabled:cursor-not-allowed disabled:opacity-50 not-disabled:hover:border-lichen not-disabled:hover:bg-mist";

/**
 * The presenter's controls for the simulated clock (DESIGN.md sections 6 and 9): a bar along the
 * bottom from 768 px, and on phones a "Day 66" button that opens the same controls as a sheet.
 */
export function DemoDock() {
  const sim = useSim().data;
  if (sim === undefined) return null;
  return <Dock sim={sim} />;
}

function Dock({ sim }: { sim: SimStatusDto }) {
  const control = useSimControl();
  const { mutate, mutateAsync, isPending } = control;
  const [playing, setPlaying] = useState(false);
  // Hours done of a +1 day run, or null when none is running.
  const [dayHoursDone, setDayHoursDone] = useState<number | null>(null);
  const dayRun = useRef<{ stopped: boolean } | null>(null);
  const [resetting, setResetting] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const story = sim.mode === "story";
  const atEnd = story && sim.day >= sim.total_days;

  useEffect(() => {
    if (!playing || isPending) return;
    const timer = window.setTimeout(() => {
      const move: SimMove = story
        ? { kind: "seek", day: sim.day + 1 }
        : { kind: "step", minutes: PLAY_LIVE_MINUTES };
      mutate(move, {
        onSuccess: (status) => {
          if (status.mode === "story" && status.day >= status.total_days) setPlaying(false);
        },
        onError: () => setPlaying(false),
      });
    }, PLAY_STEP_MS);
    return () => window.clearTimeout(timer);
  }, [playing, isPending, story, sim.day, mutate]);

  const stopDay = useCallback(() => {
    if (dayRun.current !== null) dayRun.current.stopped = true;
    dayRun.current = null;
    setDayHoursDone(null);
  }, []);

  // Leaving the page stops a +1 day run.
  useEffect(() => stopDay, [stopDay]);

  async function runDay() {
    setPlaying(false);
    const run = { stopped: false };
    dayRun.current = run;
    setDayHoursDone(0);
    try {
      for (
        let hours = HOURS_PER_DAY_STEP;
        hours <= HOURS_PER_DAY && !run.stopped;
        hours += HOURS_PER_DAY_STEP
      ) {
        await mutateAsync({ kind: "step", minutes: HOURS_PER_DAY_STEP * 60 });
        if (!run.stopped) setDayHoursDone(hours);
      }
    } catch {
      // The run stops at the failed hour; the dock shows the error from the mutation.
    } finally {
      if (dayRun.current === run) stopDay();
    }
  }

  // Any other control stops playback and a +1 day run, so the clock goes where the presenter
  // sent it.
  const move = useCallback(
    (next: SimMove) => {
      setPlaying(false);
      stopDay();
      mutate(next);
    },
    [mutate, stopDay],
  );

  function openReset() {
    setPlaying(false);
    stopDay();
    setSheetOpen(false);
    setResetting(true);
  }

  const controls: ControlsProps = {
    sim,
    playing: playing && !atEnd,
    busy: isPending || dayHoursDone !== null,
    stepping: isPending && control.variables?.kind === "step",
    switchingToLive: isPending && control.variables?.kind === "live",
    dayHoursDone,
    seekingDay: isPending && control.variables?.kind === "seek" ? control.variables.day : null,
    error: control.error === null ? null : messageOf(control.error),
    onPlay: () => {
      stopDay();
      setPlaying((now) => !now);
    },
    onDay: () => (dayHoursDone === null ? void runDay() : stopDay()),
    onMove: move,
    onReset: openReset,
  };

  return (
    <>
      <section
        aria-label="Demo controls"
        className="fixed inset-x-0 bottom-0 z-40 hidden h-14 border-t border-rule bg-paper md:block"
      >
        <DockControls {...controls} layout="bar" />
      </section>
      <Dialog.Root open={sheetOpen} onOpenChange={setSheetOpen}>
        <Dialog.Trigger className="fixed right-4 bottom-[72px] z-30 min-h-11 rounded-control border border-forest bg-forest px-4 font-medium text-paper shadow-md md:hidden hover:bg-forest/90">
          Day {sim.day}
        </Dialog.Trigger>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-50 bg-forest/40 md:hidden data-[state=closed]:animate-overlay-out data-[state=open]:animate-overlay-in" />
          <Dialog.Content
            aria-describedby={undefined}
            className="fixed inset-x-0 bottom-0 z-50 max-h-[85vh] overflow-y-auto rounded-t-panel border-t border-rule bg-paper p-4 shadow-lg md:hidden data-[state=closed]:animate-sheet-out data-[state=open]:animate-sheet-in"
          >
            <div className="mb-3 flex items-center justify-between">
              <Dialog.Title className="font-display text-base font-semibold">
                Demo controls
              </Dialog.Title>
              <Dialog.Close aria-label="Close" className={BUTTON}>
                <X aria-hidden size={20} />
              </Dialog.Close>
            </div>
            <DockControls {...controls} layout="sheet" />
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      <DecisionDialog
        open={resetting}
        onOpenChange={setResetting}
        title="Reset the demo?"
        description={resetDescription(sim)}
        confirmLabel="Reset demo"
        cancelLabel="Keep current state"
        pending={isPending}
        onConfirm={() => mutate({ kind: "reset" }, { onSuccess: () => setResetting(false) })}
      />
    </>
  );
}

function resetDescription(sim: SimStatusDto): string {
  const back = "The demo goes back to the seeded story, for everyone viewing it.";
  return sim.mode === "live"
    ? `Story mode comes back only with a reset. ${back} Decisions and replies made in Live mode are removed.`
    : back;
}

type ControlsProps = {
  sim: SimStatusDto;
  playing: boolean;
  busy: boolean;
  stepping: boolean;
  switchingToLive: boolean;
  /** Hours done of a +1 day run, or null when none is running. */
  dayHoursDone: number | null;
  /** The day a seek is on its way to, shown on the scrubber until the server answers. */
  seekingDay: number | null;
  error: string | null;
  onPlay: () => void;
  /** Starts a +1 day run, or stops the one running. */
  onDay: () => void;
  onMove: (move: SimMove) => void;
  onReset: () => void;
};

function DockControls({
  sim,
  playing,
  busy,
  stepping,
  switchingToLive,
  dayHoursDone,
  seekingDay,
  error,
  onPlay,
  onDay,
  onMove,
  onReset,
  layout,
}: ControlsProps & { layout: "bar" | "sheet" }) {
  const story = sim.mode === "story";
  const bar = layout === "bar";
  const seek = useCallback((day: number) => onMove({ kind: "seek", day }), [onMove]);

  return (
    <div
      className={
        bar ? "relative flex h-full items-center gap-3 px-4" : "flex flex-col items-stretch gap-4"
      }
    >
      {(error !== null || stepping || switchingToLive || dayHoursDone !== null) && (
        <div className={bar ? "absolute bottom-full left-4 mb-2 max-w-[72ch]" : undefined}>
          {error !== null ? (
            <p role="alert" className="rounded-panel border border-brick bg-paper p-3 text-brick">
              {error}
            </p>
          ) : (
            <p role="status" className="rounded-panel border border-rule bg-paper p-3 shadow-card">
              {switchingToLive
                ? "Switching to Live mode. This can take a few seconds."
                : dayHoursDone !== null
                  ? `Running the plant forward a day: ${dayHoursDone} of ${HOURS_PER_DAY} hours done.`
                  : "Running the plant forward. This can take a few seconds."}
            </p>
          )}
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <ModeSwitch story={story} onLive={() => onMove({ kind: "live" })} onStory={onReset} />
        <button
          type="button"
          onClick={onPlay}
          disabled={story && sim.day >= sim.total_days}
          className={`${BUTTON} flex items-center gap-2`}
        >
          {playing ? <Pause aria-hidden size={18} /> : <Play aria-hidden size={18} />}
          {playing ? "Pause" : "Play"}
        </button>
        {!story && (
          <>
            <button
              type="button"
              disabled={busy}
              onClick={() => onMove({ kind: "step", minutes: 60 })}
              className={BUTTON}
            >
              +1 hour
            </button>
            <button
              type="button"
              // While a day runs, this button stops it.
              disabled={busy && dayHoursDone === null}
              onClick={onDay}
              className={BUTTON}
            >
              {dayHoursDone === null ? "+1 day" : "Stop"}
            </button>
          </>
        )}
      </div>
      <Scrubber sim={sim} seekingDay={seekingDay} onSeek={seek} />
      <p className="shrink-0 font-medium whitespace-nowrap tabular-nums">
        {formatSimDay(sim.day, sim.total_days)}
      </p>
      <div className={`flex flex-wrap items-center gap-2 ${bar ? "ml-auto" : ""}`}>
        <ChapterMenu sim={sim} layout={layout} onSeek={seek} />
        <button
          type="button"
          onClick={onReset}
          className="min-h-11 shrink-0 rounded-control border border-brick bg-paper px-3 font-medium text-brick not-disabled:hover:bg-brick/5"
        >
          Reset demo
        </button>
      </div>
    </div>
  );
}

function ModeSwitch({
  story,
  onLive,
  onStory,
}: {
  story: boolean;
  onLive: () => void;
  onStory: () => void;
}) {
  const name = useId();
  const options = [
    { value: "story", label: "Story", checked: story, choose: onStory },
    { value: "live", label: "Live", checked: !story, choose: onLive },
  ];
  return (
    <fieldset className="flex shrink-0 rounded-control border border-rule bg-paper p-0.5">
      <legend className="sr-only">Mode</legend>
      {options.map((option) => (
        <label
          key={option.value}
          className="flex min-h-10 cursor-pointer items-center rounded-control px-3 font-medium text-forest has-checked:bg-forest has-checked:text-paper has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-forest not-has-checked:hover:bg-mist"
        >
          {/* Controlled by the server's mode: choosing Live branches the story, and choosing
              Story asks for a reset first, so neither radio changes until the server agrees. */}
          <input
            type="radio"
            name={name}
            value={option.value}
            checked={option.checked}
            onChange={option.choose}
            className="sr-only"
          />
          {option.label}
        </label>
      ))}
    </fieldset>
  );
}

type ScrubberProps = {
  sim: SimStatusDto;
  seekingDay: number | null;
  onSeek: (day: number) => void;
};

function Scrubber({ sim, seekingDay, onSeek }: ScrubberProps) {
  const [draft, setDraft] = useState<number | null>(null);
  const live = sim.mode === "live";
  const span = Math.max(1, sim.total_days - 1);

  useEffect(() => {
    if (draft === null) return;
    const timer = window.setTimeout(() => {
      onSeek(draft);
      setDraft(null);
    }, SCRUB_SETTLE_MS);
    return () => window.clearTimeout(timer);
  }, [draft, onSeek]);

  const day = draft ?? seekingDay ?? sim.day;
  return (
    // In Live mode the scrubber only shows where the clock is, so below 1024 px it gives its room
    // to the step buttons and the "Day 66 of 112" label tells the position instead.
    <div className={`relative min-w-24 flex-1 ${live ? "hidden lg:block" : ""}`}>
      <input
        type="range"
        min={1}
        max={sim.total_days}
        step={1}
        value={day}
        disabled={live}
        aria-label="Simulated day"
        aria-valuetext={formatSimDay(day, sim.total_days)}
        title={live ? "In Live mode the clock only moves forward." : undefined}
        onChange={(event) => setDraft(Number(event.target.value))}
        className="relative z-10 h-11 w-full cursor-pointer accent-forest disabled:cursor-not-allowed"
      />
      {/* Chapter ticks under the track. The 8 px insets follow the range thumb's half width. */}
      {sim.chapters.map((chapter) => (
        <span
          key={chapter.day}
          aria-hidden
          className="absolute top-1/2 mt-2 h-2 w-0.5 -translate-x-1/2 bg-molten"
          style={{ left: `calc(8px + (100% - 16px) * ${(chapter.day - 1) / span})` }}
        />
      ))}
    </div>
  );
}

function ChapterMenu({
  sim,
  layout,
  onSeek,
}: {
  sim: SimStatusDto;
  layout: "bar" | "sheet";
  onSeek: (day: number) => void;
}) {
  const [open, setOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const live = sim.mode === "live";

  function close() {
    setOpen(false);
    toggleRef.current?.focus();
  }

  return (
    <div className={layout === "bar" ? "relative" : "w-full"}>
      <button
        ref={toggleRef}
        type="button"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpen((now) => !now)}
        className={BUTTON}
      >
        Chapters
      </button>
      {open && (
        <div
          id={menuId}
          onKeyDown={(event) => {
            if (event.key === "Escape") close();
          }}
          className={
            layout === "bar"
              ? "absolute right-0 bottom-full mb-2 w-[min(92vw,440px)] rounded-panel border border-rule bg-paper p-2 shadow-lg"
              : "mt-2"
          }
        >
          {live && (
            <p className="px-2 py-1 text-sm text-lichen">
              Chapters replay the story. Reset the demo to return to Story mode.
            </p>
          )}
          <ul aria-label="Chapters">
            {sim.chapters.map((chapter) => (
              <li key={chapter.day}>
                <button
                  type="button"
                  disabled={live}
                  aria-current={chapter.day === sim.day ? "step" : undefined}
                  onClick={() => {
                    onSeek(chapter.day);
                    close();
                  }}
                  className="min-h-11 w-full rounded-control px-2 py-1 text-left hover:bg-mist disabled:cursor-not-allowed disabled:opacity-50 aria-[current=step]:font-semibold"
                >
                  {`Day ${chapter.day}: ${chapter.title}`}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function messageOf(error: Error): string {
  return error instanceof ApiError ? error.message : SERVER_UNREACHABLE;
}
