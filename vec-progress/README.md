# Experiment history log (vec-progress)

A single local HTML page for your own experiment history. Load a CSV or JSON log of dated decisions and metric results, then filter it, look at each metric on its own, and download a Markdown recap.

Everything is fictional or generic software. The bundled example is a toy text classifier ("Toy Ranker"), not biological data.

## Use

1. Open `index.html` in a browser. It is one file with no dependencies.
2. Choose "Load fictional example", or pick or drop your own `.csv` or `.json` file.
3. Filter by type, metric, date range or text, or tick "Only results that set a new best".
4. Expand "Preview Markdown" to read the exact text that will download. Clear "Include notes in recap" to omit notes from both decisions and results. Labels, dates and scores remain visible.
5. Click "Download recap (.md)". The file contains the selected entries. It recalculates best-so-far scores from those entries and leaves out the source filename and filter text.

## File formats

**CSV**: exactly these eight columns, in any order, each once, with a header row:

`id,date,type,label,metric,direction,value,note`

| Field | Rule |
| --- | --- |
| id | Unique. Letters, digits, `.`, `_`, `-`; up to 64 characters. |
| date | Real calendar date, `YYYY-MM-DD`. |
| type | `decision` or `result`. |
| label | Required, one line, up to 200 characters. |
| metric | Results only. Starts with a letter; letters, digits, `_`. |
| direction | Results only. `higher` or `lower`. The same metric must always use the same direction. |
| value | Results only. Plain decimal (`0.82`, `-3`, `1e-3`). No commas, `NaN`, `Infinity`, or `1.`. |
| note | Optional, up to 1000 characters. |

Decisions leave `metric`, `direction` and `value` empty. Quote a field if it contains a comma, and write a quote inside a field as `""`. Notes may span lines inside quotes. LF and CRLF are both accepted, and a UTF-8 byte-order mark is allowed.

**JSON**: either an array of entries, or an object whose only key is `"entries"`. Each entry is an object with the same field names. Use `null` or leave out the optional fields. `value` must be a JSON number, not a string. Duplicate keys are rejected, because `JSON.parse` would otherwise keep only the last one.

## What is rejected

A file with any problem is refused as a whole, and every problem is listed with its line or entry number. Nothing is partly imported, and the previous view stays on screen. Refused input includes:

- other extensions, files over 5 MB, and more than 10,000 rows
- missing, unknown or repeated columns or fields, blank lines, wrong field counts
- stray carriage returns, unclosed quotes, quotes inside unquoted text
- impossible dates such as `2026-02-30`, and `03/04/2026`
- non-plain numbers, and numbers in quotes in JSON
- duplicate ids, and a metric given both `higher` and `lower`
- control characters in labels

## How "new best" works

Each metric is compared only with itself. A result is a new best if it is strictly better than every earlier result for that metric, using its direction. A tie is not a new best. The first result of a metric counts as a new best. Flags are computed on the full history, so filters do not change them.

## Privacy

- No network: the page has a Content-Security-Policy that forbids all connections and loads nothing external.
- No telemetry, no analytics, no storage: nothing is written to `localStorage` or cookies.
- Text from your files is inserted with `textContent` and `createElement`, never as HTML.
- The recap is built in the page and saved by your browser's download.

## Tests

```
node --test tests/logic.test.js
```

The tests load only the logic block of `index.html` (tested on Node 22; no packages). They cover the example import, CSV and JSON edge cases, every rejection rule above, flags, filters and recap escaping.

Browser checks were run on Chromium through the preview tool: example load, filters, a rejected CSV with the previous view kept, a valid JSON file, and the recap download. Other browsers have not been tested.

## Not in scope

This is a log reader, not a scorer. It does not compute metrics, does not check runs, and does not compare with any leaderboard.
