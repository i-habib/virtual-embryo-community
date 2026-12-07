#!/usr/bin/env python3
"""VEC Wrapped: build a static, offline recap page from archived leaderboard captures.

Standard library only. The only input is <snapshots>/*/overall.json (the daily
public overall captures kept under leaderboard-anatomy/snapshots). The output is
one self-contained HTML file plus a build manifest. Nothing is fetched at run
time or at view time, and the output has no clock, randomness or telemetry, so
the same inputs always give the same bytes.

Usage:
    python3 build_wrapped.py                 # reads ../leaderboard-anatomy/snapshots, writes ./dist
    python3 build_wrapped.py --snapshots DIR --out DIR
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SNAPSHOTS = HERE.parent / "leaderboard-anatomy" / "snapshots"
DEFAULT_OUT = HERE / "dist"
ASSETS = HERE / "assets"

TRACKS = ("human", "agent")
TRACK_CODE = {"human": 0, "agent": 1}
TASKS = ("T1", "T2", "T3")
VALIDATION_KEYS = frozenset({
    "T1:val", "T2:heart:val_interp", "T2:heart:val_extrap", "T2:embryo:val_interp", "T3:gata4",
})
TEST_KEYS = frozenset({
    "T1:test", "T2:heart:test_extrap", "T2:embryo:test_interp", "T3:bcatenin",
})
# Names that many different entrants can share. They stay in the leader and
# peak highlights (those rows are exact) but are not searchable as one team.
GENERIC_NAMES = frozenset({"anonymous"})
NOT_OFFICIAL = "Archived, not official."

# Window order is the reading order. Each archive phase code maps to one window.
WINDOWS = (
    {
        "id": "validation", "phase": "p2", "split": "val", "short": "validation",
        "title": "Validation (P2)",
        "status": ("Validation boards in P2. These are validation scores, not test results. "
                   "Nothing from this window is compared with the test windows."),
    },
    {
        "id": "test-open", "phase": "p3", "split": "test", "short": "test, open",
        "title": "Test, P3 open",
        "status": ("Test boards while P3 was open. The set of listed teams changes from day to day, "
                   "so a team missing from one capture was not listed in that capture."),
    },
    {
        "id": "test-closed", "phase": "closed", "split": "test", "short": "test, closed",
        "title": "Test, after close",
        "status": ("Test boards after submissions closed. Official evaluation results, final standings "
                   "and winners are not in this archive."),
    },
)
WINDOW_BY_PHASE = {w["phase"]: w for w in WINDOWS}
WINDOW_BY_ID = {w["id"]: w for w in WINDOWS}


class ArchiveError(ValueError):
    """Raised when an archive file breaks an assumption. The build stops rather than guessing."""


# ---------------------------------------------------------------- loading

def load_captures(snapshots: Path) -> list[dict]:
    if not snapshots.is_dir():
        raise ArchiveError(f"snapshots folder not found: {snapshots}")
    paths = sorted(snapshots.glob("*/overall.json"))
    if not paths:
        raise ArchiveError(f"no */overall.json captures under {snapshots}")
    captures = []
    for path in paths:
        try:
            day = dt.date.fromisoformat(path.parent.name)
        except ValueError as exc:
            raise ArchiveError(f"snapshot folder is not a date: {path.parent.name}") from exc
        doc = json.loads(path.read_text(encoding="utf-8"))
        captures.append(validate_capture(day, doc, path.parent.name))
    captures.sort(key=lambda c: c["date"])
    return captures


def validate_capture(day: dt.date, doc: dict, label: str) -> dict:
    phase = doc.get("phase")
    window = WINDOW_BY_PHASE.get(phase)
    if window is None:
        raise ArchiveError(f"{label}: unknown phase {phase!r}; add it to WINDOWS before building")
    if doc.get("split") != window["split"]:
        raise ArchiveError(f"{label}: split {doc.get('split')!r} does not match phase {phase!r}")

    keys = [b.get("key") for b in doc.get("boards") or []]
    allowed = VALIDATION_KEYS if window["split"] == "val" else TEST_KEYS
    unknown = [k for k in keys if k not in allowed]
    if not keys or unknown:
        raise ArchiveError(f"{label}: board keys {unknown or keys} do not belong to split {window['split']!r}")

    try:
        stamp = dt.datetime.fromisoformat(str(doc.get("updated_at")))
    except ValueError as exc:
        raise ArchiveError(f"{label}: updated_at is not an ISO time") from exc
    if stamp.astimezone(dt.timezone.utc).date() != day:
        raise ArchiveError(f"{label}: updated_at falls on another UTC day than the folder name")

    rows, names = [], set()
    for raw in doc.get("rows") or []:
        name, track, rank, total = raw.get("team"), raw.get("track"), raw.get("rank"), raw.get("total")
        if not isinstance(name, str) or not name.strip():
            raise ArchiveError(f"{label}: row without a team name")
        if name in names:
            raise ArchiveError(f"{label}: duplicate team name {name!r}")
        if track not in TRACKS:
            raise ArchiveError(f"{label}: unknown track {track!r} for {name!r}")
        if not isinstance(rank, int) or isinstance(rank, bool) or rank < 1:
            raise ArchiveError(f"{label}: bad rank {rank!r} for {name!r}")
        if not isinstance(total, (int, float)) or isinstance(total, bool):
            raise ArchiveError(f"{label}: bad total for {name!r}")
        names.add(name)
        tasks_raw = raw.get("tasks") or {}
        # Round once, here, so every later number (page, recap, tests) uses the same value.
        tasks = {t: (round(float(tasks_raw[t]), 4) if tasks_raw.get(t) is not None else None) for t in TASKS}
        rows.append({"team": name, "track": track, "rank": rank, "total": round(float(total), 4),
                     "tasks": tasks})

    for track in TRACKS:
        ranks = [r["rank"] for r in rows if r["track"] == track]
        if len(ranks) != len(set(ranks)):
            raise ArchiveError(f"{label}: repeated {track} rank")

    return {
        "date": day,
        "window": window["id"],
        "rows": rows,
        "partner_count": len(doc.get("partners") or []),   # not ranked, not searchable
        "reference_count": len(doc.get("reference") or []),  # baselines, not teams
    }


# ---------------------------------------------------------------- highlights

def calendar_days(first: dt.date, last: dt.date) -> list[dt.date]:
    n = (last - first).days
    return [first + dt.timedelta(days=i) for i in range(n + 1)]


def leader_events(window_captures: list[dict], track: str) -> list[dict]:
    """Dated changes of the #1 team on one track. A change is only dated to a day
    when the previous capture was the day before; otherwise it is dated to a gap."""
    events, prev_name, prev_date = [], None, None
    for i, cap in enumerate(window_captures):
        leaders = [r for r in cap["rows"] if r["track"] == track and r["rank"] == 1]
        name = leaders[0]["team"] if leaders else None
        if i == 0:
            events.append({"date": cap["date"].isoformat(), "kind": "first", "team": name})
        elif name != prev_name:
            events.append({
                "date": cap["date"].isoformat(), "kind": "change", "team": name,
                "from_team": prev_name, "from_date": prev_date.isoformat(),
                "adjacent": (cap["date"] - prev_date).days == 1,
            })
        prev_name, prev_date = name, cap["date"]
    return events


def peak_total(window_captures: list[dict], track: str) -> dict | None:
    best = None
    for cap in window_captures:
        for r in cap["rows"]:
            if r["track"] != track:
                continue
            key = (-r["total"], cap["date"])
            if best is None or key < best[0]:
                best = (key, r["total"], cap["date"])
    if best is None:
        return None
    _, total, day = best
    teams = sorted(r["team"] for c in window_captures if c["date"] == day
                   for r in c["rows"] if r["track"] == track and r["total"] == total)
    return {"total": total, "date": day.isoformat(), "teams": teams}


def build_model(captures: list[dict]) -> dict:
    first, last = captures[0]["date"], captures[-1]["date"]
    days = calendar_days(first, last)
    present = {c["date"] for c in captures}
    missing_all = [d for d in days if d not in present]
    day_index = {d: i for i, d in enumerate(days)}

    windows = []
    for spec in WINDOWS:
        wc = [c for c in captures if c["window"] == spec["id"]]
        if not wc:
            continue  # shown as "no captures in the archive" on the page
        w_first, w_last = wc[0]["date"], wc[-1]["date"]
        w_days = calendar_days(w_first, w_last)
        w_present = {c["date"] for c in wc}
        listed = {r["team"] for c in wc for r in c["rows"]}
        windows.append({
            **{k: spec[k] for k in ("id", "title", "short", "status", "phase", "split")},
            "start": w_first.isoformat(),
            "end": w_last.isoformat(),
            "start_idx": day_index[w_first],
            "end_idx": day_index[w_last],
            "captures": len(wc),
            "missing": [d.isoformat() for d in w_days if d not in w_present],
            "distinct_teams": len(listed),
            "leaders": {t: leader_events(wc, t) for t in TRACKS},
            "peaks": {t: peak_total(wc, t) for t in TRACKS},
            "partner_rows_excluded": sum(c["partner_count"] for c in wc),
        })
        windows[-1]["head"] = window_head(windows[-1])
        windows[-1]["caution"] = window_caution(windows[-1])

    entries_by_team: dict[str, dict[str, list[dict]]] = {}
    for cap in captures:
        for r in cap["rows"]:
            entries_by_team.setdefault(r["team"], {}).setdefault(cap["window"], []).append({
                "date": cap["date"].isoformat(), "day_idx": day_index[cap["date"]],
                "track": r["track"], "rank": r["rank"], "total": r["total"], "tasks": r["tasks"],
            })

    summary = {
        "first": first.isoformat(), "last": last.isoformat(),
        "days": [d.isoformat() for d in days],
        "missing": [d.isoformat() for d in missing_all],
        "captures": len(captures),
    }
    teams = build_teams(entries_by_team, windows)
    return {"summary": summary, "windows": windows, "teams": teams, "entries_by_team": entries_by_team}


# ---------------------------------------------------------------- team text

def fmt(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.2f}"


def window_head(w: dict) -> str:
    span = f"{w['start']} to {w['end']}, {w['captures']} captures"
    if w["missing"]:
        span += f", {len(w['missing'])} missing day ({', '.join(w['missing'])})"
    return f"{w['title']}: {span}."


def window_caution(w: dict) -> str:
    if not w["missing"]:
        return ""
    return (f"No capture exists for {', '.join(w['missing'])}. Those days are left blank, "
            "not filled in.")


def team_window_lines(entries: list[dict], window_captures: int) -> list[str]:
    """Bullets for one team in one window. Only called for windows where the team is listed."""
    lines = [f"Listed on {len(entries)} of {window_captures} captures in this window; "
             f"first on {entries[0]['date']}, last on {entries[-1]['date']}."]
    top = sorted(entries, key=lambda e: (-e["total"], e["date"]))[0]
    t = top["tasks"]
    lines.append(f"Highest total {fmt(top['total'])} on {top['date']} "
                 f"({top['track']} rank {top['rank']}). Task scores that day: "
                 f"T1 {fmt(t['T1'])}, T2 {fmt(t['T2'])}, T3 {fmt(t['T3'])}.")
    for track in TRACKS:
        te = [e for e in entries if e["track"] == track]
        if te:
            b = sorted(te, key=lambda e: (e["rank"], e["date"]))[0]
            lines.append(f"Best {track} rank: #{b['rank']} on {b['date']} (total {fmt(b['total'])}).")
    last = entries[-1]
    lines.append(f"Last listed: {last['date']}, {last['track']} rank {last['rank']}, "
                 f"total {fmt(last['total'])}.")
    return lines


NOT_LISTED = "Not listed on any capture in this window."


def recap_header(summary: dict) -> list[str]:
    """Team-independent opening lines of the recap. The JavaScript copy uses the same text."""
    return [
        f"{NOT_OFFICIAL} These are saved copies of the public leaderboard, not official results. "
        "Each phase is read on its own; nothing here compares phases or counts submissions.",
        f"Capture days: {summary['first']} to {summary['last']} ({summary['captures']} captures). "
        f"Days with no capture: {', '.join(summary['missing'])}.",
    ]


def compose_recap(name: str, model: dict, team_entries: dict[str, list[dict]]) -> str:
    """Reference recap text. The page composes the same text in wrapped.js (composeRecap);
    tests check that the two agree."""
    out = [f"VEC Wrapped recap: {name}", *recap_header(model["summary"])]
    for w in model["windows"]:
        entries = sorted(team_entries.get(w["id"], []), key=lambda e: e["day_idx"])
        out.append("")
        out.append(w["head"])
        if entries:
            out.extend(f"- {line}" for line in team_window_lines(entries, w["captures"]))
        else:
            out.append(f"- {NOT_LISTED}")
        if w["caution"]:
            out.append(f"- Caution: {w['caution']}")
    return "\n".join(out)


def make_slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")[:40] or "team"
    return f"{base}-{hashlib.sha1(name.encode('utf-8')).hexdigest()[:8]}"


def build_teams(entries_by_team: dict, model_windows: list[dict]) -> list[dict]:
    teams = []
    for name in sorted(entries_by_team, key=lambda n: (n.casefold(), n)):
        if name.strip().casefold() in GENERIC_NAMES:
            continue
        per_window = entries_by_team[name]
        out_windows = {}
        for w in model_windows:
            entries = sorted(per_window.get(w["id"], []), key=lambda e: e["day_idx"])
            if not entries:
                continue
            out_windows[w["id"]] = {
                "lines": team_window_lines(entries, w["captures"]),
                "entries": [[e["day_idx"], TRACK_CODE[e["track"]], e["rank"], round(e["total"], 4),
                             *[round(e["tasks"][t], 4) if e["tasks"][t] is not None else None
                               for t in TASKS]] for e in entries],
            }
        teams.append({
            "slug": make_slug(name),
            "name": name,
            "where": [w["short"] for w in model_windows if w["id"] in out_windows],
            "windows": out_windows,
        })
    slugs = [t["slug"] for t in teams]
    if len(slugs) != len(set(slugs)):
        raise ArchiveError("team slug collision")
    return teams


# ---------------------------------------------------------------- HTML

def h(value) -> str:
    return html.escape(str(value), quote=True)


def day_label(iso: str) -> str:
    return dt.date.fromisoformat(iso).strftime("%d %b").lstrip("0")


def leader_line(track: str, ev: dict) -> str:
    to_team, from_team = ev["team"], ev.get("from_team")
    if ev["kind"] == "first":
        if to_team is None:
            return f"On {ev['date']} (first capture): no {track} #1 is listed."
        return f"On {ev['date']} (first capture): {to_team} is {track} #1."
    when = (f"On {ev['date']}" if ev["adjacent"]
            else f"Between {ev['from_date']} and {ev['date']}")
    tail = ("" if ev["adjacent"] else
            " No capture exists between those dates, so the change is dated to that gap only.")
    if to_team is None:
        return f"{when}: no {track} #1 is listed (previously {from_team}).{tail}"
    if from_team is None:
        return f"{when}: {to_team} is now {track} #1; no #1 was listed before.{tail}"
    return f"{when}: {to_team} takes {track} #1 from {from_team}.{tail}"


def render_window(w: dict) -> str:
    out = [f'<section class="window" id="{w["id"]}-window" aria-labelledby="{w["id"]}-window-h">',
           f'<h3 id="{w["id"]}-window-h">{h(w["title"])}</h3>',
           f'<p class="status-line">{h(w["status"])}</p>']
    cov = f"{w['captures']} captures, {w['start']} to {w['end']}."
    if w["missing"]:
        cov += f" No capture on {', '.join(w['missing'])}; those days are blank, not filled in."
    out.append(f'<p class="coverage">{h(cov)}</p>')
    if w["caution"]:
        out.append(f'<p class="caution"><strong>Missing day.</strong> {h(w["caution"])}</p>')
    for track in TRACKS:
        out.append(f"<h4>{track.capitalize()} track: #1 history</h4>")
        out.append('<ul class="events">')
        out.extend(f"<li>{h(leader_line(track, ev))}</li>" for ev in w["leaders"][track])
        out.append("</ul>")
        peak = w["peaks"][track]
        if peak:
            who = ", ".join(peak["teams"])
            out.append(f'<p>Highest {track} total: {peak["total"]:.2f} on {h(peak["date"])}, '
                       f'{h(who)}.</p>')
    out.append(f'<p class="muted">Teams listed at least once in this window: '
               f'{w["distinct_teams"]}. A listed team is one the board showed on a capture day. '
               "This is not a submission count.</p>")
    out.append("</section>")
    return "\n".join(out)


def render_timeline(model: dict) -> str:
    summary = model["summary"]
    window_of = {}
    for w in model["windows"]:
        for d in calendar_days(dt.date.fromisoformat(w["start"]), dt.date.fromisoformat(w["end"])):
            window_of[d.isoformat()] = w
    items = []
    for iso in summary["days"]:
        w = window_of.get(iso)
        if iso in summary["missing"]:
            items.append(f'<li class="day missing" aria-label="{h(iso)}: no capture in the archive">'
                         f'<span class="d">{h(day_label(iso))}</span><span class="s">no capture</span></li>')
        else:
            items.append(f'<li class="day {h(w["id"])}" aria-label="{h(iso)}: captured, {h(w["short"])}">'
                         f'<span class="d">{h(day_label(iso))}</span><span class="s">{h(w["short"])}</span></li>')
    legend = "; ".join(f"{w['title']}: {w['captures']} captures" for w in model["windows"])
    return ("<p>One chip per calendar day. Dashed chips have no archived capture, so nothing is "
            f"shown for them. {h(legend)}.</p>\n"
            f'<ol class="days">\n' + "\n".join(items) + "\n</ol>")


def render_page(model: dict, css: str, js: str, digest: str) -> str:
    s = model["summary"]
    win = {w["id"]: w for w in model["windows"]}
    data = {
        "days": s["days"],
        "missing": s["missing"],
        "recapHeader": recap_header(s),
        "windows": [{k: w[k] for k in ("id", "title", "short", "start", "end", "start_idx",
                                       "end_idx", "captures", "missing", "status", "head", "caution")}
                    for w in model["windows"]],
        "teams": model["teams"],
    }
    payload = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    excluded = sum(w["partner_rows_excluded"] for w in model["windows"])
    def section(wid: str) -> str:
        if wid in win:
            return render_window(win[wid])
        return ('<p class="note">No captures for this window are in the archive. '
                'Nothing is shown for it.</p>')

    body = f"""<a class="skip" href="#main">Skip to content</a>
