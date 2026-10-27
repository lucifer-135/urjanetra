/** The page's generated summary in Sora (DESIGN.md section 5, page summary sentence). */
export function SummarySentence({ text }: { text: string }) {
  return (
    <p className="max-w-[40ch] font-display text-heading font-semibold md:text-display">{text}</p>
  );
}
