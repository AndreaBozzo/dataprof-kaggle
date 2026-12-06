"""Write the Kaggle kernels (notebook + kernel-metadata.json) for two findings of the study.

    python kaggle/build.py

Each kernel is self-contained: it installs dataprof, downloads the named dataset versions
with kagglehub, and prints counts and verdicts only. Push one with
`kaggle kernels push -p kaggle/<name>`.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = "https://github.com/AndreaBozzo/dataprof-kaggle"
DATAPROF = "https://github.com/AndreaBozzo/dataprof"
USER = "andreabozzo"


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(keepends=True)}


def write(name, title, dataset, cells):
    out = HERE / name
    out.mkdir(exist_ok=True)
    nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                                       "language_info": {"name": "python"}},
          "nbformat": 4, "nbformat_minor": 4}
    (out / "notebook.ipynb").write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    meta = {"id": f"{USER}/{name}", "title": title, "code_file": "notebook.ipynb", "language": "python",
            "kernel_type": "notebook", "is_private": False, "enable_gpu": False, "enable_tpu": False,
            "enable_internet": True, "dataset_sources": [dataset], "competition_sources": [],
            "kernel_sources": [], "model_sources": []}
    (out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)


SETUP = """
%pip install -q dataprof==0.15.0 duckdb
"""

IMPORTS = """
import hashlib
import os
from pathlib import Path

# Download older versions over HTTP: inside a Kaggle run, kagglehub would otherwise try to
# attach each version to the session, which a non-interactive run does not allow.
os.environ["DISABLE_KAGGLE_CACHE"] = "true"

import dataprof
import duckdb
import kagglehub
import pandas as pd

assert dataprof.__version__ == "0.15.0", dataprof.__version__
con = duckdb.connect()


def fetch(version):
    \"\"\"Download one file of one dataset version (kagglehub caches it).\"\"\"
    return Path(kagglehub.dataset_download(f"{REF}/versions/{version}", path=FILE))
"""

# --- pvpc-es -----------------------------------------------------------------------------------
PVPC_PUBLISHED = {1387: "2026-11-25", 1388: "2026-11-26", 1389: "2026-11-27", 1390: "2026-11-28",
                  1391: "2026-11-29", 1392: "2026-11-30", 1393: "2026-12-01", 1394: "2026-12-02",
                  1395: "2026-12-03", 1396: "2026-12-04", 1397: "2026-12-05"}

pvpc = [
    md(f"""
# The daily versions of this dataset repeat one file

This dataset gets a new version every day with the note "Automatic Update".
The eleven versions from 1387 (2026-11-25) to 1397 (2026-12-05) all hold the
same `pvpc.csv`, byte for byte, and its newest hour is 2023-02-21 23:00. If you
use the file, the prices stop there.

The notebook shows it three ways: a hash of each version, a query for the newest
hour, and a check with [dataprof]({DATAPROF}), an open-source data profiler,
that a pipeline could run before accepting a new version. It is part of a
[study of how public Kaggle datasets change between versions]({STUDY}).
"""),
    code(SETUP),
    code("REF, FILE = \"sdelquin/pvpc-es\", \"pvpc.csv\"\n" + IMPORTS + f"""
# Version number and the day Kaggle published it (Kaggle API).
PUBLISHED = {PVPC_PUBLISHED!r}
paths = {{v: fetch(v) for v in PUBLISHED}}
print(len(paths), "versions downloaded")
"""),
    md("""
## Eleven versions, one file

The SHA-256 of `pvpc.csv` in each version, its row count and its newest hour.
"""),
    code("""
rows = []
for v, p in paths.items():
    n, newest = con.execute(
        'SELECT count(*), max(try_cast("Timestamp" AS TIMESTAMP)) '
        "FROM read_csv(?, header=true, all_varchar=true, sample_size=-1)", [str(p)]).fetchone()
    rows.append({"version": v, "published": PUBLISHED[v],
                 "sha256": hashlib.sha256(p.read_bytes()).hexdigest()[:12],
                 "rows": n, "newest_hour": str(newest)})
table = pd.DataFrame(rows)
print(table.to_string(index=False))
print("distinct files:", table.sha256.nunique(), "of", len(table))
"""),
    md("""
## A check a pipeline could run

dataprof's `max_date_age` rule fails when the newest date in a column is older
than an allowance, counted from a reference date. Here the reference date is
the day each version was published and the allowance is 3 days, a margin for a
daily feed.
"""),
    code("""
for v, p in paths.items():
    report = dataprof.profile_file(p, reference_date=PUBLISHED[v])
    result = report.check(max_date_age={"Timestamp": 3})
    age = [c["observed"] for c in result.to_dict()["checks"] if c["code"] == "max_date_age"][0]
    print(v, PUBLISHED[v], result.verdict, f"newest hour is {age} days old")
"""),
    md("""
The same check from a shell, on the file you have, with today as the reference
date (exit code 0 pass, 1 fail, 2 undecided):

```
python -m dataprof.check pvpc.csv --max-date-age Timestamp=3
```
"""),
    code("""