<header class="masthead">
  <p class="kicker">Community archive recap &middot; {h(day_label(s['first']))} to {h(day_label(s['last']))} 2026</p>
  <h1>VEC Wrapped</h1>
  <p class="lede">A recap of the Virtual Embryo public leaderboard, from the daily captures a
  community archive saved. It shows where the #1 spot changed hands, the highest totals, and
  one team at a time.</p>
  <p class="status" role="note"><strong>{h(NOT_OFFICIAL)}</strong> These are saved copies of
  the public leaderboard. They are not the organisers&rsquo; results, and no winners are shown.</p>
  <nav aria-label="Sections"><ul>
    <li><a href="#timeline">Captures</a></li>
    <li><a href="#validation">Validation</a></li>
    <li><a href="#test">Test</a></li>
    <li><a href="#find">Find a team</a></li>
    <li><a href="#method">Method and limits</a></li>
  </ul></nav>
</header>
<main id="main">
<section id="timeline" aria-labelledby="timeline-h">
  <h2 id="timeline-h">The archive</h2>
  <p>The archive kept {s['captures']} daily captures from {h(s['first'])} to {h(s['last'])}.
  One day, {h(', '.join(s['missing']))}, has no capture. The three windows below are read separately.</p>
  {render_timeline(model)}
</section>
<section id="validation" aria-labelledby="validation-h">
  <h2 id="validation-h">Validation</h2>
  {section('validation')}
