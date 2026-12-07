"""Write bundle-relative copies of a VEC MethodCard and RunLog."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path


def local_record(record, path_key, bundle):
    source = Path(record[path_key])
    if not source.is_absolute():
        source = bundle / source
    path = source.resolve(strict=True)
    relative = path.relative_to(bundle)
    if not path.is_file():
        raise ValueError(f"Expected a file at {relative}.")
    with path.open("rb") as artifact:
        actual = file_digest(artifact, "sha256").hexdigest()
    if actual != record["sha256"] or path.stat().st_size != record["size_bytes"]:
        raise ValueError(f"Recorded hash or size differs for {relative}.")
    return {**record, path_key: relative.as_posix()}


def export_records(bundle, card_file, log_file):
    card = json.loads(card_file.read_text(encoding="utf-8"))
    ledger = [
        json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    if not card["artifacts"] or not ledger:
        raise ValueError("Include at least one MethodCard artifact and one RunLog entry.")
    card["artifacts"] = [local_record(item, "path", bundle) for item in card["artifacts"]]
    ledger = [local_record(item, "artifact", bundle) for item in ledger]
    card_text = json.dumps(card, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    log_text = "".join(json.dumps(entry, ensure_ascii=False, allow_nan=False) + "\n" for entry in ledger)

    destination = bundle / "portable-records"
    destination.mkdir()
    (destination / "methodcard.json").write_text(card_text, encoding="utf-8")
    (destination / "runs.jsonl").write_text(log_text, encoding="utf-8")
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--methodcard", type=Path, required=True)
    parser.add_argument("--runlog", type=Path, required=True)
    args = parser.parse_args()
    try:
        path = export_records(args.bundle.resolve(strict=True), args.methodcard, args.runlog)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"Cannot export records: {error}\n")
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
