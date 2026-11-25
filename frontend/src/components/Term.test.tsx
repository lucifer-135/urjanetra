import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { GLOSSARY } from "../lib/glossary";
import { Term } from "./Term";

function renderTerm() {
  render(
    <p>
      Only days that passed the <Term name="guardrails">guardrails</Term> are counted.{" "}
      <button type="button">Elsewhere</button>
    </p>,
  );
  return screen.getByRole("button", { name: "guardrails" });
}

describe("Term", () => {
  it("gives the word its explanation as a description, for screen readers", () => {
    const term = renderTerm();

    expect(term).toHaveAccessibleDescription(GLOSSARY.guardrails);
    expect(term).toHaveAttribute("aria-expanded", "false");
  });

  it("shows the explanation on a tap, and hides it on a second tap", async () => {
    const user = userEvent.setup();
    const term = renderTerm();

    await user.click(term);
    expect(term).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("note")).toHaveTextContent(GLOSSARY.guardrails);

    await user.click(term);
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("hides the explanation on Escape and on a tap elsewhere", async () => {
    const user = userEvent.setup();
    const term = renderTerm();

    await user.click(term);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("note")).toBeNull();

    await user.click(term);
    await user.click(screen.getByRole("button", { name: "Elsewhere" }));
    expect(screen.queryByRole("note")).toBeNull();
  });
});
