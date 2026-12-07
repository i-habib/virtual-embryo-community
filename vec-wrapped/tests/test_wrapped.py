"""Tests for VEC Wrapped: conservative archive semantics, offline output, reproducible build.

Run from the vec-wrapped folder:  python3 -m unittest discover -s tests -v
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import build_wrapped as bw  # noqa: E402

REAL_SNAPSHOTS = bw.DEFAULT_SNAPSHOTS
SVG_NS = "http://www.w3.org/2000/svg"  # a namespace constant used by createElementNS, not a request


def _doc(phase: str, day: str, rows: list[dict], partners: list[dict] | None = None,
         boards: list[str] | None = None) -> dict:
    split = "val" if phase == "p2" else "test"
    keys = boards or (["T1:val", "T2:heart:val_interp", "T2:heart:val_extrap",
                       "T2:embryo:val_interp", "T3:gata4"] if split == "val" else
                      ["T1:test", "T2:heart:test_extrap", "T2:embryo:test_interp", "T3:bcatenin"])
    return {
        "phase": phase, "split": split, "shows_scores": True,
        "boards": [{"key": k} for k in keys],
        "updated_at": f"{day}T12:00:00+00:00",
        "rows": rows, "partners": partners or [], "reference": [], "counts": {"teams": len(rows)},
    }


def _row(team: str, track: str, rank: int, total: float) -> dict:
    return {"team": team, "track": track, "rank": rank, "total": total,
            "tasks": {"T1": total / 3, "T2": total / 3, "T3": total / 3}}


def _write(root: Path, day: str, doc: dict) -> None:
    folder = root / day
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "overall.json").write_text(json.dumps(doc), encoding="utf-8")


def _synthetic(root: Path) -> Path:
    """A small archive: validation day 1, then test days 2 and 4 (day 3 missing, same window)."""
    snaps = root / "snapshots"
    _write(snaps, "2026-10-26", _doc("p2", "2026-10-26", [
        _row("Alpha", "human", 1, 240.0), _row("Beta", "human", 2, 230.0),
        _row("Anonymous", "agent", 1, 200.0)]))
    _write(snaps, "2026-10-27", _doc("p2", "2026-10-27", [
        _row("Beta", "human", 1, 250.0), _row("Alpha", "human", 2, 245.0),
        _row("Anonymous", "agent", 1, 210.0)]))
    _write(snaps, "2026-10-28", _doc("p3", "2026-10-28", [
        _row("Gamma", "human", 1, 180.0), _row("Alpha", "human", 2, 170.0)],
        partners=[{"team": "Partner Only", "track": "human"}]))
    _write(snaps, "2026-10-30", _doc("p3", "2026-10-30", [
        _row("Alpha", "human", 1, 190.0), _row("Gamma", "human", 2, 185.0)]))
    return snaps


def _model_from(snaps: Path) -> dict:
    return bw.build_model(bw.load_captures(snaps))


class ArchiveSemantics(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="vecw-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_real_archive_shape(self) -> None:
        if not REAL_SNAPSHOTS.is_dir():
            self.skipTest("leaderboard-anatomy snapshots not present")
        model = _model_from(REAL_SNAPSHOTS)
        self.assertEqual(model["summary"]["captures"], 52)
        self.assertEqual(model["summary"]["missing"], ["2026-12-01"])
        counts = {w["id"]: w["captures"] for w in model["windows"]}
        self.assertEqual(counts, {"validation": 13, "test-open": 29, "test-closed": 10})
        closed = next(w for w in model["windows"] if w["id"] == "test-closed")
        self.assertEqual(closed["missing"], ["2026-12-01"])
        self.assertEqual(closed["start"], "2026-11-26")
        self.assertEqual(next(w for w in model["windows"] if w["id"] == "validation")["missing"], [])

    def test_only_overall_files_are_read(self) -> None:
        if not REAL_SNAPSHOTS.is_dir():
            self.skipTest("leaderboard-anatomy snapshots not present")
        out = self.tmp / "out"
        manifest = bw.build(REAL_SNAPSHOTS.resolve(), out)
        paths = [i["path"] for i in manifest["inputs"]]
        self.assertEqual(len(paths), 52)
        self.assertTrue(all(p.endswith("/overall.json") for p in paths))
        self.assertFalse(any("T1_" in p or "T2_" in p or "T3_" in p for p in paths))

    def test_unknown_phase_is_refused(self) -> None:
        snaps = self.tmp / "snapshots"
        _write(snaps, "2026-10-26", _doc("p9", "2026-10-26", [_row("A", "human", 1, 1.0)]))
        with self.assertRaisesRegex(bw.ArchiveError, "unknown phase"):
            bw.load_captures(snaps)

    def test_validation_and_test_keys_do_not_mix(self) -> None:
        snaps = self.tmp / "snapshots"
        _write(snaps, "2026-10-26", _doc("p2", "2026-10-26", [_row("A", "human", 1, 1.0)],
                                         boards=["T1:val", "T1:test"]))
        with self.assertRaisesRegex(bw.ArchiveError, "do not belong"):
            bw.load_captures(snaps)

    def test_duplicate_team_and_repeated_rank_are_refused(self) -> None:
        snaps = self.tmp / "snapshots"
        _write(snaps, "2026-10-26", _doc("p2", "2026-10-26",
                                         [_row("A", "human", 1, 1.0), _row("A", "human", 2, 2.0)]))
        with self.assertRaisesRegex(bw.ArchiveError, "duplicate team"):
            bw.load_captures(snaps)
        snaps2 = self.tmp / "snapshots2"
        _write(snaps2, "2026-10-26", _doc("p2", "2026-10-26",
                                          [_row("A", "human", 1, 1.0), _row("B", "human", 1, 2.0)]))
        with self.assertRaisesRegex(bw.ArchiveError, "repeated human rank"):
            bw.load_captures(snaps2)

    def test_updated_at_on_another_day_is_refused(self) -> None:
        snaps = self.tmp / "snapshots"
        doc = _doc("p2", "2026-10-26", [_row("A", "human", 1, 1.0)])
        doc["updated_at"] = "2026-10-25T23:00:00+00:00"
        _write(snaps, "2026-10-26", doc)
        with self.assertRaisesRegex(bw.ArchiveError, "another UTC day"):
            bw.load_captures(snaps)

    def test_missing_day_is_listed_and_never_filled(self) -> None:
        model = _model_from(_synthetic(self.tmp))
        self.assertEqual(model["summary"]["missing"], ["2026-10-29"])
        test_window = next(w for w in model["windows"] if w["id"] == "test-open")
        self.assertEqual(test_window["missing"], ["2026-10-29"])
        alpha = next(t for t in model["teams"] if t["name"] == "Alpha")
        days = [e[0] for e in alpha["windows"]["test-open"]["entries"]]
        self.assertEqual(days, [model["summary"]["days"].index("2026-10-28"),
                                model["summary"]["days"].index("2026-10-30")])
        # The break in the series is explicit: there is no entry for the missing day.
        self.assertNotIn(model["summary"]["days"].index("2026-10-29"), days)

    def test_leader_change_across_gap_is_not_dated_to_a_day(self) -> None:
        model = _model_from(_synthetic(self.tmp))
        test_window = next(w for w in model["windows"] if w["id"] == "test-open")
        change = [e for e in test_window["leaders"]["human"] if e["kind"] == "change"]
        self.assertEqual(len(change), 1)
        self.assertFalse(change[0]["adjacent"])
        self.assertEqual(change[0]["from_date"], "2026-10-28")
        self.assertEqual(change[0]["date"], "2026-10-30")
        line = bw.leader_line("human", change[0])
        self.assertIn("Between 2026-10-28 and 2026-10-30", line)

    def test_adjacent_leader_change_is_dated(self) -> None:
        model = _model_from(_synthetic(self.tmp))
        val = next(w for w in model["windows"] if w["id"] == "validation")
        change = [e for e in val["leaders"]["human"] if e["kind"] == "change"]
        self.assertEqual(len(change), 1)
        self.assertTrue(change[0]["adjacent"])
        self.assertEqual(change[0]["date"], "2026-10-27")
        self.assertEqual(change[0]["team"], "Beta")

    def test_partners_are_not_searchable_or_ranked(self) -> None:
        model = _model_from(_synthetic(self.tmp))
        names = {t["name"] for t in model["teams"]}
        self.assertNotIn("Partner Only", names)
        test_window = next(w for w in model["windows"] if w["id"] == "test-open")
        self.assertEqual(test_window["partner_rows_excluded"], 1)

    def test_generic_name_is_kept_in_highlights_but_not_searchable(self) -> None:
        model = _model_from(_synthetic(self.tmp))
        self.assertNotIn("Anonymous", {t["name"] for t in model["teams"]})
        val = next(w for w in model["windows"] if w["id"] == "validation")
        agent_leaders = [e["team"] for e in val["leaders"]["agent"]]
        self.assertIn("Anonymous", agent_leaders)

    def test_recap_has_no_progress_or_submission_claims(self) -> None:
        model = _model_from(_synthetic(self.tmp))
        for team in model["teams"]:
            recap = bw.compose_recap(team["name"], model, model["entries_by_team"][team["name"]])
            stripped = recap.replace("counts submissions", "")
            self.assertNotIn("submission", stripped.lower())
            for banned in ("improv", "gain", "delta", "progress", "compared", "%"):
                self.assertNotIn(banned, recap.lower(), f"{banned!r} in recap for {team['name']}")
            self.assertIn("Archived, not official.", recap)
            self.assertIn("not official results", recap)

    def test_team_slugs_are_unique_and_ascii(self) -> None:
        model = _model_from(_synthetic(self.tmp))
        slugs = [t["slug"] for t in model["teams"]]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertTrue(all(re.fullmatch(r"[a-z0-9-]+", s) for s in slugs))

    def test_peak_reports_the_earliest_day_for_a_tie(self) -> None:
        snaps = self.tmp / "snapshots"
        _write(snaps, "2026-10-26", _doc("p2", "2026-10-26", [_row("A", "human", 1, 240.0)]))
        _write(snaps, "2026-10-27", _doc("p2", "2026-10-27", [_row("A", "human", 1, 240.0)]))
        model = _model_from(snaps)
        val = next(w for w in model["windows"] if w["id"] == "validation")
        self.assertEqual(val["peaks"]["human"]["date"], "2026-10-26")


class OfflineAndEscaping(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="vecw-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.snaps = _synthetic(self.tmp)
        self.page = self.tmp / "out"
        bw.build(self.snaps, self.page)
        self.html = (self.page / "index.html").read_text(encoding="utf-8")

    def test_no_network_references(self) -> None:
        scrubbed = self.html.replace(SVG_NS, "")
        self.assertNotRegex(scrubbed, r"https?://")
        self.assertNotRegex(scrubbed, r"//[a-z0-9.-]+\.[a-z]{2,}")
        self.assertNotRegex(scrubbed, r"<link\b")
        self.assertNotRegex(scrubbed, r"<img\b")
        self.assertNotRegex(scrubbed, r"<iframe\b")
        self.assertNotRegex(scrubbed, r"@import")
        self.assertIsNone(re.search(r"<script[^>]+\bsrc=", self.html))
        scripts = " ".join(re.findall(r"<script[^>]*>(.*?)</script>", self.html, re.S))
        for token in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "localStorage",
                      "document.cookie", "gtag(", "google-analytics", "navigator.connection"):
            self.assertNotIn(token, scripts, token)
        self.assertNotRegex(self.html, r"<[a-z]+[^>]+\b(href|src)=\"https?:")
        ids = re.findall(r'\sid="([^"]+)"', self.html)
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        self.assertEqual(dupes, [], "duplicate ids")

    def test_csp_blocks_connections(self) -> None:
        self.assertIn("connect-src 'none'", self.html)
        self.assertIn("default-src 'none'", self.html)

    def test_team_name_cannot_close_the_data_script(self) -> None:
        snaps = self.tmp / "snapshots-evil"
        _write(snaps, "2026-10-26", _doc("p2", "2026-10-26",
                                         [_row('</script><b>x"&amp;', "human", 1, 1.0)]))
        out = self.tmp / "out-evil"
        bw.build(snaps, out)
        html_text = (out / "index.html").read_text(encoding="utf-8")
        self.assertEqual(html_text.count("</script>"), 3)  # the three real script closings only
        self.assertIn("<\\/script>", html_text)
        static = html_text.split('<script id="wrapped-data"')[0]
        self.assertNotIn("<b>x", static)

    def test_static_page_has_landmarks_and_status(self) -> None:
        self.assertIn('<html lang="en">', self.html)
        self.assertIn("Archived, not official.", self.html)
        for anchor in ('id="timeline"', 'id="validation"', 'id="test"', 'id="find"', 'id="method"'):
            self.assertIn(anchor, self.html)
        self.assertIn('id="team-search"', self.html)
        self.assertIn("Missing day", self.html)
        self.assertIn("Between 2026-10-28 and 2026-10-30", self.html)

    def test_manifest_matches_output(self) -> None:
        manifest = json.loads((self.page / "build-manifest.json").read_text(encoding="utf-8"))
        data = (self.page / "index.html").read_bytes()
        self.assertEqual(manifest["output"]["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(manifest["output"]["bytes"], len(data))


class Reproducibility(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="vecw-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_same_inputs_same_bytes(self) -> None:
        snaps = _synthetic(self.tmp / "src")
        a, b = self.tmp / "a", self.tmp / "b"
        bw.build(snaps, a)
        bw.build(snaps, b)
        for name in ("index.html", "build-manifest.json"):
            self.assertEqual((a / name).read_bytes(), (b / name).read_bytes(), name)

    def test_real_archive_builds_twice_identically(self) -> None:
        if not REAL_SNAPSHOTS.is_dir():
            self.skipTest("leaderboard-anatomy snapshots not present")
        a, b = self.tmp / "a", self.tmp / "b"
        bw.build(REAL_SNAPSHOTS.resolve(), a)
        bw.build(REAL_SNAPSHOTS.resolve(), b)
        self.assertEqual((a / "index.html").read_bytes(), (b / "index.html").read_bytes())

    def test_cli_refuses_bad_archive_with_exit_2(self) -> None:
        bad = self.tmp / "bad"
        _write(bad, "2026-10-26", _doc("p9", "2026-10-26", [_row("A", "human", 1, 1.0)]))
        code = bw.main(["--snapshots", str(bad), "--out", str(self.tmp / "o")])
        self.assertEqual(code, 2)
        self.assertFalse((self.tmp / "o" / "index.html").exists())


class Accessibility(unittest.TestCase):
    @staticmethod
    def _luminance(hex_color: str) -> float:
        rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    def _ratio(self, a: str, b: str) -> float:
        la, lb = sorted((self._luminance(a), self._luminance(b)), reverse=True)
        return (la + 0.05) / (lb + 0.05)

    def _tokens(self) -> tuple[dict, dict]:
        css = (HERE / "assets" / "wrapped.css").read_text(encoding="utf-8")
        light_part, dark_part = css.split("@media (prefers-color-scheme: dark)", 1)
        def grab(block: str) -> dict:
            return {m.group(1): m.group(2) for m in re.finditer(r"--([a-z-]+):\s*(#[0-9a-fA-F]{6});", block)}
        return grab(light_part), grab(dark_part)

    def test_text_pairs_meet_aa_in_both_themes(self) -> None:
        for theme, tokens in zip(("light", "dark"), self._tokens()):
            pairs = [("ink", "paper"), ("ink", "card"), ("muted", "paper"), ("muted", "card"),
                     ("accent", "paper"), ("caution", "paper"), ("caution", "card"), ("slate", "paper"),
                     ("slate", "card"), ("accent-ink", "accent")]
            for fg, bg in pairs:
                ratio = self._ratio(tokens[fg], tokens[bg])
                self.assertGreaterEqual(ratio, 4.5, f"{theme}: {fg} on {bg} is {ratio:.2f}")

    def test_focus_ring_contrast_for_non_text(self) -> None:
        for theme, tokens in zip(("light", "dark"), self._tokens()):
            ratio = self._ratio(tokens["focus"], tokens["paper"])
            self.assertGreaterEqual(ratio, 3.0, f"{theme} focus ring {ratio:.2f}")

    def test_reduced_motion_and_no_web_fonts(self) -> None:
        css = (HERE / "assets" / "wrapped.css").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion", css)
        self.assertNotIn("@import", css)
        self.assertNotIn("url(", css)


@unittest.skipUnless(shutil.which("node"), "node not installed; parity check skipped")
class RecapParity(unittest.TestCase):
    """The page composes recaps in JavaScript. This checks it matches the Python reference text."""

    def test_js_recap_equals_python_reference(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="vecw-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        snaps = REAL_SNAPSHOTS if REAL_SNAPSHOTS.is_dir() else _synthetic(tmp / "src")
        bw.build(snaps.resolve(), tmp / "out")
        html_text = (tmp / "out" / "index.html").read_text(encoding="utf-8")
        payload = re.search(r'<script id="wrapped-data" type="application/json">(.*?)</script>',
                            html_text, re.S).group(1).replace("<\\/", "</")
        (tmp / "payload.json").write_text(payload, encoding="utf-8")
        model = bw.build_model(bw.load_captures(snaps.resolve()))
        expected = {t["name"]: bw.compose_recap(t["name"], model, model["entries_by_team"][t["name"]])
                    for t in model["teams"]}
        js = (HERE / "assets" / "wrapped.js").read_text(encoding="utf-8")
        harness = tmp / "harness.js"
        harness.write_text(_NODE_HARNESS, encoding="utf-8")
        proc = subprocess.run(
            ["node", str(harness), str(tmp / "payload.json"), str(HERE / "assets" / "wrapped.js")],
            capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        got = json.loads(proc.stdout)
        self.assertEqual(set(got), set(expected))
        mismatches = [n for n in expected if got[n] != expected[n]]
        self.assertEqual(mismatches, [], f"{len(mismatches)} recaps differ, first: {mismatches[:3]}")
        self.assertTrue(js)


_NODE_HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const payload = fs.readFileSync(process.argv[2], 'utf8');
const js = fs.readFileSync(process.argv[3], 'utf8');
function stub() {
  const f = function () { return stub(); };
  return new Proxy(f, {
    get(t, p) { if (p in t) return t[p]; if (p === Symbol.toPrimitive) return () => ''; return stub(); },
    set(t, p, v) { t[p] = v; return true; },
    apply() { return stub(); },
  });
}
const sandbox = {
  document: {
    getElementById(id) { return id === 'wrapped-data' ? { textContent: payload } : stub(); },
    createElement() { return stub(); },
    createElementNS() { return stub(); },
    createTextNode() { return stub(); },
    body: stub(), documentElement: stub(),
  },
  window: { addEventListener() {}, location: { hash: '' } },
  history: { replaceState() {} },
  navigator: {},
};
sandbox.window.window = sandbox.window;
vm.createContext(sandbox);
vm.runInContext(js, sandbox);
const data = JSON.parse(payload);
const out = {};
for (const t of data.teams) out[t.name] = sandbox.window.VECWrapped.composeRecap(t);
process.stdout.write(JSON.stringify(out));
"""


if __name__ == "__main__":
    unittest.main(verbosity=2)
