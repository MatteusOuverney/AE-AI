const percentage = new Intl.NumberFormat("pt-BR", {
  style: "percent", maximumFractionDigits: 2,
});
const quantity = new Intl.NumberFormat("pt-BR");
const dateFormat = new Intl.DateTimeFormat("pt-BR", { timeZone: "UTC" });
const instances = new Map();

export function formatPercent(value) {
  return value === null || value === undefined ? "—" : percentage.format(value / 100);
}

export function formatCount(value) {
  return quantity.format(value);
}

function formatDate(isoDate) {
  return dateFormat.format(new Date(isoDate + "T00:00:00Z"));
}

function valueLabel(row, kind) {
  if (kind === "distribution") return row.label + " · " + formatCount(row.count);
  if (kind === "evolution") {
    return formatDate(row.date) + " · " + row.label + " · " + formatPercent(row.average);
  }
  return row.label + " · " + formatPercent(row.average);
}

function horizontalChart(rows) {
  return {
    type: "bar",
    data: {
      labels: rows.map((row) => row.label),
      datasets: [{
        label: "Aproveitamento",
        data: rows.map((row) => row.average),
        backgroundColor: "#258e80",
        borderRadius: 4,
        maxBarThickness: 18,
      }],
    },
    options: {
      indexAxis: "y",
      scales: {
        x: { beginAtZero: true, max: 100, ticks: { callback: (value) => value + "%" } },
        y: { grid: { display: false }, ticks: { autoSkip: false } },
      },
    },
  };
}

function evolutionChart(rows) {
  return {
    type: "line",
    data: {
      labels: rows.map((row) => formatDate(row.date)),
      datasets: [{
        label: "Aproveitamento",
        data: rows.map((row) => row.average),
        borderColor: "#087d70",
        backgroundColor: "#087d701e",
        pointRadius: rows.length > 14 ? 2 : 4,
        pointHoverRadius: 5,
        fill: true,
        tension: 0.12,
      }],
    },
    options: {
      scales: {
        x: { grid: { display: false }, ticks: { maxTicksLimit: 8 } },
        y: { beginAtZero: true, max: 100, ticks: { callback: (value) => value + "%" } },
      },
    },
  };
}

function distributionChart(rows) {
  return {
    type: "bar",
    data: {
      labels: rows.map((row) => row.label),
      datasets: [{
        label: "Resultados",
        data: rows.map((row) => row.count),
        backgroundColor: "#258e80",
        borderRadius: 5,
        maxBarThickness: 46,
      }],
    },
    options: {
      scales: {
        x: { grid: { display: false } },
        y: { beginAtZero: true, ticks: { precision: 0 } },
      },
    },
  };
}

function renderChart(id, rows, kind, configForRows) {
  const canvas = document.getElementById(id + "-chart");
  const frame = canvas.parentElement;
  const message = frame.nextElementSibling;
  const values = document.getElementById(id + "-values");
  const details = values.parentElement;
  const horizontal = kind === "comparison";

  instances.get(id)?.destroy();
  instances.delete(id);
  const items = rows.map((row) => {
    const item = document.createElement("li");
    item.textContent = valueLabel(row, kind);
    return item;
  });
  values.replaceChildren(...items);
  details.hidden = rows.length === 0;
  frame.hidden = rows.length === 0 || typeof window.Chart !== "function";
  message.hidden = !frame.hidden;

  if (frame.hidden) {
    message.textContent = rows.length === 0
      ? "Sem resultados para este gráfico."
      : "Gráfico indisponível. Os valores podem ser consultados abaixo.";
    return;
  }

  if (horizontal) {
    frame.style.height = Math.max(220, rows.length * 26 + 34) + "px";
  }

  const config = configForRows(rows);
  const formatValue = kind === "distribution" ? formatCount : formatPercent;
  Object.assign(config.options, {
    animation: false,
    locale: "pt-BR",
    maintainAspectRatio: false,
    responsive: true,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          title: (items) => kind === "evolution" && items.length > 0
            ? formatDate(rows[items[0].dataIndex].date) + " · " + rows[items[0].dataIndex].label
            : items[0]?.label ?? "",
          label: (item) => formatValue(item.raw),
        },
      },
    },
  });

  const chart = new window.Chart(canvas, config);
  instances.set(id, chart);
}

export function renderCharts(data) {
  const hasGrades = data.distribution.some((row) => row.count > 0);
  renderChart("evolution", data.evolution, "evolution", evolutionChart);
  renderChart("distribution", hasGrades ? data.distribution : [], "distribution", distributionChart);
  renderChart("subject", data.subjects, "comparison", horizontalChart);
  renderChart("class", data.classes, "comparison", horizontalChart);
}
