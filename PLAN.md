# How public datasets change between versions

A study of what changes when a public Kaggle dataset publishes a new
version, measured with [dataprof](https://github.com/AndreaBozzo/dataprof).
Each version is profiled and checked against the version before it, the way a
pipeline would check a new batch against the last one it accepted.

## Questions

1. How often does a new version drop rows, add nulls, change a column's type,
   or stop advancing its dates?
2. Which of those changes are stated in the version notes, and which are not?
3. Where does dataprof read a real file wrongly or not at all? Each such case
   is a defect report for dataprof, with a minimal reproduction.

## Scope

- 10 to 15 datasets, each with at least three published versions and a tabular
  file (CSV, JSON, JSONL or Parquet) present in every version compared.
- Licences that allow analysis. The repository stores **no Kaggle data**: only
  dataset references, version numbers, file hashes, dataprof reports reduced
  to the numbers compared, and code. Anyone can rerun the study by
  downloading the same versions.
- One dataprof release, pinned in `pyproject.toml`, for every result. A rerun
  on a newer release is a separate, labelled result.

## Method

For each dataset and each pair of consecutive versions `(N, N+1)` of the same
file:

1. Download both versions with `kagglehub` into `data/` (git-ignored).
2. Profile version N with `profile_file()` and save the report as the
   baseline.
3. Run `python -m dataprof.check` on version N+1 with that baseline and one
   policy shared by every dataset (`policies/version-change.json`): row count
   drop and growth, null count increase, column type changes, duplicate rows,
   date age where a date column exists.
4. Record the verdict, every failed check, and the version note Kaggle shows
   for N+1.
5. Confirm each failed check by hand with a small pandas or DuckDB query.
   A check counts as a finding only if that query reproduces it.

## Outputs

- `results/versions.csv`: one row per (dataset, file, version pair): rows,
  columns, verdict, failed checks, and whether the version note mentions the
  change.
- `results/findings.md`: each confirmed finding with its reproduction query.
- `results/dataprof-defects.md`: each case where dataprof crashed, refused a
  readable file, or reported a number the hand query contradicts, with a
  minimal reproduction. These are reported to dataprof as issues by the
  maintainer, not from this repository.
- `notebooks/`: a few write-ups of the clearest findings, runnable from a clean
  download.

## Layout

```
pyproject.toml          dataprof pinned, kagglehub, pandas, duckdb
datasets.json           chosen datasets, files, version ranges, licences
policies/               the shared gate policy
src/                    download, profile, check, tabulate
results/                committed outputs (no raw data)
notebooks/              write-ups
data/                   downloads, git-ignored
```

## Stages

1. **Selection.** Search Kaggle for candidates, record each with its versions,
   file names, sizes and licence in `datasets.json`. Stop for review.
2. **Harness.** Download, profile, check and tabulate one dataset end to end.
3. **Run.** All datasets; confirm every failed check by hand. Done: 161 pairs
   on dataprof 0.15.0, all 82 failed checks confirmed
   (`results/versions.csv`, `results/confirmations.csv`).
4. **Write-up.** Findings, defects, and three notebooks. Done:
   `results/findings.md`, `results/dataprof-defects.md`,
   `results/known-limitations.md` and
   - `notebooks/01-pvpc-es-republished-file.ipynb`
   - `notebooks/02-boston-crime-empty-columns.ipynb`
   - `notebooks/03-act-air-quality-duplicate-rows.ipynb`

The first two stages ran on the dataprof development build; stages 3 and 4 on
the pinned 0.15.0 release. The first run on 0.14.1 (12 pairs) is kept apart in
`results/0.14.1/`.

## Running the notebooks

Each notebook downloads the dataset versions it names with `kagglehub`
(Kaggle credentials as `kagglehub` reads them), profiles them with dataprof
0.15.0, runs the check and a DuckDB query, and compares the verdicts with
`results/versions.csv`. They print counts, verdicts and aggregates only. From
the repository root:

```
uv run --with jupyterlab jupyter lab notebooks/
```
