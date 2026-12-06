# Findings

Observations about the published files, from dataprof 0.15.0 and a DuckDB
query on the downloaded versions. They state what the files hold, not why.
Dataset notes are quoted from the Kaggle version notes. The first run, on
dataprof 0.14.1, is kept in `results/0.14.1/`; "Changes from 0.14.1 to 0.15.0"
at the end says what moved.

Run: 161 version pairs of 17 file series from 14 datasets, checked with
`policies/version-change.json` plus a per-pair `column_types`
(`policies/README.md`). Verdicts: 119 pass, 42 fail, 0 inconclusive, 0 error.
All 82 failed checks were reproduced by a DuckDB query
(`results/confirmations.csv`: 82 confirmed, 0 refuted, 0 mismatch). The Kaggle
version note of each of the 42 failing pairs was read by hand: all say only
"Update", "Automatic Update <date>" or "publicdata.au version <date>" with a
link, and none mentions the change (`note_mentions_change` is `no` for those
rows and left empty for passing pairs).

| Dataset | File | Pairs | Fail | Failed checks (count) |
| --- | --- | --- | --- | --- |
| sdelquin/pvpc-es | pvpc.csv | 10 | 10 | max_date_age (10) |
| nationaldigitalau/qld-bushfire-incidents-current | data.csv | 10 | 10 | max_null_percentage_increase (19), max_row_count_drop (5), max_row_count_growth (4), column_type (2) |
| nationaldigitalau/qld-bushfire-incidents-current | data.parquet | 10 | 10 | the same 30 checks as data.csv |
| adamtbradley/massachusetts-unemployment-claims-data | initial_claims_by_city_or_town.csv | 9 | 8 | max_date_age (8) |
| nationaldigitalau/act-air-quality | data.parquet | 9 | 4 | max_duplicate_rows (4) |
| other 12 file series | | 113 | 0 | none |

The 113 passing pairs of the other series include 19 that prove nothing: the
Seattle tree file (9 pairs) and the Queensland `data.json` (10 pairs) are
profiled as one row each (`results/known-limitations.md`), so every check
compares one row with one row.

Cross-check of the profiles themselves: for every downloaded version of the
157 files that are not one-record JSON, a DuckDB `count(*)` and the count of
whole-row duplicates (`count(*)` minus `count(DISTINCT *)`, every CSV column
read as text) equal dataprof's `rows` and `duplicate_rows`. No difference.

## 1. Boston crime: four columns are empty in the newest rows

Dataset `davidmarkawad/boston-crime-incident-reports`, file
`boston_crime_all.parquet`, versions 119 to 128 (9 pairs) plus earlier
versions downloaded by number.

- `OFFENSE_CODE_GROUP` and `UCR_PART`: in versions 119 and 128 the newest row
  with a value has `OCCURRED_ON_DATE` 2018-12-31 23:45. Every row dated 2019 or
  later is null in both columns (100.0 percent null in each of 2022, 2023, 2024,
  2025 and 2026). This is older than the listed versions, so it is not a change
  between them.
- `Lat` and `Long`: in each checked version from 98 to 128 (98, 100, 110, 115, 118, 119, 128) the newest row with a value has
  `OCCURRED_ON_DATE` 2026-10-28 00:45, and every later row is null (5,760 rows
  dated after that moment in version 119, none with a value). In version 90
  (newest row 2026-10-24) and version 80 (newest row 2026-10-14) the newest rows
  have values. Version 95 (newest row 2026-10-29) is the first checked version
  whose newest rows are null. The onset lies between versions 90 and 95
  (versions 91 to 94 were not downloaded).
- Rows added between version 119 and version 128, taken as incident numbers
  present in 128 and absent in 119: 2,101 rows, dated 2024-10-25 to
  2026-12-02. All 2,101 are null in `OFFENSE_CODE_GROUP` and `UCR_PART`, and
  2,099 are null in `Lat` and `Long`.
- Effect on the check: each version adds about 0.01 to 0.04 percent of rows,
  all null in these columns, so the null share of `Lat` rose by at most 0.04
  points per version. That is below the 1 point allowed by
  `max_null_percentage_increase` (see `policies/README.md`), so no pair fails.
  The stricter `max_null_count_increase` of 0 failed all nine (tried in the first run, on 0.14.1).

Queries (DuckDB, `p` is the version file):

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
FROM read_parquet(p128)
WHERE INCIDENT_NUMBER NOT IN (SELECT INCIDENT_NUMBER FROM read_parquet(p119));
```

## 2. pvpc-es: eleven versions, one file

Dataset `sdelquin/pvpc-es`, file `pvpc.csv`, the eleven versions 1387 to 1397
(published 2026-11-25 to 2026-12-05).

- The SHA-256 of the file is the same in all eleven versions (`datasets.json`).
- Versions 1387 and 1397 both hold 77,904 rows, with `Timestamp` from
  2014-04-01T00:00:00 to 2023-02-21T23:00:00.
- The newest `Timestamp` lies 1,374 days before the publication date of
  version 1388 and 1,383 days before that of version 1397. dataprof's
  `max_date_age` check observed each number of the ten pairs, and a query
  reproduces them (`results/confirmations.csv`, outcome `confirmed`).
- The version notes read "Automatic Update" followed by the date, for every
  version.

```sql
SELECT min(Timestamp), max(Timestamp), count(*)
FROM read_csv(p, header = true, all_varchar = true);
```

pvpc-es is kept in the dataset list as the example of a feed that publishes
on schedule without advancing; the other datasets were chosen for changing.

## 3. Massachusetts unemployment claims: two weeks republished, then two weeks at once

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

## 4. Queensland bushfire incidents: a live list, so row counts and null shares swing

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
  share.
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

## 5. ACT air quality: repeated rows join the file

Dataset `nationaldigitalau/act-air-quality`, file `data.parquet`, versions 3
to 12 (weekly, 2026-10-06 to 2026-12-01).

- Whole-row duplicates grow from 36 in version 4 to 96 (version 5), 171
  (version 6), 174 (version 9) and 182 (version 10), and stay at 182 in the
  versions after. The four pairs where the count rises fail `max_duplicate_rows`
  (allowance: the baseline's own count). Each count is reproduced with
  `count(*) - count(DISTINCT *)`.
- The repeated rows added are 60, 75, 3 and 8, in versions that added 524, 563,
  510 and 498 rows.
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
