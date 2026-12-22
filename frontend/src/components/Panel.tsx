import { useId, type ReactNode } from "react";

const SURFACE = "min-w-0 rounded-panel border border-rule bg-paper p-4 shadow-card md:p-6";

/** The same white surface for content that brings its own heading. */
export function Card({ className = "", children }: { className?: string; children: ReactNode }) {
  return <div className={`${SURFACE} ${className}`}>{children}</div>;
}

type PanelProps = {
  title: string;
  /** One line under the title. */
  description?: ReactNode;
  /** Controls or a link for this panel, on the right of its title. */
  actions?: ReactNode;
  className?: string;
  children: ReactNode;
};

/** A titled white panel on the Mist page: one subject of a screen (DESIGN.md section 6). */
export function Panel({ title, description, actions, className = "", children }: PanelProps) {
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className={`${SURFACE} ${className}`}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h2 id={titleId} className="font-display text-[21px] leading-7 font-semibold">
            {title}
          </h2>
          {description !== undefined && (
            <p className="mt-1 max-w-[72ch] text-lichen">{description}</p>
          )}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}
