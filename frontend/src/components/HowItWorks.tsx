// Small drawings for Home's three steps, in the same shapes and colours as the real screens: load
// bars from Energy, moved heats from the melting plan, and the gap to the baseline from Savings.
// They are decoration; each step's text says the same in words.

const FRAME = "h-full w-full max-w-[260px]";

/** Each machine's load, metered on its own. */
export function MeasurePicture() {
  const loads = [
    { y: 6, width: 206, color: "var(--color-series-furnace)" },
    { y: 24, width: 58, color: "var(--color-series-air)" },
    { y: 42, width: 84, color: "var(--color-series-sand)" },
    { y: 60, width: 34, color: "var(--color-series-pumps)" },
    { y: 78, width: 22, color: "var(--color-series-misc)" },
  ];
  return (
    <svg viewBox="0 0 260 96" className={FRAME}>
      {loads.map((load) => (
        <g key={load.y}>
          <circle cx={8} cy={load.y + 6} r={4} fill="var(--color-field)" />
          <rect x={24} y={load.y} width={load.width} height={12} rx={3} fill={load.color} />
        </g>
      ))}
    </svg>
  );
}

/** A heat leaves the peak band for the solar band. */
export function RecommendPicture() {
  return (
    <svg viewBox="0 0 260 96" className={FRAME}>
      <rect x={0} y={8} width={260} height={80} rx={6} fill="var(--color-mist)" />
      <rect x={30} y={8} width={110} height={80} fill="var(--color-sun-band)" />
      <rect x={184} y={8} width={54} height={80} fill="var(--color-peak-band)" />
      <rect
        x={42}
        y={20}
        width={42}
        height={22}
        rx={3}
        fill="var(--color-series-furnace)"
        stroke="var(--color-forest)"
      />
      <rect
        x={88}
        y={54}
        width={42}
        height={22}
        rx={3}
        fill="var(--color-series-furnace)"
        stroke="var(--color-forest)"
      />
      <rect
        x={190}
        y={54}
        width={42}
        height={22}
        rx={3}
        fill="none"
        stroke="var(--color-brick)"
        strokeDasharray="4 3"
      />
      <path
        d="M186 65 H140 m7 -5 l-7 5 l7 5"
        fill="none"
        stroke="var(--color-forest)"
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/** Actual energy falls below the adjusted baseline; the gap is the saving. */
export function VerifyPicture() {
  const baseline = "4,28 44,20 84,30 124,22 164,30 204,20 256,26";
  const actual = "256,74 204,64 164,70 124,52 84,46 44,24 4,30";
  return (
    <svg viewBox="0 0 260 96" className={FRAME}>
      <polygon points={`${baseline} ${actual}`} fill="var(--color-field-tint)" />
      <polyline
        points={baseline}
        fill="none"
        stroke="var(--color-lichen)"
        strokeWidth={2}
        strokeDasharray="6 4"
      />
      <polyline points={actual} fill="none" stroke="var(--color-forest)" strokeWidth={2.5} />
      <circle cx={232} cy={48} r={13} fill="var(--color-field)" />
      <path
        d="M226 48 l4.5 4.5 l8 -9"
        fill="none"
        stroke="var(--color-paper)"
        strokeWidth={2.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
