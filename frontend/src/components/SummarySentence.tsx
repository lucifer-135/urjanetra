/** The page's generated summary in Sora (DESIGN.md section 5, page summary sentence). */
export function SummarySentence({ text }: { text: string }) {
  return (
    <p className="max-w-[52ch] font-display text-[22px] leading-8 font-semibold text-pretty md:text-[30px] md:leading-[40px]">
      {text}
    </p>
  );
}
