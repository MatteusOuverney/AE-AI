import { getAnalytics, getFilters } from "./api.js";
import { formatCount, formatPercent, renderCharts } from "./charts.js";

const form = document.getElementById("filters");
const dashboard = document.getElementById("dashboard");
const statusBox = document.getElementById("dashboard-status");
const statusText = document.getElementById("status-text");
const retryButton = document.getElementById("retry");
const filterFields = [
  ["period", "periods", "Todos"],
  ["subject_id", "subjects", "Todas"],
  ["class_id", "classes", "Todas"],
  ["student_id", "students", "Todos"],
  ["assessment_id", "assessments", "Todas"],
  ["topic_id", "topics", "Todos"],
];
const dependentFields = {
  period: ["subject_id", "class_id", "student_id", "assessment_id", "topic_id"],
  subject_id: ["class_id", "student_id", "assessment_id", "topic_id"],
  class_id: ["student_id", "assessment_id", "topic_id"],
  student_id: ["assessment_id", "topic_id"],
  assessment_id: ["topic_id"],
};
let activeRequest;

function setText(id, text) {
  document.getElementById(id).textContent = text;
}

function readFilters() {
  const filters = new URLSearchParams();
  for (const [name, value] of new FormData(form)) {
    if (value !== "") filters.set(name, value);
  }
  return filters;
}

function updateOptions(optionGroups) {
  for (const [name, group, defaultLabel] of filterFields) {
    const select = form.elements.namedItem(name);
    const selected = select.value;
    const options = optionGroups[group].map((option) => new Option(option.label, option.id));
    select.replaceChildren(new Option(defaultLabel, ""), ...options);
    if (options.some((option) => option.value === selected)) {
      select.value = selected;
    }
  }
}

function reportStatus(text = "", error = false) {
  statusText.textContent = text;
  statusBox.classList.toggle("is-error", error);
  retryButton.hidden = !error;
}

function cell(tag, value, options = {}) {
  const element = document.createElement(tag);
  element.textContent = value;
  if (options.scope) element.scope = options.scope;
  if (options.className) element.className = options.className;
  return element;
}

function setEmpty(contentId, emptyId, empty, message) {
  document.getElementById(contentId).hidden = empty;
  const placeholder = document.getElementById(emptyId);
  placeholder.hidden = !empty;
  placeholder.textContent = empty ? message : "";
}

function lowestFirst(rows) {
  return [...rows].sort((first, second) =>
    first.average - second.average || first.label.localeCompare(second.label, "pt-BR")
  );
}

function renderCriticalTopics(topics) {
  const list = document.getElementById("critical-topics");
  const items = lowestFirst(topics).map((topic) => {
    const item = document.createElement("li");
    item.append(cell("span", topic.label), cell("span", formatPercent(topic.average), {
      className: "critical-value",
    }));
    return item;
  });
  list.replaceChildren(...items);
  setEmpty("critical-topics", "critical-empty", items.length === 0, "Nenhum tópico abaixo do limiar neste recorte.");
}

function renderResultTable(kind, rows, criticalIds) {
  const bodies = { students: "student-rows", topics: "topic-rows" };
  const body = document.getElementById(bodies[kind]);
  const rendered = lowestFirst(rows).map((row) => {
    const tr = document.createElement("tr");
    const label = cell("th", row.label, { scope: "row" });
    if (criticalIds.has(row.id)) {
      label.append(cell("span", "Crítico", { className: "flag" }));
    }
    tr.append(label, cell("td", formatCount(row.count)), cell("td", formatPercent(row.average)));
    return tr;
  });

  body.replaceChildren(...rendered);
  setEmpty(kind + "-scroll", kind + "-empty", rendered.length === 0, "Sem resultados no recorte selecionado.");
}

