# policies

`version-change.json` is the one policy applied to every dataset. Its keys are
the keyword arguments of `ProfileReport.check()` (the same names
`python -m dataprof.check --policy` reads); the harness passes the profile of
version N as the baseline and checks version N+1.

| Key | Value | Why |
| --- | --- | --- |
| `max_row_count_drop` | `0` (percent) | The studied feeds append. A new version with fewer rows than the last is a change worth a look, however small, so no loss is allowed. The exact counts are in `results/versions.csv`, so a looser threshold can be applied afterwards. |
| `max_row_count_growth` | `10` (percent) | Growth is the normal case, so only a jump of more than 10 percent in one version fails: a file published twice, or a join that fanned out. A first release followed by a bulk load would trip it. |
| `max_null_percentage_increase` | `{"*": 1}` (points, 0-100) | No column both versions profile may see its null share rise by more than one percentage point. The unit is the share of rows, so a feed that appends rows with an empty field moves it a little each version and passes. On the nine Boston crime pairs (rows added each day: 0.01 to 0.04 percent of the file, new rows null in four columns) the largest rise of any column was 0.04 points, 25 times below the limit. One point is a round tolerance, not a measured one: a version that adds 2 percent of rows with a column empty in all of them, to a column with few nulls, would fail it. A stricter exact-count rule, `max_null_count_increase`, was tried first and failed every Boston pair on the appended rows alone. |
| `max_duplicate_rows` | `0`, raised per pair | dataprof's rule is absolute, not a change from the baseline. Alone, `0` would fail every version of a file that already holds duplicate rows. The harness therefore replaces it with the duplicate-row count of the baseline profile, so the check fails only when version N+1 has more duplicates than version N. |
| `forbid_removed_columns` | `true` | A column of version N that version N+1 no longer has. |
| `forbid_added_columns` | `true` | A column version N did not have. Together with the previous key this is the schema check. |
| `column_types` | per pair, from the baseline profile | Each column of version N must keep the type dataprof inferred for it in version N (dataprof 0.15.0). Built by the harness, see "Column types" below. |

The keys other than `column_types` are the same as in the first run on dataprof
0.14.1 (`results/0.14.1/`); none was renamed in 0.15.0.

## Date age

`max_date_age` takes column names and has no `*` form, so it cannot sit in a
policy shared by files with different date columns. The harness adds it from
`datasets.json` (`date_column`, `max_date_age_days`) for the datasets that have
a date column: the newest value of that column may lie at most
`max_date_age_days` before the day the version was published. The allowance is
set from each feed's cadence (3 days for daily feeds, 14 days for weekly ones,
about two months for monthly ones). A dataset with no date column
(`date_column: null`) has no date check.

The reference date of each profile is the publication date of the Kaggle
version, passed to `profile_file(reference_date=...)`, so a version published
last month is judged as of last month. `python -m dataprof.check` of 0.14.1 had
no option for it and used the day it ran; 0.15.0 has `--reference-date`. The
harness calls the same `ProfileReport.check()` the command wraps, with the
reference date set while profiling. The command gives the same verdicts
when run on a version published today (checked on one pair of the Boston crime
dataset: same failed checks).

## Column types

dataprof 0.14.1 had no rule that fails on a type change: it appeared as a
`column_type_changed` diagnostic that did not move the verdict, and the first
run recorded it only in `type_changes`. dataprof 0.15.0 adds `column_types`,
a declared type per column. It makes one `column_type` check per named column,
needs no baseline, and has no `*` form, so it cannot sit in the shared file.
The harness builds it for each pair from the profile of version N:

- every column of version N maps to its inferred `data_type`;
- a column with no non-null value in version N is left out, because 0.15.0
  treats a column with no values as `not_assessed` and a type declared from
  nothing would be a guess;
- a type outside the rule's names (`string`, `identifier`, `integer`, `float`,
  `date`, `boolean`, `nested`) is left out. Both lists are recorded in
  `results/versions.csv` (`types_declared`, `types_not_declared`).

A column that exists only in version N+1 gets no declared type: the schema
check (`forbid_added_columns`) covers it. A declared `string` also accepts an
inferred `identifier`, so a move between those two is not a failure. The
`column_type_changed` diagnostic is still recorded in `type_changes`, so the
column shows both the failed check and the diagnostic, and a pair can show the
diagnostic without a failure (a `string` to `identifier` change; no pair of
this run did). No baseline of this run had a column left out of the declared
types.

The type that decides is the one dataprof infers over the whole file, so a
change in the values can move it without a change a reader would call a type
change: in the Queensland bushfire file a column of compact timestamps is
`integer` until one row carries fractional seconds, then `float`
(`results/findings.md`, finding 4). `confirm.py` classifies the values of each
failing column with a query on both versions (see `src/README.md`).

## Not in the policy

Quality score floors and drops are left out: the study asks what changed in
the data, and a score mixes in dimensions (timeliness among them) that move
with the clock.
