# How public datasets change between versions

A study of what changes when a public Kaggle dataset publishes a new version,
measured with [dataprof](https://github.com/AndreaBozzo/dataprof). Each version
of a file is profiled and checked against the version before it, the way a
pipeline would check a new batch against the last one it accepted.

## Results

161 pairs of consecutive versions from 14 datasets, checked with dataprof
0.15.0 and one shared policy: 119 pass, 42 fail. Every failed check was
reproduced by a DuckDB query (82 of 82).

- A daily feed republished the same file eleven times, with its newest
  reading about 1,380 days old.
- A crime dataset adds rows every day with four columns empty, two of them
  since 2019. A null-share rule passes every version.
- An air-quality dataset gained repeated rows across four versions, from 36 to
  182 copies.
- No version note mentioned any of these changes.
- 19 passes checked nothing: two JSON files put their records under a key and
  are profiled as one row.

The full write-up is [results/findings.md](results/findings.md). The three
clearest findings each have a notebook in [notebooks/](notebooks/).

Two of them are also public Kaggle notebooks, attached to their datasets:
[pvpc-es: daily versions repeat one file](https://www.kaggle.com/code/andreabozzo/pvpc-es-daily-versions-repeat-one-file)
and
[ACT air quality: repeated rows](https://www.kaggle.com/code/andreabozzo/act-air-quality-repeated-rows).
Their source is in [kaggle/](kaggle/) (`python kaggle/build.py` writes them).

## What is in this repository

| Path | Content |
| --- | --- |
| [PLAN.md](PLAN.md) | Questions, method, scope and stages |
| [datasets.json](datasets.json) | The datasets, versions, file hashes and licences |
| [policies/](policies/) | The shared check policy and why each limit was chosen |
| [src/](src/) | Download, profile, check, confirm and tabulate |
| [results/](results/) | One row per version pair, the confirming queries, findings, dataprof defects and limitations |
| [notebooks/](notebooks/) | One notebook per finding, runnable from a clean download |

The repository holds no Kaggle data: only dataset references, version
numbers, file hashes, counts and other aggregates, and code.

## Rerunning it

You need [uv](https://docs.astral.sh/uv/) and a Kaggle login that `kagglehub`
can read (for example `kaggle auth login`). From the repository root:

```
uv sync
uv run python src/run.py          # download, profile and check every pair
uv run python src/confirm.py      # reproduce each failed check with DuckDB
uv run --with jupyterlab jupyter lab notebooks/
```

[src/README.md](src/README.md) explains each script and its options. The
results are tied to dataprof 0.15.0, pinned in `pyproject.toml`; a first run on
0.14.1 is kept apart in `results/0.14.1/`.

## Data sources and licences

The datasets belong to their publishers on Kaggle, under the licences recorded
in `datasets.json`. Eleven are CC0, one is under the Open Database Licence
with its contents held by the original authors, and two are CC BY 4.0:

- [ACT air quality](https://www.kaggle.com/datasets/nationaldigitalau/act-air-quality)
  and
  [Queensland bushfire incidents](https://www.kaggle.com/datasets/nationaldigitalau/qld-bushfire-incidents-current),
  published by nationaldigitalau, licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This study
  derives counts and dates from them and changes nothing in the data.

## Licence

The code and the write-up are licensed under either of

- Apache License, Version 2.0 ([LICENSE-APACHE](LICENSE-APACHE))
- MIT license ([LICENSE-MIT](LICENSE-MIT))

at your option.
