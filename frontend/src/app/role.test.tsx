import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RoleProvider, useRole } from "./role";

function ShowRole() {
  const { role, setRole } = useRole();
  return (
    <button type="button" onClick={() => setRole("owner")}>
      {role}
    </button>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("RoleProvider", () => {
  it("remembers the chosen role for the next visit", async () => {
    const first = render(
      <RoleProvider>
        <ShowRole />
      </RoleProvider>,
    );
    await userEvent.click(screen.getByRole("button", { name: "supervisor" }));
    first.unmount();

    render(
      <RoleProvider>
        <ShowRole />
      </RoleProvider>,
    );

    expect(screen.getByRole("button", { name: "owner" })).toBeInTheDocument();
  });

  it("ignores a stored value that is not a role", () => {
    window.localStorage.setItem("urjanetra.role", "director");

    render(
      <RoleProvider>
        <ShowRole />
      </RoleProvider>,
    );

    expect(screen.getByRole("button", { name: "supervisor" })).toBeInTheDocument();
  });

  it("still switches the role when the browser blocks storage", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("Blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("Blocked");
    });

    render(
      <RoleProvider>
        <ShowRole />
      </RoleProvider>,
    );
    await userEvent.click(screen.getByRole("button", { name: "supervisor" }));

    expect(screen.getByRole("button", { name: "owner" })).toBeInTheDocument();
  });
});
