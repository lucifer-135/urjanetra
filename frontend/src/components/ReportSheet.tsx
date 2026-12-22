import type { ReactNode } from "react";

/** A printable report on a sheet of paper; print drops the frame, so the PDF holds only the text. */
export function ReportSheet({ children }: { children: ReactNode }) {
  return (
    <article className="max-w-[1000px] space-y-8 rounded-panel border border-rule bg-paper p-4 shadow-card md:space-y-10 md:p-10 print:max-w-none print:border-0 print:p-0 print:shadow-none">
      {children}
    </article>
  );
}