function renderHeatmap(entries) {
  const table = document.getElementById("heatmap");
  const classes = new Map();
  const topics = new Map();
  for (const entry of entries) {
    classes.set(entry.class_id, entry.class_label);
    if (!topics.has(entry.topic_id)) {
      topics.set(entry.topic_id, { label: entry.topic_label, classResults: new Map() });
    }
    topics.get(entry.topic_id).classResults.set(entry.class_id, entry);
  }

  const classOrder = [...classes].sort((first, second) => first[1].localeCompare(second[1], "pt-BR"));
  const header = document.createElement("tr");
  header.append(
    cell("th", "Tópico", { scope: "col" }),
    ...classOrder.map(([, label]) => cell("th", label, { scope: "col" })),
  );
  table.tHead.replaceChildren(header);

  const rows = [...topics.values()].sort((first, second) => first.label.localeCompare(second.label, "pt-BR"));
  table.tBodies[0].replaceChildren(...rows.map((topic) => {
    const tr = document.createElement("tr");
    tr.append(cell("th", topic.label, { scope: "row" }));
    for (const [classId] of classOrder) {
      const result = topic.classResults.get(classId);
      if (result === undefined) {
        const missing = cell("td", "—", { className: "heat-missing" });
        missing.title = "Sem resultado";
        missing.setAttribute("aria-label", "Sem resultado");
        tr.append(missing);
        continue;
      }

      const isLow = result.below_threshold;
      const score = cell("td", formatPercent(result.average), { className: isLow ? "heat-low" : "heat-ok" });
      score.title = formatCount(result.count) + " resultados" + (isLow ? " · Abaixo do limiar" : "");
      tr.append(score);
    }
    return tr;
  }));

  setEmpty("heatmap-scroll", "heatmap-empty", rows.length === 0, "Sem combinações de tópico e turma neste recorte.");
}

function renderDashboard(data) {
  const { summary } = data;
  setText("average", formatPercent(summary.average));
  setText("result-count", formatCount(summary.result_count) + (summary.result_count === 1
    ? " resultado de avaliação" : " resultados de avaliações"));
  setText("student-count", formatCount(summary.student_count));
  setText("class-count", formatCount(summary.class_count));
  setText("assessment-count", formatCount(summary.assessment_count));
  setText("threshold-label", "Crítico abaixo de " + formatPercent(data.threshold));

  renderCriticalTopics(data.critical_topics);
  renderResultTable("students", data.students, new Set(data.critical_students.map((row) => row.id)));
  renderResultTable("topics", data.topics, new Set(data.critical_topics.map((row) => row.id)));
  renderHeatmap(data.heatmap);
  renderCharts(data);
}

async function refresh() {
  activeRequest?.abort();
  const controller = new AbortController();
  activeRequest = controller;
  if (!form.reportValidity()) {
    dashboard.hidden = true;
    dashboard.setAttribute("aria-busy", "false");
    reportStatus("Revise os filtros selecionados e o limiar crítico.", true);
    return;
  }

  const signal = controller.signal;
  const requestedFilters = readFilters();
  dashboard.hidden = true;
  dashboard.setAttribute("aria-busy", "true");
  reportStatus("Carregando dados do recorte…");

  try {
    const options = await getFilters(requestedFilters, signal);
    if (activeRequest !== controller) return;
    updateOptions(options);
    const data = await getAnalytics(readFilters(), signal);
    if (activeRequest !== controller) return;

    dashboard.hidden = false;
    renderDashboard(data);
    reportStatus(data.summary.result_count === 0
      ? "Nenhum resultado encontrado para os filtros selecionados."
      : "");
  } catch (error) {
    if (activeRequest !== controller || signal.aborted) return;
    dashboard.hidden = true;
    reportStatus(error instanceof TypeError
      ? "Falha de comunicação com a API. Verifique se o servidor está em execução."
      : error.message, true);
  } finally {
    if (activeRequest === controller) dashboard.setAttribute("aria-busy", "false");
  }
}

form.addEventListener("change", (event) => {
  for (const child of dependentFields[event.target.name] ?? []) {
    form.elements.namedItem(child).value = "";
  }
  refresh();
});

form.addEventListener("reset", (event) => {
  event.preventDefault();
  for (const [name] of filterFields) form.elements.namedItem(name).value = "";
  const threshold = form.elements.namedItem("threshold");
  threshold.value = threshold.defaultValue;
  refresh();
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  refresh();
});

retryButton.addEventListener("click", refresh);
refresh();
