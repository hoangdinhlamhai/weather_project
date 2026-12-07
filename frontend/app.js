const elements = {
  connection: document.querySelector("#connection-state"),
  connectionLabel: document.querySelector("#connection-label"),
  lastUpdated: document.querySelector("#last-updated"),
  currentDate: document.querySelector("#current-date"),
  currentTemperature: document.querySelector("#current-temperature"),
  currentCondition: document.querySelector("#current-condition"),
  currentHumidity: document.querySelector("#current-humidity"),
  currentRain: document.querySelector("#current-rain"),
  currentCloud: document.querySelector("#current-cloud"),
  chart: document.querySelector("#temperature-chart"),
  chartDescription: document.querySelector("#chart-description"),
  chartArea: document.querySelector("#chart-area"),
  chartLine: document.querySelector("#chart-line"),
  chartPoints: document.querySelector("#chart-points"),
  chartYLabels: document.querySelector("#chart-y-labels"),
  chartXLabels: document.querySelector("#chart-x-labels"),
  chartOverlay: document.querySelector("#chart-overlay"),
  trendNote: document.querySelector("#trend-note"),
  forecastTemperature: document.querySelector("#forecast-temperature"),
  forecastCondition: document.querySelector("#forecast-condition"),
  forecastDate: document.querySelector("#forecast-date"),
  forecastEmpty: document.querySelector("#forecast-empty"),
  modelVersion: document.querySelector("#model-version"),
  clusterCount: document.querySelector("#cluster-count"),
  clusterList: document.querySelector("#cluster-list"),
  recentRows: document.querySelector("#recent-rows"),
  period: document.querySelector("#period-select"),
  refresh: document.querySelector("#refresh-button"),
  message: document.querySelector("#global-message"),
};

const numberFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
const dayFormat = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "short" });
const fullDateFormat = new Intl.DateTimeFormat("vi-VN", {
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
});
let messageTimer;

function formatNumber(value, suffix = "") {
  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? `${numberFormat.format(numericValue)}${suffix}` : "—";
}

function formatDate(value, options = "short") {
  if (!value) return "—";
  const date = new Date(`${String(value).slice(0, 10)}T00:00:00`);
  if (Number.isNaN(date.getTime())) return "—";
  return options === "full" ? fullDateFormat.format(date) : dayFormat.format(date);
}

function describeWeather(row) {
  const rain = Number(row?.rain_sum);
  const cloud = Number(row?.cloud_cover);
  if (Number.isFinite(rain) && rain >= 1) return "Có mưa";
  if (Number.isFinite(cloud) && cloud >= 75) return "Nhiều mây";
  if (Number.isFinite(cloud) && cloud >= 35) return "Mây rải rác";
  return "Trời quang";
}

function setConnection(state, label) {
  elements.connection.dataset.state = state;
  elements.connectionLabel.textContent = label;
}

function setChartMessage(message, visible = true) {
  elements.chartOverlay.textContent = message;
  elements.chartOverlay.hidden = !visible;
  if (visible) {
    elements.chartDescription.textContent = message;
  }
}

