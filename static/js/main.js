// Entry point: wires DOM events to the API and rendering modules.

import * as api from "./api.js";
import { renderSeverityChart, showChartMessage } from "./chart.js";
import * as ui from "./ui.js";
import {
  MAX_SYMPTOM_LENGTH,
  toDateTimeLocalValue,
  toIsoWithOffset,
  validatePatientId,
  validateSymptomForm,
} from "./validation.js";

const STORAGE_KEY = "healthtrack:lastPatientId";

const state = {
  patientId: null,
  order: "asc",
  isSubmitting: false,
  timestampEdited: false,
  // Incremented on every load so a slow, stale response can't overwrite a newer one.
  loadToken: 0,
};

const $ = (id) => document.getElementById(id);

/* ---------- localStorage (may be unavailable, e.g. privacy mode) ---------- */

function rememberPatient(patientId) {
  try {
    localStorage.setItem(STORAGE_KEY, patientId);
  } catch {
    // Storage is a convenience only; ignore failures.
  }
}

function recallPatient() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

/* ---------- Loading data ---------- */

/** Load history (table + chart) and the summary for the current patient in parallel. */
async function loadPatientData() {
  const patientId = state.patientId;
  const token = ++state.loadToken;
  ui.renderHistoryLoading(patientId);
  ui.renderSummaryLoading();

  const [history, summary] = await Promise.allSettled([
    api.fetchHistory(patientId, state.order),
    api.fetchSummary(patientId),
  ]);
  if (token !== state.loadToken) {
    return; // the user switched patient or order while we were waiting
  }

  if (history.status === "fulfilled") {
    ui.renderHistory(patientId, history.value.items);
    renderSeverityChart(history.value.items);
  } else {
    ui.renderHistoryError(history.reason.message, { onRetry: loadPatientData });
    showChartMessage("The chart will appear once the history loads.");
  }

  if (summary.status === "fulfilled") {
    ui.renderSummary(summary.value);
  } else {
    ui.renderSummaryError(summary.reason.message, { onRetry: loadPatientData });
  }
}

function selectPatient(patientId) {
  state.patientId = patientId;
  $("patient-id").value = patientId;
  rememberPatient(patientId);
  return loadPatientData();
}

/* ---------- Symptom form ---------- */

function resetTimestamp() {
  const input = $("timestamp");
  const now = new Date();
  input.value = toDateTimeLocalValue(now);
  input.max = toDateTimeLocalValue(now);
  state.timestampEdited = false;
}

function readSymptomForm() {
  const timestampValue = $("timestamp").value;
  return {
    patientId: $("patient-id").value,
    symptom: $("symptom").value,
    severity: Number($("severity").value),
    // An untouched field means "now": let the server stamp the exact time.
    occurredAt: state.timestampEdited && timestampValue ? new Date(timestampValue) : null,
  };
}

function buildPayload(values) {
  const payload = {
    patient_id: values.patientId.trim(),
    symptom: values.symptom.trim(),
    severity: values.severity,
  };
  if (values.occurredAt) {
    payload.timestamp = toIsoWithOffset(values.occurredAt);
  }
  return payload;
}

function showSubmitError(error, payload) {
  if (error.kind === "validation") {
    const errors = Object.fromEntries(error.details.map((d) => [d.field, d.message]));
    const unmatched = ui.showFieldErrors(errors);
    ui.showFormError(unmatched.length ? unmatched.join(" ") : error.message);
    return;
  }
  // Network/timeout/server problems: keep the user's input and offer to resend
  // exactly the same payload.
  const onRetry = error.retryable ? () => submitPayload(payload) : undefined;
  ui.showFormError(error.message, { onRetry });
}

async function submitPayload(payload) {
  if (state.isSubmitting) {
    return;
  }
  state.isSubmitting = true;
  ui.setSubmitting(true);
  ui.hideFormError();
  ui.clearAllFieldErrors();
  try {
    await api.submitSymptom(payload);
  } catch (error) {
    showSubmitError(error, payload);
    return;
  } finally {
    state.isSubmitting = false;
    ui.setSubmitting(false);
  }

  ui.showToast(`Symptom saved for ${payload.patient_id}.`);
  $("symptom").value = "";
  ui.updateCharCounter(0, MAX_SYMPTOM_LENGTH);
  resetTimestamp();
  await selectPatient(payload.patient_id);
}

function onSymptomSubmit(event) {
  event.preventDefault();
  if (state.isSubmitting) {
    return;
  }
  ui.clearAllFieldErrors();
  ui.hideFormError();
  const values = readSymptomForm();
  const errors = validateSymptomForm(values);
  if (Object.keys(errors).length) {
    ui.showFieldErrors(errors);
    return;
  }
  submitPayload(buildPayload(values));
}

/* ---------- Patient form ---------- */

function onPatientSubmit(event) {
  event.preventDefault();
  ui.clearFieldError("patient_id");
  const value = $("patient-id").value;
  const error = validatePatientId(value);
  if (error) {
    ui.showFieldErrors({ patient_id: error });
    return;
  }
  selectPatient(value.trim());
}

/* ---------- Wiring ---------- */

function init() {
  $("patient-form").addEventListener("submit", onPatientSubmit);
  $("symptom-form").addEventListener("submit", onSymptomSubmit);

  $("symptom").addEventListener("input", (event) => {
    ui.updateCharCounter(event.target.value.length, MAX_SYMPTOM_LENGTH);
    ui.clearFieldError("symptom");
  });
  $("severity").addEventListener("input", (event) => {
    ui.updateSeverityReadout(Number(event.target.value));
  });
  $("timestamp").addEventListener("input", () => {
    state.timestampEdited = true;
    ui.clearFieldError("timestamp");
  });
  $("patient-id").addEventListener("input", () => ui.clearFieldError("patient_id"));
  $("order").addEventListener("change", (event) => {
    state.order = event.target.value;
    if (state.patientId) {
      loadPatientData();
    }
  });

  // Browsers may restore form values on reload; start from what is on screen.
  state.order = $("order").value;
  ui.updateSeverityReadout(Number($("severity").value));
  ui.updateCharCounter(0, MAX_SYMPTOM_LENGTH);
  resetTimestamp();

  const remembered = recallPatient();
  if (remembered && !validatePatientId(remembered)) {
    selectPatient(remembered);
  }
}

init();
