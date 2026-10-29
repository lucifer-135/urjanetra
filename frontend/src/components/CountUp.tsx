import { useEffect, useRef, useState } from "react";
import { usePrefersReducedMotion } from "../lib/motion";

const DURATION_MS = 700;

// Fast at first, settling at the end.
function easeOut(progress: number): number {
  return 1 - (1 - progress) ** 3;
}

/**
 * A number that counts up when it first appears and glides to a new value when it changes, with a
 * short Field-tint flash (DESIGN.md section 13). Screen readers get the final value at once from
 * a hidden copy; the moving copy is hidden from them. With less motion asked for, the value is
 * shown straight away.
 */
export function CountUp({ value, format }: { value: number; format: (value: number) => string }) {
  const reduced = usePrefersReducedMotion();
  const [shown, setShown] = useState(reduced ? value : 0);
  const [changed, setChanged] = useState(false);
  const previous = useRef<number | null>(null);

  useEffect(() => {
    const from = previous.current;
    previous.current = value;
    // The first value is not a change; later values flash.
    if (from !== null && from !== value) setChanged(true);
    if (reduced) {
      setShown(value);
      return;
    }
    const start = from ?? 0;
    let began: number | null = null;
    let frame = window.requestAnimationFrame(function step(time) {
      began ??= time;
      const progress = Math.min(1, (time - began) / DURATION_MS);
      setShown(start + (value - start) * easeOut(progress));
      if (progress < 1) frame = window.requestAnimationFrame(step);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [value, reduced]);

  return (
    <span className="relative">
      <span
        aria-hidden
        data-testid="count-up"
        onAnimationEnd={() => setChanged(false)}
        className={`rounded-control tabular-nums ${changed ? "motion-safe:animate-value-flash" : ""}`}
      >
        {format(shown)}
      </span>
      <span className="sr-only">{format(value)}</span>
    </span>
  );
}
