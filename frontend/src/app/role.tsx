import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

// The role changes what the dashboard shows. It is a demo switch, not a login (DESIGN.md section 9).
export type Role = "owner" | "supervisor" | "operator";

export const ROLES: readonly Role[] = ["owner", "supervisor", "operator"];
export const ROLE_NAMES: Record<Role, string> = {
  owner: "Owner",
  supervisor: "Supervisor",
  operator: "Operator",
};

type RoleState = { role: Role; setRole: (role: Role) => void };

const RoleContext = createContext<RoleState | null>(null);

/** Waiting work belongs to the supervisor; the other roles see this instead of decision buttons. */
export const SUPERVISOR_DECIDES =
  "Waiting for the supervisor to decide. There is nothing for you to do here.";

const ROLE_KEY = "urjanetra.role";

function storedRole(): Role | null {
  try {
    const stored = window.localStorage.getItem(ROLE_KEY);
    return ROLES.find((role) => role === stored) ?? null;
  } catch {
    // Storage can be blocked (private windows); the default role is used.
    return null;
  }
}

/**
 * Remembers the chosen role across reloads and shared links, so an owner who reloads a screen
 * does not suddenly see the supervisor's version. `initialRole` applies when none is remembered.
 */
export function RoleProvider({
  children,
  initialRole = "supervisor",
}: {
  children: ReactNode;
  initialRole?: Role;
}) {
  const [role, setStateRole] = useState<Role>(() => storedRole() ?? initialRole);
  const state = useMemo(() => {
    const setRole = (next: Role) => {
      setStateRole(next);
      try {
        window.localStorage.setItem(ROLE_KEY, next);
      } catch {
        // Not remembered across visits, but the role still switches now.
      }
    };
    return { role, setRole };
  }, [role]);
  return <RoleContext value={state}>{children}</RoleContext>;
}

export function useRole(): RoleState {
  const state = useContext(RoleContext);
  if (state === null) throw new Error("useRole needs a RoleProvider above it.");
  return state;
}
