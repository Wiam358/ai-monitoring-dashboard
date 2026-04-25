const storageKey = "ai-monitoring-api-url";

const elements = {
  apiBaseUrl: document.getElementById("apiBaseUrl"),
  saveConfig: document.getElementById("saveConfig"),
  globalStatus: document.getElementById("globalStatus"),
  capturedAt: document.getElementById("capturedAt"),
  alertCount: document.getElementById("alertCount"),
  cpuValue: document.getElementById("cpuValue"),
  memoryValue: document.getElementById("memoryValue"),
  requestRateValue: document.getElementById("requestRateValue"),
  errorRateValue: document.getElementById("errorRateValue"),
  latencyValue: document.getElementById("latencyValue"),
  healthValue: document.getElementById("healthValue"),
  anomalyList: document.getElementById("anomalyList"),
  recommendationList: document.getElementById("recommendationList"),
  historyRows: document.getElementById("historyRows"),
};

function getApiBaseUrl() {
  return localStorage.getItem(storageKey) || "http://localhost:8100";
}

function setApiBaseUrl(url) {
  localStorage.setItem(storageKey, url.replace(/\/$/, ""));
}

function severityClass(severity) {
  return ["high", "medium", "low", "healthy"].includes(severity) ? severity : "low";
}

function formatDate(value) {
  if (!value) return "Pending";
  return new Date(value).toLocaleString();
}

function formatNumber(value, suffix = "") {
  return `${Number(value || 0).toFixed(2)}${suffix}`;
}

async function fetchJson(path) {
  const response = await fetch(`${getApiBaseUrl()}${path}`);
  if (!response.ok) {
    throw new Error(`Request failed with status ${response.status}`);
  }
  return response.json();
}

function renderAlerts(alerts) {
  elements.alertCount.textContent = String(alerts.length);
  elements.anomalyList.innerHTML = alerts.length
    ? alerts
        .map(
          (alert) => `
            <div class="list-item">
              <div class="badge ${severityClass(alert.severity)}">${alert.severity}</div>
              <h3>${alert.type}</h3>
              <p>${alert.message}</p>
              <small>${formatDate(alert.detected_at)}</small>
            </div>
          `
        )
        .join("")
    : `<div class="list-item"><p>No anomalies detected yet.</p></div>`;

  elements.historyRows.innerHTML = alerts.length
    ? alerts
        .map(
          (alert) => `
            <tr>
              <td>${formatDate(alert.detected_at)}</td>
              <td>${alert.type}</td>
              <td><span class="badge ${severityClass(alert.severity)}">${alert.severity}</span></td>
              <td>${alert.value}</td>
              <td>${alert.recommendation}</td>
            </tr>
          `
        )
        .join("")
    : `<tr><td colspan="5">No alert history available.</td></tr>`;
}

function renderRecommendations(recommendations) {
  elements.recommendationList.innerHTML = recommendations.length
    ? recommendations
        .map(
          (recommendation) => `
            <div class="list-item">
              <p>${recommendation}</p>
            </div>
          `
        )
        .join("")
    : `<div class="list-item"><p>No recommendations yet.</p></div>`;
}

function renderSnapshot(snapshotPayload) {
  const { metrics = {}, captured_at: capturedAt, global_status: globalStatus } = snapshotPayload;
  elements.globalStatus.textContent = globalStatus || "unknown";
  elements.capturedAt.textContent = formatDate(capturedAt);
  elements.cpuValue.textContent = formatNumber(metrics.cpu_usage_percent, "%");
  elements.memoryValue.textContent = formatNumber(metrics.memory_usage_mb, " MB");
  elements.requestRateValue.textContent = formatNumber(metrics.request_rate, " req/s");
  elements.errorRateValue.textContent = formatNumber(metrics.error_rate, " req/s");
  elements.latencyValue.textContent = formatNumber(metrics.avg_response_time_ms, " ms");
  elements.healthValue.textContent = metrics.health_status >= 1 ? "Healthy" : "Critical";
}

async function refreshDashboard() {
  try {
    const [snapshot, alertsResponse] = await Promise.all([
      fetchJson("/snapshot"),
      fetchJson("/alerts?limit=20"),
    ]);
    renderSnapshot(snapshot);
    renderAlerts(alertsResponse.alerts || []);
    renderRecommendations(snapshot.recommendations || []);
  } catch (error) {
    elements.globalStatus.textContent = "unreachable";
    elements.anomalyList.innerHTML = `<div class="list-item"><p>${error.message}</p></div>`;
  }
}

elements.apiBaseUrl.value = getApiBaseUrl();
elements.saveConfig.addEventListener("click", () => {
  setApiBaseUrl(elements.apiBaseUrl.value);
  refreshDashboard();
});

refreshDashboard();
setInterval(refreshDashboard, 10000);

