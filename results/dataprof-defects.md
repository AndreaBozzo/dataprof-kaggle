# dataprof defects found by the study

Each case has a reproduction on synthetic rows only. Version: dataprof 0.14.1
from PyPI unless stated. The 0.15.0 run found no new defect: no pair crashed or
was refused (0 errors in 161 pairs), and every number a query could check
(rows and duplicate rows of 157 files, all 82 failed checks) matched.

## 1. A column's type depends on where one zero-padded value sits

Status: reproduces on 0.14.1; fixed in 0.15.0 (rechecked on the 0.15.0 wheel,
commit f3089f80). Do not report.

Recheck on 0.15.0: the script below prints `integer` for all five positions
(0.14.1 printed `string` at positions 0 and 50,000). A variant with 1, 10 and
100 copies of `007` in 100,000 rows, each placed at four different offsets,
types the column `integer` at every offset; with 1,000 and 2,000 copies (1 and
2 percent) it types it `string` at every offset. So the type no longer depends
on where the value sits, and a zero-padded share of 1 percent flips it, as the
0.15 documentation states. In the real data, `REPORTING_AREA` of the Boston
crime dataset (17 zero-padded values) is `float` in all eleven versions 119 to
129 on 0.15.0, where 0.14.1 flipped it between `float` and `string` on four
pairs.

The text below is the original report on 0.14.1.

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
digit codes (`zero_padded_count`).

Cost to the study: the four `type_changes` entries of the first run that the
confirmation query refuted (`results/0.14.1/confirmations.csv`, outcome
`refuted`) were this case.

Known limitations of 0.14.1 and 0.15.0 are in `known-limitations.md`.
