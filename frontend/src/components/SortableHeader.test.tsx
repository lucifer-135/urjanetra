import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { useTableSort } from "../lib/sort";
import { SortableHeader } from "./SortableHeader";

type Row = { name: string; kwh: number };
const ROWS: Row[] = [
  { name: "Pumps", kwh: 30 },
  { name: "Furnace", kwh: 900 },
];

function Table() {
  const { rows, sort, toggle } = useTableSort(ROWS, {
    name: (row) => row.name,
    kwh: (row) => row.kwh,
  });
  return (
    <table>
      <thead>
        <tr>
          <SortableHeader label="Load" sortKey="name" sort={sort} onSort={toggle} />
          <SortableHeader label="Energy" sortKey="kwh" sort={sort} onSort={toggle} />
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.name}>
            <td>{row.name}</td>
            <td>{row.kwh}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const firstColumn = () =>
  screen
    .getAllByRole("row")
    .slice(1)
    .map((row) => row.firstChild?.textContent);

describe("SortableHeader", () => {
  it("sorts the table by its column and says so to screen readers", async () => {
    render(<Table />);
    const energy = screen.getByRole("columnheader", { name: /Energy/ });
    expect(energy).not.toHaveAttribute("aria-sort");

    await userEvent.click(screen.getByRole("button", { name: /Energy/ }));
    expect(energy).toHaveAttribute("aria-sort", "ascending");
    expect(firstColumn()).toEqual(["Pumps", "Furnace"]);

    await userEvent.click(screen.getByRole("button", { name: /Energy/ }));
    expect(energy).toHaveAttribute("aria-sort", "descending");
    expect(firstColumn()).toEqual(["Furnace", "Pumps"]);

    await userEvent.click(screen.getByRole("button", { name: /Energy/ }));
    expect(energy).not.toHaveAttribute("aria-sort");
    expect(firstColumn()).toEqual(["Pumps", "Furnace"]);
  });

  it("leaves the other columns unsorted", async () => {
    render(<Table />);
    await userEvent.click(screen.getByRole("button", { name: /Energy/ }));
    expect(screen.getByRole("columnheader", { name: /Load/ })).not.toHaveAttribute("aria-sort");
  });
});
