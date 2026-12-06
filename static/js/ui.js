// DOM rendering helpers. User-supplied text is only ever inserted with
// textContent (never innerHTML), so symptom descriptions cannot inject markup.

import { severityBand } from "./validation.js";

const byId = (id) => document.getElementById(id);

// Server field name -> [input id, error element id]
const FIELD_ELEMENTS = {
  patient_id: ["patient-id", "patient-id-error"],
  symptom: ["symptom", "symptom-error"],
  severity: ["severity", "severity-error"],
  timestamp: ["timestamp", "timestamp-error"],
};

const dateTimeFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

/** Format an ISO string or epoch milliseconds as a readable local date and time. */
export function formatDateTime(value) {
  return dateTimeFormat.format(new Date(value));
}

function el(tag, { className, text } = {}) {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text !== undefined) {
    node.textContent = text;
  }
  return node;
}

/* ---------- Field errors ---------- */

export function showFieldError(field, message) {
  const ids = FIELD_ELEMENTS[field];
  if (!ids) {
    return false;
  }
  const [inputId, errorId] = ids;
  byId(inputId).setAttribute("aria-invalid", "true");
  const errorNode = byId(errorId);
  errorNode.textContent = message;
  errorNode.hidden = false;
  return true;
}

export function clearFieldError(field) {
  const [inputId, errorId] = FIELD_ELEMENTS[field];
  byId(inputId).removeAttribute("aria-invalid");
  const errorNode = byId(errorId);
  errorNode.textContent = "";
  errorNode.hidden = true;
}

export function clearAllFieldErrors() {
  Object.keys(FIELD_ELEMENTS).forEach(clearFieldError);
}

/** Show several field errors and move focus to the first invalid input. */
export function showFieldErrors(errors) {
  const unmatched = [];
  let firstInput = null;
  for (const [field, message] of Object.entries(errors)) {
    if (showFieldError(field, message)) {
      firstInput ??= byId(FIELD_ELEMENTS[field][0]);
    } else {
      unmatched.push(message);
    }
  }
  firstInput?.focus();
  return unmatched;
}

/* ---------- Form status ---------- */

function retryButton(onRetry, label = "Retry") {
  const button = el("button", { className: "btn btn--secondary btn--small", text: label });
  button.type = "button";
  button.addEventListener("click", onRetry, { once: true });
  return button;
}

/** Show a form-level error; with `onRetry`, add a Retry button that re-sends the request. */
export function showFormError(message, { onRetry } = {}) {
  const box = byId("form-status");
  const children = [el("p", { text: message })];
  if (onRetry) {
    children.push(retryButton(onRetry));
  }
  box.replaceChildren(...children);
  box.hidden = false;
}

export function hideFormError() {
  const box = byId("form-status");
  box.replaceChildren();
  box.hidden = true;
}

let toastTimer = null;

export function showToast(message) {
  const toast = byId("toast");
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toast.hidden = true;
  }, 4000);
}

/* ---------- Symptom form widgets ---------- */

export function setSubmitting(isSubmitting) {
  const button = byId("submit-button");
  button.disabled = isSubmitting;
  button.classList.toggle("is-busy", isSubmitting);
  button.setAttribute("aria-busy", String(isSubmitting));
  button.querySelector(".btn__label").textContent = isSubmitting ? "Saving…" : "Save symptom";
}

export function updateCharCounter(length, max) {
  const counter = byId("symptom-counter");
  counter.textContent = `${length} / ${max}`;
  counter.classList.toggle("counter--near-limit", length >= max * 0.9);
}

export function updateSeverityReadout(severity) {
  const band = severityBand(severity);
  byId("severity-value").textContent = String(severity);
  byId("severity-band").textContent = band.label;
  byId("severity").setAttribute("aria-valuetext", `${severity} out of 10, ${band.label}`);
}

/* ---------- History table ---------- */

function severityBadge(severity) {
  const band = severityBand(severity);
  const badge = el("span", { className: `badge badge--${band.level}` });
  badge.append(el("span", { text: String(severity) }), el("span", { className: "badge__label", text: band.label }));
  return badge;
}

