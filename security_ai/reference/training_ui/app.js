"use strict";

const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 4 });
const percent = new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: 2 });
const detectionPercent = new Intl.NumberFormat("vi-VN", { style: "percent", maximumFractionDigits: 4 });
const date = new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "short" });
const states = {
  running: "Đang chạy", completed: "Hoàn tất", failed: "Có lỗi",
  stopped: "Đã dừng", interrupted: "Bị gián đoạn",
};
const fitFields = [
  ["search.method", "Cách dò tham số", ["single", "random", "grid"]],
  ["search.trials", "Số trial", 1],
  ["fit.selection_metric", "Chỉ số chọn model", ["macro_f1", "balanced_accuracy", "accuracy", "mlogloss", "merror"]],
  ["fit.num_boost_round", "Số boosting round tối đa", 1],
  ["fit.early_stopping_rounds", "Early stopping", 1],
  ["fit.class_weight_exponent", "Mức cân bằng lớp", "any"],
  ["fit.refit", "Tập dùng khi refit", ["full_train", "tuning_sample"]],
  ["fit.max_trial_seconds", "Giới hạn mỗi trial (giây)", "any"],
  ["fit.max_refit_seconds", "Giới hạn refit (giây)", "any"],
];
const xgbFields = [
  ["xgboost.booster", "Booster", ["gbtree", "dart", "gblinear"]],
  ["xgboost.max_depth", "Độ sâu tối đa", 1],
  ["xgboost.learning_rate", "Learning rate", "any"],
  ["xgboost.min_child_weight", "Min child weight", "any"],
  ["xgboost.subsample", "Subsample", "any"],
  ["xgboost.colsample_bytree", "Colsample by tree", "any"],
  ["xgboost.gamma", "Gamma", "any"],
  ["xgboost.reg_alpha", "L1 · alpha", "any"],
  ["xgboost.reg_lambda", "L2 · lambda", "any"],
  ["xgboost.max_bin", "Max bin", 1],
  ["xgboost.nthread", "Luồng CPU", 1],
  ["xgboost.seed", "Seed", 1],
];

let presets = {};
let preset = "cic";
let selectedRun = null;
let runs = [];
let report = null;
let reportRequest = 0;
let submitting = false;
let stopping = false;
let pollBusy = false;
let historyKey = "";
const controls = new Map();
const drafts = new Map();

function node(tag, text, className) {
  const result = document.createElement(tag);
  if (text !== undefined) result.textContent = text;
  if (className) result.className = className;
  return result;
}

function metric(value, format = number) {
  return Number.isFinite(value) ? format.format(value) : "—";
}

function table(target, headings, rows, options = {}) {
  const sheet = node("table", undefined, options.className);
  const head = sheet.createTHead().insertRow();
  for (const heading of headings) {
    const cell = node("th", heading);
    cell.scope = "col";
    head.append(cell);
  }
  const body = sheet.createTBody();
  rows.forEach((row, index) => {
    const record = body.insertRow();
    if (index === options.highlight) record.classList.add("winner");
    row.forEach((value, col) => {
      const cell = col === 0 ? node("th", value) : node("td", value);
      if (col === 0) cell.scope = "row";
      if (col && options.intensities) cell.dataset.intensity = options.intensities[index][col - 1];
      record.append(cell);
    });
  });
  const scroll = node("div", undefined, "table-scroll");
  scroll.append(sheet);
  target.replaceChildren(scroll);
}

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || "Không xử lý được yêu cầu.");
  return value;
}

function setError(message = "") {
  $("form-error").hidden = !message;
  $("form-error").textContent = message;
}

function show(view) {
  const training = view === "train";
  $("train-view").hidden = !training;
  $("report-view").hidden = training;
  $("nav-train").toggleAttribute("aria-current", training);
  $("nav-report").toggleAttribute("aria-current", !training);
  $(training ? "nav-train" : "nav-report").setAttribute("aria-current", "page");
}

function setButtons() {
  const ready = Boolean(presets[preset]);
  $("start").disabled = !ready || submitting || runs.some((run) => run.state === "running");
  $("check-plan").disabled = !ready || submitting;
  $("stop").disabled = stopping;
}

