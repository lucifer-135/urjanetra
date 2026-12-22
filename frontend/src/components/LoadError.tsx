import { ApiError, SERVER_UNREACHABLE } from "../api/client";

/** Why a page or a panel could not load, in the server's own words when it gave any. */
export function LoadError({ error }: { error: Error }) {
  return (
    <p
      role="alert"
      className="max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
    >
      {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
    </p>
  );
}
