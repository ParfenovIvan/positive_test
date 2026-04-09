const API_BASE = "http://localhost:8000";

const samplesNode = document.getElementById("samples");
const reportsListNode = document.getElementById("reports-list");
const reportForm = document.getElementById("report-form");
const statusNode = document.getElementById("form-status");
const dashboardTitleNode = document.getElementById("dashboard-title");
const summaryCardsNode = document.getElementById("summary-cards");
const distributionChartNode = document.getElementById("distribution-chart");
const suiteSummaryNode = document.getElementById("suite-summary");
const suitePairsBodyNode = document.getElementById("suite-pairs-body");
const fileBarsNode = document.getElementById("file-bars");
const filesTableBodyNode = document.getElementById("files-table-body");
const filesCountNode = document.getElementById("files-count");
const refreshReportsButton = document.getElementById("refresh-reports");

let reportsCache = [];

async function init() {
  await Promise.all([loadSamples(), loadReports()]);
}

async function loadSamples() {
  const response = await fetch(`${API_BASE}/api/samples`);
  const payload = await response.json();
  samplesNode.innerHTML = "";

  payload.items.forEach((item) => {
    const wrapper = document.createElement("label");
    wrapper.className = "checkbox-item";
    wrapper.innerHTML = `
      <input type="checkbox" name="sample-file" value="${item.name}" />
      <span>
        <strong>${item.name}</strong><br />
        <small>${item.path}</small>
      </span>
    `;
    samplesNode.appendChild(wrapper);
  });
}

async function loadReports() {
  const response = await fetch(`${API_BASE}/api/reports`);
  const payload = await response.json();
  reportsCache = payload.items;
  renderReports();
  if (reportsCache.length > 0) {
    await openReport(reportsCache[0].id);
  } else {
    clearDashboard();
  }
}

function renderReports() {
  reportsListNode.innerHTML = "";
  if (reportsCache.length === 0) {
    reportsListNode.innerHTML = `<p class="muted">Пока нет сохранённых отчётов.</p>`;
    return;
  }

  reportsCache.forEach((report) => {
    const metrics = report.summary.metrics || {};
    const lineCoverage = formatRate(metrics.line_coverage?.rate);
    const classCoverage = formatRate(metrics.class_coverage?.rate);
    const card = document.createElement("article");
    card.className = "report-item";
    card.innerHTML = `
      <strong>${report.name}</strong>
      <p class="muted">${new Date(report.created_at).toLocaleString("ru-RU")}</p>
      <p class="muted">Источники: ${(report.source_files || []).join(", ")}</p>
      <p>Line coverage: <strong>${lineCoverage}</strong></p>
      <p>Class coverage: <strong>${classCoverage}</strong></p>
      <button class="secondary-button" type="button">Открыть</button>
    `;
    card.querySelector("button").addEventListener("click", () => openReport(report.id));
    reportsListNode.appendChild(card);
  });
}

async function openReport(reportId) {
  const response = await fetch(`${API_BASE}/api/reports/${reportId}`);
  const payload = await response.json();
  renderDashboard(payload);
}

function renderDashboard(payload) {
  dashboardTitleNode.textContent = `${payload.name} • ${new Date(payload.created_at).toLocaleString("ru-RU")}`;
  const metrics = payload.report.summary.metrics || {};
  const files = payload.report.files || [];
  const suiteComparison = payload.report.suite_comparison || { suites: [], pairs: [] };

  summaryCardsNode.innerHTML = orderedMetricKeys(metrics)
    .filter((key) => metrics[key])
    .map((key) => buildMetricCard(labelForMetric(key), metrics[key]))
    .join("");

  renderDistributionChart(files);
  renderSuiteComparison(suiteComparison);
  renderFileBars(files);

  filesCountNode.textContent = `Всего файлов: ${files.length}`;
  filesTableBodyNode.innerHTML = files
    .map((file) => `
      <tr>
        <td>${file.path}</td>
        <td>${formatRate(file.metrics.line_coverage?.rate)}</td>
        <td>${formatRate(file.metrics.branch_coverage?.rate)}</td>
        <td>${formatRate(file.metrics.class_coverage?.rate)}</td>
        <td>${formatRate(file.metrics.method_coverage?.rate)}</td>
      </tr>
    `)
    .join("");
}

