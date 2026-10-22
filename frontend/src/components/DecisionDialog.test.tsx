import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { DecisionDialog } from "./DecisionDialog";

describe("DecisionDialog", () => {
  it("cannot reject until the reason has text", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(
      <DecisionDialog
        open
        onOpenChange={() => {}}
        title="Reject this recommendation?"
        reasonLabel="Why are you rejecting this recommendation? The reason is saved in the history."
        confirmLabel="Reject"
        pending={false}
        onConfirm={onConfirm}
      />,
    );
    const reject = screen.getByRole("button", { name: "Reject" });
    const reason = screen.getByLabelText(
      "Why are you rejecting this recommendation? The reason is saved in the history.",
    );

    expect(reject).toBeDisabled();
    await user.type(reason, "   ");
    expect(reject).toBeDisabled();
    await user.type(reason, "The planned shift is needed for an export order.");
    expect(reject).toBeEnabled();
    await user.click(reject);

    expect(onConfirm).toHaveBeenCalledWith("The planned shift is needed for an export order.");
  });

  it("confirms without a reason when none is asked for", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(
      <DecisionDialog
        open
        onOpenChange={() => {}}
        title="Reset the demo?"
        description="The story starts again from day 1. Decisions made in Live mode are lost."
        confirmLabel="Reset demo"
        pending={false}
        onConfirm={onConfirm}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Reset demo" }));

    expect(onConfirm).toHaveBeenCalledWith(null);
  });
});