export function renderHistory(patientId, items) {
  const meta = byId("history-meta");
  const status = byId("history-status");
  const wrap = byId("history-table-wrap");
  const body = byId("history-body");

  const noun = items.length === 1 ? "entry" : "entries";
  meta.textContent = `Patient ${patientId} · ${items.length} ${noun}`;

  if (items.length === 0) {
    status.className = "state state--empty";
    status.replaceChildren(el("p", { text: "No symptoms logged yet for this patient." }));
    wrap.hidden = true;
    body.replaceChildren();
    return;
  }

  status.className = "state";
  status.replaceChildren();
  const rows = items.map((item) => {
    const row = document.createElement("tr");
    const when = el("td", { className: "cell-when" });
    const time = el("time", { text: formatDateTime(item.timestamp) });
    time.dateTime = item.timestamp;
    when.append(time);
    const severity = el("td");
    severity.append(severityBadge(item.severity));
    row.append(when, el("td", { className: "cell-symptom", text: item.symptom }), severity);
    return row;
  });
  body.replaceChildren(...rows);
  wrap.hidden = false;
}

export function renderHistoryLoading(patientId) {
  const status = byId("history-status");
  byId("history-meta").textContent = `Patient ${patientId}`;
  status.className = "state state--loading";
  const spinner = el("span", { className: "spinner" });
  spinner.setAttribute("aria-hidden", "true");
  status.replaceChildren(spinner, document.createTextNode("Loading history…"));
  byId("history-table-wrap").hidden = true;
}

export function renderHistoryError(message, { onRetry } = {}) {
  const status = byId("history-status");
  status.className = "state state--error";
  const children = [el("p", { text: `Couldn't load the history. ${message}` })];
  if (onRetry) {
    children.push(retryButton(onRetry));
  }
  status.replaceChildren(...children);
  byId("history-table-wrap").hidden = true;
}

/* ---------- Summary card ---------- */

const TREND_TEXT = {
  improving: {
    icon: "↓",
    label: "Improving",
    detail: "Severity has been going down.",
    tone: "good",
  },
  worsening: {
    icon: "↑",
    label: "Worsening",
    detail: "Severity has been going up.",
    tone: "bad",
  },
  stable: {
    icon: "→",
    label: "Stable",
    detail: "Severity has stayed about the same.",
    tone: "neutral",
  },
  insufficient_data: {
    icon: "…",
    label: "Not enough data",
    detail: "Needs at least 3 entries in the last 14 days.",
    tone: "neutral",
  },
};

function setSummaryStatus(variant, children) {
  const status = byId("summary-status");
  status.className = `state state--${variant}`;
  status.replaceChildren(...children);
  byId("summary-stats").hidden = true;
}

export function renderSummaryLoading() {
  const spinner = el("span", { className: "spinner" });
  spinner.setAttribute("aria-hidden", "true");
  setSummaryStatus("loading", [spinner, document.createTextNode("Loading summary…")]);
}

export function renderSummaryError(message, { onRetry } = {}) {
  const children = [el("p", { text: `Couldn't load the summary. ${message}` })];
  if (onRetry) {
    children.push(retryButton(onRetry));
  }
  setSummaryStatus("error", children);
}

export function renderSummary(summary) {
  if (summary.count === 0) {
    setSummaryStatus("empty", [el("p", { text: "No data yet. Log a symptom to build a summary." })]);
    return;
  }

  byId("stat-count").textContent = String(summary.count);
  byId("stat-average").textContent = `${summary.average_severity.toFixed(1)} / 10`;
  byId("stat-max").textContent = `${summary.max_severity} / 10`;
  byId("stat-common").textContent = summary.most_common_symptom;

  const trend = TREND_TEXT[summary.trend] ?? TREND_TEXT.insufficient_data;
  const pill = el("span", { className: `trend__pill trend__pill--${trend.tone}` });
  const icon = el("span", { text: trend.icon });
  icon.setAttribute("aria-hidden", "true");
  pill.append(icon, el("span", { text: trend.label }));
  const wrapper = el("span", { className: "trend" });
  wrapper.append(pill, el("span", { className: "trend__detail", text: trend.detail }));
  byId("stat-trend").replaceChildren(wrapper);

  const status = byId("summary-status");
  status.className = "state";
  status.replaceChildren();
  byId("summary-stats").hidden = false;
}
