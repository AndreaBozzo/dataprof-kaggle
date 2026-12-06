# Findings

How public Kaggle datasets change between versions, measured with dataprof.
Each version of a file is profiled and checked against the version before it,
the way a pipeline would check a new batch against the last one it accepted.
The questions, the method and the scope are in [PLAN.md](../PLAN.md); the
policy applied to every dataset is in [policies/README.md](../policies/README.md).

The repository stores no Kaggle data. Every number below can be reproduced by
downloading the named dataset versions with `kagglehub` and running the query
shown, or the notebook that goes with the finding.

## Summary

- **Selection.** 14 datasets, 17 file series, 161 pairs of consecutive
  versions, published between October and December 2026. The datasets were
  picked because they update often and have a tabular file in every version, so
  the rates below describe this selection, not Kaggle.
- **Run.** dataprof 0.15.0 gave 119 pass, 42 fail, 0 inconclusive, 0 error. All
  82 failed checks were reproduced by a DuckDB query (82 confirmed, 0 refuted).
- **19 of the 119 passes check nothing.** Two JSON series put their records
  under a key and dataprof profiles each file as one row (see "Where dataprof
  fell short"). The real comparison covers 142 pairs.
- **Failures are concentrated.** The 42 failing pairs come from four datasets:
  pvpc-es (10), Queensland bushfire incidents (20, the same data as CSV and as
  Parquet), Massachusetts unemployment claims (8) and ACT air quality (4). The
  other ten datasets, 94 pairs with a real check, never failed.
- **No version note mentions the change.** All 42 failing pairs carry a note
  that reads "Update", "Automatic Update <date>" or a portal version label. No
  note of the 161 contains any word about nulls, types, columns, duplicates,
  corrections or changes.
- **Three findings have notebooks:** a daily feed that republishes one file
  (pvpc-es), columns that are empty in the newest rows (Boston crime), and
  repeated rows that join a file over time (ACT air quality).

## First result: dataprof 0.14.1, 12 pairs

The first run used dataprof 0.14.1 on 12 pairs: pvpc-es (3 pairs) and Boston
crime (9 pairs). It is kept in `results/0.14.1/` and is not mixed with the
results below.

- 9 pass, 3 fail. The three failures are `max_date_age` on pvpc-es, the same
  stale file as in finding 2.
- 0.14.1 had no rule that fails on a column type change. A type change appeared
  as a `column_type_changed` diagnostic that did not move the verdict. The run
  recorded four of them on the Boston `REPORTING_AREA` column, and the
  confirmation query refuted all four: the column holds 17 zero-padded values
  such as `000`, and 0.14.1 typed it `float` or `string` depending on where
  those values sat in the file. That is a dataprof defect, reproduced on
  synthetic rows (`results/dataprof-defects.md`, defect 1), and it is fixed in
  0.15.0.
- The run found no other defect in 0.14.1: no crash, and of the 7 checks a
  query could verify, 3 were confirmed and the 4 refuted ones are that defect.

## Main result: dataprof 0.15.0, 161 pairs

Run: 161 version pairs of 17 file series from 14 datasets, checked with
`policies/version-change.json` plus a per-pair `column_types` rule built from
the older version. Each version is profiled with its Kaggle publication date as
the reference date, so a date check is judged as of the day the version
appeared.

| Dataset | File | Pairs | Fail | Failed checks (count) |
| --- | --- | --- | --- | --- |
| sdelquin/pvpc-es | pvpc.csv | 10 | 10 | max_date_age (10) |
| nationaldigitalau/qld-bushfire-incidents-current | data.csv | 10 | 10 | max_null_percentage_increase (19), max_row_count_drop (5), max_row_count_growth (4), column_type (2) |
| nationaldigitalau/qld-bushfire-incidents-current | data.parquet | 10 | 10 | the same 30 checks as data.csv |
| adamtbradley/massachusetts-unemployment-claims-data | initial_claims_by_city_or_town.csv | 9 | 8 | max_date_age (8) |
| nationaldigitalau/act-air-quality | data.parquet | 9 | 4 | max_duplicate_rows (4) |
| other 12 file series | | 113 | 0 | none |

The 113 passing pairs of the last row include the 19 one-row JSON pairs: the
Seattle tree file (9 pairs) and the Queensland `data.json` (10 pairs).

Cross-check of the profiles: for every downloaded version of the 157 files that
are not one-record JSON, a DuckDB `count(*)` and the count of whole-row
duplicates (`count(*)` minus `count(DISTINCT *)`, every CSV column read as text)
equal dataprof's `rows` and `duplicate_rows`. No difference.

### How often a new version changed

Over the 142 pairs whose profile means something. A pair is counted once per
file, so the Queensland data (CSV and Parquet) and the Zillow data (CSV and
Parquet) each count twice.

| Change between two consecutive versions | Pairs | Datasets | Where |
| --- | --- | --- | --- |
| Fewer rows than the version before | 10 | 1 | Queensland bushfire (5 pairs, in both files) |
| Rows up by more than 10 percent | 8 | 1 | Queensland bushfire (4 pairs, in both files) |
| A column's null share up by more than 1 point | 14 | 1 | Queensland bushfire (7 pairs, in both files) |
| A column's inferred type changed | 4 | 1 | Queensland bushfire (2 pairs, in both files) |
| A column added or removed | 0 | 0 | |
| Whole-row duplicates increased | 4 | 1 | ACT air quality |
| Newest date older than the feed's allowance | 18 | 2 | pvpc-es (10), Massachusetts claims (8) |
| File byte-identical to the version before | 12 | 2 | pvpc-es (10), Massachusetts claims (2) |

Read with these limits:

- The Queensland file is the current list of incidents, 14 to 45 rows. Rows go
  up and down with the incidents, and one row moves a column's null share by 2
  to 7 points. Its row and null failures are real, and they say little about
  datasets of ordinary size (finding 4).
- Without the Queensland pairs, 122 pairs remain. None dropped rows, none
  added a null share above one point, none changed a type or a column. 107 grew
  and 15 kept the same row count (12 of those byte-identical, 3 from the CPI
  file with the same count and different bytes).
- The date check applies to the 8 datasets that have a date column (76 pairs).
  18 pairs failed it. Only the pvpc-es pairs and two Massachusetts pairs are
  versions that did not advance. The other six Massachusetts failures are a
  steady lag of 16 days against an allowance of 14, which measures how the
  allowance was set (finding 3).
- The allowances come from one policy and are round numbers, not tuned per
  dataset. A looser or stricter policy moves the counts above, and
  `results/versions.csv` holds the raw numbers for it.
- dataprof's `max_row_count_drop` of 0 flags any loss. The only dataset that
  lost rows is Queensland.

So in this selection, a new version of a daily or weekly feed almost always
adds rows and keeps its columns and types. The changes a pipeline needs to
catch are of three kinds: a version that republishes the same data, columns
that stop being filled, and rows that repeat.

### Do the version notes mention the change?

The note of each of the 42 failing pairs was read by hand. All 42 say only
"Update", "Automatic Update <date>" or "publicdata.au version <date>" with a
link, and none mentions the change: `note_mentions_change` is `no` for these
rows and empty for the passing pairs, which were not read one by one. A
keyword scan of all 161 notes (null, empty, missing, stale, duplicate, type,
schema, column, dropped, removed, fix, correct, bug, change) matches none of
them. Three datasets state a row total in the note (Boston crime, the CPI file,
humans-top), which describes the size and not a change.

Most notes are generated by the publishing script (a date or a label). A note
cannot be relied on to say that a file was republished unchanged, that a column
went empty or that rows repeat.

### Where dataprof fell short

- **One defect, fixed.** On 0.14.1 a column's type depended on where a single
  zero-padded value sat. It produced the four refuted type diagnostics of the
  first run. Rechecked on 0.15.0, it no longer reproduces
  (`results/dataprof-defects.md`).
- **No new defect on 0.15.0.** 0 errors in 161 pairs, no refused file among the
  selected ones, and every number a query could check matched.
- **JSON with records under a key reads as one row.** A JSON file shaped
  `{"publicdata": ..., "records": [...]}` and a GeoJSON `FeatureCollection`
  profile as one row with nested columns. This affects the Queensland
  `data.json` (10 pairs) and the Seattle tree file (9 pairs), so their 19
  passes check nothing. The CSV and Parquet files of the same Queensland
  dataset give the real counts. This is documented behaviour, listed in
  `results/known-limitations.md`; the missing signal is tracked in
  [dataprof#1513](https://github.com/AndreaBozzo/dataprof/issues/1513).
- **A CSV with repeated header names is refused.** The S&P 500 daily dataset
  first chosen for the study (a yfinance export with about 2,500 columns named
  `Close`, `High`, `Low`, `Open` and `Volume`) raised `ValueError`, and was
  replaced by a JSON Lines dataset. Documented refusal, also in
  `results/known-limitations.md`.

## Findings in detail

Observations about the published files, from dataprof 0.15.0 and a DuckDB query
on the downloaded versions. They state what the files hold, not why. Findings
1, 2 and 5 have a notebook in `notebooks/` that downloads the versions, profiles
them, runs the check and the query, and compares with `results/versions.csv`.

### 1. Boston crime: four columns are empty in the newest rows

Dataset `davidmarkawad/boston-crime-incident-reports`, file
`boston_crime_all.parquet`, versions 119 to 129 (10 pairs, daily) plus earlier
versions downloaded by number (80, 90, 95, 98, 100, 110, 115, 118). Notebook:
[02-boston-crime-empty-columns](../notebooks/02-boston-crime-empty-columns.ipynb).

- `OFFENSE_CODE_GROUP` and `UCR_PART`: in every checked version the newest row
  with a value has `OCCURRED_ON_DATE` 2018-12-31 23:45. Every row dated 2019 or
  later is null in both columns (100.0 percent null in each of 2022, 2023, 2024,
  2025 and 2026). This is older than the listed versions, so it is not a change
  between them.
- `Lat` and `Long`: in each checked version from 98 to 129 the newest row with a
  value has `OCCURRED_ON_DATE` 2026-10-28 00:45, and every later row is null
  (5,760 rows dated after that moment in version 119, none with a value). In
  version 90 (newest row 2026-10-24) and version 80 (newest row 2026-10-14) the
  newest rows have values. Version 95 (newest row 2026-10-29) is the first
  checked version whose newest rows are null. The onset lies between versions 90
  and 95 (versions 91 to 94 were not downloaded).
- Rows added between version 119 and version 129, taken as incident numbers
  present in 129 and absent in 119: 2,347 rows, dated 2024-10-25 to
  2026-12-03. All 2,347 are null in `OFFENSE_CODE_GROUP` and `UCR_PART`, and
  2,345 are null in `Lat` and `Long`.
- Effect on the check: each version adds 0.01 to 0.04 percent of rows, all null
  in these columns, so the null share of `Lat` rose by at most 0.04 points per
  version. That is below the 1 point allowed by `max_null_percentage_increase`,
  so no pair fails. The stricter `max_null_count_increase` of 0 failed all nine
  pairs of the first run, and on the pair 128 to 129 it fails six columns: four
  by the 246 added rows and two by 2 and 3 nulls.
- A pipeline using the study's policy sees a pass on every version.

```sql
-- newest row with a value, per column
SELECT max(OCCURRED_ON_DATE) FILTER (WHERE OFFENSE_CODE_GROUP IS NOT NULL),
       max(OCCURRED_ON_DATE) FILTER (WHERE UCR_PART IS NOT NULL),
       max(OCCURRED_ON_DATE) FILTER (WHERE Lat IS NOT NULL),
       max(OCCURRED_ON_DATE) FILTER (WHERE Long IS NOT NULL)
FROM read_parquet(p);

-- null share by year
SELECT year(OCCURRED_ON_DATE), count(*),
       100.0 * avg((OFFENSE_CODE_GROUP IS NULL)::int),
       100.0 * avg((UCR_PART IS NULL)::int),
       100.0 * avg((Lat IS NULL)::int)
FROM read_parquet(p) WHERE OCCURRED_ON_DATE >= '2022-01-01' GROUP BY 1 ORDER BY 1;

-- rows added between two versions
SELECT count(*), min(OCCURRED_ON_DATE), max(OCCURRED_ON_DATE),
       count(*) FILTER (WHERE OFFENSE_CODE_GROUP IS NULL), count(*) FILTER (WHERE UCR_PART IS NULL),
       count(*) FILTER (WHERE Lat IS NULL), count(*) FILTER (WHERE Long IS NULL)
FROM read_parquet(p129)
WHERE INCIDENT_NUMBER NOT IN (SELECT INCIDENT_NUMBER FROM read_parquet(p119));
```

### 2. pvpc-es: eleven versions, one file

Dataset `sdelquin/pvpc-es`, file `pvpc.csv`, the eleven versions 1387 to 1397
(published 2026-11-25 to 2026-12-05). Notebook:
[01-pvpc-es-republished-file](../notebooks/01-pvpc-es-republished-file.ipynb).

- The SHA-256 of the file is the same in all eleven versions (`datasets.json`).
- Versions 1387 and 1397 both hold 77,904 rows, with `Timestamp` from
  2014-04-01T00:00:00 to 2023-02-21T23:00:00.
- The newest `Timestamp` lies 1,374 days before the publication date of
  version 1388 and 1,383 days before that of version 1397. dataprof's
  `max_date_age` check observed each number of the ten pairs, and a query
  reproduces them (`results/confirmations.csv`, outcome `confirmed`).
- The version notes read "Automatic Update" followed by the date, for every
  version.
- A pipeline gating on rows, columns, nulls or duplicates passes all ten pairs.
  Only a rule on the age of the newest date fails.

```sql
SELECT min(Timestamp), max(Timestamp), count(*)
FROM read_csv(p, header = true, all_varchar = true);
```

pvpc-es is kept in the dataset list as the example of a feed that publishes on
schedule without advancing; the other datasets were chosen for changing.

### 3. Massachusetts unemployment claims: two weeks republished, then two weeks at once

Dataset `adamtbradley/massachusetts-unemployment-claims-data`, file
`initial_claims_by_city_or_town.csv`, versions 52 to 61 (published weekly,
2026-10-05 to 2026-11-30).

- Versions 53, 54 and 55 are byte-identical (`content_identical` is true for
  the pairs 53 to 54 and 54 to 55), all with 123,202 rows. Their `Week-Ending
  Date` values are 16 and 23 days older than the publication date of versions 54
  and 55 (the pair 52 to 53 observed 9).
- Version 56 holds 123,904 rows, 702 more, and each later version adds 351 rows
  (124,255, 124,606, ..., 125,659 in version 61).
- From version 54 on, the newest `Week-Ending Date` lies 16 days before the
  publication date (23 for version 55). The policy allows 14, so 8 of the 9
  pairs fail `max_date_age`. A lag of 16 days is the feed's steady state after
  version 56, so the allowance mostly measures how it was calibrated. The
  republished versions 54 and 55 are the actual stall.
- The version notes read "Update" for every version.

```sql
SELECT max(try_cast("Week-Ending Date" AS TIMESTAMP)), count(*)
FROM read_csv(p, header = true, all_varchar = true, sample_size = -1);
```

### 4. Queensland bushfire incidents: a live list, so row counts and null shares swing

Dataset `nationaldigitalau/qld-bushfire-incidents-current`, files `data.csv`
and `data.parquet`, versions 40 to 50 (2026-11-24 to 2026-12-06). The two files
fail the same checks on every pair (10 of 10 pairs each).

- The file is the current incident list, so its size follows the incidents:
  16, 33, 45, 42, 29, 28, 15, 16, 19, 14, 22 rows over versions 40 to 50. Four
  pairs grow by more than 10 percent and five fall; each is a
  `max_row_count_*` failure that a query reproduces with the same two counts.
- With 14 to 45 rows, one row moves a column's null share by 2 to 7 points.
  `incident_number`, `incident_type`, `location_name` and `cross_street` fail
  `max_null_percentage_increase` 19 times: for instance `cross_street` goes from
  46.43 to 66.67 percent null in the pair 45 to 46 (query and dataprof agree).
  The nulls are in the files; the small row count makes each of them a large
  share. This is noise from the list's size and is not
  used as a finding.
- `item_time_utc` holds a compact UTC timestamp, `YYYYMMDDHHMMSS`, and some
  rows carry fractional seconds (a dot and up to six more digits). In versions
  45 to 50 dataprof types the column `float` when at least one value has a
  fraction and `integer` when none has. Version 47 has no fractional value, so
  `column_type` fails on the pairs 46 to 47 (float to integer) and 47 to 48 (integer to float). The query class
  of the column matches dataprof's type on both sides of both pairs. The values
  are timestamps, so the type moves with a detail of the clock reading, not with
  a change of meaning.
- The version notes are the publicdata.au version label and a link.
- The `data.json` file of the same dataset profiles as one row, so its 10 pairs
  pass without checking anything (`results/known-limitations.md`).

```sql
SELECT count(*),
       count(*) FILTER (WHERE item_time_utc ~ '^[0-9]+$')  AS integers,
       count(*) FILTER (WHERE item_time_utc !~ '^[0-9]+$') AS with_fraction
FROM read_csv(p, header = true, all_varchar = true, sample_size = -1);
-- version 46: 15, 14, 1   version 47: 16, 16, 0   version 48: 19, 17, 2
```

### 5. ACT air quality: repeated rows join the file

Dataset `nationaldigitalau/act-air-quality`, file `data.parquet`, versions 3 to
12 (weekly, 2026-10-04 to 2026-11-30). Notebook:
[03-act-air-quality-duplicate-rows](../notebooks/03-act-air-quality-duplicate-rows.ipynb),
which covers versions 4 to 10.

- Whole-row duplicates grow from 36 in version 4 to 96 (version 5), 171
  (version 6), 174 (version 9) and 182 (version 10), and stay at 182 in the
  versions after. The four pairs where the count rises fail `max_duplicate_rows`
  (allowance: the baseline's own count). Each count is reproduced with
  `count(*) - count(DISTINCT *)`.
- The repeated rows added are 60, 75, 3 and 8, in versions that added 524, 563,
  510 and 498 rows.
- In version 10 the 182 surplus copies sit at three stations (Monash 62, Civic
  60, Florey 60) and are readings dated 2026-08-06 to 2026-11-13.
- The version notes read "publicdata.au version <date>" with a link.

```sql
SELECT count(*) - (SELECT count(*) FROM (SELECT DISTINCT * FROM read_parquet(p)))
FROM read_parquet(p);
```

## Changes from 0.14.1 to 0.15.0

The first run covered 12 pairs (pvpc-es 3, Boston crime 9). This run covers the
same 12 pairs plus 149 more, so the comparison is on those 12.

- Verdicts and every number (rows, columns, duplicate rows, date age) are
  identical on the 12 shared pairs: 3 fail (pvpc-es, `max_date_age`) and 9 pass.
- Boston crime `REPORTING_AREA`: 0.14.1 typed the column `float` or `string`
  depending on where its 17 zero-padded values (`000`) sat, giving four
  `column_type_changed` diagnostics on the pairs 121 to 122, 122 to 123, 126 to
  127 and 127 to 128, all refuted by the query. 0.15.0 types the column `float`
  in all eleven versions 119 to 129, counts the 17 zero-padded values in
  `zero_padded_count`, and reports no diagnostic. The new `column_type` check
  passes on every Boston pair. The recheck of the cause is in
  `dataprof-defects.md`.
- A type change now fails a check. On 0.14.1 it was a diagnostic that did not
  move the verdict. Four of the 161 pairs fail `column_type` (Queensland
  `item_time_utc` in the CSV and the Parquet file, finding 4), and in each the
  query reproduces the change. The Queensland pairs were not run on 0.14.1, so
  there is no 0.14.1 verdict to set against them.
- Findings 3 to 5 come from pairs that the first run did not cover; nothing
  from the first run went away except the four refuted type diagnostics above. The pvpc-es finding now spans ten pairs
  (1387 to 1397) instead of three.
- The two limitations of 0.14.1 (a CSV with repeated header names is refused;
  a JSON file with records under a key profiles as one row) are unchanged on
  0.15.0.

## Limits of the study

- 14 datasets chosen for frequent updates, not a sample of Kaggle. The counts
  describe these feeds.
- One policy for every dataset. Thresholds (0 percent row loss, 10 percent
  growth, 1 point of null share, a date allowance per cadence) are round
  numbers. `results/versions.csv` keeps the raw numbers so another threshold can
  be applied.
- The Kaggle API lists the 10 newest versions of a dataset, so older versions
  are not compared and their notes are not available. The Boston onset between
  versions 90 and 95 was not narrowed, because versions 91 to 94 were not
  downloaded.
- A failed check is a finding only if a query reproduces it. The queries read
  the same files, so they confirm what dataprof measured and not whether the
  publisher meant it.
- The study does not say why a file changed. Causes (a script that stopped
  matching, a portal change, a bug in a join) are not visible in the files.
