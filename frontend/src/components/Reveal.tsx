import { useEffect, useRef, useState, type ReactNode } from "react";
import { usePrefersReducedMotion } from "../lib/motion";

// A section shows once its top is above this share of the window's height.
const SHOW_FROM = 0.9;

/**
 * A Home section that fades and rises into place the first time it scrolls into view
 * (DESIGN.md section 13). It checks on scroll rather than with an IntersectionObserver: a jump
 * (End key, a link) can pass a section without it ever intersecting, and it must not stay hidden.
 * Content is shown at once for viewers who ask for less motion, and always in print.
 */
export function Reveal({ children, className = "" }: { children: ReactNode; className?: string }) {
  const reduced = usePrefersReducedMotion();
  const element = useRef<HTMLDivElement>(null);
  const [seen, setSeen] = useState(false);

  useEffect(() => {
    if (reduced || seen) return;
    let frame = 0;
    const check = () => {
      frame = 0;
      const node = element.current;
      if (node !== null && node.getBoundingClientRect().top < window.innerHeight * SHOW_FROM) {
        setSeen(true);
      }
    };
    const schedule = () => {
      if (frame === 0) frame = window.requestAnimationFrame(check);
    };
    check();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    return () => {
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      if (frame !== 0) window.cancelAnimationFrame(frame);
    };
  }, [reduced, seen]);

  const hidden = !reduced && !seen;
  return (
    <div
      ref={element}
      className={`transition-[opacity,translate] duration-500 ease-out ${
        hidden ? "translate-y-4 opacity-0" : "translate-y-0 opacity-100"
      } print:translate-y-0 print:opacity-100 ${className}`}
    >
      {children}
    </div>
  );
}
