# Findings

Observations about the published files, from dataprof 0.14.1 and a DuckDB
query on the downloaded versions. They state what the files hold, not why.
Dataset notes are quoted from the Kaggle version notes.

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
  The stricter `max_null_count_increase` of 0 failed all nine.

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

## 2. pvpc-es: ten versions, one file

Dataset `sdelquin/pvpc-es`, file `pvpc.csv`, the ten listed versions 1387 to
1396 (published 2026-11-25 to 2026-12-04).

- The SHA-256 of the file is the same in all ten versions (`datasets.json`).
- Versions 1387 and 1396 both hold 77,904 rows, with `Timestamp` from
  2014-04-01T00:00:00 to 2023-02-21T23:00:00.
- The newest `Timestamp` lies 1,382 days before the publication date of
  version 1396 (2026-12-04). dataprof's `max_date_age` check observed 1,380,
  1,381 and 1,382 days for the pairs ending in versions 1394, 1395 and 1396, and
  a query reproduces each number (`results/confirmations.csv`, outcome
  `confirmed`).
- The version notes read "Automatic Update" followed by the date, for every
  version.

```sql
SELECT min(Timestamp), max(Timestamp), count(*)
FROM read_csv(p, header = true, all_varchar = true);
```

pvpc-es is kept in the dataset list as the example of a feed that publishes
on schedule without advancing; the other datasets were chosen for changing.
