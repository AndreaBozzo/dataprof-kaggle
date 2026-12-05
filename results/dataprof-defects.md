# dataprof defects found by the study

Each case has a reproduction on synthetic rows only. Version: dataprof 0.14.1
from PyPI unless stated.

## 1. A column's type depends on where one zero-padded value sits

A column of 100,000 numeric strings holds one `007`. The inferred type is
`integer` or `string` depending only on the row where `007` sits. The same
values in another order give the other type, so two Kaggle versions of the
same data with the value on a different row differ in `data_type`, and
`dataprof.check` reports a `column_type_changed` diagnostic that no data
change explains.

Seen on the Boston crime dataset (`REPORTING_AREA`, 17 values such as `000`
in about 840,000, the same 17 in versions 121 and 122): version 121 typed
`float`, version 122 typed `string`, and `type_homogeneity` was identical in
both (`numeric` 9,995, `text` 5). A single-column Parquet file of that column
reproduces it, and delta-debugging the column down to one row gave `['000']`.

```python
import dataprof as dp

N = 100_000
base = [str(1 + (i * 7919) % 900) for i in range(N)]  # numeric, none zero-padded


def inferred_type(position: int) -> str:
    values = list(base)
    values[position] = "007"
    with open("zero_padded.csv", "w", newline="\n") as fh:
        fh.write("area\n" + "\n".join(values) + "\n")
    return dp.profile_file("zero_padded.csv").column_profiles["area"].data_type


for position in (0, 1, 10, 50_000, 99_999):
    print(position, inferred_type(position))
```

Output on 0.14.1:

```
0 string
1 integer
10 integer
50000 string
99999 integer
```

Expected: one zero-padded value in 100,000 types the column the same wherever
it sits. The documentation of the development tree says that from 0.15 at least
1 percent of the numeric values must keep a leading zero to type a column as
digit codes (`zero_padded_count`), counted over every value read. The
reproduction should be rerun on 0.15.0; if it still prints a mix of types, the
defect stands.

Cost to the study: any `type_changes` entry that the confirmation query
refutes (`results/confirmations.csv`, outcome `refuted`) may be this case.

## 2. A CSV with repeated header names is refused

`pandas.read_csv` reads a CSV whose header repeats a name (it renames the
repeats `Close.1`, `Close.2`). `profile_file` raises `ValueError` and
profiles nothing. The S&P 500 dataset of the study
(`yash16jr/s-and-p500-daily-update-dataset`) is such a file: a yfinance
export with about 2,500 columns named `Close`, `High`, `Low`, `Open` and
`Volume`, once per ticker, followed by a row of tickers. The profiler's message
tells the caller to rename the columns, so this may be intended; it is listed
because the study cannot profile that file without a rewrite step, and because
a header the file's publisher wrote is not the caller's to rename.

```python
import pandas as pd
import dataprof as dp

with open("dup_header.csv", "w", newline="\n") as fh:
    fh.write("Price,Close,Close,High\nTicker,AAA,BBB,AAA\n2024-01-02,1.5,2.5,1.6\n2024-01-03,1.6,2.4,1.7\n")

print(list(pd.read_csv("dup_header.csv").columns))
dp.profile_file("dup_header.csv")
```

Output on 0.14.1:

```
['Price', 'Close', 'Close.1', 'High']
ValueError: Duplicate column name: 'Close'
Source: CSV header. Column names must be unique after normalization; rename or drop the duplicate column(s) before profiling.
```

Expected: either the profile with the repeats renamed the way pandas does (an
option would do), or the refusal as it is. Not a crash, a refusal of a file
other readers accept.
