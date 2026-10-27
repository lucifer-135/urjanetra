const WIDTH = 120;
const HEIGHT = 32;
// Room for the dots, so they are not cut at the edges.
const PAD = 3;

type Point = { x: number; y: number };

/**
 * A small trend line without axes (DESIGN.md section 8.1). It is decoration: the sentence next
 * to it states the values. A null point (a day not counted) breaks the line, and the latest day
 * gets a dot.
 */
export function Sparkline({ points }: { points: (number | null)[] }) {
  const values = points.filter((value): value is number => value !== null);
  if (values.length === 0) return null;

  const low = Math.min(0, ...values);
  const high = Math.max(...values);
  const span = high - low || 1;
  const step = points.length > 1 ? (WIDTH - 2 * PAD) / (points.length - 1) : 0;
  const toPoint = (value: number, index: number): Point => ({
    x: points.length > 1 ? PAD + index * step : WIDTH / 2,
    y: PAD + (1 - (value - low) / span) * (HEIGHT - 2 * PAD),
  });

  const runs: Point[][] = [];
  let run: Point[] = [];
  points.forEach((value, index) => {
    if (value === null) {
      if (run.length > 0) runs.push(run);
      run = [];
    } else {
      run.push(toPoint(value, index));
    }
  });
  if (run.length > 0) runs.push(run);

  const latest = runs.at(-1)?.at(-1);
  const lone = runs.filter((points) => points.length === 1).map(([point]) => point);
  const dots = latest !== undefined && !lone.includes(latest) ? [...lone, latest] : lone;

  return (
    <svg
      aria-hidden
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      width={WIDTH}
      height={HEIGHT}
      className="overflow-visible text-field"
    >
      {runs
        .filter((points) => points.length > 1)
        .map((points) => (
          <polyline
            key={`${points[0].x}`}
            points={points.map(({ x, y }) => `${x},${y}`).join(" ")}
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            strokeLinejoin="round"
            strokeLinecap="round"
          />
        ))}
      {dots.map(({ x, y }) => (
        <circle key={`${x}`} cx={x} cy={y} r={2.5} fill="currentColor" />
      ))}
    </svg>
  );
}
