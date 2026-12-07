// Run from the repository root. Emit the fictional recap for the bundled figure.
const {readFileSync} = require("node:fs");
const {runInNewContext} = require("node:vm");
const input = readFileSync("paper-figure/examples/fictional-paired.csv", "utf8");
const rows = input.trim().split("\n").slice(1).map(row => row.split(","));
const entries = rows.flatMap(([unit, baseline, method], i) =>
  [["baseline", baseline], ["method", method]].map(([label, value]) => ({
    id: `${i}-${label}`, date: "2026-12-01", type: "result",
    label: `${unit} ${label}`, metric: "absolute_error", direction: "lower",
    value: Number(value), note: "",
  }))
);
const app = readFileSync("vec-progress/index.html", "utf8");
const logic = app.slice(app.indexOf("// BEGIN LOGIC"), app.indexOf("// END LOGIC"));
const recap = runInNewContext(logic + "\nbuildRecap(entries, {}, {title: 'Fictional paired-site recap'})", {entries});
process.stdout.write(recap);
