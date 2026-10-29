import { ArrowRight, type LucideIcon } from "lucide-react";
import { useId, type ReactNode } from "react";
import { Link } from "react-router";

type BentoCardProps = {
  title: string;
  icon: LucideIcon;
  children: ReactNode;
  /** The screen the whole card opens. Leave it out when the card holds its own buttons. */
  to?: string;
  /** The name of that screen, for the "Open Energy" hint. */
  opens?: string;
  className?: string;
};

/**
 * One tile of a bento grid (DESIGN.md section 6). A tile that opens a screen is one large link:
 * the link is stretched over the tile, so a click anywhere opens it, and the tile lifts on hover
 * with an "Open …" hint. A tile with its own buttons stays a plain section, because a link must
 * not contain other controls.
 */
export function BentoCard({
  title,
  icon: Icon,
  children,
  to,
  opens,
  className = "",
}: BentoCardProps) {
  const titleId = useId();
  const linked = to !== undefined;
  return (
    <section
      aria-labelledby={linked ? undefined : titleId}
      className={`group relative flex min-w-0 flex-col rounded-panel border border-rule bg-paper p-5 shadow-card md:p-6 ${
        linked
          ? "transition-[translate,box-shadow,border-color] hover:-translate-y-0.5 hover:border-lichen/40 hover:shadow-card-hover has-focus-visible:shadow-card-hover has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-forest"
          : ""
      } ${className}`}
    >
      <h2 id={titleId} className="flex items-center gap-2 font-medium">
        <Icon aria-hidden size={20} className="shrink-0 text-field" />
        {linked ? (
          <Link
            to={to}
            aria-label={`${title}: open ${opens ?? title}`}
            // The ::after covers the whole tile, so the tile is one click target.
            className="after:absolute after:inset-0 after:rounded-panel after:content-[''] focus-visible:outline-none"
          >
            {title}
          </Link>
        ) : (
          title
        )}
      </h2>
      <div className="mt-3 flex-1">{children}</div>
      {linked && (
        <p
          aria-hidden
          className="mt-4 flex items-center gap-1 text-sm font-medium text-field opacity-70 transition-opacity group-hover:opacity-100 group-has-focus-visible:opacity-100"
        >
          Open {opens ?? title}
          <ArrowRight
            size={16}
            className="transition-[translate] group-hover:translate-x-0.5 motion-reduce:transition-none"
          />
        </p>
      )}
    </section>
  );
}
