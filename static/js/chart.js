// Severity trend chart.
//
// Chart.js is loaded on demand from jsDelivr (exact version + Subresource
// Integrity). If the CDN is unreachable or blocked, the rest of the page keeps
// working and a short "chart unavailable" note is shown instead.

import { formatDateTime } from "./ui.js";
import { severityBand } from "./validation.js";

const CHART_JS_URL = "https://cdn.jsdelivr.net/npm/chart.js@4.6.3/dist/chart.umd.min.js";
const CHART_JS_INTEGRITY = "sha384-15+MaZPOQzB6LgzespevqKOM2SRE6r5627BhWsFOtm0OQQS0adbw35Gsmt3mxPVE";
const LOAD_TIMEOUT_MS = 10000;
const MIN_POINTS = 2;
const TOOLTIP_TEXT_LIMIT = 80;

const BAND_COLOURS = { mild: "#1f8a5a", moderate: "#c27c00", severe: "#c4321f" };

let libraryPromise = null;
let chart = null;
let renderToken = 0;

const byId = (id) => document.getElementById(id);
const shortDate = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" });

function loadChartLibrary() {
  if (window.Chart) {
    return Promise.resolve(window.Chart);
  }
  libraryPromise ??= new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = CHART_JS_URL;
    script.integrity = CHART_JS_INTEGRITY;
    script.crossOrigin = "anonymous";
    script.async = true;
    const timer = setTimeout(() => reject(new Error("Chart.js load timed out")), LOAD_TIMEOUT_MS);
    script.addEventListener("load", () => {
      clearTimeout(timer);
      window.Chart ? resolve(window.Chart) : reject(new Error("Chart.js missing after load"));
    });
    script.addEventListener("error", () => {
      clearTimeout(timer);
      reject(new Error("Chart.js failed to load"));
    });
    document.head.append(script);
  }).catch((error) => {
    libraryPromise = null; // allow a later render to try again
    throw error;
  });
  return libraryPromise;
}

function destroyChart() {
  chart?.destroy();
  chart = null;
}

function showStatus(message, variant) {
  const status = byId("chart-status");
  const text = document.createElement("p");
  text.textContent = message;
  status.className = `state state--${variant}`;
  status.replaceChildren(text);
  byId("chart-wrap").hidden = true;
}

function truncate(text, limit) {
  return text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
}

function buildConfig(points) {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return {
    type: "line",
    data: {
      datasets: [
        {
          label: "Severity",
          data: points,
          borderColor: "#2459d6",
          backgroundColor: "rgba(36, 89, 214, 0.10)",
          fill: true,
          tension: 0.25,
          pointRadius: 5,
          pointHoverRadius: 7,
          pointBackgroundColor: points.map((p) => BAND_COLOURS[severityBand(p.y).level]),
          pointBorderColor: "#ffffff",
          pointBorderWidth: 1.5,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: reduceMotion ? false : { duration: 400 },
      interaction: { mode: "nearest", intersect: false },
      scales: {
        x: {
          type: "linear",
          ticks: { maxTicksLimit: 7, callback: (value) => shortDate.format(value) },
          grid: { display: false },
        },
        y: {
          min: 0,
          max: 10,
          ticks: { stepSize: 1 },
          title: { display: true, text: "Severity (1–10)" },
        },
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: (items) => formatDateTime(items[0].raw.x),
            label: (item) => `Severity ${item.raw.y}/10 (${severityBand(item.raw.y).label})`,
            afterLabel: (item) => truncate(item.raw.symptom, TOOLTIP_TEXT_LIMIT),
          },
        },
      },
    },
  };
}

/** Show an explanatory message instead of the chart (e.g. no patient, load failure). */
export function showChartMessage(message) {
  renderToken += 1;
  destroyChart();
  showStatus(message, "empty");
}

/** Render (or re-render) the chart for a patient's history items, in any order. */
export async function renderSeverityChart(items) {
  const token = ++renderToken;
  destroyChart();

  if (items.length < MIN_POINTS) {
    showStatus("Log at least 2 symptoms to see a severity trend.", "empty");
    return;
  }

  let Chart;
  try {
    Chart = await loadChartLibrary();
  } catch {
    if (token === renderToken) {
      showStatus(
        "Chart unavailable: the charting library couldn't be loaded. All entries are still listed in the history table.",
        "note",
      );
    }
    return;
  }
  if (token !== renderToken) {
    return; // a newer render started while the library was loading
  }

  const points = items
    .map((item) => ({ x: Date.parse(item.timestamp), y: item.severity, symptom: item.symptom }))
    .sort((a, b) => a.x - b.x);

  const status = byId("chart-status");
  status.className = "state";
  status.replaceChildren();
  byId("chart-wrap").hidden = false;
  chart = new Chart(byId("severity-chart"), buildConfig(points));
}
