# src

All commands run from the repository root with `uv run python src/<script>`.
Kaggle credentials are read the way `kagglehub` reads them (the `kaggle` CLI
login works).

## Listing a dataset's versions and their notes

`kaggle datasets` has no version-listing command, and `kaggle datasets files`
lists the files of one version only. The Kaggle API does return versions:
`ApiGetDatasetRequest` (owner and dataset slug) answers with an `ApiDataset`
whose `versions` field holds `version_number`, `creation_date` and
`version_notes`, and `ApiListDatasetFilesRequest` with `dataset_version_number`
lists the files of any one version. Both are in `kagglesdk`, which `kagglehub`
installs; `kagglehub.clients.build_kaggle_client()` builds the authenticated
client. `kaggle_meta.py` wraps the two calls:

```
uv run python src/kaggle_meta.py owner/name
```

Limits found by trying it:

- `versions` holds at most the **10 newest** versions, whatever the dataset's
  `current_version_number`. Older versions are not listed, and their notes
  cannot be read this way.
- Older versions can still be downloaded by number (version 1000 of a dataset
  at version 1396 downloaded), so a pair outside the listed range can be
  profiled but has no note.
- A dataset that does not exist, or a private one, answers 403.
- A version whose file list is requested must exist; the file names of old
  versions are not guaranteed to match the current ones, so `build_catalog.py`
  stops when a chosen file is missing from a listed version.
- `kagglehub.dataset_download("owner/name/versions/N", path="file")` downloads
  one file of one version, which is how the harness avoids fetching the other
  files of a dataset.

## Selection

- `discover.py "query" ...` searches Kaggle (sorted by last update, datasets up
  to 500 MB) and prints the ones with at least three versions.
- `build_catalog.py` holds the hand-made selection (files compared, date
  column, reason) and writes `datasets.json` from the API: licence as Kaggle
  states it, the listed versions with dates and notes, and each compared file's
  size per version. The API lists the 10 newest versions only, so a rerun keeps
  the versions an earlier run listed that have since left that window (with
  their notes and hashes) and adds the new ones; run `hash_versions.py` after
  it to hash the new versions.

## Pinned release

`pyproject.toml` pins `dataprof==0.15.0`. The first run (12 pairs) was on
0.14.1 and is kept apart in `results/0.14.1/`; the results in `results/` come
from 0.15.0 and each row names its release (`dataprof_version`). Profile
reports are cached per release in `data/reports/<version>/`, so a report of
another release is never reused as a baseline.

## Harness

- `run.py` downloads each listed version of each compared file, profiles it
  once (reports cached in `data/reports/<dataprof version>/`, git-ignored: they hold
  sample values), checks version N+1 against N with `policies/version-change.json`
  plus the pair's `column_types` (the inferred type of every column of version N
  that has a value, see `policies/README.md`) and writes one row per pair to `results/versions.csv`. A pair already in the
  CSV is skipped; a pair that ended in `error` is tried again.

  ```
  uv run python src/run.py                          # every dataset
  uv run python src/run.py --dataset owner/name     # one dataset
  uv run python src/run.py --last 3                 # newest 3 pairs of each file
  ```

  Each version is profiled with its Kaggle publication date as the reference
  date, so date-age checks are judged as of the day the version appeared (see
  `policies/README.md`). Columns of the CSV: both version numbers and dates,
  SHA-256 of both files, whether they are byte-identical, rows, columns and
  duplicate rows on each side, the verdict, the failed checks
  (`code:column`), checks that could not be decided, column type changes
  (`column:old>new`), the number of columns given a declared type and the ones
  left out (`types_declared`, `types_not_declared`), the age of the newest date,
  the dataprof release, the Kaggle version note and `note_mentions_change`,
  which stays empty until the note is read by hand (done for the failing pairs
  only).
- `confirm.py` re-derives every failed check (and every type change) with a
  DuckDB query on the downloaded files and writes `results/confirmations.csv`
  with the outcome (`confirmed`, `refuted`, `mismatch`, `not_run`), the SQL and
  the dataprof release. A `column_type` failure or `column_type_changed`
  diagnostic is checked by classifying the non-null values of the column in
  both versions (boolean, date, integer, float, string) and comparing the class
  with dataprof's type.
  It reads CSV with every column as text and applies dataprof's null tokens
  (empty or blank, `null` and `nan` in any case, `NA`, `N/A`, `n/a`, `#N/A`,
  `\N`, `None`) so counts are comparable. Run it from the repository root:
  `uv run python src/confirm.py`.
- `hash_versions.py` downloads the compared files of every listed version and
  records their SHA-256 in `datasets.json` (`versions[].sha256`). It prints the
  number of version pairs whose bytes differ, which is how static feeds were
  found and replaced.
