/**
 * One plain sentence or two for each technical word the screens use, for an owner or operator
 * who is not an energy engineer. Each must match how UrjaNetra computes the figure: the baseline
 * in analytics/baseline.py, the guardrails in analytics/mv.py, SEC in analytics/kpis.py.
 */
export const GLOSSARY = {
  sec: "The plant's electricity divided by the tonnes of molten metal tapped from the furnaces. Lower is better.",
  adjustedBaseline:
    "The energy the plant would have used without the changes. It was learned from the first four weeks, before any change, and is adjusted for each period's tonnes melted, alloy mix, working hours, moulding and weather.",
  guardrails:
    "Checks that a saving did not cost production. A day passes when output is at least 98% of plan and rejects are no more than 1 percentage point above the first four weeks. Only days that pass count as savings.",
  powerFactor:
    "How much of the current the plant draws does useful work, from 0 to 1. Below 0.95, the bill's kVA and kVAh charges rise even though the machines do the same work.",
  kva: "The total power the supply has to carry, including the extra current caused by a low power factor. Many electricity boards charge for the month's highest 15-minute kVA.",
} as const;

export type GlossaryName = keyof typeof GLOSSARY;