function parseConfig() {
  let config;
  try {
    config = JSON.parse($("config-json").value);
  } catch {
    throw new Error("JSON cấu hình có lỗi cú pháp. Kiểm tra trong Cấu hình nâng cao.");
  }
  if (!config || ["xgboost", "fit", "search"].some((key) =>
    !config[key] || typeof config[key] !== "object" || Array.isArray(config[key]))) {
    throw new Error("JSON cần có các mục xgboost, fit và search.");
  }
  return config;
}

function syncControls(config) {
  for (const [key, input] of controls) {
    const [group, field] = key.split(".");
    const value = config[group]?.[field];
    if (input.tagName === "SELECT" && value != null &&
        !Array.from(input.options, (option) => option.value).includes(String(value))) {
      input.append(node("option", String(value)));
    }
    input.value = value ?? "";
  }
  controls.get("search.trials").disabled = config.search?.method !== "random";
  $("search-range").hidden = !["grid", "random"].includes(config.search?.method);
  renderRanges(config.search.space);
}

function renderRanges(space) {
  $("range-fields").replaceChildren(...Object.entries(space ?? {}).map(([key, values]) => {
    const label = node("label", key, "stack");
    const input = node("input");
    let savedValue = JSON.stringify(values);
    input.value = savedValue;
    input.spellcheck = false;
    input.addEventListener("change", () => {
      try {
        const config = parseConfig();
        const values = JSON.parse(input.value);
        if (!Array.isArray(values) || !values.length) {
          throw new Error(`Dải ${key} cần là một mảng JSON có ít nhất một giá trị.`);
        }
        config.search.space[key] = values;
        $("config-json").value = JSON.stringify(config, null, 2);
        savedValue = JSON.stringify(values);
        setError();
      } catch (error) {
        input.value = savedValue;
        setError(error.message);
      }
      clearPlan();
    });
    label.append(input);
    return label;
  }));
}

function addControls(target, fields) {
  for (const [key, caption, type] of fields) {
    const input = node(Array.isArray(type) ? "select" : "input");
    if (Array.isArray(type)) {
      const blank = node("option", "Mặc định");
      blank.value = "";
      input.append(blank, ...type.map((value) => node("option", value)));
    } else {
      input.type = "number";
      input.step = type;
      input.placeholder = ["fit.max_trial_seconds", "fit.max_refit_seconds"].includes(key)
        ? "Không giới hạn" : "Mặc định";
    }
    const label = node("label", caption, "stack");
    label.append(input);
    target.append(label);
    controls.set(key, input);
    input.addEventListener("change", () => {
      try {
        const config = parseConfig();
        const [group, field] = key.split(".");
        if (!input.value) delete config[group][field];
        else config[group][field] = input.type === "number" ? input.valueAsNumber : input.value;
        if (key === "search.method" && input.value === "grid") delete config.search.trials;
        $("config-json").value = JSON.stringify(config, null, 2);
        syncControls(config);
        clearPlan();
        setError();
      } catch (error) {
        setError(error.message);
      }
    });
  }
}

function clearPlan() {
  $("plan-panel").hidden = true;
}

function selectPreset(key, config = null, reset = false) {
  if (!presets[key]) return;
  if (!reset && !config && $("config-json").value) {
    drafts.set(preset, { path: $("dataset-path").value, raw: $("config-json").value });
  }
  preset = key;
  const { dataset, output, ...settings } = config || presets[key].config;
  const draft = !reset && !config && drafts.get(key);
  $("dataset-path").value = draft ? draft.path : dataset.path;
  $("config-json").value = draft ? draft.raw : JSON.stringify(settings, null, 2);
  if (reset || config) drafts.delete(key);
  const mqttSelected = key === "mqtt-full" || key === "mqtt-balanced";
  $("mqtt-variant-field").hidden = !mqttSelected;
  if (mqttSelected) $("mqtt-variant").value = key;
  for (const button of $("datasets").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.preset === (mqttSelected ? "mqtt-full" : key)));
  }
  try {
    syncControls(parseConfig());
    setError();
  } catch (error) {
    setError(error.message);
  }
  clearPlan();
  setButtons();
}

function requestConfig() {
  const path = $("dataset-path").value.trim();
  if (!path) throw new Error("Nhập thư mục dataset đã chia tập.");
  return { preset, config: { ...parseConfig(), dataset: { path } } };
}