function buildMetricCard(label, value = {}) {
  const percent = normalizeRate(value.rate);
  const badge = gradeForRate(value.rate);
  return `
    <article class="metric-card">
      <div class="metric-topline">
        <div class="metric-label">${label}</div>
        <div class="metric-badge">${badge}</div>
      </div>
      <div class="metric-value">${formatRate(value.rate)}</div>
      <div class="muted">${value.covered ?? 0} / ${value.total ?? 0}</div>
      <div class="progress-track">
        <div class="progress-fill" style="width:${percent}%"></div>
      </div>
    </article>
  `;
}

function renderDistributionChart(files) {
  if (!files.length) {
    distributionChartNode.className = "distribution-chart empty-state";
    distributionChartNode.textContent = "Нет отчёта для анализа";
    return;
  }

  const buckets = {
    high: files.filter((file) => (file.metrics.line_coverage?.rate ?? 0) >= 0.8).length,
    medium: files.filter((file) => {
      const rate = file.metrics.line_coverage?.rate ?? 0;
      return rate >= 0.5 && rate < 0.8;
    }).length,
    low: files.filter((file) => (file.metrics.line_coverage?.rate ?? 0) < 0.5).length,
  };

  distributionChartNode.className = "distribution-chart";
  distributionChartNode.innerHTML = `
    <div class="distribution-stack">
      ${buildDistributionRow("Сильное", buckets.high, files.length, "good")}
      ${buildDistributionRow("Среднее", buckets.medium, files.length, "mid")}
      ${buildDistributionRow("Слабое", buckets.low, files.length, "bad")}
    </div>
  `;
}

function buildDistributionRow(label, count, total, style) {
  const width = total === 0 ? 0 : Math.round((count / total) * 100);
  return `
    <div class="distribution-bar">
      <strong>${label}</strong>
      <div class="distribution-track">
        <div class="distribution-fill fill-${style}" style="width:${width}%"></div>
      </div>
      <span class="muted">${count} шт.</span>
    </div>
  `;
}

function renderSuiteComparison(suiteComparison) {
  const suites = suiteComparison.suites || [];
  const pairs = suiteComparison.pairs || [];

  if (!suites.length) {
    suiteSummaryNode.className = "suite-summary empty-state";
    suiteSummaryNode.textContent = "После выбора отчёта здесь появится сравнение test suites";
    suitePairsBodyNode.innerHTML = `<tr><td colspan="6" class="muted">Нет данных для сравнения</td></tr>`;
    return;
  }

  suiteSummaryNode.className = "suite-summary";
  suiteSummaryNode.innerHTML = suites
    .map((suite) => `
      <article class="suite-card">
        <h4>${suite.id}</h4>
        <p class="muted">${suite.input.path}</p>
        <div class="suite-stats">
          <div class="suite-stat-line"><span>Line coverage</span><strong>${formatRate(suite.summary.metrics.line_coverage?.rate)}</strong></div>
          <div class="suite-stat-line"><span>Покрытых файлов</span><strong>${suite.contribution.covered_files}</strong></div>
          <div class="suite-stat-line"><span>Покрытых строк</span><strong>${suite.contribution.covered_lines}</strong></div>
          <div class="suite-stat-line"><span>Уникальных строк</span><strong>${suite.contribution.exclusive_lines}</strong></div>
          <div class="suite-stat-line"><span>Уникальных файлов</span><strong>${suite.contribution.exclusive_files}</strong></div>
        </div>
      </article>
    `)
    .join("");

  if (!pairs.length) {
    suitePairsBodyNode.innerHTML = `<tr><td colspan="6" class="muted">Для одного suite попарное сравнение не требуется</td></tr>`;
    return;
  }

  suitePairsBodyNode.innerHTML = pairs
    .map((pair) => `
      <tr>
        <td>${pair.left}</td>
        <td>${pair.right}</td>
        <td>${pair.shared_lines}</td>
        <td>${pair.left_only_lines}</td>
        <td>${pair.right_only_lines}</td>
        <td>${pair.shared_files}</td>
      </tr>
    `)
    .join("");
}

function renderFileBars(files) {
  if (!files.length) {
    fileBarsNode.className = "file-bars empty-state";
    fileBarsNode.textContent = "После выбора отчёта здесь появится сравнение файлов";
    return;
  }

  const topFiles = [...files]
    .sort((left, right) => (right.metrics.line_coverage?.rate ?? 0) - (left.metrics.line_coverage?.rate ?? 0))
    .slice(0, 10);

  fileBarsNode.className = "file-bars";
  fileBarsNode.innerHTML = topFiles
    .map((file) => {
      const rate = file.metrics.line_coverage?.rate ?? 0;
      const branchRate = file.metrics.branch_coverage?.rate;
      const classRate = file.metrics.class_coverage?.rate;
      const methodRate = file.metrics.method_coverage?.rate;
      const percent = normalizeRate(rate);
      const bandClass = classForRate(rate);
      return `
        <div class="file-bar-row">
          <div class="file-name">${file.path}</div>
          <div class="file-bar-track">
            <div class="file-bar-fill ${bandClass}" style="width:${percent}%"></div>
          </div>
          <div class="bar-number">${formatRate(rate)}</div>
          <div class="muted">ветки: ${formatRate(branchRate)} • классы: ${formatRate(classRate)} • методы: ${formatRate(methodRate)}</div>
        </div>
      `;
    })
    .join("");
}

