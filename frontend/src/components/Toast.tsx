import { useEffect } from "react";

const SHOW_MS = 6_000;

/** Confirms an action with the same verb as its button, then goes away by itself. */
export function Toast({ message, onDone }: { message: string | null; onDone: () => void }) {
  useEffect(() => {
    if (message === null) return;
    const timer = window.setTimeout(onDone, SHOW_MS);
    return () => window.clearTimeout(timer);
  }, [message, onDone]);

  // Above the demo dock, and on phones above the tab bar and the dock's button.
  return (
    <div
      role="status"
      aria-live="polite"
      className="pointer-events-none fixed inset-x-4 bottom-32 z-50 flex justify-center md:bottom-20"
    >
      {message !== null && (
        <p className="pointer-events-auto max-w-[72ch] rounded-panel bg-forest px-4 py-3 text-paper shadow-lg motion-safe:animate-toast-in">
          {message}
        </p>
      )}
    </div>
  );
}
