// Run with: node --test tests/
// Loads only the LOGIC block of index.html (no DOM, no network).
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
const begin = html.indexOf("// BEGIN LOGIC");
const end = html.indexOf("// END LOGIC");
assert.ok(begin > 0 && end > begin, "logic markers present");
const logicSource = html.slice(begin, end);
const api = vm.runInNewContext(
  logicSource + "\n;({ parseHistory, parseCsvHistory, parseJsonHistory, annotateEntries, filterEntries, buildRecap, metricSummaries, EXAMPLE_CSV, HISTORY_LIMITS })",
  {}
);
const csvFixture = fs.readFileSync(path.join(root, "examples", "fictional_history.csv"), "utf8");
const jsonFixture = fs.readFileSync(path.join(root, "examples", "fictional_history.json"), "utf8");

const plain = (x) => JSON.parse(JSON.stringify(x)); // cross-realm arrays from vm
const HEADER = "id,date,type,label,metric,direction,value,note";
const csvWith = (...rows) => [HEADER, ...rows].join("\n") + "\n";
const expectReject = (name, text, pattern) => {
  const r = api.parseHistory(name, text);
  assert.equal(r.ok, false, `${name} should be rejected`);
  const msgs = r.errors.map((e) => `${e.where}: ${e.message}`).join(" | ");
  assert.match(msgs, pattern, `error text for ${name}: ${msgs}`);
};

test("embedded example equals the shipped CSV example", () => {
  assert.equal(api.EXAMPLE_CSV, csvFixture);
});

test("normal entry: shipped CSV example imports 22 entries", () => {
  const r = api.parseHistory("fictional_history.csv", csvFixture);
  assert.equal(r.ok, true, JSON.stringify(r.errors));
  assert.equal(r.entries.length, 22);
  assert.equal(r.entries.filter((e) => e.type === "decision").length, 4);
  assert.equal(r.entries.filter((e) => e.type === "result").length, 18);
  assert.deepEqual(plain(api.metricSummaries(api.annotateEntries(r.entries)).map((s) => s.metric)), ["accuracy", "macro_f1", "runtime_s"]);
});

test("normal entry: shipped JSON example gives the same entries as the CSV", () => {
  const c = api.parseHistory("a.csv", csvFixture);
  const j = api.parseHistory("a.json", jsonFixture);
  assert.equal(j.ok, true, JSON.stringify(j.errors));
  assert.deepEqual(j.entries, c.entries);
});

test("normal entry: bare JSON array is accepted", () => {
  const arr = JSON.stringify(JSON.parse(jsonFixture).entries);
  const r = api.parseHistory("x.JSON", arr);
  assert.equal(r.ok, true, JSON.stringify(r.errors));
  assert.equal(r.entries.length, 22);
});

test("CSV: CRLF line endings and a UTF-8 BOM are accepted", () => {
  const text = "﻿" + csvWith("d1,2026-01-01,decision,Start,,,,").replace(/\n/g, "\r\n");
  const r = api.parseHistory("a.csv", text);
  assert.equal(r.ok, true, JSON.stringify(r.errors));
  assert.equal(r.entries[0].label, "Start");
});

test("CSV: quoted fields may hold commas, quotes and newlines", () => {
  const text = csvWith(
    '"d1",2026-01-01,decision,"Pick A, not B","","","","He said ""ship it""\nthen stop"',
  );
  const r = api.parseHistory("a.csv", text);
  assert.equal(r.ok, true, JSON.stringify(r.errors));
  assert.equal(r.entries[0].label, "Pick A, not B");
  assert.equal(r.entries[0].note, 'He said "ship it"\nthen stop');
});

test("CSV: column order may differ from the documented order", () => {
  const text = "label,id,date,type,value,direction,metric,note\nRun 1,r1,2026-01-02,result,0.5,higher,acc,\n";
  const r = api.parseHistory("a.csv", text);
  assert.equal(r.ok, true, JSON.stringify(r.errors));
  assert.equal(r.entries[0].value, 0.5);
});

test("reject: wrong file extension", () => {
  expectReject("history.txt", csvFixture, /only \.csv and \.json/);
});

test("reject: missing, unknown and duplicate columns", () => {
  expectReject("a.csv", "id,date,type,label,metric,direction,value\n", /missing column "note"/);
  expectReject("a.csv", HEADER + ",owner\n", /unknown column "owner"/);
  expectReject("a.csv", HEADER.replace("note", "id") + "\n", /appears twice/);
});

test("reject: empty file, header only, and blank line", () => {
  expectReject("a.csv", "", /file is empty|no data rows|header/);
  expectReject("a.csv", HEADER + "\n", /no data rows/);
  expectReject("a.csv", csvWith("d1,2026-01-01,decision,Start,,,,") + "\n", /blank line/);
});

