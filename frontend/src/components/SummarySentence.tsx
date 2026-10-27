/** The page's generated summary in Sora (DESIGN.md section 5, page summary sentence). */
export function SummarySentence({ text }: { text: string }) {
  return (
    <p className="max-w-[40ch] font-display text-[24px] leading-8 font-semibold md:text-[36px] md:leading-[44px]">
      {text}
    </p>
  );
}