function svgElement(name, attributes = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function renderChart(rows) {
  const points = rows
    .map((row) => ({ date: row.time, value: Number(row.temperature_2m) }))
    .filter((point) => Number.isFinite(point.value));

  elements.chartPoints.replaceChildren();
  elements.chartXLabels.replaceChildren();
  elements.chartYLabels.replaceChildren();

  if (!points.length) {
    elements.chartArea.setAttribute("d", "");
    elements.chartLine.setAttribute("d", "");
    setChartMessage("Chưa có dữ liệu nhiệt độ cho khoảng thời gian này.");
    elements.chartDescription.textContent = "Không có dữ liệu nhiệt độ cho biểu đồ.";
    elements.trendNote.textContent = "Hãy thử một khoảng thời gian khác hoặc làm mới dữ liệu.";
    return;
  }

  const width = 720;
  const plot = { left: 48, right: 704, top: 24, bottom: 206 };
  const values = points.map((point) => point.value);
  const minValue = Math.floor(Math.min(...values) - 1);
  const maxValue = Math.ceil(Math.max(...values) + 1);
  const range = Math.max(1, maxValue - minValue);
  const xAt = (index) => plot.left + (points.length === 1 ? 0 : (index / (points.length - 1)) * (plot.right - plot.left));
  const yAt = (value) => plot.bottom - ((value - minValue) / range) * (plot.bottom - plot.top);
  const path = points.map((point, index) => `${index === 0 ? "M" : "L"}${xAt(index).toFixed(2)},${yAt(point.value).toFixed(2)}`).join(" ");
  const area = `${path} L${xAt(points.length - 1).toFixed(2)},${plot.bottom} L${xAt(0).toFixed(2)},${plot.bottom} Z`;

  elements.chartLine.setAttribute("d", path);
  elements.chartArea.setAttribute("d", area);
  setChartMessage("", false);

  for (let index = 0; index < 4; index += 1) {
    const ratio = index / 3;
    const value = maxValue - ratio * range;
    const y = plot.top + ratio * (plot.bottom - plot.top);
    const label = svgElement("text", { x: 38, y: y + 3, "text-anchor": "end" });
    label.textContent = `${numberFormat.format(value)}°`;
    elements.chartYLabels.append(label);
  }

  const labelIndices = [...new Set([0, Math.floor((points.length - 1) / 2), points.length - 1])];
  labelIndices.forEach((index) => {
    const label = svgElement("text", {
      x: xAt(index),
      y: 233,
      "text-anchor": index === 0 ? "start" : index === points.length - 1 ? "end" : "middle",
    });
    label.textContent = formatDate(points[index].date);
    elements.chartXLabels.append(label);
  });

  points.forEach((point, index) => {
    if (points.length > 28 && index % 3 !== 0 && index !== points.length - 1) return;
    const circle = svgElement("circle", {
      cx: xAt(index),
      cy: yAt(point.value),
      r: index === points.length - 1 ? 5 : 3,
      class: index === points.length - 1 ? "chart-point is-latest" : "chart-point",
    });
    const title = svgElement("title");
    title.textContent = `${formatDate(point.date, "full")}: ${formatNumber(point.value, " °C")}`;
    circle.append(title);
    elements.chartPoints.append(circle);
  });

  const mean = values.reduce((total, value) => total + value, 0) / values.length;
  elements.trendNote.textContent = `${points.length} mốc quan sát · nhiệt độ trung bình ${formatNumber(mean, " °C")}.`;
  elements.chartDescription.textContent = `Biểu đồ có ${points.length} mốc nhiệt độ, từ ${formatNumber(minValue, " °C")} đến ${formatNumber(maxValue, " °C")}. Mốc gần nhất là ${formatNumber(values.at(-1), " °C")}.`;
}

function renderCurrent(rows) {
  const latest = rows.at(-1);
  if (!latest) {
    elements.currentDate.textContent = "Chưa có bản ghi";
    elements.currentTemperature.textContent = "—";
    elements.currentCondition.textContent = "Chưa có dữ liệu quan sát";
    elements.currentHumidity.textContent = "—";
    elements.currentRain.textContent = "—";
    elements.currentCloud.textContent = "—";
    elements.lastUpdated.textContent = "Chưa có dữ liệu trong cơ sở dữ liệu.";
    return;
  }

  elements.currentDate.textContent = formatDate(latest.time, "full");
  elements.currentTemperature.textContent = formatNumber(latest.temperature_2m);
  elements.currentCondition.textContent = describeWeather(latest);
  elements.currentHumidity.textContent = formatNumber(latest.humidity_2m, "%");
  elements.currentRain.textContent = formatNumber(latest.rain_sum, " mm");
  elements.currentCloud.textContent = formatNumber(latest.cloud_cover, "%");
  elements.lastUpdated.textContent = `Bản ghi mới nhất · ${formatDate(latest.time, "full")}`;
}

function renderPrediction(prediction) {
  if (!prediction) {
    elements.forecastTemperature.innerHTML = "—<span>°</span>";
    elements.forecastCondition.textContent = "Chưa có dự báo";
    elements.forecastDate.textContent = "Mô hình cần đủ dữ liệu lịch sử.";
    elements.forecastEmpty.hidden = false;
    elements.modelVersion.textContent = "";
    return;
  }
  elements.forecastTemperature.innerHTML = `${formatNumber(prediction.temperature_pred)}<span>°</span>`;
  elements.forecastCondition.textContent = prediction.weather_type_pred || "Chưa xác định loại thời tiết";
  elements.forecastDate.textContent = `Cho ngày ${formatDate(prediction.predict_for_datetime, "full")}`;
  elements.forecastEmpty.hidden = true;
  elements.modelVersion.textContent = prediction.model_version ? `Phiên bản mô hình · ${prediction.model_version}` : "";
}

function renderClusters(clusters) {
  elements.clusterCount.textContent = `${clusters.length} ngày`;
  elements.clusterList.replaceChildren();
  if (!clusters.length) {
    const item = document.createElement("li");
    item.className = "list-placeholder";
    item.textContent = "Chưa có ngày nào được phân cụm.";
    elements.clusterList.append(item);
    return;
  }

  clusters.slice(0, 5).forEach((cluster) => {
    const item = document.createElement("li");
    const label = document.createElement("span");
    label.className = "cluster-label";
    const marker = document.createElement("span");
    marker.className = "cluster-marker";
    marker.dataset.cluster = String((Number(cluster.cluster_id) % 5) + 1);
    marker.setAttribute("aria-hidden", "true");
    label.append(marker, document.createTextNode(cluster.cluster_label || `Nhóm ${cluster.cluster_id}`));
    const date = document.createElement("time");
    date.className = "cluster-date";
    date.dateTime = String(cluster.date || "").slice(0, 10);
    date.textContent = formatDate(cluster.date);
    item.append(label, date);
    elements.clusterList.append(item);
  });
}

function renderRecent(rows) {
  elements.recentRows.replaceChildren();
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "table-state";
    cell.textContent = "Chưa có dữ liệu quan sát. Hãy kiểm tra dịch vụ nạp dữ liệu.";
    row.append(cell);
    elements.recentRows.append(row);
    return;
  }

  rows.slice(-7).reverse().forEach((entry) => {
    const row = document.createElement("tr");
    const values = [
      formatDate(entry.time, "full"),
      formatNumber(entry.temperature_2m, " °C"),
      formatNumber(entry.humidity_2m, "%"),
      formatNumber(entry.rain_sum, " mm"),
      formatNumber(entry.wind_speed_10m, " km/h"),
    ];
    values.forEach((value, index) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      if (index === 1) cell.className = "temperature-cell";
      row.append(cell);
    });
    elements.recentRows.append(row);
  });
}

