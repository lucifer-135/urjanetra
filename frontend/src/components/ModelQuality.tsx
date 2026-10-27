import type { ModelQualityDto } from "../api/types";
import { formatPct } from "../lib/format";

/** How well the baseline predicted days it had not seen. */
export function ModelQuality({ quality }: { quality: ModelQualityDto }) {
  return (
    <section>
      <h2 className="mb-2 font-display text-[21px] leading-7 font-semibold">
        How accurate is the baseline?
      </h2>
      <p className="max-w-[72ch]">
        On days it had not seen, the model predicted daily plant energy within{" "}
        {formatPct(quality.cv_rmse)} (CV(RMSE) {formatPct(quality.cv_rmse)}, NMBE{" "}
        {formatPct(quality.nmbe)}, R² {quality.r2.toFixed(2)}).
      </p>
    </section>
  );
}