</section>
<section id="test" aria-labelledby="test-h">
  <h2 id="test-h">Test</h2>
  <p>The test windows are split at the P3 opening, and again at the close of submissions. Their
  scores are not comparable with each other, and not with validation.</p>
  {section('test-open')}
  {section('test-closed')}
</section>
<section id="find" class="finder" aria-labelledby="find-h">
  <h2 id="find-h">Find a team</h2>
  <p>Search by name. Each team shows its three windows separately, a dated sparkline, a table of
  captured values, and a recap you can copy. Teams named &ldquo;Anonymous&rdquo; are not listed,
  because the name is shared by different entrants.</p>
  <div class="search">
    <label for="team-search">Team name</label>
    <input id="team-search" type="search" autocomplete="off" spellcheck="false">
  </div>
  <p id="team-summary" role="status" class="muted"></p>
  <ul id="team-results" class="results"></ul>
  <div id="team-panel" class="panel" hidden></div>
</section>
<noscript><p class="note">Team search needs JavaScript. The archive, validation and test sections
work without it.</p></noscript>
<section id="method" aria-labelledby="method-h">
  <h2 id="method-h">Method and limits</h2>
  <ul>
    <li>Sources: only the {s['captures']} <code>overall.json</code> captures. No other archive file was read.</li>
    <li>A capture is one saved copy of the public response for one UTC day. &ldquo;On a date&rdquo; means that day&rsquo;s capture.</li>
    <li>Rank is the board&rsquo;s own rank, counted within each track (human and agent). Ranks of the two tracks are not compared.</li>
    <li>Total is the board&rsquo;s total: the three task scores added together. Values are shown to two decimals.</li>
    <li>Partner rows ({excluded} across all captures) and baseline reference rows are left out of rankings and search.</li>
    <li>Team names are matched exactly as text. The archive has no team ids, so a renamed team appears as a different team.</li>
    <li>A team missing from a capture means only that the capture did not list it. It says nothing about whether the team submitted.</li>
    <li>No submission counts are given or inferred, and no progress is shown between windows.</li>
    <li>Days with no capture are left blank. Values are not carried forward or interpolated.</li>
    <li>The sparkline uses a fixed 0 to 300 scale, the range a total can take.</li>
    <li>This page makes no network requests, sets no cookies and has no analytics.</li>
  </ul>