import subprocess, sys
r = subprocess.run([sys.executable, "-m", "dataprof.check", str(paths[max(paths)]),
                    "--max-date-age", "Timestamp=3"], capture_output=True, text=True)
print("exit code", r.returncode)
print((r.stdout + r.stderr).strip())
"""),
    md(f"""
## Summary

- Versions 1387 to 1397 hold the same bytes: 77,904 rows from 2014-04-01 to
  2023-02-21 23:00.
- Row count, columns and nulls do not move, so checks on those pass. Only a
  check on the age of the newest date fails, on every version.
- The version notes carry the date of the update and do not say that the data
  is unchanged.

The study, its method and the other datasets are at
[{STUDY.removeprefix("https://")}]({STUDY}).
"""),
]

# --- ACT air quality ---------------------------------------------------------------------------
ACT_PUBLISHED = {4: "2026-10-06", 5: "2026-10-12", 6: "2026-10-25", 7: "2026-10-27", 8: "2026-11-04",
                 9: "2026-11-09", 10: "2026-11-20", 11: "2026-11-23", 12: "2026-11-30"}

act = [
    md(f"""
# Repeated rows in the hourly readings

`data.parquet` holds the hourly readings of the ACT air-quality stations. Some
rows are exact copies of another row: 36 in version 4, 182 from version 10 on,
including the newest version, 12. The copies sit at three stations, so an
average or a count per station and hour counts those readings twice.

The notebook counts the copies per version, shows where they are, and runs a
check with [dataprof]({DATAPROF}), an open-source data profiler, that a
pipeline could run before accepting a new version. It is part of a
[study of how public Kaggle datasets change between versions]({STUDY}).
"""),
    code(SETUP),
    code("REF, FILE = \"nationaldigitalau/act-air-quality\", \"data.parquet\"\n" + IMPORTS + f"""
# Version number and the day Kaggle published it (Kaggle API).
PUBLISHED = {ACT_PUBLISHED!r}
paths = {{v: fetch(v) for v in PUBLISHED}}
print(len(paths), "versions downloaded")
"""),
    md("""
## Copies per version

`count(*)` minus the number of distinct rows, over every column.
"""),
    code("""
def counts(p):
    return con.execute(
        "SELECT count(*), count(*) - (SELECT count(*) FROM (SELECT DISTINCT * FROM read_parquet(?))) "
        "FROM read_parquet(?)", [str(p), str(p)]).fetchone()

c = {v: counts(p) for v, p in paths.items()}
table = pd.DataFrame([(v, PUBLISHED[v], n, d) for v, (n, d) in c.items()],
                     columns=["version", "published", "rows", "duplicate_rows"])
table["added_copies"] = table.duplicate_rows.diff()
print(table.to_string(index=False))
"""),
    md("""
## Where the copies are

Every row minus one copy of each distinct row leaves the surplus copies. Counts
per station, and the dates of the readings they repeat, in the newest version.
"""),
    code("""
newest = paths[max(paths)]
where = con.execute(\"\"\"
    SELECT name AS station, count(*) AS surplus_copies,
           min(datetime)::DATE AS first_reading, max(datetime)::DATE AS last_reading
    FROM (SELECT * FROM read_parquet(?) EXCEPT ALL SELECT DISTINCT * FROM read_parquet(?))
    GROUP BY name ORDER BY 2 DESC, 1\"\"\", [str(newest), str(newest)]).df()
print(where.to_string(index=False))
"""),
    md("""
## A check a pipeline could run

dataprof counts duplicate rows exactly. Checking each version against the one
before, with the earlier version's own count as the allowance, fails exactly on
the versions that add copies, and passes the others.
"""),
    code("""
reports = {v: dataprof.profile_file(p) for v, p in paths.items()}
for v in reports:
    assert reports[v].to_dict()["quality"]["uniqueness"]["duplicate_rows"] == c[v][1]
print("dataprof and the query agree on every version")
versions = sorted(reports)
for old, new in zip(versions, versions[1:]):
    allowed = reports[old].to_dict()["quality"]["uniqueness"]["duplicate_rows"]
    result = reports[new].check(max_duplicate_rows=allowed)
    print(f"{old}->{new}", result.verdict, f"duplicate rows {c[new][1]}, allowed {allowed}")
"""),
    md(f"""
## Summary

- Exact copies of rows grew from 36 (version 4) to 182 (version 10) and are
  still 182 in version 12.
- The surplus copies sit at three stations and repeat readings from August to
  November 2026.
- Row counts, columns, nulls and dates look normal in every version, so only a
  duplicate-row check sees this.

To drop the copies when reading the file: `SELECT DISTINCT * FROM
read_parquet('data.parquet')`, or `df.drop_duplicates()` in pandas.

Data: ACT air quality, published by nationaldigitalau under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The study, its
method and the other datasets are at
[{STUDY.removeprefix("https://")}]({STUDY}).
"""),
]

write("pvpc-es-daily-versions-repeat-one-file", "pvpc-es: daily versions repeat one file", "sdelquin/pvpc-es", pvpc)
write("act-air-quality-repeated-rows", "ACT air quality: repeated rows", "nationaldigitalau/act-air-quality", act)
