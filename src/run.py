"""Profile each version of a chosen file and check it against the one before.

For every dataset in datasets.json, every compared file and every pair of
consecutive listed versions (N, N+1):

1. download both versions with kagglehub (into data/, git-ignored),
2. profile N and N+1 once each (reports cached under data/reports/),
3. check N+1 against N with policies/version-change.json,
4. add one row to results/versions.csv.

A pair already in the CSV is skipped, so the script can be stopped and rerun;
a pair that ended in an error is tried again.

Usage:
    uv run python src/run.py                      # every dataset
    uv run python src/run.py --dataset owner/name # one dataset (repeatable)
    uv run python src/run.py --last 3             # newest 3 pairs of each file
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("KAGGLEHUB_CACHE", str(ROOT / "data" / "kagglehub"))

import dataprof  # noqa: E402
import kagglehub  # noqa: E402
from dataprof import ProfileReport, profile_file  # noqa: E402

DATASETS = ROOT / "datasets.json"
POLICY = ROOT / "policies" / "version-change.json"
RESULTS = ROOT / "results" / "versions.csv"
# Reports are cached per dataprof release: a report written by another release
# is never reused as a baseline.
REPORTS = ROOT / "data" / "reports" / dataprof.__version__

VALID_TYPES = {"string", "identifier", "integer", "float", "date", "boolean", "nested"}

COLUMNS = [
    "dataset",
    "file",
    "version_old",
    "version_new",
    "created_old",
    "created_new",
    "sha256_old",
    "sha256_new",
    "content_identical",
    "rows_old",
    "rows_new",
    "columns_old",
    "columns_new",
    "duplicate_rows_old",
    "duplicate_rows_new",
    "verdict",
    "failed_checks",
    "inconclusive_checks",
    "type_changes",
    "types_declared",
    "types_not_declared",
    "date_age_days",
    "note_new",
    "note_mentions_change",
    "dataprof_version",
    "error",
]


def key_of(row: dict) -> tuple[str, str, str, str]:
    return (row["dataset"], row["file"], str(row["version_old"]), str(row["version_new"]))


def load_rows() -> dict[tuple, dict]:
    if not RESULTS.exists():
        return {}
    with RESULTS.open(newline="", encoding="utf-8") as fh:
        return {key_of(r): r for r in csv.DictReader(fh)}


def save_rows(rows: dict[tuple, dict]) -> None:
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows.values())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(ref: str, version: int, file: str) -> Path:
    return Path(kagglehub.dataset_download(f"{ref}/versions/{version}", path=file))


def created_date(version: dict) -> str:
    return version["created"][:10]


def profile_version(ref: str, file: str, version: dict, path: Path) -> ProfileReport:
    """Profile one version with the date it was published as the reference
    date, and cache the report so the next pair reuses it as its baseline."""
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{ref}__{file}__v{version['version']}")
    saved = REPORTS / f"{slug}.json"
    if saved.exists():
        return ProfileReport.load(saved)
    report = profile_file(
        path,
        reference_date=created_date(version),
        source_version=str(version["version"]),
    )
    saved.parent.mkdir(parents=True, exist_ok=True)
    report.save(saved)
    return report


def duplicate_rows(report: ProfileReport) -> int | None:
    return report.to_dict()["quality"]["uniqueness"]["duplicate_rows"]


def declared_types(old: ProfileReport) -> tuple[dict[str, str], list[str]]:
    """The type each column of the baseline was inferred as, as the `column_types`
    policy of the pair, and the columns left out as `name:type`. A column with
    no non-null value in the baseline establishes no type (`all_null`), and a
    type outside the policy's vocabulary cannot be declared (see
    policies/README.md)."""
    declared, left_out = {}, []
    for c in old.to_dict()["columns"]:
        if c["null_count"] >= c["total_count"]:
            left_out.append(f"{c['name']}:all_null")
        elif c["data_type"] not in VALID_TYPES:
            left_out.append(f"{c['name']}:{c['data_type']}")
        else:
            declared[c["name"]] = c["data_type"]
    return declared, left_out


def check_pair(ds: dict, old: ProfileReport, new: ProfileReport, types: dict[str, str]):
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    # Whole-row duplicates the baseline already had are not a change: the
    # allowance is the baseline's own count (see policies/README.md).
    policy["max_duplicate_rows"] = duplicate_rows(old) or 0
    # Each column keeps the type the baseline inferred (0.15 `column_types`).
    policy["column_types"] = types
    if ds["date_column"]:
        policy["max_date_age"] = {ds["date_column"]: ds["max_date_age_days"]}
    return new.check(**policy, baseline=old)


def summarise(result) -> dict:
    d = result.to_dict()
    failed, other, age = [], [], ""
    for c in d["checks"]:
        label = c["code"] + (f":{c['column']}" if c.get("column") else "")
        if c["status"] == "failed":
            failed.append(label)
        elif c["status"] not in ("passed", "not_applicable"):
            other.append(f"{label}={c['status']}")
        if c["code"] == "max_date_age" and c.get("observed") is not None:
            age = c["observed"]
    diagnostics = (d.get("baseline") or {}).get("diagnostics") or []
    types = [
        "{}:{}>{}".format(
            x.get("column"), x["data_type"]["a"], x["data_type"]["b"]
        )
        for x in diagnostics
        if x["code"] == "column_type_changed"
    ]
    return {
        "verdict": d["verdict"],
        "failed_checks": ";".join(failed),
        "inconclusive_checks": ";".join(other),
        "type_changes": ";".join(types),
        "date_age_days": age,
    }


def run_pair(ds: dict, file: str, old: dict, new: dict) -> dict:
    row = {c: "" for c in COLUMNS}
    row.update(
        dataset=ds["ref"],
        file=file,
        version_old=old["version"],
        version_new=new["version"],
        created_old=old["created"],
        created_new=new["created"],
        note_new=new["notes"],
        dataprof_version=dataprof.__version__,
    )
    try:
        path_old = fetch(ds["ref"], old["version"], file)
        path_new = fetch(ds["ref"], new["version"], file)
        row["sha256_old"], row["sha256_new"] = sha256(path_old), sha256(path_new)
        row["content_identical"] = row["sha256_old"] == row["sha256_new"]
        rep_old = profile_version(ds["ref"], file, old, path_old)
        rep_new = profile_version(ds["ref"], file, new, path_new)
        row.update(
            rows_old=rep_old.rows,
            rows_new=rep_new.rows,
            columns_old=rep_old.columns,
            columns_new=rep_new.columns,
            duplicate_rows_old=duplicate_rows(rep_old),
            duplicate_rows_new=duplicate_rows(rep_new),
        )
        types, left_out = declared_types(rep_old)
        row.update(types_declared=len(types), types_not_declared=";".join(left_out))
        row.update(summarise(check_pair(ds, rep_old, rep_new, types)))
    except Exception as exc:  # recorded, not hidden: the pair is retried next run
        row["verdict"] = "error"
        row["error"] = f"{type(exc).__name__}: {exc}"[:300].replace("\n", " ")
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dataset", action="append", help="dataset reference; repeatable")
    parser.add_argument("--last", type=int, help="only the newest N pairs of each file")
    args = parser.parse_args()

    datasets = json.loads(DATASETS.read_text(encoding="utf-8"))
    if args.dataset:
        datasets = [d for d in datasets if d["ref"] in args.dataset]
        if not datasets:
            parser.error("no dataset of datasets.json matches")
    rows = load_rows()
    done = skipped = 0
    for ds in datasets:
        versions = sorted(ds["versions"], key=lambda v: v["version"])
        pairs = list(zip(versions, versions[1:]))
        if args.last:
            pairs = pairs[-args.last :]
        for file in ds["files"]:
            for old, new in pairs:
                key = (ds["ref"], file, str(old["version"]), str(new["version"]))
                if key in rows and rows[key]["verdict"] != "error":
                    skipped += 1
                    continue
                row = run_pair(ds, file, old, new)
                rows[key] = row
                save_rows(rows)
                done += 1
                print(
                    f"{ds['ref']} {file} v{old['version']}->v{new['version']}: "
                    f"{row['verdict']} {row['failed_checks'] or row['error']}",
                    flush=True,
                )
    print(f"{done} pairs run, {skipped} already in {RESULTS.name}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
