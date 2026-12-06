// Thin wrapper around fetch() for the HealthTrack JSON API.
//
// Every failure is turned into an ApiError with a `kind` the UI can act on:
//   "network"      - the request never reached the server (offline, server down)
//   "timeout"      - no complete response within REQUEST_TIMEOUT_MS
//   "validation"   - 422, with per-field `details` from the server
//   "server"       - 5xx
//   "client"       - other 4xx
//   "bad_response" - the server answered with something that is not our JSON

export const REQUEST_TIMEOUT_MS = 8000;

export const MESSAGES = {
  network: "Couldn't reach the server. Check your connection and try again.",
  timeout: "The server is taking too long to respond. Please try again.",
  validation: "Please fix the highlighted fields.",
  server: "Something went wrong on our side. Please try again in a moment.",
  client: "The request could not be completed.",
  bad_response: "The server sent an unexpected response. Please try again.",
};

/** Kinds of failure where simply trying again may succeed. */
const RETRYABLE = new Set(["network", "timeout", "server", "bad_response"]);

export class ApiError extends Error {
  constructor(kind, message, { status = null, details = [] } = {}) {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
    this.details = details;
  }

  get retryable() {
    return RETRYABLE.has(this.kind);
  }
}

/** Parse a response body as JSON; returns undefined if it is empty or not JSON. */
async function readJson(response) {
  const text = await response.text();
  if (!text) {
    return undefined;
  }
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

function errorFromResponse(response, data) {
  const envelope = data?.error;
  if (response.status === 422) {
    const details = Array.isArray(envelope?.details) ? envelope.details : [];
    return new ApiError("validation", MESSAGES.validation, { status: 422, details });
  }
  if (response.status >= 500) {
    return new ApiError("server", MESSAGES.server, { status: response.status });
  }
  if (!envelope) {
    return new ApiError("bad_response", MESSAGES.bad_response, { status: response.status });
  }
  return new ApiError("client", envelope.message || MESSAGES.client, { status: response.status });
}

async function request(path, { method = "GET", body, timeoutMs = REQUEST_TIMEOUT_MS } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const headers = { Accept: "application/json" };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  let response;
  let data;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    // Reading the body is inside the timeout too: a stalled body must not hang the UI.
    data = await readJson(response);
  } catch (error) {
    if (error.name === "AbortError") {
      throw new ApiError("timeout", MESSAGES.timeout);
    }
    // fetch() only rejects when no HTTP response arrived at all.
    throw new ApiError("network", MESSAGES.network);
  } finally {
    clearTimeout(timer);
  }

  if (!response.ok) {
    throw errorFromResponse(response, data);
  }
  if (data === undefined) {
    throw new ApiError("bad_response", MESSAGES.bad_response, { status: response.status });
  }
  return data;
}

const patientPath = (patientId) => `/api/patients/${encodeURIComponent(patientId)}`;

export function submitSymptom(payload) {
  return request("/api/symptoms", { method: "POST", body: payload });
}

export function fetchHistory(patientId, order = "asc") {
  const query = new URLSearchParams({ order });
  return request(`${patientPath(patientId)}/symptoms?${query}`);
}

export function fetchSummary(patientId) {
  return request(`${patientPath(patientId)}/summary`);
}