function renderPlan(plan) {
  $("plan-panel").hidden = false;
  $("plan-trials").textContent = `${number.format(plan.trial_count)} trial`;
  const available = plan.available_rows_by_class;
  const tuning = plan.tuning_rows_by_class;
  table($("plan-table"), ["Lớp", "Train dò / tổng", "Val dò / tổng", "Test"], plan.classes.map((label) => [
    label, `${metric(tuning.train[label])} / ${metric(available.train[label])}`,
    `${metric(tuning.validation[label])} / ${metric(available.validation[label])}`, metric(available.test[label]),
  ]));
}

function renderHistory() {
  const current = JSON.stringify([selectedRun, runs]);
  if (current === historyKey) return;
  historyKey = current;
  if (!runs.length) {
    $("history-list").replaceChildren(node("p", "Chưa có lượt chạy."));
    return;
  }
  $("history-list").replaceChildren(...runs.map((run) => {
    const button = node("button", run.dataset, "history-entry");
    button.type = "button";
    if (run.id === selectedRun) button.setAttribute("aria-current", "true");
    button.append(node("small", `${date.format(new Date(run.started))} · ${states[run.state]}`));
    button.addEventListener("click", () => {
      chooseRun(run.id);
      if (run.has_report) openReport(run.id);
      else show("train");
    });
    return button;
  }));
}

function renderStatus(run) {
  $("run-name").textContent = `${run.dataset} · ${date.format(new Date(run.started))}`;
  $("run-status").textContent = states[run.state];
  $("run-status").dataset.state = run.state;
  const newLog = run.log || "Đang chờ nhật ký huấn luyện.";
  const log = $("run-log");
  if (log.textContent !== newLog) {
    const atBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 30;
    log.textContent = newLog;
    if (atBottom) log.scrollTop = log.scrollHeight;
  }
  const progress = Array.from(run.log.matchAll(/^Trial (\d+)\/(\d+) /gm)).at(-1);
  $("progress-info").hidden = !progress;
  if (progress) {
    $("trial-progress").max = Number(progress[2]);
    $("trial-progress").value = Number(progress[1]);
    const phase = run.log.includes("Evaluating ") ? "Đánh giá" :
      run.log.includes("Refitting ") ? "Refit" : "Dò siêu tham số";
    $("progress-label").textContent = `${phase} · ${progress[1]}/${progress[2]} trial`;
  }
  $("stop").hidden = run.state !== "running";
  $("open-report").hidden = !run.has_report;
}

async function updateStatus(id) {
  if (!id) return;
  try {
    const status = await api(`/api/runs/${id}`);
    if (id === selectedRun) renderStatus(status);
  } catch (error) {
    if (id === selectedRun) setError(error.message);
  }
}

function chooseRun(id) {
  selectedRun = id;
  renderHistory();
  updateStatus(id);
}

async function poll() {
  if (pollBusy) return;
  pollBusy = true;
  try {
    runs = await api("/api/runs");
    if (!selectedRun && runs.length) selectedRun = runs[0].id;
    renderHistory();
    setButtons();
    await updateStatus(selectedRun);
  } catch (error) {
    setError(error.message);
  } finally {
    pollBusy = false;
  }
}

function detectionCounts(order, matrix) {
  const normal = order.map((label) => ["BENIGN", "NORMAL"].includes(label.toUpperCase()));
  if (!normal.some(Boolean) || normal.every(Boolean)) return null;
  const counts = [[0, 0], [0, 0]];
  matrix.forEach((row, i) => row.forEach((value, j) => {
    counts[normal[i] ? 0 : 1][normal[j] ? 0 : 1] += value;
  }));
  return counts;
}

function renderDetection(order, matrix) {
  const counts = detectionCounts(order, matrix);
  $("binary-report").hidden = !counts;
  if (!counts) return;

  const [[tn, fp], [fn, tp]] = counts;
  const normal = tn + fp;
  const attack = tp + fn;
  const metrics = [
    ["Accuracy Normal / Attack", tn + tp, normal + attack],
    ["Nhận đúng Normal", tn, normal],
    ["Phát hiện Attack", tp, attack],
    ["Báo nhầm Normal thành Attack", fp, normal],
  ];
  $("binary-metrics").replaceChildren(...metrics.map(([label, numerator, denominator]) => {
    const card = node("div", undefined, "metric");
    card.append(node("span", label), node("strong", metric(numerator / denominator, detectionPercent)),
      node("small", `${number.format(numerator)} / ${number.format(denominator)} mẫu`));
    return card;
  }));
}

