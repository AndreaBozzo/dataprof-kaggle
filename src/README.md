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
  size per version.

## Pinned release

`pyproject.toml` pins `dataprof==0.14.1`, the latest release on PyPI. These
results are a first run; they will be rerun on 0.15.0 once it is published, and
the rerun will be labelled as a separate result.
