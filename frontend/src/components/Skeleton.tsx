/**
 * A placeholder block with a light band sweeping across it while data loads (DESIGN.md
 * section 13). The caller gives it the size and shape of what will replace it, so the page does
 * not jump. Screen readers skip it; the loading region around it carries the label.
 */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden className={`shimmer ${className}`} />;
}

/** A loading panel shaped like a chart panel: title, two lines of summary, then the chart. */
export function PanelSkeleton({
  label,
  bodyClassName = "h-56",
}: {
  label: string;
  /** The height of the area under the summary, to match the panel that replaces it. */
  bodyClassName?: string;
}) {
  return (
    <div
      aria-busy="true"
      aria-label={label}
      className="rounded-panel border border-rule bg-paper p-4 md:p-6 shadow-card"
    >
      <Skeleton className="h-6 w-64 max-w-full rounded-chip" />
      <Skeleton className="mt-3 h-4 w-full max-w-2xl rounded-chip" />
      <Skeleton className="mt-2 h-4 w-3/5 max-w-xl rounded-chip" />
      <Skeleton className={`mt-6 rounded-control ${bodyClassName}`} />
    </div>
  );
}
