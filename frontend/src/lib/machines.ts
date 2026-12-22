import type { MachineHealthDto } from "../api/types";

const ATTENTION_WORDS = { alarm: "Alarm", warning: "Warning" } as const;
type AttentionState = keyof typeof ATTENTION_WORDS;

export function needsAttention(state: string | undefined): state is AttentionState {
  return state === "alarm" || state === "warning";
}

const URGENCY = { alarm: 0, warning: 1, watch: 2, healthy: 3, learning: 4 } as const;

/** The motor that needs attention most comes first; among equals, the lower health score. */
export function worstFirst(machines: MachineHealthDto[]): MachineHealthDto[] {
  const urgency = (machine: MachineHealthDto) => URGENCY[machine.latest?.state ?? "learning"];
  const score = (machine: MachineHealthDto) => machine.latest?.score ?? 100;
  return [...machines].sort((a, b) => urgency(a) - urgency(b) || score(a) - score(b));
}

/**
 * One sentence on the motors for the Overview tile (DESIGN.md section 8.1). Alarm and Warning
 * need attention, worst first; Watch still counts as healthy but is mentioned.
 */
export function machineHealthSummary(machines: MachineHealthDto[]): {
  attention: number;
  text: string;
} {
  const assessed = machines.filter(
    (machine) => machine.latest !== null && machine.latest.state !== "learning",
  );
  if (assessed.length === 0) {
    return { attention: 0, text: "Still learning each motor's normal behaviour." };
  }
  const flagged = assessed
    .filter((machine) => needsAttention(machine.latest?.state))
    .sort(
      (a, b) => (a.latest?.state === "alarm" ? -1 : 0) - (b.latest?.state === "alarm" ? -1 : 0),
    );
  if (flagged.length > 0) {
    const names = flagged
      .map((machine) => {
        const state = machine.latest?.state;
        return needsAttention(state) ? `${machine.name} (${ATTENTION_WORDS[state]})` : machine.name;
      })
      .join(", ");
    const verb = flagged.length === 1 ? "needs" : "need";
    return {
      attention: flagged.length,
      text: `${flagged.length} of ${machines.length} motors ${verb} attention: ${names}.`,
    };
  }
  const watched = assessed.filter((machine) => machine.latest?.state === "watch").length;
  const watchNote = watched > 0 ? ` ${watched} ${watched === 1 ? "is" : "are"} on watch.` : "";
  return { attention: 0, text: `All ${machines.length} motors are healthy.${watchNote}` };
}
