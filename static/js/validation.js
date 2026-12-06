// Client-side validation that mirrors the server rules (app/constants.py).
// It gives instant feedback only; the server remains the source of truth.

export const SEVERITY_MIN = 1;
export const SEVERITY_MAX = 10;
export const MAX_SYMPTOM_LENGTH = 500;
export const MAX_PATIENT_ID_LENGTH = 64;
export const PATIENT_ID_PATTERN = /^[A-Za-z0-9_-]+$/;
export const FUTURE_TOLERANCE_MS = 5 * 60 * 1000;
export const EARLIEST_TIMESTAMP = new Date("1900-01-01T00:00:00Z");

/** Return an error message for an invalid patient ID, or null if it is valid. */
export function validatePatientId(rawValue) {
  const value = rawValue.trim();
  if (!value) {
    return "Enter a patient ID.";
  }
  if (value.length > MAX_PATIENT_ID_LENGTH) {
    return `Patient ID must be at most ${MAX_PATIENT_ID_LENGTH} characters.`;
  }
  if (!PATIENT_ID_PATTERN.test(value)) {
    return "Use only letters, numbers, hyphens (-) or underscores (_).";
  }
  return null;
}

/**
 * Validate the symptom form.
 * @param {{patientId: string, symptom: string, severity: number, occurredAt: Date | null}} values
 * @returns {Record<string, string>} map of field name -> error message (empty when valid)
 */
export function validateSymptomForm({ patientId, symptom, severity, occurredAt }, now = new Date()) {
  const errors = {};

  const patientError = validatePatientId(patientId);
  if (patientError) {
    errors.patient_id = patientError;
  }

  const trimmed = symptom.trim();
  if (!trimmed) {
    errors.symptom = "Describe the symptom (it can't be blank).";
  } else if (trimmed.length > MAX_SYMPTOM_LENGTH) {
    errors.symptom = `Keep the description to ${MAX_SYMPTOM_LENGTH} characters or fewer.`;
  }

  if (!Number.isInteger(severity) || severity < SEVERITY_MIN || severity > SEVERITY_MAX) {
    errors.severity = `Severity must be a whole number from ${SEVERITY_MIN} to ${SEVERITY_MAX}.`;
  }

  if (occurredAt !== null) {
    if (Number.isNaN(occurredAt.getTime())) {
      errors.timestamp = "Enter a valid date and time.";
    } else if (occurredAt.getTime() > now.getTime() + FUTURE_TOLERANCE_MS) {
      errors.timestamp = "The time can't be in the future.";
    } else if (occurredAt < EARLIEST_TIMESTAMP) {
      errors.timestamp = "The date must be on or after 1 January 1900.";
    }
  }

  return errors;
}

/** Map a severity to a human label and a CSS modifier (colour is never the only signal). */
export function severityBand(severity) {
  if (severity <= 3) {
    return { label: "Mild", level: "mild" };
  }
  if (severity <= 6) {
    return { label: "Moderate", level: "moderate" };
  }
  return { label: "Severe", level: "severe" };
}

const pad = (n) => String(n).padStart(2, "0");

/** Format a Date as an ISO 8601 string with the user's UTC offset, e.g. 2026-01-31T14:30:00+05:30. */
export function toIsoWithOffset(date) {
  const offsetMinutes = -date.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? "+" : "-";
  const abs = Math.abs(offsetMinutes);
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}` +
    `${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`
  );
}

/** Format a Date for a <input type="datetime-local"> value (local time, minute precision). */
export function toDateTimeLocalValue(date) {
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}
