#!/usr/bin/env python3
"""Check that an already extracted release folder contains every file its manifest declares.

The manifest lists the required README, license, fixture, expected-output and
environment files. For each one this tool reports ok, missing, empty, not_a_file,
outside_bundle, unreadable or hash_mismatch, then writes a JSON and/or Markdown receipt.

Stdlib only. It never runs anything from the bundle, never extracts archives, never
opens a network connection, and never reads or displays file contents (declared
files are only stat-ed, and hashed when the manifest pins a sha256).

Exit codes: 0 = every declared item is present and valid, 1 = at least one failed,
2 = the check could not run (bad arguments, missing folder, invalid manifest).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

TOOL_NAME = "release-smoke-check"
TOOL_VERSION = "0.1.0"
SCHEMA_VERSION = 1
DEFAULT_MANIFEST_NAME = "release_manifest.json"
KINDS = ("readme", "fixture", "license", "expected_output", "environment")
REQUIRED_KINDS = ("readme", "license")  # a handoff must always declare these two
ENTRY_KEYS = {"path", "kind", "sha256"}
HASH_CHUNK = 1024 * 1024

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_USAGE = 2


class UsageError(Exception):
    """The check could not run. Maps to exit code 2."""


@dataclass(frozen=True)
class Entry:
    path: str
    kind: str
    sha256: str | None


def _check_relative_path(path: str, where: str) -> None:
    if not path:
        raise UsageError(f"{where}: 'path' must not be empty")
    if "\\" in path or path.startswith("/") or ":" in path.split("/")[0]:
        raise UsageError(f"{where}: 'path' must be a relative POSIX path, got {path!r}")
    segments = path.split("/")
    if any(seg in ("", ".", "..") for seg in segments):
        raise UsageError(f"{where}: 'path' must not contain empty, '.', or '..' segments: {path!r}")


def parse_manifest(data: object) -> tuple[str, list[Entry]]:
    """Validate manifest structure. Returns (release label, entries). Raises UsageError."""
    if not isinstance(data, dict):
        raise UsageError("manifest must be a JSON object")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise UsageError(f"manifest 'schema_version' must be {SCHEMA_VERSION}")
    label = data.get("release", "")
    if not isinstance(label, str):
        raise UsageError("manifest 'release' must be a string when present")
    raw_entries = data.get("entries")
    if not isinstance(raw_entries, list) or not raw_entries:
        raise UsageError("manifest 'entries' must be a non-empty list")

    entries: list[Entry] = []
    seen: set[str] = set()
    for i, item in enumerate(raw_entries):
        where = f"entries[{i}]"
        if not isinstance(item, dict):
            raise UsageError(f"{where} must be an object")
        unknown = set(item) - ENTRY_KEYS
        if unknown:
            raise UsageError(f"{where} has unknown keys: {sorted(unknown)}")
        path = item.get("path")
        kind = item.get("kind")
        digest = item.get("sha256")
        if not isinstance(path, str):
            raise UsageError(f"{where}: 'path' must be a string")
        _check_relative_path(path, where)
        if kind not in KINDS:
            raise UsageError(f"{where}: 'kind' must be one of {', '.join(KINDS)}; got {kind!r}")
        if digest is not None:
            if (not isinstance(digest, str) or len(digest) != 64
                    or any(c not in "0123456789abcdefABCDEF" for c in digest)):
                raise UsageError(f"{where}: 'sha256' must be 64 hex characters")
            digest = digest.lower()
        if path in seen:
            raise UsageError(f"{where}: duplicate path {path!r}")
        seen.add(path)
        entries.append(Entry(path=path, kind=kind, sha256=digest))

    declared = {e.kind for e in entries}
    for kind in REQUIRED_KINDS:
        if kind not in declared:
            raise UsageError(f"manifest must declare at least one '{kind}' entry")
    return label, entries


def _is_within(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(HASH_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_entry(root: Path, entry: Entry) -> dict:
    """Check one declared file. `root` must already be resolved."""
    record = {
        "path": entry.path,
        "kind": entry.kind,
        "status": "",
        "size_bytes": None,
        "sha256": None,
        "detail": "",
    }

    def done(status: str, detail: str = "") -> dict:
        record["status"] = status
        record["detail"] = detail
        return record

    candidate = root / entry.path
    if not os.path.lexists(candidate):
        return done("missing", "not present in bundle")
    try:
        resolved = candidate.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        return done("unreadable", f"cannot resolve path ({exc.__class__.__name__})")
    if not _is_within(resolved, root):
        return done("outside_bundle", "path resolves outside the bundle folder (symbolic link?)")
    if not candidate.exists():
        return done("missing", "broken symbolic link")
    if not candidate.is_file():
        return done("not_a_file", "declared path is a folder or special file")
    try:
        size = candidate.stat().st_size
        record["size_bytes"] = size
        if size == 0:
            return done("empty", "zero-byte file")
        if entry.sha256 is not None:
            record["sha256"] = _sha256_file(candidate)
            if record["sha256"] != entry.sha256:
                return done("hash_mismatch", "sha256 differs from the manifest")
    except OSError as exc:
        return done("unreadable", f"cannot read ({exc.strerror or exc.__class__.__name__})")
    return done("ok")


def build_receipt(label: str, root: Path, manifest_path: Path, manifest_sha256: str,
                  results: list[dict]) -> dict:
    by_kind = {kind: {"declared": 0, "ok": 0} for kind in KINDS}
    for rec in results:
        by_kind[rec["kind"]]["declared"] += 1
        if rec["status"] == "ok":
            by_kind[rec["kind"]]["ok"] += 1
    ok_count = sum(1 for rec in results if rec["status"] == "ok")
    verdict = "PASS" if ok_count == len(results) else "FAIL"
    return {
        "tool": TOOL_NAME,
        "tool_version": TOOL_VERSION,
        "schema_version": SCHEMA_VERSION,
        "checked_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "release_label": label,
        "bundle_folder_name": root.name,
        "manifest_file_name": manifest_path.name,
        "manifest_sha256": manifest_sha256,
        "verdict": verdict,
        "summary": {
            "declared": len(results),
            "ok": ok_count,
            "failed": len(results) - ok_count,
            "by_kind": by_kind,
        },
        "entries": results,
    }


def _md_cell(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ") if text is not None else ""


def render_markdown(receipt: dict) -> str:
    s = receipt["summary"]
    lines = [
        f"# Release smoke check: {receipt['verdict']}",
        "",
        f"- Release: {_md_cell(receipt['release_label']) or '(not labelled)'}",
        f"- Bundle folder: `{receipt['bundle_folder_name']}`",
        f"- Manifest: `{receipt['manifest_file_name']}` (sha256 `{receipt['manifest_sha256']}`)",
        f"- Checked (UTC): {receipt['checked_at_utc']}",
        f"- Declared: {s['declared']} · OK: {s['ok']} · Failed: {s['failed']}",
        "",
        "## By kind",
        "",
        "| Kind | Declared | OK |",
        "| --- | ---: | ---: |",
    ]
    for kind in KINDS:
        k = s["by_kind"][kind]
        lines.append(f"| {kind} | {k['declared']} | {k['ok']} |")
    lines += [
        "",
        "## Declared items",
        "",
        "| Status | Kind | Path | Detail |",
        "| --- | --- | --- | --- |",
    ]
    for rec in receipt["entries"]:
        lines.append(f"| {rec['status']} | {rec['kind']} | `{_md_cell(rec['path'])}` | {_md_cell(rec['detail'])} |")
    lines += [
        "",
        f"Generated by {receipt['tool']} {receipt['tool_version']}. Exit 0 means PASS, 1 means FAIL.",
        "",
    ]
    return "\n".join(lines)


def run(args: argparse.Namespace) -> int:
    bundle = Path(args.bundle)
    if not bundle.is_dir():
        if bundle.exists():
            raise UsageError(f"{bundle} is not a folder. Extract archives first; this tool never extracts them.")
        raise UsageError(f"bundle folder not found: {bundle}")
    root = bundle.resolve()

    manifest_path = Path(args.manifest) if args.manifest else root / DEFAULT_MANIFEST_NAME
    if not manifest_path.is_file():
        raise UsageError(f"no manifest at {manifest_path} (pass --manifest PATH)")

    for out in (args.json, args.md):
        if out and _is_within(Path(out).resolve(), root):
            raise UsageError("refusing to write a receipt inside the bundle folder; choose a path outside it")

    try:
        raw = manifest_path.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"manifest is not readable UTF-8 JSON: {exc}") from exc
    label, entries = parse_manifest(data)
    manifest_sha256 = hashlib.sha256(raw).hexdigest()

    results = [check_entry(root, entry) for entry in entries]
    receipt = build_receipt(label, root, manifest_path, manifest_sha256, results)

    try:
        if args.json:
            Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        if args.md:
            Path(args.md).parent.mkdir(parents=True, exist_ok=True)
            Path(args.md).write_text(render_markdown(receipt), encoding="utf-8")
    except OSError as exc:
        raise UsageError(f"cannot write receipt: {exc.strerror or exc}") from exc

    s = receipt["summary"]
    print(f"{TOOL_NAME} {TOOL_VERSION}: {receipt['verdict']} "
          f"({s['ok']} of {s['declared']} declared items present and valid)")
    for rec in results:
        if rec["status"] != "ok":
            print(f"  FAIL  {rec['status']:<14} [{rec['kind']}] {rec['path']}: {rec['detail']}")
    return EXIT_PASS if receipt["verdict"] == "PASS" else EXIT_FAIL


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="release_smoke_check.py",
        description="Check that an extracted release folder contains every file its manifest declares.",
        epilog="Exit codes: 0 PASS, 1 FAIL (declared item missing or invalid), 2 check could not run.",
    )
    parser.add_argument("bundle", help="path to the already extracted release folder")
    parser.add_argument("--manifest", help=f"manifest JSON (default: BUNDLE/{DEFAULT_MANIFEST_NAME})")
    parser.add_argument("--json", metavar="PATH", help="write the JSON receipt here (outside the bundle)")
    parser.add_argument("--md", metavar="PATH", help="write the Markdown receipt here (outside the bundle)")
    parser.add_argument("--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