function showMessage(message) {
  window.clearTimeout(messageTimer);
  elements.message.textContent = message;
  elements.message.classList.add("is-visible");
  messageTimer = window.setTimeout(() => elements.message.classList.remove("is-visible"), 4200);
}

async function requestJson(path) {
  const response = await fetch(path, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

async function loadDashboard() {
  elements.refresh.disabled = true;
  elements.refresh.querySelector(".refresh-symbol").textContent = "…";
  setConnection("loading", "Đang cập nhật");
  setChartMessage("Đang tải lịch sử nhiệt độ…");

  const groupby = elements.period.value;
  const results = await Promise.allSettled([
    requestJson(`/api/weather?groupby=${encodeURIComponent(groupby)}&limit=180`),
    requestJson("/api/predictions/latest"),
    requestJson("/api/clusters?limit=90"),
    requestJson("/api/health"),
  ]);

  const [weatherResult, predictionResult, clusterResult, healthResult] = results;
  const errors = [];

  if (weatherResult.status === "fulfilled" && Array.isArray(weatherResult.value)) {
    const rows = weatherResult.value;
    renderCurrent(rows);
    renderChart(rows);
    renderRecent(rows);
  } else {
    errors.push("lịch sử thời tiết");
    const detail = weatherResult.status === "rejected" ? weatherResult.reason.message : "phản hồi không hợp lệ";
    renderCurrent([]);
    renderRecent([]);
    setChartMessage("Không tải được biểu đồ. Hãy thử làm mới dữ liệu.");
    showMessage(`Không tải được lịch sử thời tiết (${detail}).`);
  }

  if (predictionResult.status === "fulfilled") {
    renderPrediction(predictionResult.value);
  } else {
    errors.push("dự báo");
    renderPrediction(null);
  }

  if (clusterResult.status === "fulfilled" && Array.isArray(clusterResult.value)) {
    renderClusters(clusterResult.value);
  } else {
    errors.push("phân cụm");
    renderClusters([]);
  }

  if (healthResult.status === "fulfilled") {
    setConnection("ready", errors.length ? "Dữ liệu chưa đầy đủ" : "Đang hoạt động");
  } else {
    setConnection("error", "API chưa sẵn sàng");
    errors.push("kết nối API");
  }

  if (errors.length) showMessage(`Một số dữ liệu chưa tải được: ${errors.join(", ")}.`);
  elements.refresh.disabled = false;
  elements.refresh.querySelector(".refresh-symbol").textContent = "↻";
}

elements.period.addEventListener("change", loadDashboard);
elements.refresh.addEventListener("click", loadDashboard);
loadDashboard();
