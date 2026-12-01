const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

const script = readFileSync(path.join(__dirname, "../dashboard/dashboard.js"), "utf8");

function viewer() {
  const elements = { explorer: {}, snapshot: {} };
  const context = vm.createContext({
    fetch: async () => ({ ok: false }),
    document: { getElementById: (id) => elements[id] },
  });
  vm.runInContext(script, context);
  return { elements, context };
}

const activity = [
  { year: 2024, month: 2, matched: 3, unmatched: 2, unidentified: 5 },
  { year: 2024, month: 2, matched: 1, unmatched: 0, unidentified: 0 },
  { year: 2024, month: 4, matched: 1, unmatched: 2, unidentified: 4 },
  { year: 2025, month: 2, matched: 7, unmatched: 0, unidentified: 0 },
];
const dates = { min: "2024-02-28", max: "2025-02-28" };

test("annual and monthly counts retain all linkage groups and leave calendar gaps", () => {
  const { context } = viewer();
  const years = context.timeSeries(activity, 2024, 2025, "annual", dates);
  assert.equal(years[0].value, 18);
  assert.match(years[0].detail, /2 \/ 12.*boundary/);
  assert.equal(years[1].value, 7);
  const months = context.timeSeries(activity, 2024, 2024, "monthly", dates);
  assert.equal(months.length, 12);
  assert.equal(months[1].value, 11);
  assert.equal(months[2].value, null);
  assert.equal(months[3].value, 7);
});

test("seasonal mean omits partial boundaries and years with no observations", () => {
  const { context } = viewer();
  const months = context.timeSeries(activity, 2024, 2025, "seasonal", dates);
  assert.equal(months[0].value, null);
  assert.equal(months[1].value, 7);
  assert.match(months[1].detail, /1 \/ 2/);
  assert.equal(months[3].value, 7);
  const fullFebruary = { min: "2024-02-01", max: "2025-02-28" };
  assert.equal(context.timeSeries(activity, 2024, 2025, "seasonal", fullFebruary)[1].value, 9);
  assert.equal(context.partialMonth("2024-02", { min: "2024-01-01", max: "2024-02-28" }), true);
  assert.equal(context.partialMonth("2024-02", { min: "2024-01-01", max: "2024-02-29" }), false);
});

test("missing export leaves the viewer closed and identifies the expected file", async () => {
  const { elements } = viewer();
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(elements.explorer.hidden, true);
  assert.match(elements.snapshot.textContent, /dashboard\.json/);
});

function payload() {
  return {
    version: 1,
    snapshot: {id: "a".repeat(64), period: [2024, 2025], coverage: {
      crash: {min: "2024-02-05", max: "2025-04-03", unobserved_month_count: 22},
      inspection: {min: "2025-04-17", max: "2025-04-17", unobserved_month_count: 23},
    }},
    activity: [
      {source: "crash", year: 2024, month: 2, state: "NJ", matched: 3, unmatched: 5, unidentified: 4},
      {source: "crash", year: 2025, month: 4, state: "NJ", matched: 7, unmatched: 0, unidentified: 0},
      {source: "inspection", year: 2025, month: 4, state: "NY", matched: 1, unmatched: 0, unidentified: 0},
    ],
    carriers: ["fleet", "operation"].flatMap(dimension => [
      {year: 2024, dimension, category: "0", carrier_years: 1, crash_records: 3, inspection_records: null},
      {year: 2025, dimension, category: "0", carrier_years: 2, crash_records: 7, inspection_records: 1},
    ]),
  };
}

test("payload checks accept consistent v1 data and an empty extract", () => {
  const {context} = viewer();
  assert.equal(context.compatible(payload()), true);
  const empty = payload();
  empty.activity = [];
  empty.carriers = [];
  for (const source of ["crash", "inspection"]) empty.snapshot.coverage[source] =
    {min: null, max: null, unobserved_month_count: 24};
  assert.equal(context.compatible(empty), true);
});

