import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../api/client";
import { simQueryKey, useSim } from "../api/queries";

const count = new Intl.NumberFormat("en-IN");

/** Whether the event log is unchanged since it was written, from its hash chain (PRD.md F18). */
export function RecordCheck() {
  const sim = useSim().data;
  const chain = useQuery({
    queryKey: simQueryKey(sim, "audit-chain"),
    enabled: sim !== undefined,
    queryFn: () => apiGet("/api/audit/chain"),
  });
  if (chain.data === undefined) return null;
  return (
    <p className={`max-w-measure text-sm ${chain.data.intact ? "text-lichen" : "text-brick"}`}>
      {chain.data.intact
        ? `Record check: the ${count.format(chain.data.events)} records in the decision log are ` +
          "unchanged since they were written. Each record carries a fingerprint of the one " +
          "before it, so any later change would show here."
        : "Record check: a record in the decision log was changed or removed after it was " +
          "written."}
    </p>
  );
}
