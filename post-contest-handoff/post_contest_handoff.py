#!/usr/bin/env python3
"""Turn a post-contest handoff template (JSON) into a readable Markdown handoff and a manifest.

A handoff passes on the things that are easy to lose after a contest closes: who owns
which piece now, which decisions and questions are still open, what could and could not be
reproduced, and what to do next. This tool checks the template and writes two files.
It does not hash files, score anything or compare results.

Stdlib only. It never runs the commands listed in the template (they are printed as text),
never opens a network connection, and reads only the template file you name.

Commands:
  check TEMPLATE [--strict]           validate the template and print problems and warnings
  build TEMPLATE --out DIR [--force]  validate, then write HANDOFF.md and handoff_manifest.json

Exit codes: 0 = valid (with --strict, also no warnings), 1 = the template is invalid
(or has warnings under --strict), 2 = the tool could not run (unreadable template, bad
arguments, output files exist and --force was not given).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

TOOL_NAME = "post-contest-handoff"
TOOL_VERSION = "0.1.0"
TEMPLATE_VERSION = 1
MANIFEST_VERSION = 1
HANDOFF_FILE = "HANDOFF.md"
MANIFEST_FILE = "handoff_manifest.json"
UNASSIGNED = "unassigned"

REPRO_STATUSES = ("reproduced", "partly_reproduced", "not_reproduced", "not_attempted")
REPRO_LABELS = {
    "reproduced": "Reproduced",
    "partly_reproduced": "Partly reproduced",
    "not_reproduced": "Not reproduced",
    "not_attempted": "Not attempted",
}
OWNERSHIP_STATUSES = ("owned", "transferred", "open")
STEP_STATUSES = ("todo", "doing", "done")
ROLES = ("organizer", "entrant", "maintainer", "reviewer", "contributor")
ARTIFACT_KINDS = ("code", "report", "config", "data_reference", "model_output")
CONTACT_CHANNELS = ("issue_tracker", "discussion", "public_note")

TOP_LEVEL = ("template_version", "project", "contributors", "artifacts", "commands",
             "reproduction", "ownership", "open_questions", "caveats", "next_steps")
OPTIONAL_TOP_LEVEL = ("contact",)

MAX_SHORT = 120
MAX_LINK = 300
MAX_TEXT = 1000
MAX_COMMAND = 300
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Text must not leak private material. Public links and repository-relative paths are fine.
PRIVATE_PATTERNS = (
    (re.compile(r"(^|[\s(\"'])(/home/|/Users/|/root/)"), "absolute local path"),
    (re.compile(r"\b[A-Za-z]:\\"), "Windows local path"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "email address"),
)
# Shown as warnings: the tool never runs commands, but a reviewer should see these first.
RISKY_COMMAND_PATTERNS = (
    (re.compile(r"\b(curl|wget)\b"), "uses the network"),
    (re.compile(r"\bpip install\b|\bnpm install\b"), "installs packages"),
    (re.compile(r"\brm\s+-[a-zA-Z]*r"), "deletes files recursively"),
    (re.compile(r"\bgit push\b"), "pushes to a remote"),
)

EXIT_OK = 0
EXIT_INVALID = 1
EXIT_USAGE = 2


class Problems:
    """Collects errors (the template is rejected) and warnings (the handoff is still written)."""

    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, where: str, message: str) -> None:
        self.errors.append(f"{where}: {message}")

    def warn(self, where: str, message: str) -> None:
        self.warnings.append(f"{where}: {message}")


# ---------- field helpers: each returns a cleaned value and records problems ----------

def _check_keys(obj: object, where: str, required: tuple, optional: tuple, p: Problems) -> bool:
    """True only when obj is a dict with every required key. Unknown keys are errors (typo guard)."""
    if not isinstance(obj, dict):
        p.error(where, "must be a JSON object")
        return False
    for key in required:
        if key not in obj:
            p.error(where, f"missing required field '{key}'")
    for key in obj:
        if key not in required and key not in optional:
            p.error(where, f"unknown field '{key}' (check the spelling)")
    return all(key in obj for key in required)


def _text(value: object, where: str, field: str, p: Problems, limit: int = MAX_TEXT) -> str:
    if not isinstance(value, str):
        p.error(where, f"'{field}' must be a string")
        return ""
    text = value.strip()
    if not text:
        p.error(where, f"'{field}' must not be empty")
        return ""
    if any(ord(ch) < 32 for ch in text):
        p.error(where, f"'{field}' must be one line without tabs or control characters")
    if len(text) > limit:
        p.error(where, f"'{field}' is {len(text)} characters; the limit is {limit}")
    for pattern, label in PRIVATE_PATTERNS:
        if pattern.search(text):
            p.error(where, f"'{field}' contains an {label}; use a repository-relative path, "
                           "a public link, or a challenge issue instead")
    return text


def _ident(value: object, where: str, field: str, p: Problems) -> str:
    if not isinstance(value, str) or not ID_RE.match(value) or value == UNASSIGNED:
        p.error(where, f"'{field}' must be 1-40 lowercase letters, digits or hyphens "
                       f"(and not '{UNASSIGNED}'), got {value!r}")
        return ""
    return value


def _choice(value: object, options: tuple, where: str, field: str, p: Problems) -> str:
    if not isinstance(value, str) or value not in options:
        p.error(where, f"'{field}' must be one of: {', '.join(options)}; got {value!r}")
        return ""
    return value


def _owner(value: object, owners: set, where: str, field: str, p: Problems) -> str:
    if not isinstance(value, str) or value not in owners:
        p.error(where, f"'{field}' must be a contributor id or '{UNASSIGNED}', got {value!r}")
        return ""
    return value


def _date(value: object, where: str, field: str, p: Problems) -> str:
    if not isinstance(value, str) or not DATE_RE.match(value):
        p.error(where, f"'{field}' must be a date like 2026-09-30")
        return ""
    try:
        return dt.date.fromisoformat(value).isoformat()
    except ValueError:
        p.error(where, f"'{field}' is not a real calendar date: {value}")
        return ""


def _bool(value: object, where: str, field: str, p: Problems) -> bool:
    if not isinstance(value, bool):
        p.error(where, f"'{field}' must be true or false")
        return False
    return value


def _list(value: object, where: str, field: str, p: Problems) -> list:
    if not isinstance(value, list):
        p.error(where, f"'{field}' must be a list (use [] when there is nothing to report)")
        return []
    return value


def _texts(value: object, where: str, field: str, p: Problems, limit: int = MAX_TEXT) -> list[str]:
    return [_text(item, where, f"{field} item", p, limit) for item in _list(value, where, field, p)]


def _location(value: object, where: str, field: str, p: Problems) -> str:
    text = _text(value, where, field, p, MAX_LINK)
    if not text:
        return ""
    if text.startswith("https://"):
        if any(ch.isspace() for ch in text):
            p.error(where, f"'{field}' must not contain spaces")
        return text
    unsafe = (
        text.startswith(("/", "~", "file:", "http://"))
        or "://" in text or ":" in text or "\\" in text
        or any(ch.isspace() for ch in text) or ".." in text.split("/")
    )
    if unsafe:
        p.error(where, f"'{field}' must be an https:// link or a relative path inside the "
                       f"repository, got {text!r}")
    return text


def _unique(ids: list[str], section: str, p: Problems) -> None:
    for item_id, count in Counter(i for i in ids if i).items():
        if count > 1:
            p.error(section, f"id '{item_id}' is used {count} times; ids must be unique")


# ---------- validation ----------

def validate(raw: object) -> tuple[dict, Problems]:
    """Return a cleaned model of the template plus all problems. The model is only complete when
    there are no errors; warnings do not stop the handoff from being written."""
    p = Problems()
    if not _check_keys(raw, "template", TOP_LEVEL, OPTIONAL_TOP_LEVEL, p):
        return {}, p
    if type(raw["template_version"]) is not int or raw["template_version"] != TEMPLATE_VERSION:
        p.error("template_version", f"must be the number {TEMPLATE_VERSION}")

    project: dict = {}
    pr = raw["project"]
    if _check_keys(pr, "project", ("name", "contest", "summary", "as_of"), (), p):
        project = {
            "name": _text(pr["name"], "project", "name", p, MAX_SHORT),
            "contest": _text(pr["contest"], "project", "contest", p, MAX_SHORT),
            "summary": _text(pr["summary"], "project", "summary", p),
            "as_of": _date(pr["as_of"], "project", "as_of", p),
        }
    as_of = project.get("as_of", "")

    contributors = []
    for i, c in enumerate(_list(raw["contributors"], "template", "contributors", p)):
        where = f"contributors[{i}]"
        if _check_keys(c, where, ("id", "name", "role", "areas", "active"), (), p):
            contributors.append({
                "id": _ident(c["id"], where, "id", p),
                "name": _text(c["name"], where, "name", p, MAX_SHORT),
                "role": _choice(c["role"], ROLES, where, "role", p),
                "areas": _texts(c["areas"], where, "areas", p, MAX_SHORT),
                "active": _bool(c["active"], where, "active", p),
            })
    if not contributors:
        p.error("contributors", "need at least one contributor: the person or group receiving "
                                "the handoff, or the one handing it over")
    _unique([c["id"] for c in contributors], "contributors", p)
    owners = {c["id"] for c in contributors if c["id"]} | {UNASSIGNED}

    artifacts = []
    for i, a in enumerate(_list(raw["artifacts"], "template", "artifacts", p)):
        where = f"artifacts[{i}]"
        if _check_keys(a, where, ("id", "kind", "location", "visibility", "description"), (), p):
            visibility = a["visibility"]
            if visibility != "public":
                p.error(where, "only public artifacts can be listed; move private material "
                               "out of the handoff")
            artifacts.append({
                "id": _ident(a["id"], where, "id", p),
                "kind": _choice(a["kind"], ARTIFACT_KINDS, where, "kind", p),
                "location": _location(a["location"], where, "location", p),
                "visibility": "public",
                "description": _text(a["description"], where, "description", p),
            })
    _unique([a["id"] for a in artifacts], "artifacts", p)

    commands = []
    for i, c in enumerate(_list(raw["commands"], "template", "commands", p)):
        where = f"commands[{i}]"
        if _check_keys(c, where, ("id", "purpose", "command", "requires"), (), p):
            command = _text(c["command"], where, "command", p, MAX_COMMAND)
            if "`" in command:
                p.error(where, "'command' must not contain backticks")
            for pattern, label in RISKY_COMMAND_PATTERNS:
                if command and pattern.search(command):
                    p.warn(where, f"'command' {label}; this tool does not run it, but check it first")
            commands.append({
                "id": _ident(c["id"], where, "id", p),
                "purpose": _text(c["purpose"], where, "purpose", p, MAX_SHORT),
                "command": command,
                "requires": _text(c["requires"], where, "requires", p, MAX_SHORT),
            })
    _unique([c["id"] for c in commands], "commands", p)

    reproduction: dict = {}
    rr = raw["reproduction"]
    if _check_keys(rr, "reproduction",
                   ("status", "checked_on", "environment", "matched", "not_matched"), (), p):
        status = _choice(rr["status"], REPRO_STATUSES, "reproduction", "status", p)
        checked = _date(rr["checked_on"], "reproduction", "checked_on", p)
        if checked and as_of and checked > as_of:
            p.error("reproduction", f"'checked_on' ({checked}) is after the project 'as_of' date ({as_of})")
        matched = _texts(rr["matched"], "reproduction", "matched", p)
        not_matched = _texts(rr["not_matched"], "reproduction", "not_matched", p)
        if status == "not_attempted" and (matched or not_matched):
            p.error("reproduction", "'not_attempted' needs empty 'matched' and 'not_matched' lists")
        if status == "reproduced" and (not matched or not_matched):
            p.error("reproduction", "'reproduced' needs 'matched' items and an empty 'not_matched' list")
        if status == "partly_reproduced" and not (matched and not_matched):
            p.error("reproduction", "'partly_reproduced' needs items in both 'matched' and 'not_matched'")
        if status == "not_reproduced" and (matched or not not_matched):
            p.error("reproduction", "'not_reproduced' needs an empty 'matched' list and items in 'not_matched'")
        reproduction = {
            "status": status,
            "checked_on": checked,
            "environment": _text(rr["environment"], "reproduction", "environment", p, MAX_SHORT * 2),
            "matched": matched,
            "not_matched": not_matched,
        }
        if status != "not_attempted" and not commands:
            p.warn("commands", "a reproduction was attempted but no commands are documented")

    ownership = []
    for i, o in enumerate(_list(raw["ownership"], "template", "ownership", p)):
        where = f"ownership[{i}]"
        if _check_keys(o, where, ("id", "item", "owner", "status", "decision"), (), p):
            owner = _owner(o["owner"], owners, where, "owner", p)
            status = _choice(o["status"], OWNERSHIP_STATUSES, where, "status", p)
            if status in ("owned", "transferred") and owner == UNASSIGNED:
                p.error(where, f"'{status}' items need a named owner, not '{UNASSIGNED}'")
            ownership.append({
                "id": _ident(o["id"], where, "id", p),
                "item": _text(o["item"], where, "item", p, MAX_SHORT),
                "owner": owner,
                "status": status,
                "decision": _text(o["decision"], where, "decision", p),
            })
    _unique([o["id"] for o in ownership], "ownership", p)

    open_questions = []
    for i, q in enumerate(_list(raw["open_questions"], "template", "open_questions", p)):
        where = f"open_questions[{i}]"
        if _check_keys(q, where, ("id", "question", "blocking", "suggested_owner"), (), p):
            open_questions.append({
                "id": _ident(q["id"], where, "id", p),
                "question": _text(q["question"], where, "question", p),
                "blocking": _bool(q["blocking"], where, "blocking", p),
                "suggested_owner": _owner(q["suggested_owner"], owners, where, "suggested_owner", p),
            })
    _unique([q["id"] for q in open_questions], "open_questions", p)

    caveats = []
    for i, cv in enumerate(_list(raw["caveats"], "template", "caveats", p)):
        where = f"caveats[{i}]"
        if _check_keys(cv, where, ("id", "text"), (), p):
            caveats.append({
                "id": _ident(cv["id"], where, "id", p),
                "text": _text(cv["text"], where, "text", p),
            })
    _unique([cv["id"] for cv in caveats], "caveats", p)

    next_steps = []
    for i, s in enumerate(_list(raw["next_steps"], "template", "next_steps", p)):
        where = f"next_steps[{i}]"
        if _check_keys(s, where, ("id", "action", "owner", "status"), (), p):
            next_steps.append({
                "id": _ident(s["id"], where, "id", p),
                "action": _text(s["action"], where, "action", p),
                "owner": _owner(s["owner"], owners, where, "owner", p),
                "status": _choice(s["status"], STEP_STATUSES, where, "status", p),
            })
    _unique([s["id"] for s in next_steps], "next_steps", p)

    contact = None
    if "contact" in raw and _check_keys(raw["contact"], "contact", ("channel", "where"), (), p):
        channel = _choice(raw["contact"]["channel"], CONTACT_CHANNELS, "contact", "channel", p)
        where_text = _text(raw["contact"]["where"], "contact", "where", p, MAX_LINK)
        if channel in ("issue_tracker", "discussion") and where_text and not where_text.startswith("https://"):
            p.error("contact", f"'{channel}' needs an https:// link in 'where'")
        contact = {"channel": channel, "where": where_text}

    blocking = [q for q in open_questions if q["blocking"]]
    open_steps = [s for s in next_steps if s["status"] != "done"]
    if blocking and not open_steps:
        p.warn("next_steps", f"{len(blocking)} blocking open question(s) but no next step is still open")
    if any(o["status"] == "open" for o in ownership) and not open_steps:
        p.warn("ownership", "an ownership item is still open but no next step is still open")

    model = {
        "project": project,
        "contributors": contributors,
        "artifacts": artifacts,
        "commands": commands,
        "reproduction": reproduction,
        "ownership": ownership,
        "open_questions": open_questions,
        "caveats": caveats,
        "next_steps": next_steps,
        "contact": contact,
    }
    return model, p


# ---------- rendering ----------

def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _bullets(items: list[str]) -> list[str]:
    return [f"- {item}" for item in items] if items else ["None."]


def render_markdown(m: dict, warnings: list[str]) -> str:
    p, r = m["project"], m["reproduction"]
    out: list[str] = [
        f"# Handoff: {p['name']}",
        "",
        f"*{p['contest']}. As of {p['as_of']}. Written by {TOOL_NAME} {TOOL_VERSION}. "
        "No command in this document was run.*",
        "",
        "## Summary",
        "",
        p["summary"],
        "",
        "## Reproduction status",
        "",
        f"**{REPRO_LABELS[r['status']]}**, checked on {r['checked_on']}.",
        "",
        f"Environment: {r['environment']}",
        "",
        "Matched:",
        "",
        *_bullets(r["matched"]),
        "",
        "Did not match:",
        "",
        *_bullets(r["not_matched"]),
        "",
        "## Ownership decisions",
        "",
    ]
    if m["ownership"]:
        out += ["| Item | Owner | Status | Decision |", "| --- | --- | --- | --- |"]
        out += [f"| {_cell(o['item'])} | {o['owner']} | {o['status']} | {_cell(o['decision'])} |"
                for o in m["ownership"]]
    else:
        out.append("None recorded.")
    out += ["", "## Open questions", ""]
    questions = sorted(m["open_questions"], key=lambda q: not q["blocking"])  # blocking first, stable
    out += _bullets([
        f"**{'Blocking' if q['blocking'] else 'Not blocking'}** ({q['id']}): {q['question']} "
        f"Suggested owner: {q['suggested_owner']}."
        for q in questions
    ])
    out += ["", "## Next steps", ""]
    if m["next_steps"]:
        out += ["| Status | Owner | Action |", "| --- | --- | --- |"]
        out += [f"| {s['status']} | {s['owner']} | {_cell(s['action'])} |" for s in m["next_steps"]]
    else:
        out.append("None.")
    out += ["", "## Public artifacts", ""]
    out += _bullets([
        f"**{a['kind']}**: {a['description']} "
        + (f"[{a['location']}]({a['location']})" if a["location"].startswith("https://")
           else f"`{a['location']}`")
        for a in m["artifacts"]
    ])
    out += ["", "## Commands (documented only; not run by this tool)", ""]
    if m["commands"]:
        for c in m["commands"]:
            out += [f"### {c['id']}: {c['purpose']}", "", f"Requires: {c['requires']}", "",
                    "```sh", c["command"], "```", ""]
    else:
        out += ["None.", ""]
    out += ["## Caveats", ""]
    out += _bullets([f"{cv['text']}" for cv in m["caveats"]])
    out += ["", "## Contributors", ""]
    out += _bullets([
        f"**{c['name']}** ({c['role']}, {'active' if c['active'] else 'inactive'}): "
        f"{', '.join(c['areas']) if c['areas'] else 'no areas listed'}"
        for c in m["contributors"]
    ])
    if m["contact"]:
        out += ["", "## Contact route", "",
                f"{m['contact']['channel'].replace('_', ' ')}: {m['contact']['where']}"]
    if warnings:
        out += ["", "## Warnings for the reviewer", ""]
        out += _bullets(warnings)
    out.append("")
    return "\n".join(out)


def build_manifest(m: dict, warnings: list[str]) -> dict:
    return {
        "manifest_version": MANIFEST_VERSION,
        "tool": TOOL_NAME,
        "tool_version": TOOL_VERSION,
        "project": m["project"],
        "reproduction": m["reproduction"],
        "contributors": m["contributors"],
        "artifacts": m["artifacts"],
        "commands": [dict(c, executed=False) for c in m["commands"]],
        "ownership": m["ownership"],
        "open_questions": m["open_questions"],
        "caveats": m["caveats"],
        "next_steps": m["next_steps"],
        "contact": m["contact"],
        "counts": {
            "blocking_open_questions": sum(q["blocking"] for q in m["open_questions"]),
            "open_ownership_items": sum(o["status"] == "open" for o in m["ownership"]),
            "next_steps_not_done": sum(s["status"] != "done" for s in m["next_steps"]),
        },
        "commands_executed": 0,
        "warnings": warnings,
    }


# ---------- command line ----------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Validate a post-contest handoff template and write a Markdown handoff "
                    "and a JSON manifest. Never runs the commands it lists.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="validate the template and print problems and warnings")
    check.add_argument("template", help="handoff template JSON file")
    check.add_argument("--strict", action="store_true", help="treat warnings as failures")
    build = sub.add_parser("build", help="validate, then write HANDOFF.md and the manifest")
    build.add_argument("template", help="handoff template JSON file")
    build.add_argument("--out", required=True, help="output folder (created if missing)")
    build.add_argument("--force", action="store_true", help="overwrite existing output files")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    template = Path(args.template)
    try:
        text = template.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read template {template.name}: {exc}", file=sys.stderr)
        return EXIT_USAGE
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        print(f"invalid: {template.name} is not JSON (line {exc.lineno}, column {exc.colno}: "
              f"{exc.msg})", file=sys.stderr)
        return EXIT_INVALID

    model, problems = validate(raw)
    if problems.errors:
        print(f"invalid: {len(problems.errors)} problem(s) in {template.name}:", file=sys.stderr)
        for line in problems.errors:
            print(f"  - {line}", file=sys.stderr)
        return EXIT_INVALID

    if args.command == "check":
        print(f"ok: {template.name} is valid ({len(model['contributors'])} contributors, "
              f"{len(model['open_questions'])} open questions, {len(model['next_steps'])} next steps)")
        for line in problems.warnings:
            print(f"warning: {line}")
        return EXIT_INVALID if (args.strict and problems.warnings) else EXIT_OK

    out = Path(args.out)
    targets = [out / HANDOFF_FILE, out / MANIFEST_FILE]
    existing = [t.name for t in targets if t.exists()]
    if existing and not args.force:
        print(f"error: {', '.join(existing)} already exist in {args.out}; use --force to overwrite",
              file=sys.stderr)
        return EXIT_USAGE
    try:
        out.mkdir(parents=True, exist_ok=True)
        targets[0].write_text(render_markdown(model, problems.warnings), encoding="utf-8")
        targets[1].write_text(
            json.dumps(build_manifest(model, problems.warnings), indent=2, sort_keys=True,
                       ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"error: cannot write output: {exc}", file=sys.stderr)
        return EXIT_USAGE
    for target in targets:
        print(f"wrote {target}")
    for line in problems.warnings:
        print(f"warning: {line}")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