function renderScores() {
  const { evaluation } = report;
  const scores = evaluation[$("report-split").value];
  const kpis = [
    ["Accuracy", metric(scores.accuracy, percent)],
    ["Macro F1", metric(scores.macro_f1 ?? scores.macro_f1_supported, percent)],
    ["Số mẫu đánh giá", metric(scores.rows)],
    ["Boosting round thực tế", metric(evaluation.actual_rounds)],
  ];
  $("report-metrics").replaceChildren(...kpis.map(([label, value]) => {
    const card = node("div", undefined, "metric");
    card.append(node("span", label), node("strong", value));
    return card;
  }));
  const order = scores.class_order;
  const matrix = scores.confusion_matrix;
  renderDetection(order, matrix);
  table($("confusion"), ["Nhãn thật", ...order], matrix.map((row, i) => [order[i], ...row.map((n) => metric(n))]), {
    className: "confusion",
    intensities: matrix.map((row) => {
      const total = row.reduce((sum, value) => sum + value, 0);
      return row.map((value) => total ? Math.ceil(5 * value / total) : 0);
    }),
  });
  const perClass = order.map((label) => scores.per_class[label]);
  const optional = [
    ["PR-AUC", "pr_auc_average_precision"], ["ROC-AUC", "roc_auc"], ["Brier", "brier_one_vs_rest"],
  ].filter(([, key]) => perClass.some((row) => Number.isFinite(row[key])));
  table($("per-class"), ["Lớp", "Mẫu", "Precision", "Recall", "F1", ...optional.map(([label]) => label)],
    perClass.map((row, i) => [order[i], metric(row.support), metric(row.precision, percent),
      metric(row.recall, percent), metric(row.f1, percent), ...optional.map(([, key]) => metric(row[key]))]));
  const scenarios = scores.by_stratum ?? Object.entries(scores.by_scenario ?? {}).map(([scenario, counts]) => ({
    scenario, ...counts,
  }));
  table($("scenarios"), ["Kịch bản", "Lớp", "Mẫu", "Đúng", "Accuracy"], scenarios.map((row) => [
    row.scenario, row.label ?? "—", metric(row.rows), metric(row.correct), metric(row.correct / row.rows, percent),
  ]));
}

function renderTrial() {
  const trial = report.tuning.trials.find((entry) => String(entry.trial) === $("trial-select").value);
  const winner = trial.trial === report.tuning.selected.trial;
  $("trial-selection").textContent = [winner ? "Cấu hình được chọn" : null,
    `${trial.selection_metric} = ${metric(trial.validation_score)}`,
    `${metric(trial.selected_rounds)} vòng tốt nhất`].filter(Boolean).join(" · ");
  $("trial-params").textContent = JSON.stringify({ xgboost: trial.xgboost, fit: trial.fit }, null, 2);
}

async function openReport(id) {
  const version = ++reportRequest;
  show("report");
  report = null;
  $("report-content").hidden = true;
  $("report-actions").hidden = true;
  $("report-message").hidden = false;
  $("report-subtitle").textContent = "Xem chỉ số, cấu hình thắng và kết quả từng trial.";
  if (!id) {
    $("report-message").textContent = "Chọn một lượt đã chạy xong trong lịch sử.";
    return;
  }
  $("report-message").textContent = "Đang tải báo cáo.";
  try {
    const value = await api(`/api/runs/${id}/report`);
    if (version !== reportRequest) return;
    report = { ...value, id };
    const run = runs.find((entry) => entry.id === id);
    const { selected, trials } = report.tuning;
    $("report-subtitle").textContent = [run?.dataset, run && date.format(new Date(run.started)),
      `${metric(report.evaluation.train_rows)} mẫu train`,
      `Trial được chọn ${selected.trial}/${trials.length}`,
      report.evaluation.refit_time_limit_reached ? "Refit đã chạm giới hạn thời gian" : null,
    ].filter(Boolean).join(" · ");
    $("report-split").value = "test";
    renderScores();
    table($("trial-table"), ["Trial", selected.selection_metric, "Vòng tốt nhất", "Vòng đã chạy", "Giới hạn"],
      trials.map((trial) => [trial.trial, metric(trial.validation_score), metric(trial.selected_rounds),
        metric(trial.trained_rounds), trial.time_limit_reached ? "Đã chạm" : "—"]),
      { highlight: trials.findIndex((trial) => trial.trial === selected.trial) });
    $("trial-select").replaceChildren(...trials.map((trial) => {
      const option = node("option", `Trial ${trial.trial}`);
      option.value = trial.trial;
      return option;
    }));
    $("trial-select").value = selected.trial;
    renderTrial();
    for (const [button, filename] of [["download-report", "evaluation.json"], ["download-model", "model.ubj"],
      ["download-tuning", "tuning.json"]]) {
      $(button).href = `/api/runs/${id}/download/${filename}`;
    }
    $("report-message").hidden = true;
    $("report-content").hidden = false;
    $("report-actions").hidden = false;
  } catch (error) {
    if (version === reportRequest) $("report-message").textContent = error.message;
  }
}

