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

export function RoleProvider({
  children,
  initialRole = "supervisor",
}: {
  children: ReactNode;
  initialRole?: Role;
}) {
  const [role, setRole] = useState<Role>(initialRole);
  const state = useMemo(() => ({ role, setRole }), [role]);
  return <RoleContext value={state}>{children}</RoleContext>;
}

export function useRole(): RoleState {
  const state = useContext(RoleContext);
  if (state === null) throw new Error("useRole needs a RoleProvider above it.");
  return state;
}
