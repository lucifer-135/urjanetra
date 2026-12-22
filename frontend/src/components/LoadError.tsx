import { ApiError, SERVER_UNREACHABLE } from "../api/client";

// The request was fine, but the plant's data does not reach far enough to answer it yet.
const NOT_YET = 422;

/** Why a page or a panel could not load, in the server's own words when it gave any. */
export function LoadError({ error }: { error: Error }) {
  if (error instanceof ApiError && error.status === NOT_YET) {
    return (
      <p role="status" className="max-w-[72ch] text-lichen">
        {error.message}
      </p>
    );
  }
  return (
    <p
      role="alert"
      className="max-w-[72ch] rounded-panel border border-brick bg-paper p-4 text-brick"
    >
      {error instanceof ApiError ? error.message : SERVER_UNREACHABLE}
    </p>
  );
}
