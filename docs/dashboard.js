"use strict";
const { summary, rows } = window.RETAIL_DATA;
const names = { last_week: "Last week", four_week_mean: "Four-week mean", boosted_trees: "Boosted trees" };
const product = document.querySelector("#product");
const method = document.querySelector("#method");
const canvas = document.querySelector("#chart");
const historical = rows.filter(row => row.record_type === "Backtest");
const upcoming = rows.filter(row => row.record_type === "Forecast");
const products = new Map(upcoming.map(row => [row.sku, row.description]));
const formatted = (n, decimals = 0) => new Intl.NumberFormat("en-US", {maximumFractionDigits: decimals}).format(n);
const date = value => new Date(value + "T00:00:00Z").toLocaleDateString("en-US", {month: "short", day: "numeric", timeZone: "UTC"});
const average = (n, count) => n / count;
const option = (value, label) => new Option(label, value);
product.add(option("all", "All products"));
for (const [sku, label] of [...products].sort((a, b) => a[1].localeCompare(b[1]))) product.add(option(sku, label + " (" + sku + ")"));
for (const [key, label] of Object.entries(names)) method.add(option(key, label + (key === summary.selected_model ? " · selected on validation" : "")));
method.value = summary.selected_model;

function table(id, headers, values) {
  const target = document.querySelector(id);
  target.replaceChildren();
  const head = target.createTHead().insertRow();
  for (const value of headers) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = value;
    head.appendChild(cell);
  }
  const body = target.createTBody();
  for (const cells of values) {
    const row = body.insertRow();
    for (const value of cells) row.insertCell().textContent = value;
  }
}

function chart(weeks) {
  const scale = window.devicePixelRatio || 1;
  const width = canvas.clientWidth, height = canvas.clientHeight;
  if (!width) return;
  canvas.width = width * scale;
  canvas.height = height * scale;
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  const left = 51, right = width - 17, top = 13, bottom = height - 29;
  const max = Math.max(1, ...weeks.flatMap(item => [item.actual, item.forecast]));
  const x = index => left + (right - left) * index / Math.max(weeks.length - 1, 1);
  const y = amount => bottom - (bottom - top) * amount / max;
  ctx.font = "11px system-ui";
  ctx.fillStyle = "#50635d";
  for (let index = 0; index <= 4; index++) {
    const value = max * index / 4;
    ctx.strokeStyle = "#dce5dd";
    ctx.beginPath();
    ctx.moveTo(left, y(value));
    ctx.lineTo(right, y(value));
    ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillText(formatted(value), left - 6, y(value) + 4);
  }
  weeks.forEach((point, index) => {
    if (width < 500 && index % 2 !== 0) return;
    ctx.textAlign = index === weeks.length - 1 ? "right" : "center";
    ctx.fillText(date(point.week), x(index), bottom + 18);
  });
  for (const [field, color, dash] of [["actual", "#126b60", []], ["forecast", "#ad4d20", [6, 4]]]) {
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.5;
    ctx.setLineDash(dash);
    ctx.beginPath();
    weeks.forEach((point, index) => index ? ctx.lineTo(x(index), y(point[field])) : ctx.moveTo(x(index), y(point[field])));
    ctx.stroke();
  }
}

function render() {
  const filter = row => product.value === "all" || row.sku === product.value;
  const selected = historical.filter(filter);
  const forecasts = upcoming.filter(filter);
  const key = method.value;
  const weeks = new Map();
  const errors = new Map();
  let sumError = 0, signedError = 0, sumActual = 0;
  for (const row of selected) {
    const week = weeks.get(row.week_start) || { week: row.week_start, actual: 0, forecast: 0 };
    const sku = errors.get(row.sku) || { label: row.description, n: 0, sum: 0, absolute: 0 };
    const error = row[key] - row.actual_units;
    week.actual += row.actual_units;
    week.forecast += row[key];
    sku.n++;
    sku.sum += error;
    sku.absolute += Math.abs(error);
    sumError += Math.abs(error);
    signedError += error;
    sumActual += row.actual_units;
    weeks.set(row.week_start, week);
    errors.set(row.sku, sku);
  }
  const metric = document.querySelector("#metrics");
  metric.replaceChildren();
  const percentage = value => sumActual ? formatted(100 * value / sumActual, 1) + "%" : "—";
  for (const [label, value] of [
    ["Products shown", formatted(errors.size)], ["MAE · units / product-week", formatted(average(sumError, selected.length), 1)],
    ["Weighted absolute error", percentage(sumError)], ["Bias · forecast minus actual", percentage(signedError)],
  ]) {
    const card = document.createElement("div");
    card.className = "metric";
    const caption = document.createElement("span");
    caption.textContent = label;
    const number = document.createElement("strong");
    number.textContent = value;
    card.append(caption, number);
    metric.append(card);
  }
  const series = [...weeks.values()].sort((a, b) => a.week.localeCompare(b.week));
  chart(series);
  document.querySelector("#period").textContent = "Holdout · " + date(summary.test_start) + " – " + date(summary.test_end) + ", 2011";
  document.querySelector("#next-week").textContent = "Week of " + date(summary.forecast_week) + ", 2011. Forecast only.";
  table("#weekly", ["Week of", "Actual", "Forecast"], series.map(row => [date(row.week), formatted(row.actual), formatted(row.forecast, 1)]));
  table("#errors", ["Product", "MAE", "Avg. bias"], [...errors.values()]
    .sort((a, b) => average(b.absolute, b.n) - average(a.absolute, a.n)).slice(0, 7)
    .map(row => [row.label, formatted(average(row.absolute, row.n), 1), formatted(average(row.sum, row.n), 1)]));
  table("#next", ["Product", "Units", "Recent avg."], forecasts.sort((a, b) => b[key] - a[key]).slice(0, 7)
    .map(row => [row.description, formatted(row[key], 1), formatted(row.recent_four_week_mean, 1)]));
}
product.addEventListener("change", render);
method.addEventListener("change", render);
window.addEventListener("resize", render);
render();
