// Monthly reports (PRD.md F17): the story's calendar months, up to the simulated day.

const STORY_FIRST_MONTH = "2026-01";
const MONTH_NAMES = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

/** Months as YYYY-MM, from the story's first to the simulated day's, oldest first. */
export function storyMonths(simDate: string): string[] {
  const [lastYear, lastMonth] = yearAndMonth(simDate);
  let [year, month] = yearAndMonth(STORY_FIRST_MONTH);
  const months: string[] = [];
  while (year < lastYear || (year === lastYear && month <= lastMonth)) {
    months.push(`${year}-${String(month).padStart(2, "0")}`);
    month += 1;
    if (month > 12) {
      month = 1;
      year += 1;
    }
  }
  return months;
}

/** The month asked for in the address when the story has it, or the simulated day's month. */
export function reportMonth(requested: string | null, simDate: string): string {
  const months = storyMonths(simDate);
  return requested !== null && months.includes(requested) ? requested : simDate.slice(0, 7);
}

/** A month's first and last dates (YYYY-MM-DD). */
export function monthBounds(month: string): { from: string; to: string } {
  const [year, monthNumber] = yearAndMonth(month);
  // Day 0 of the next month is this month's last day.
  const lastDay = new Date(Date.UTC(year, monthNumber, 0)).getUTCDate();
  return { from: `${month}-01`, to: `${month}-${String(lastDay).padStart(2, "0")}` };
}

/** "March 2026" */
export function monthName(month: string): string {
  const [year, monthNumber] = yearAndMonth(month);
  return `${MONTH_NAMES[monthNumber - 1]} ${year}`;
}

function yearAndMonth(text: string): [number, number] {
  return [Number(text.slice(0, 4)), Number(text.slice(5, 7))];
}
