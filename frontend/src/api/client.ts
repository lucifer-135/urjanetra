// Typed requests to the backend. Paths, query parameters, bodies and responses all come from the
// generated OpenAPI schema, so a backend change that breaks a screen fails the type check.
import type { paths } from "./schema";

export const SERVER_UNREACHABLE =
  "The dashboard cannot reach the demo server. If the server was asleep, it can take up to a " +
  "minute to start. The page will try again automatically.";

type Method = "get" | "post";
type PathWith<M extends Method> = {
  [P in keyof paths]: paths[P] extends Record<M, object> ? P : never;
}[keyof paths];
type OperationOf<P extends keyof paths, M extends Method> =
  paths[P] extends Record<M, infer O> ? O : never;
type ResponseOf<O> = O extends {
  responses: { 200: { content: { "application/json": infer T } } };
}
  ? T
  : never;
type QueryOf<O> = O extends { parameters: { query?: infer Q } } ? Q : never;
type PathParamsOf<O> = O extends { parameters: { path: infer A } } ? A : never;
type BodyOf<O> = O extends { requestBody: { content: { "application/json": infer B } } }
  ? B
  : undefined;

type RequestOptions<O> = { query?: QueryOf<O>; path?: PathParamsOf<O> };

/** A request the server answered with an error, or could not answer at all (status 0). */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string, options?: ErrorOptions) {
    super(message, options);
    this.name = "ApiError";
    this.status = status;
  }
}

export function apiGet<P extends PathWith<"get">>(
  path: P,
  options: RequestOptions<OperationOf<P, "get">> = {},
): Promise<ResponseOf<OperationOf<P, "get">>> {
  return request("GET", buildUrl(path, options), undefined);
}

export function apiPost<P extends PathWith<"post">>(
  path: P,
  body: BodyOf<OperationOf<P, "post">>,
  options: RequestOptions<OperationOf<P, "post">> = {},
): Promise<ResponseOf<OperationOf<P, "post">>> {
  return request("POST", buildUrl(path, options), body);
}

async function request<T>(method: "GET" | "POST", url: string, body: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    throw new ApiError(0, SERVER_UNREACHABLE, { cause: error });
  }
  const payload = await readJson(response);
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(payload) ?? SERVER_UNREACHABLE);
  }
  // The response shape is the generated schema's: the server validates it before sending.
  return payload as T;
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    // A proxy in front of a sleeping server answers with an HTML page, not JSON.
    return null;
  }
}

function errorMessage(payload: unknown): string | null {
  if (typeof payload === "object" && payload !== null && "message" in payload) {
    const { message } = payload;
    if (typeof message === "string") return message;
  }
  return null;
}

function buildUrl(path: string, options: { query?: unknown; path?: unknown }): string {
  const pathParams = (options.path ?? {}) as Record<string, string | number>;
  const filled = path.replace(/\{(\w+)\}/g, (_, name: string) => {
    if (!(name in pathParams)) throw new Error(`The request to ${path} needs a value for ${name}.`);
    return encodeURIComponent(String(pathParams[name]));
  });
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries((options.query ?? {}) as Record<string, unknown>)) {
    if (value !== undefined && value !== null) query.set(name, String(value));
  }
  const search = query.toString();
  return search ? `${filled}?${search}` : filled;
}
