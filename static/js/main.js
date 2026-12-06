// Entry point: wires DOM events to the API and rendering modules.

import * as api from "./api.js";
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

async function loadHistory() {
  const patientId = state.patientId;
  try {
    const history = await api.fetchHistory(patientId, state.order);
    ui.renderHistory(patientId, history.items);
  } catch (error) {
    ui.renderHistoryError(error.message);
  }
}

function selectPatient(patientId) {
  state.patientId = patientId;
  $("patient-id").value = patientId;
  rememberPatient(patientId);
  return loadHistory();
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

async function submitPayload(payload) {
  state.isSubmitting = true;
  $("submit-button").disabled = true;
  ui.hideFormError();
  try {
    await api.submitSymptom(payload);
    ui.showToast("Symptom saved.");
    $("symptom").value = "";
    ui.updateCharCounter(0, MAX_SYMPTOM_LENGTH);
    resetTimestamp();
    await selectPatient(payload.patient_id);
  } catch (error) {
    if (error.status === 422) {
      const errors = Object.fromEntries(error.details.map((d) => [d.field, d.message]));
      const unmatched = ui.showFieldErrors(errors);
      if (unmatched.length) {
        ui.showFormError(unmatched.join(" "));
      }
    } else {
      ui.showFormError(error.message);
    }
  } finally {
    state.isSubmitting = false;
    $("submit-button").disabled = false;
  }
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
      loadHistory();
    }
  });

  ui.updateSeverityReadout(Number($("severity").value));
  ui.updateCharCounter(0, MAX_SYMPTOM_LENGTH);
  resetTimestamp();

  const remembered = recallPatient();
  if (remembered && !validatePatientId(remembered)) {
    selectPatient(remembered);
  }
}

init();