test("reject: stray carriage return and unbalanced or malformed quotes", () => {
  expectReject("a.csv", HEADER + "\rd1,2026-01-01,decision,Start,,,,\n", /stray carriage return/);
  expectReject("a.csv", csvWith('d1,2026-01-01,decision,"Start,,,,'), /never closed/);
  expectReject("a.csv", csvWith('d1,2026-01-01,decision,Sta"rt,,,,'), /quote character inside/);
  expectReject("a.csv", csvWith('d1,2026-01-01,decision,"Start"x,,,,'), /after a closing quote/);
});

test("reject: wrong field count", () => {
  expectReject("a.csv", csvWith("d1,2026-01-01,decision,Start,,,"), /expected 8 fields, found 7/);
});

test("reject: dates that are not real YYYY-MM-DD dates", () => {
  expectReject("a.csv", csvWith("d1,03/04/2026,decision,Start,,,,"), /not a real date/);
  expectReject("a.csv", csvWith("d1,2026-02-30,decision,Start,,,,"), /not a real date/);
  expectReject("a.csv", csvWith("d1,2026-02-29,decision,Start,,,,"), /not a real date/);
  expectReject("a.csv", csvWith("d1,2026-1-5,decision,Start,,,,"), /not a real date/);
  const ok = api.parseHistory("a.csv", csvWith("d1,2024-02-29,decision,Start,,,,"));
  assert.equal(ok.ok, true, JSON.stringify(ok.errors));
});

test("reject: numbers that are ambiguous or not finite", () => {
  for (const bad of ["0,5", "NaN", "Infinity", "1.", ".5", "1 000", "0x10", "1e400"]) {
    const text = csvWith(`r1,2026-01-02,result,Run,acc,higher,${bad},`);
    const r = api.parseHistory("a.csv", text);
    assert.equal(r.ok, false, `value ${bad} must be rejected`);
  }
  for (const good of ["-0.5", "1e-3", "0", "12.25"]) {
    const r = api.parseHistory("a.csv", csvWith(`r1,2026-01-02,result,Run,acc,higher,${good},`));
    assert.equal(r.ok, true, `value ${good} should be accepted: ${JSON.stringify(r.errors)}`);
  }
});

