"""Check each failed check of results/versions.csv with a DuckDB query.

For every failed check the script runs a query on the two downloaded files and
compares its answer with the numbers dataprof reported (read from the cached
reports in data/reports/). Outcome per check:

  confirmed   the query reproduces the change and dataprof's numbers match it
  refuted     the query finds no such change
  mismatch    the query finds a change but its numbers differ from dataprof's
  not_run     no query for this input (for example JSON), or a column that
              cannot be read the same way

The 0.15 check `column_type` (declared type, see policies/README.md) and the
diagnostic `column_type_changed` are confirmed by classifying the values of the
column in both versions with a query: boolean (true/false), date (ISO date or
timestamp), integer (digits only), float (numbers, at least one not an
integer) or string (anything else, or a mix). The check is confirmed when the
query's class matches dataprof's type on both sides and differs between them,
and refuted when the query's class on the new version still fits the declared
type.
Output: results/confirmations.csv, one row per failed check or type change,
with the SQL that was run on the old version and the release that produced it.

Usage: uv run python src/confirm.py [--dataset owner/name]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path

import duckdb
from dataprof import ProfileReport
from run import POLICY, REPORTS, ROOT, fetch, load_rows

OUT = ROOT / "results" / "confirmations.csv"
FIELDS = [
    "dataset", "file", "version_old", "version_new", "check", "column",
    "dataprof_old", "dataprof_new", "query_old", "query_new", "outcome", "sql",
    "dataprof_version",
]  # fmt: skip

NULL_TOKENS = "('NA', 'N/A', 'n/a', '#N/A', '\\N', 'None')"


def report_path(ds: str, file: str, version: str) -> Path:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{ds}__{file}__v{version}")
    return REPORTS / f"{slug}.json"


def source(path: Path) -> str | None:
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        return f"read_parquet('{path.as_posix()}')"
    if suffix in (".csv", ".tsv", ".txt"):
        return f"read_csv('{path.as_posix()}', header=true, all_varchar=true, sample_size=-1)"
    return None


def null_predicate(col: str) -> str:
    c = f'CAST("{col}" AS VARCHAR)'
    return (
        f'("{col}" IS NULL OR trim({c}) = \'\' OR lower(trim({c})) IN (\'null\', \'nan\')'
        f" OR trim({c}) IN {NULL_TOKENS})"
    )


def value_class_sql(col: str, src: str) -> str:
    """One row: the number of non-null values and how many read as boolean,
    date, integer and number (a number includes the integers)."""
    c = f'trim(CAST("{col}" AS VARCHAR))'
    return (
        f"SELECT count(*), "
        f"count(*) FILTER (WHERE lower({c}) IN ('true', 'false')), "
        f"count(*) FILTER (WHERE regexp_matches({c}, '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}([ T].*)?$') "
        f"AND try_cast({c} AS TIMESTAMP) IS NOT NULL), "
        f"count(*) FILTER (WHERE regexp_matches({c}, '^[+-]?[0-9]+$')), "
        f"count(*) FILTER (WHERE regexp_matches({c}, '^[+-]?([0-9]+[.]?[0-9]*|[.][0-9]+)([eE][+-]?[0-9]+)?$')) "
        f"FROM {src} WHERE NOT {null_predicate(col)}"
    )


def value_class(con, col: str, src: str) -> str:
    n, booleans, dates, integers, numbers = con.execute(value_class_sql(col, src)).fetchone()
    if n == 0:
        return "none"
    for name, count in (("boolean", booleans), ("date", dates), ("integer", integers), ("float", numbers)):
        if count == n:
            return name
    return "string"


def fits(declared: str, observed: str) -> bool:
    """A declared type accepts the observed one; `string` also accepts `identifier`."""
    return declared == observed or (declared == "string" and observed == "identifier")


def scalar(con, sql: str):
    return con.execute(sql).fetchone()[0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", action="append")
    args = parser.parse_args()
    rows = [r for r in load_rows().values()
            if r["verdict"] in ("fail", "inconclusive") or r["type_changes"]]  # fmt: skip
    if args.dataset:
        rows = [r for r in rows if r["dataset"] in args.dataset]
    con = duckdb.connect()
    out = []
    for r in rows:
        ds, file, vo, vn = r["dataset"], r["file"], r["version_old"], r["version_new"]
        p_old, p_new = fetch(ds, int(vo), file), fetch(ds, int(vn), file)
        src_old, src_new = source(p_old), source(p_new)
        rep_old = ProfileReport.load(report_path(ds, file, vo)).to_dict()
        rep_new = ProfileReport.load(report_path(ds, file, vn)).to_dict()
        prof = lambda rep: {c["name"]: c for c in rep["columns"]}  # noqa: E731
        items = [(c.split(":", 1)[0], c.split(":", 1)[1] if ":" in c else "")
                 for c in filter(None, r["failed_checks"].split(";"))]  # fmt: skip
        failed_types = {col for check, col in items if check == "column_type"}
        items += [("column_type_changed", t.split(":", 1)[0])
                  for t in filter(None, r["type_changes"].split(";"))
                  if t.split(":", 1)[0] not in failed_types]  # fmt: skip
        for check, col in items:
            row = dict.fromkeys(FIELDS, "")
            row.update(dataset=ds, file=file, version_old=vo, version_new=vn, check=check, column=col)
            if src_old is None:
                row["outcome"] = "not_run"
                row["dataprof_version"] = r["dataprof_version"]
                out.append(row)
                continue
            if check == "max_null_count_increase":
                sql = f'SELECT count(*) FROM {src_old} WHERE {null_predicate(col)}'
                q_old, q_new = scalar(con, sql), scalar(con, sql.replace(src_old, src_new))
                d_old, d_new = prof(rep_old)[col]["null_count"], prof(rep_new)[col]["null_count"]
                same = (q_new - q_old) == (d_new - d_old)
                outcome = "refuted" if q_new <= q_old else ("confirmed" if same else "mismatch")
            elif check == "max_null_percentage_increase":
                limit = json.loads(POLICY.read_text(encoding="utf-8"))["max_null_percentage_increase"]
                limit = limit.get(col, limit.get("*", 0)) if isinstance(limit, dict) else limit
                sql = f"SELECT 100.0 * count(*) FILTER (WHERE {null_predicate(col)}) / count(*) FROM {src_old}"
                q_old, q_new = scalar(con, sql), scalar(con, sql.replace(src_old, src_new))
                q_old, q_new = round(q_old, 2), round(q_new, 2)
                d_old, d_new = prof(rep_old)[col]["null_percentage"], prof(rep_new)[col]["null_percentage"]
                same = abs((q_new - q_old) - (d_new - d_old)) < 0.011
                outcome = "refuted" if q_new - q_old <= limit else ("confirmed" if same else "mismatch")
            elif check in ("max_row_count_drop", "max_row_count_growth"):
                sql = f"SELECT count(*) FROM {src_old}"
                q_old, q_new = scalar(con, sql), scalar(con, sql.replace(src_old, src_new))
                d_old, d_new = rep_old["execution"]["rows_processed"], rep_new["execution"]["rows_processed"]
                moved = q_new < q_old if check.endswith("drop") else q_new > q_old
                outcome = "refuted" if not moved else ("confirmed" if (q_old, q_new) == (d_old, d_new) else "mismatch")
            elif check == "max_duplicate_rows":
                sql = f"SELECT count(*) - (SELECT count(*) FROM (SELECT DISTINCT * FROM {src_old})) FROM {src_old}"
                q_old, q_new = scalar(con, sql), scalar(con, sql.replace(src_old, src_new))
                d_old = rep_old["quality"]["uniqueness"]["duplicate_rows"]
                d_new = rep_new["quality"]["uniqueness"]["duplicate_rows"]
                outcome = "refuted" if q_new <= q_old else ("confirmed" if (q_old, q_new) == (d_old, d_new) else "mismatch")
            elif check == "max_date_age":
                sql = f'SELECT max(try_cast("{col}" AS TIMESTAMP)) FROM {src_old}'
                newest = scalar(con, sql.replace(src_old, src_new))
                q_old = ""
                q_new = (date.fromisoformat(r["created_new"][:10]) - newest.date()).days if newest else ""
                d_old, d_new = "", r["date_age_days"]
                outcome = "not_run" if q_new == "" else ("confirmed" if q_new == int(d_new) else "mismatch")
            elif check in ("forbid_removed_column", "forbid_added_column"):
                sql = f"SELECT column_name FROM (DESCRIBE SELECT * FROM {src_old})"
                names_old = {x[0] for x in con.execute(sql).fetchall()}
                names_new = {x[0] for x in con.execute(sql.replace(src_old, src_new)).fetchall()}
                q_old, q_new = col in names_old, col in names_new
                d_old, d_new = col in prof(rep_old), col in prof(rep_new)
                outcome = "confirmed" if (q_old, q_new) == (d_old, d_new) and q_old != q_new else "refuted"
            elif check in ("column_type", "column_type_changed"):
                sql = value_class_sql(col, src_old)
                q_old, q_new = value_class(con, col, src_old), value_class(con, col, src_new)
                d_old, d_new = prof(rep_old)[col]["data_type"], prof(rep_new)[col]["data_type"]
                if d_old == "identifier" or d_new == "identifier":
                    outcome = "not_run"  # no hand rule for what dataprof calls an identifier
                elif fits(d_old, q_new):
                    outcome = "refuted"
                elif (q_old, q_new) == (d_old, d_new) and q_old != q_new:
                    outcome = "confirmed"
                else:
                    outcome = "mismatch"
            else:
                outcome, sql, q_old, q_new, d_old, d_new = "not_run", "", "", "", "", ""
            row["dataprof_version"] = r["dataprof_version"]
            row.update(dataprof_old=d_old, dataprof_new=d_new, query_old=q_old, query_new=q_new,
                       outcome=outcome, sql=sql.replace("\n", " ").replace(ROOT.as_posix() + "/", ""))  # fmt: skip
            out.append(row)
            print(ds, vo, vn, check, col, outcome, flush=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)


if __name__ == "__main__":
    main()
