import { useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { GLOSSARY, type GlossaryName } from "../lib/glossary";

// The explanation box keeps this far from the window's edges, so it never makes a phone scroll
// sideways.
const EDGE_PX = 16;
const GAP_PX = 6;
const MAX_WIDTH_PX = 288;
// Room the box needs below the word; with less, it opens above the word.
const ROOM_BELOW_PX = 140;

/**
 * A technical word with its plain explanation. A tooltip opens only on hover, which phones do not
 * have, so the word is a button: a tap shows the explanation, and a second tap, Escape, a tap
 * elsewhere or a scroll hides it. Screen readers hear the explanation as the button's
 * description. It must not sit inside a link.
 */
export function Term({ name, children }: { name: GlossaryName; children: ReactNode }) {
  const [anchor, setAnchor] = useState<DOMRect | null>(null);
  const descriptionId = useId();
  const button = useRef<HTMLButtonElement>(null);
  const open = anchor !== null;

  useEffect(() => {
    if (!open) return;
    const close = () => setAnchor(null);
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    };
    const onPointer = (event: PointerEvent) => {
      // The button's own click toggles the box, so its pointerdown must not close it first.
      if (event.target instanceof Node && button.current?.contains(event.target)) return;
      close();
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onPointer);
    // The box is fixed to where the word was, so a scroll would leave it behind.
    window.addEventListener("scroll", close, true);
    window.addEventListener("resize", close);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onPointer);
      window.removeEventListener("scroll", close, true);
      window.removeEventListener("resize", close);
    };
  }, [open]);

  return (
    <>
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-describedby={descriptionId}
        onClick={() => setAnchor(open ? null : (button.current?.getBoundingClientRect() ?? null))}
        className="cursor-help text-left underline decoration-dotted decoration-1 underline-offset-4 hover:decoration-solid print:no-underline"
      >
        {children}
      </button>
      {/* Kept outside the sentence, so the sentence's own text stays as written. */}
      {createPortal(
        <span id={descriptionId} hidden>
          {GLOSSARY[name]}
        </span>,
        document.body,
      )}
      {anchor !== null &&
        createPortal(
          <span
            role="note"
            style={placement(anchor)}
            className="fixed z-50 rounded-control bg-forest px-3 py-2 text-sm leading-5 font-normal text-paper shadow-md motion-safe:animate-pop-in"
          >
            {GLOSSARY[name]}
          </span>,
          document.body,
        )}
    </>
  );
}

/** Below the word, or above it near the bottom of the window, and always inside the window. */
function placement(anchor: DOMRect): CSSProperties {
  const width = Math.min(MAX_WIDTH_PX, window.innerWidth - 2 * EDGE_PX);
  const left = Math.min(Math.max(anchor.left, EDGE_PX), window.innerWidth - EDGE_PX - width);
  const below = anchor.bottom + ROOM_BELOW_PX <= window.innerHeight;
  return below
    ? { width, left, top: anchor.bottom + GAP_PX }
    : { width, left, bottom: window.innerHeight - anchor.top + GAP_PX };
}