function clearDashboard() {
  dashboardTitleNode.textContent = "Выберите отчёт слева или создайте новый";
  summaryCardsNode.innerHTML = "";
  distributionChartNode.className = "distribution-chart empty-state";
  distributionChartNode.textContent = "Нет отчёта для анализа";
  suiteSummaryNode.className = "suite-summary empty-state";
  suiteSummaryNode.textContent = "После выбора отчёта здесь появится сравнение test suites";
  suitePairsBodyNode.innerHTML = `<tr><td colspan="6" class="muted">Нет данных для сравнения</td></tr>`;
  fileBarsNode.className = "file-bars empty-state";
  fileBarsNode.textContent = "После выбора отчёта здесь появится сравнение файлов";
  filesCountNode.textContent = "";
  filesTableBodyNode.innerHTML = "";
}

reportForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  statusNode.textContent = "Собираем отчёт...";
  statusNode.className = "status";

  const formData = new FormData();
  formData.append("name", document.getElementById("report-name").value);

  const selectedSamples = Array.from(document.querySelectorAll('input[name="sample-file"]:checked')).map((node) => node.value);
  formData.append("sample_files", JSON.stringify(selectedSamples));

  const filesInput = document.getElementById("report-files");
  Array.from(filesInput.files).forEach((file) => formData.append("files", file));

  appendOptionalFile(formData, "api_coverage_file", document.getElementById("api-coverage-file"));
  appendOptionalFile(formData, "expertise_file", document.getElementById("expertise-file"));
  appendOptionalFile(formData, "test_automation_file", document.getElementById("test-automation-file"));

  const response = await fetch(`${API_BASE}/api/reports`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    statusNode.textContent = error.detail || "Не удалось собрать отчёт";
    statusNode.className = "status error";
    return;
  }

  const payload = await response.json();
  statusNode.textContent = `Отчёт «${payload.name}» сохранён.`;
  statusNode.className = "status success";
  reportForm.reset();
  await loadReports();
  renderDashboard({
    ...payload,
    created_at: new Date().toISOString(),
  });
});

refreshReportsButton.addEventListener("click", loadReports);

function normalizeRate(value) {
  if (value === null || value === undefined) {
    return 0;
  }
  return Math.max(0, Math.min(100, value * 100));
}

function formatRate(value) {
  if (value === null || value === undefined) {
    return "n/a";
  }
  return `${(value * 100).toFixed(1)}%`;
}

function labelForMetric(key) {
  const labels = {
    line_coverage: "Покрытие строк",
    branch_coverage: "Покрытие ветвлений",
    class_coverage: "Покрытие классов",
    method_coverage: "Покрытие методов",
    api_coverage: "Покрытие API",
    expertise: "Экспертиза",
    test_automation: "Автоматизация",
  };
  return labels[key] || key;
}

function orderedMetricKeys(metrics) {
  const preferred = [
    "line_coverage",
    "branch_coverage",
    "class_coverage",
    "method_coverage",
    "api_coverage",
    "expertise",
    "test_automation",
  ];
  const known = preferred.filter((key) => metrics[key]);
  const other = Object.keys(metrics).filter((key) => !preferred.includes(key));
  return [...known, ...other];
}

function gradeForRate(rate) {
  if (rate === null || rate === undefined) {
    return "n/a";
  }
  if (rate >= 0.8) {
    return "сильное";
  }
  if (rate >= 0.5) {
    return "среднее";
  }
  return "слабое";
}

function classForRate(rate) {
  if (rate >= 0.8) {
    return "is-good";
  }
  if (rate >= 0.5) {
    return "is-mid";
  }
  return "is-bad";
}

function appendOptionalFile(formData, fieldName, input) {
  if (!input || !input.files || input.files.length === 0) {
    return;
  }
  formData.append(fieldName, input.files[0]);
}

init().catch((error) => {
  statusNode.textContent = `Ошибка инициализации: ${error.message}`;
  statusNode.className = "status error";
});
