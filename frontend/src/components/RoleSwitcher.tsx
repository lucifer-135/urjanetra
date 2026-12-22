import { useId } from "react";
import { ROLE_NAMES, ROLES, useRole } from "../app/role";

export function RoleSwitcher() {
  const { role, setRole } = useRole();
  const id = useId();

  return (
    <div className="flex shrink-0 items-center gap-2 text-sm">
      <label htmlFor={id} className="hidden whitespace-nowrap text-lichen 2xl:inline">
        Viewing as
      </label>
      <select
        id={id}
        aria-label="Viewing as"
        value={role}
        onChange={(event) => {
          const chosen = ROLES.find((option) => option === event.target.value);
          if (chosen !== undefined) setRole(chosen);
        }}
        className="min-h-11 rounded-control border border-rule bg-paper px-2 font-medium text-forest not-disabled:hover:border-lichen not-disabled:hover:bg-mist"
      >
        {ROLES.map((option) => (
          <option key={option} value={option}>
            {ROLE_NAMES[option]}
          </option>
        ))}
      </select>
    </div>
  );
}
