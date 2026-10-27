import { describe, expect, it } from "vitest";
import { nextSort, sortRows } from "./sort";

type Row = { name: string; kwh: number };
const ROWS: Row[] = [
  { name: "Pumps", kwh: 30 },
  { name: "air", kwh: 120 },
  { name: "Furnace", kwh: 900 },
];
const VALUES = { name: (row: Row) => row.name, kwh: (row: Row) => row.kwh };

describe("nextSort", () => {
  it("goes ascending, then descending, then back to the table's own order", () => {
    const first = nextSort(null, "kwh");
    expect(first).toEqual({ key: "kwh", direction: "ascending" });
    const second = nextSort(first, "kwh");
    expect(second).toEqual({ key: "kwh", direction: "descending" });
    expect(nextSort(second, "kwh")).toBeNull();
  });

  it("starts a new column ascending", () => {
    expect(nextSort({ key: "kwh", direction: "descending" }, "name")).toEqual({
      key: "name",
      direction: "ascending",
    });
  });
});

describe("sortRows", () => {
  it("keeps the table's own order when no column is chosen", () => {
    expect(sortRows(ROWS, null, VALUES)).toEqual(ROWS);
  });

  it("sorts numbers by value and words alphabetically, ignoring case", () => {
    expect(
      sortRows(ROWS, { key: "kwh", direction: "descending" }, VALUES).map((r) => r.kwh),
    ).toEqual([900, 120, 30]);
    expect(
      sortRows(ROWS, { key: "name", direction: "ascending" }, VALUES).map((r) => r.name),
    ).toEqual(["air", "Furnace", "Pumps"]);
  });

  it("does not change the rows it is given", () => {
    const rows = [...ROWS];
    sortRows(rows, { key: "kwh", direction: "ascending" }, VALUES);
    expect(rows).toEqual(ROWS);
  });
});