test("reject: type-specific rules", () => {
  expectReject("a.csv", csvWith("d1,2026-01-01,decision,Start,acc,,,"), /decision must leave "metric" empty/);
  expectReject("a.csv", csvWith("d1,2026-01-01,decision,Start,,,0.5,"), /decision must leave "value" empty/);
  expectReject("a.csv", csvWith("r1,2026-01-02,result,Run,,higher,0.5,"), /needs a "metric"/);
  expectReject("a.csv", csvWith("r1,2026-01-02,result,Run,acc,,0.5,"), /direction" set to "higher" or "lower"/);
  expectReject("a.csv", csvWith("r1,2026-01-02,result,Run,acc,higher,,"), /needs a numeric value/);
  expectReject("a.csv", csvWith("r1,2026-01-02,result,Run,2acc,higher,0.5,"), /must start with a letter/);
  expectReject("a.csv", csvWith("r1,2026-01-02,note,Run,,,,"), /must be "decision" or "result"/);
});

test("reject: duplicate ids and inconsistent metric directions", () => {
  expectReject("a.csv", csvWith("d1,2026-01-01,decision,A,,,,", "d1,2026-01-02,decision,B,,,,"), /duplicate id "d1"/);
  expectReject(
    "a.csv",
    csvWith("r1,2026-01-01,result,A,acc,higher,0.5,", "r2,2026-01-02,result,B,acc,lower,0.4,"),
    /one metric needs one direction/,
  );
});

test("reject: control characters and over-long labels", () => {
  expectReject("a.csv", csvWith('d1,2026-01-01,decision,"Bad\tlabel",,,,'), /control character/);
  expectReject("a.csv", csvWith(`d1,2026-01-01,decision,${"x".repeat(201)},,,,`), /longer than 200/);
});

test("reject: all problems are reported together, and nothing is imported", () => {
  const text = csvWith("d1,2026-02-30,decision,A,,,,", "r9,2026-01-02,result,B,acc,sideways,0.5,");
  const r = api.parseHistory("a.csv", text);
  assert.equal(r.ok, false);
  assert.equal(r.entries.length, 0);
  assert.equal(r.errors.length, 2);
  assert.equal(r.errors[0].where, "line 2");
  assert.equal(r.errors[1].where, "line 3");
});

test("JSON: strings where numbers belong are rejected", () => {
  const doc = JSON.stringify({ entries: [{ id: "r1", date: "2026-01-02", type: "result", label: "Run", metric: "acc", direction: "higher", value: "0.5", note: null }] });
  expectReject("a.json", doc, /value must be a finite number/);
});

test("JSON: unknown fields, missing fields and wrong top-level shape are rejected", () => {
  expectReject("a.json", JSON.stringify({ entries: [{ id: "d1", date: "2026-01-01", type: "decision", label: "A", owner: "x" }] }), /unknown field "owner"/);
  expectReject("a.json", JSON.stringify({ entries: [{ date: "2026-01-01", type: "decision", label: "A" }] }), /id is required/);
  expectReject("a.json", JSON.stringify({ schema: 1, entries: [] }), /top level must be/);
  expectReject("a.json", JSON.stringify({ entries: [] }), /no entries/);
  expectReject("a.json", JSON.stringify([42]), /entry must be an object/);
});

test("JSON: duplicate keys are rejected instead of silently keeping the last one", () => {
  const text = '{"entries":[{"id":"d1","id":"d2","date":"2026-01-01","type":"decision","label":"A"}]}';
  expectReject("a.json", text, /duplicate key "id"/);
  const nested = '{"entries":[{"id":"d1","date":"2026-01-01","type":"decision","label":"A","note":{"a":1,"a":2}}]}';
  expectReject("a.json", nested, /duplicate key "a"/);
  // the same key name in different objects is fine
  const fine = '{"entries":[{"id":"d1","date":"2026-01-01","type":"decision","label":"A"},{"id":"d2","date":"2026-01-02","type":"decision","label":"B"}]}';
  assert.equal(api.parseHistory("a.json", fine).ok, true);
});

test("JSON: syntax errors are reported without crashing", () => {
  expectReject("a.json", '{"entries": [', /not valid JSON/);
  expectReject("a.json", "NaN", /not valid JSON/);
});

test("within-metric flags: strict improvements only, computed on full history", () => {
  const r = api.parseHistory("fictional_history.csv", csvFixture);
  const annotated = api.annotateEntries(r.entries);
  const byId = Object.fromEntries(annotated.map((e) => [e.id, e]));
  // accuracy: 0.71, 0.76, 0.75, 0.79 (new best), 0.78, 0.78 (tie, not new)
  assert.equal(byId["r-001"].isNewBest, true);
  assert.equal(byId["r-004"].isNewBest, true);
  assert.equal(byId["r-007"].isNewBest, false);
  assert.equal(byId["r-010"].isNewBest, true);
  assert.equal(byId["r-013"].isNewBest, false);
  assert.equal(byId["r-016"].isNewBest, false);
  assert.equal(byId["r-016"].bestSoFar, 0.79);
  assert.equal(byId["r-016"].bestId, "r-010");
  // runtime is lower-is-better: 28.0 beats 12.4? no. 12.4 is first and best; 28.0 does not beat it
  assert.equal(byId["r-003"].isNewBest, true);
  assert.equal(byId["r-015"].isNewBest, false);
  assert.equal(byId["r-015"].bestSoFar, 12.4);
});

test("lower-is-better metric flags a new best when the value falls", () => {
  const e = [
    { id: "a", date: "2026-01-01", type: "result", label: "A", metric: "t", direction: "lower", value: 5, note: null },
    { id: "b", date: "2026-01-02", type: "result", label: "B", metric: "t", direction: "lower", value: 3, note: null },
    { id: "c", date: "2026-01-03", type: "result", label: "C", metric: "t", direction: "lower", value: 3, note: null },
  ];
  const out = api.annotateEntries(e);
  assert.deepEqual(plain(out.map((x) => x.isNewBest)), [true, true, false]);
  assert.equal(out[2].bestSoFar, 3);
  assert.equal(out[2].bestId, "b");
});

test("filters: type, metric, date range, search and only-new-best", () => {
  const r = api.parseHistory("fictional_history.csv", csvFixture);
  const all = api.annotateEntries(r.entries);
  const count = (f) => api.filterEntries(all, f).length;
  assert.equal(count({ type: "decision" }), 4);
  assert.equal(count({ type: "result" }), 18);
  assert.equal(count({ metric: "runtime_s" }), 6);
  assert.equal(count({ metric: "accuracy", from: "2026-02-01", to: "2026-02-28" }), 2);
  assert.equal(count({ search: "BUDGET" }), 3); // two labels/notes in the decisions + one note
  assert.equal(count({ search: "ensemble" }), 4); // three results plus the "Drop the ensemble" decision
  assert.equal(count({ onlyNewBest: true }), 9); // accuracy 3 + macro_f1 5 + runtime 1
  // metric filter hides decisions
  assert.equal(count({ metric: "accuracy", type: "decision" }), 0);
  // filtering does not change the flag of a row: r-013 is not a new best even though it is first in this window
  const window = api.filterEntries(all, { metric: "accuracy", from: "2026-02-15" });
  assert.equal(window[0].id, "r-013");
  assert.equal(window[0].isNewBest, false);
});

test("summaries: best per metric uses the whole history", () => {
  const r = api.parseHistory("fictional_history.csv", csvFixture);
  const s = Object.fromEntries(api.metricSummaries(api.annotateEntries(r.entries)).map((x) => [x.metric, x]));
  assert.equal(s.accuracy.best.value, 0.79);
  assert.equal(s.accuracy.best.id, "r-010");
  assert.equal(s.macro_f1.best.value, 0.75);
  assert.equal(s.runtime_s.best.value, 12.4);
  assert.equal(s.runtime_s.count, 6);
});

test("recap: decisions, one table per metric, and selected best", () => {
  const r = api.parseHistory("fictional_history.csv", csvFixture);
  const md = api.buildRecap(r.entries, { metric: "accuracy", from: "2026-01-01" }, { source: "fictional_history.csv" });
  assert.match(md, /^# Experiment history recap/);
  assert.match(md, /Entries in this recap: 6\./);
  assert.doesNotMatch(md, /fictional_history\.csv/);
  assert.match(md, /### accuracy \(higher is better\)/);
  assert.match(md, /\| 2026-02-02 \| Small ensemble \(3 models\) \| 0\.79 \| 0\.79 \| yes \|/);
  assert.match(md, /Best in this recap: 0\.79 \(Small ensemble \(3 models\), 2026-02-02\)\./);
  assert.doesNotMatch(md, /### runtime_s/);
  const full = api.buildRecap(r.entries, {}, {});
  assert.match(full, /- 2026-01-05: Adopt character n-gram features \(Word features were too sparse on the toy set\)/);
  assert.match(md, /## Decisions\n\nNone in this view\./);
});

test("recap: an all-decision view says so for the results section", () => {
  const r = api.parseHistory("fictional_history.csv", csvFixture);
  const md = api.buildRecap(r.entries, { type: "decision" }, {});
  assert.match(md, /## Results by metric\n\nNone in this view\./);
});

test("recap: labels and notes cannot break the Markdown table or add markup", () => {
  const entries = [
    { id: "r1", date: "2026-01-01", type: "result", label: "A | <img src=x>\nnew line", metric: "acc", direction: "higher", value: 0.5, note: "back\\slash" },
  ];
  const md = api.buildRecap(entries, {}, {});
  assert.ok(md.includes("A \\| \\<img src=x\\> new line"), md);
  assert.ok(md.includes("back\\\\slash"), md);
  assert.equal(md.split("\n").filter((l) => l.startsWith("| 2026")).length, 1);
});

test("limits: oversized text is refused before parsing", () => {
  const big = "x".repeat(api.HISTORY_LIMITS.maxBytes + 1);
  const r = api.parseHistory("a.csv", big);
  assert.equal(r.ok, false);
  assert.match(r.errors[0].message, /larger than 5 MB/);
});


test("shared recap omits filtered labels and scores and recomputes best values", () => {
  const entries = [
    { id: "a", date: "2026-01-01", type: "result", label: "private label", metric: "score", direction: "higher", value: 99, note: "private notes" },
    { id: "b", date: "2026-01-02", type: "result", label: "public result", metric: "score", direction: "higher", value: 12, note: "" },
  ];
  const md = api.buildRecap(entries, { from: "2026-01-02" }, { source: "private.csv" });
  assert.doesNotMatch(md, /private|99|1 of 2/);
  assert.match(md, /12 \| 12 \| yes/);
  assert.match(md, /Best in this recap: 12/);
});

test("recap without notes keeps decisions, result labels and scores", () => {
  const entries = [
    { id: "d", date: "2026-01-01", type: "decision", label: "Switch baseline", note: "unshared decision text" },
    { id: "r", date: "2026-01-02", type: "result", label: "New baseline", metric: "score", direction: "higher", value: 12, note: "unshared result text" },
  ];
  const shared = api.buildRecap(entries, {}, { includeNotes: false });
  const full = api.buildRecap(entries);
  assert.match(full, /unshared decision text/);
  assert.match(full, /unshared result text/);
  assert.doesNotMatch(shared, /unshared|\| Note \|/);
  assert.match(shared, /- 2026-01-01: Switch baseline/);
  assert.match(shared, /\| 2026-01-02 \| New baseline \| 12 \| 12 \| yes \|\n/);
});
