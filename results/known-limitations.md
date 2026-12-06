# Known limitations of dataprof met by the study

These are documented behaviours, not defects. Both were met on 0.14.1 and
reproduce unchanged on 0.15.0 (the repeated-header script below prints the same
`ValueError`, and the JSON files below profile as one row in the 0.15.0 run).

## A CSV with repeated header names is refused

`pandas.read_csv` reads a CSV whose header repeats a name (it renames the
repeats `Close.1`, `Close.2`). `profile_file` raises `ValueError` and
profiles nothing. The S&P 500 dataset first chosen for the study
(`yash16jr/s-and-p500-daily-update-dataset`, dropped for this reason) is such a file: a yfinance
export with about 2,500 columns named `Close`, `High`, `Low`, `Open` and
`Volume`, once per ticker, followed by a row of tickers. This is a documented refusal, not a defect. It is listed because the study cannot profile such a file without a rewrite step.

```python
import pandas as pd
import dataprof as dp

with open("dup_header.csv", "w", newline="\n") as fh:
    fh.write("Price,Close,Close,High\nTicker,AAA,BBB,AAA\n2024-01-02,1.5,2.5,1.6\n2024-01-03,1.6,2.4,1.7\n")

print(list(pd.read_csv("dup_header.csv").columns))
dp.profile_file("dup_header.csv")
```

Output on 0.14.1 and 0.15.0:

```
['Price', 'Close', 'Close.1', 'High']
ValueError: Duplicate column name: 'Close'
Source: CSV header. Column names must be unique after normalization; rename or drop the duplicate column(s) before profiling.
```

The refusal is the intended behaviour. The file is left out of the comparison
until a rewrite step (renaming repeats the way pandas does) is added.

## A JSON file whose records sit under a key profiles as one row

A JSON file shaped `{"publicdata": ..., "fields": ..., "records": [...]}`
(`nationaldigitalau/qld-bushfire-incidents-current`, `data.json`) or a GeoJSON
`FeatureCollection` (`anthonyylee/seattle-combined-tree-point`) profiles as one
row with nested columns. The CSV and Parquet files of the same Queensland
dataset give the real row count, and their results are the ones to read. The
two JSON series stay in `results/versions.csv` (19 pairs, 1 row each, all
`pass`), and those passes check nothing.