async function submit(planOnly) {
  if (submitting) return;
  submitting = true;
  setButtons();
  setError();
  try {
    const config = requestConfig();
    if (planOnly) {
      const snapshot = JSON.stringify(config);
      const plan = await api("/api/plan", config);
      if (JSON.stringify(requestConfig()) === snapshot) renderPlan(plan);
    } else {
      const run = await api("/api/runs", config);
      runs = [run, ...runs.filter((entry) => entry.id !== run.id)];
      chooseRun(run.id);
    }
  } catch (error) {
    setError(error.message);
  } finally {
    submitting = false;
    setButtons();
  }
}

addControls($("fit-fields"), fitFields);
addControls($("xgb-fields"), xgbFields);
$("dataset-path").addEventListener("input", clearPlan);
$("config-json").addEventListener("input", clearPlan);
$("config-json").addEventListener("change", () => {
  try {
    syncControls(parseConfig());
    setError();
  } catch (error) {
    setError(error.message);
  }
});
$("datasets").addEventListener("click", (event) => {
  const button = event.target.closest("[data-preset]");
  if (!button) return;
  const key = button.dataset.preset === "mqtt-full" ? $("mqtt-variant").value : button.dataset.preset;
  if (key !== preset) selectPreset(key);
});
$("mqtt-variant").addEventListener("change", (event) => selectPreset(event.target.value));
$("reset").addEventListener("click", () => selectPreset(preset, null, true));
$("nav-train").addEventListener("click", () => show("train"));
$("nav-report").addEventListener("click", () => {
  const run = runs.find((item) => item.id === selectedRun && item.has_report) ?? runs.find((item) => item.has_report);
  if (run && run.id !== selectedRun) chooseRun(run.id);
  openReport(run?.id);
});
$("check-plan").addEventListener("click", () => submit(true));
$("train-form").addEventListener("submit", (event) => {
  event.preventDefault();
  submit(false);
});
$("stop").addEventListener("click", async () => {
  stopping = true;
  setButtons();
  try {
    await api("/api/stop", { id: selectedRun });
    await poll();
  } catch (error) {
    setError(error.message);
  } finally {
    stopping = false;
    setButtons();
  }
});
$("open-report").addEventListener("click", () => openReport(selectedRun));
$("report-split").addEventListener("change", renderScores);
$("trial-select").addEventListener("change", renderTrial);
$("reuse-config").addEventListener("click", async () => {
  const id = report.id;
  try {
    const config = await api(`/api/runs/${id}/config`);
    const run = runs.find((entry) => entry.id === id);
    if (!run || !Object.hasOwn(presets, run.preset)) {
      throw new Error("Lượt chạy này dùng một lựa chọn dataset đã gỡ khỏi Studio.");
    }
    selectPreset(run.preset, config);
    show("train");
  } catch (error) {
    show("train");
    setError(error.message);
  }
});

(async () => {
  try {
    presets = await api("/api/presets");
    const requested = new URLSearchParams(location.search).get("preset");
    selectPreset(Object.hasOwn(presets, requested) ? requested : "cic", null, true);
    await poll();
    setInterval(poll, 1600);
  } catch (error) {
    setError(error.message);
  }
})();