test("payload checks reject invalid dates, duplicate grains and contradictory carrier counts", () => {
  const {context} = viewer();
  const changes = [
    d => { d.version = 2; },
    d => { d.snapshot.id = "unverified"; },
    d => { d.snapshot.period.reverse(); },
    d => { d.snapshot.coverage.crash.min = "2024-02-30"; },
    d => { d.snapshot.coverage.crash.max = "2024-01-01"; },
    d => { d.snapshot.coverage.crash.min = null; },
    d => { d.snapshot.coverage.crash.unobserved_month_count = 0; },
    d => { d.activity.push({...d.activity[0]}); },
    d => { d.activity[0].month = 1; },
    d => { d.activity[0].matched = -1; },
    d => { d.activity[0].matched = Number.MAX_SAFE_INTEGER; },
    d => { d.carriers.push({...d.carriers[0]}); },
    d => { d.carriers[0].crash_records++; },
    d => { d.carriers[0].inspection_records = 0; },
    d => { d.carriers[1].carrier_years++; },
    d => { d.carriers = d.carriers.filter(r => r.dimension === "fleet"); },
  ];
  for (const change of changes) {
    const data = payload();
    change(data);
    assert.equal(context.compatible(data), false, change.toString());
  }
  for (const data of [null, {}, {version: 1}, {snapshot: {period: null}}]) assert.equal(context.compatible(data), false);
});

test("reset restores the full-period crash view and clears jurisdiction and category", () => {
  const {context, elements} = viewer();
  for (const id of ["source", "first", "last", "grouping", "dimension", "category", "state"]) {
    elements[id] = {value: "old", replaceChildren() {}};
  }
  const buttons = ["trends", "geography", "carriers"].map(view => ({
    dataset: {view}, setAttribute(name, value) { this[name] = value; },
  }));
  context.document.querySelectorAll = () => buttons;
  context.Option = function(label, value) { this.label = label; this.value = value; };
  context.fixture = payload();
  vm.runInContext("dataset = fixture; view = 'carriers';", context);
  let rendered = 0;
  context.render = () => rendered++;
  context.resetFilters();
  assert.deepEqual(Object.fromEntries(Object.entries(elements).filter(([id]) => "value" in elements[id]).map(([id, el]) => [id, el.value])),
    {source: "crash", first: 2024, last: 2025, grouping: "annual", dimension: "fleet", category: "", state: ""});
  assert.equal(rendered, 1);
  assert.equal(buttons[0]["aria-pressed"], "true");
  assert.equal(buttons[2]["aria-pressed"], "false");
});

test("calendar means keep a measured zero and distinguish an absent month", () => {
  const {context} = viewer();
  const data = [{year: 2024, month: 2, matched: 0, unmatched: 0, unidentified: 0}];
  const months = context.timeSeries(data, 2024, 2024, "seasonal", {min: "2024-02-01", max: "2024-02-29"});
  assert.equal(months[1].value, 0);
  assert.equal(months[0].value, null);
  assert.equal(months[1].detail, "1 / 1");
});

test("carrier charts retain every category while geography shows its disclosed top twelve", () => {
  const {context, elements} = viewer();
  const element = () => ({children: [], style: {}, append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children = children; }});
  elements.chart = element();
  context.document.createElement = element;
  context.bars = Array.from({length: 13}, (_, i) => ({label: "Group " + i, value: i + 1}));
  vm.runInContext("chartRows = bars; chartStyle = 'bars'; view = 'carriers';", context);
  context.drawChart();
  assert.equal(elements.chart.children[0].children.length, 13);
  vm.runInContext("view = 'geography';", context);
  context.drawChart();
  assert.equal(elements.chart.children[0].children.length, 12);
});

test("dimension changes clear the previous category and contradictory year ranges remain inclusive", async () => {
  const {context, elements} = viewer();
  let changed;
  elements.controls = {addEventListener(type, callback) { changed = callback; }};
  elements.reset = {addEventListener() {}};
  elements.fingerprint = {};
  elements.first = {value: "2024"};
  elements.last = {value: "2025"};
  elements.category = {value: "Missing"};
  context.fetch = async () => ({ok: true, json: async () => payload()});
  context.document.querySelectorAll = () => [];
  context.window = {addEventListener() {}};
  context.choices = () => {};
  context.setStates = () => {};
  context.render = () => {};
  await context.start();
  changed({target: {id: "dimension"}});
  assert.equal(elements.category.value, "");
  elements.first.value = "2025";
  elements.last.value = "2024";
  changed({target: {id: "first", value: "2025"}});
  assert.equal(elements.last.value, "2025");
  elements.first.value = "2025";
  elements.last.value = "2024";
  changed({target: {id: "last", value: "2024"}});
  assert.equal(elements.first.value, "2024");
});
