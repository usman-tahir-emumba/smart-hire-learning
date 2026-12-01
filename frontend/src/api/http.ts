export const API_BASE_PATH = "/api";

const ACCESS_TOKEN_STORAGE_KEY = "smarthire.accessToken";

export type FieldErrors = Record<string, string[]>;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly details: FieldErrors;
  readonly method: string;
  readonly path: string;

  constructor(options: {
    status: number;
    code: string;
    message: string;
    requestId: string | null;
    details?: FieldErrors;
    method: string;
    path: string;
  }) {
    super(options.message);
    this.status = options.status;
    this.code = options.code;
    this.requestId = options.requestId;
    this.details = options.details ?? {};
    this.method = options.method;
    this.path = options.path;
  }

  fieldMessages(fieldKey: string): string[] {
    return this.details[fieldKey] ?? [];
  }
}

export function readStoredAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_STORAGE_KEY);
}

export function storeAccessToken(token: string | null): void {
  if (token) {
    localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(ACCESS_TOKEN_STORAGE_KEY);
  }
}

type SessionRejectedListener = (error: ApiError) => void;
const sessionRejectedListeners = new Set<SessionRejectedListener>();

export function onSessionRejected(listener: SessionRejectedListener): () => void {
  sessionRejectedListeners.add(listener);
  return () => sessionRejectedListeners.delete(listener);
}

export type QueryParams = Record<string, string | number | undefined | null>;

export function buildQueryString(params: QueryParams | undefined): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export interface RawRequest {
  method: string;
  path: string;
  body?: BodyInit;
  contentType?: string;
  authenticated?: boolean;
  headers?: Record<string, string>;
}

export interface RawResponse {
  status: number;
  requestId: string | null;
  headers: Record<string, string>;
  bodyText: string;
  parsedBody: unknown;
  durationMs: number;
}

export async function sendRawRequest(request: RawRequest): Promise<RawResponse> {
  const headers: Record<string, string> = { ...request.headers };
  if (request.contentType) headers["Content-Type"] = request.contentType;
  const token = readStoredAccessToken();
  if (token && request.authenticated !== false) headers["Authorization"] = `Bearer ${token}`;

  const startedAt = performance.now();
  let response: Response;
  try {
    response = await fetch(`${API_BASE_PATH}${request.path}`, {
      method: request.method,
      headers,
      body: request.body,
    });
  } catch (networkFailure) {
    throw new ApiError({
      status: 0,
      code: "NETWORK_ERROR",
      message: `Could not reach the backend: ${(networkFailure as Error).message}`,
      requestId: null,
      method: request.method,
      path: request.path,
    });
  }
  const bodyText = await response.text();
  let parsedBody: unknown = null;
  if (bodyText) {
    try {
      parsedBody = JSON.parse(bodyText);
    } catch {
      parsedBody = bodyText;
    }
  }
  const responseHeaders: Record<string, string> = {};
  response.headers.forEach((value, key) => {
    responseHeaders[key] = value;
  });
  return {
    status: response.status,
    requestId: response.headers.get("x-request-id"),
    headers: responseHeaders,
    bodyText,
    parsedBody,
    durationMs: Math.round(performance.now() - startedAt),
  };
}

interface ErrorEnvelopeShape {
  error?: { code?: string; message?: string; requestId?: string; details?: FieldErrors };
  detail?: unknown;
}

function toApiError(request: RawRequest, response: RawResponse): ApiError {
  const envelope = (typeof response.parsedBody === "object" ? response.parsedBody : null) as
    | ErrorEnvelopeShape
    | null;
  if (envelope?.error) {
    return new ApiError({
      status: response.status,
      code: envelope.error.code ?? "UNKNOWN",
      message: envelope.error.message ?? `HTTP ${response.status}`,
      requestId: envelope.error.requestId ?? response.requestId,
      details: envelope.error.details,
      method: request.method,
      path: request.path,
    });
  }
  const fallbackMessage =
    response.status === 502 || response.status === 504
      ? "Backend is not reachable through the dev proxy (is it running on BACKEND_URL?)"
      : `Unexpected error response: ${response.bodyText.slice(0, 300) || "(empty body)"}`;
  return new ApiError({
    status: response.status,
    code: "NON_ENVELOPE_ERROR",
    message: fallbackMessage,
    requestId: response.requestId,
    method: request.method,
    path: request.path,
  });
}

export interface JsonResponse<ResponseBody> {
  body: ResponseBody;
  headers: Record<string, string>;
}

export async function requestJson<ResponseBody>(request: RawRequest): Promise<ResponseBody> {
  return (await requestJsonWithHeaders<ResponseBody>(request)).body;
}

export async function requestJsonWithHeaders<ResponseBody>(
  request: RawRequest,
): Promise<JsonResponse<ResponseBody>> {
  const response = await sendRawRequest(request);
  if (response.status >= 200 && response.status < 300) {
    return { body: response.parsedBody as ResponseBody, headers: response.headers };
  }
  const error = toApiError(request, response);
  const tokenWasSent = request.authenticated !== false && readStoredAccessToken() !== null;
  if (error.status === 401 && tokenWasSent) {
    sessionRejectedListeners.forEach((listener) => listener(error));
  }
  throw error;
}

export function getJson<ResponseBody>(path: string, query?: QueryParams): Promise<ResponseBody> {
  return requestJson<ResponseBody>({ method: "GET", path: `${path}${buildQueryString(query)}` });
}

export function sendJson<ResponseBody>(
  method: "POST" | "PATCH" | "PUT" | "DELETE",
  path: string,
  body?: unknown,
  options: { authenticated?: boolean } = {},
): Promise<ResponseBody> {
  return requestJson<ResponseBody>({
    method,
    path,
    body: body === undefined ? undefined : JSON.stringify(body),
    contentType: body === undefined ? undefined : "application/json",
    authenticated: options.authenticated,
  });
}
