// Thin wrapper around fetch() for the HealthTrack JSON API.

export class ApiError extends Error {
  constructor(message, { status = null, details = [] } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

async function request(path, { method = "GET", body } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new ApiError(data?.error?.message ?? "Request failed.", {
      status: response.status,
      details: data?.error?.details ?? [],
    });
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