</section>
</main>
<footer class="foot">
  <p>{h(NOT_OFFICIAL)} Built from {s['captures']} archived captures. Input digest <code>{h(digest)}</code>.</p>
</footer>"""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>VEC Wrapped: archive recap, not official</title>
<meta name="description" content="Archived, not official recap of the Virtual Embryo public leaderboard captures, 15 October to 6 December 2026.">
<style>
{css}
</style>
</head>
<body>
<script>document.documentElement.classList.add("js");</script>
{body}
<script id="wrapped-data" type="application/json">{payload}</script>
<script>
{js}
</script>
</body>
</html>
"""


# ---------------------------------------------------------------- build

def build(snapshots: Path, out: Path) -> dict:
    captures = load_captures(snapshots)
    model = build_model(captures)

    inputs = []
    for path in sorted(snapshots.glob("*/overall.json")):
        rel = f"{path.parent.name}/overall.json"
        inputs.append({"path": rel, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    digest = hashlib.sha256(
        "".join(f"{i['path']} {i['sha256']}\n" for i in inputs).encode("utf-8")
    ).hexdigest()[:16]

    css = (ASSETS / "wrapped.css").read_text(encoding="utf-8")
    js = (ASSETS / "wrapped.js").read_text(encoding="utf-8")
    page = render_page(model, css, js, digest)

    out.mkdir(parents=True, exist_ok=True)
    page_bytes = page.encode("utf-8")
    (out / "index.html").write_bytes(page_bytes)
    manifest = {
        "generator": "vec-wrapped/build_wrapped.py",
        "inputs": inputs,
        "input_digest": digest,
        "captures": len(captures),
        "missing_days": model["summary"]["missing"],
        "windows": [{"id": w["id"], "start": w["start"], "end": w["end"], "captures": w["captures"]}
                    for w in model["windows"]],
        "teams_searchable": len(model["teams"]),
        "output": {"path": "index.html", "bytes": len(page_bytes),
                   "sha256": hashlib.sha256(page_bytes).hexdigest()},
    }
    (out / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--snapshots", type=Path, default=DEFAULT_SNAPSHOTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        manifest = build(args.snapshots.resolve(), args.out.resolve())
    except ArchiveError as exc:
        print(f"build refused: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {args.out / 'index.html'} ({manifest['output']['bytes']} bytes), "
          f"{manifest['captures']} captures, {manifest['teams_searchable']} searchable teams, "
          f"missing days: {', '.join(manifest['missing_days']) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
