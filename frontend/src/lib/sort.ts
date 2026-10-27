import { useMemo, useState } from "react";

export type SortDirection = "ascending" | "descending";
export type SortState<K extends string> = { key: K; direction: SortDirection } | null;
export type SortValues<T, K extends string> = Record<K, (row: T) => string | number>;

/** A column's header cycles ascending, descending, then back to the table's own order. */
export function nextSort<K extends string>(current: SortState<K>, key: K): SortState<K> {
  if (current === null || current.key !== key) return { key, direction: "ascending" };
  if (current.direction === "ascending") return { key, direction: "descending" };
  return null;
}

const collator = new Intl.Collator("en-IN", { sensitivity: "base", numeric: true });

/** A sorted copy of `rows`; with no column chosen, the rows keep the order they came in. */
export function sortRows<T, K extends string>(
  rows: readonly T[],
  sort: SortState<K>,
  values: SortValues<T, K>,
): T[] {
  if (sort === null) return [...rows];
  const value = values[sort.key];
  const sign = sort.direction === "ascending" ? 1 : -1;
  return [...rows].sort((a, b) => {
    const left = value(a);
    const right = value(b);
    const order =
      typeof left === "number" && typeof right === "number"
        ? left - right
        : collator.compare(String(left), String(right));
    return order * sign;
  });
}

/** Sort state for one table: the sorted rows, the current sort and the header click handler. */
export function useTableSort<T, K extends string>(rows: readonly T[], values: SortValues<T, K>) {
  const [sort, setSort] = useState<SortState<K>>(null);
  // `values` is a new object on every render, so only the rows and the sort recompute.
  const [columns] = useState(() => values);
  const sorted = useMemo(() => sortRows(rows, sort, columns), [rows, sort, columns]);
  return { rows: sorted, sort, toggle: (key: K) => setSort((current) => nextSort(current, key)) };
}
