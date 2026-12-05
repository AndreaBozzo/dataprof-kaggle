# policies

`version-change.json` is the one policy applied to every dataset. Its keys are
the keyword arguments of `ProfileReport.check()` (the same names
`python -m dataprof.check --policy` reads); the harness passes the profile of
version N as the baseline and checks version N+1.

| Key | Value | Why |
| --- | --- | --- |
| `max_row_count_drop` | `0` (percent) | The studied feeds append. A new version with fewer rows than the last is a change worth a look, however small, so no loss is allowed. The exact counts are in `results/versions.csv`, so a looser threshold can be applied afterwards. |
| `max_row_count_growth` | `10` (percent) | Growth is the normal case, so only a jump of more than 10 percent in one version fails: a file published twice, or a join that fanned out. A first release followed by a bulk load would trip it. |
| `max_null_count_increase` | `{"*": 0}` | No column both versions profile may gain a null. Decided on exact counts, so one new null fails it. It is the strictest form: an appended row with an empty field fails it too, so it flags nearly every pair of an appending feed. The confirmation step (`src/confirm.py`) records the counts, so the pairs where nulls rose faster than rows can be told apart afterwards. |
| `max_duplicate_rows` | `0`, raised per pair | dataprof's rule is absolute, not a change from the baseline. Alone, `0` would fail every version of a file that already holds duplicate rows. The harness therefore replaces it with the duplicate-row count of the baseline profile, so the check fails only when version N+1 has more duplicates than version N. |
| `forbid_removed_columns` | `true` | A column of version N that version N+1 no longer has. |
| `forbid_added_columns` | `true` | A column version N did not have. Together with the previous key this is the schema check. |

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
last month is judged as of last month. `python -m dataprof.check` has no
option for it and uses the day it runs; the harness calls the same
`ProfileReport.check()` the command wraps. The command gives the same verdicts
when run on a version published today (checked on one pair of the Boston crime
dataset: same failed checks).

## Column types

dataprof 0.14.1 has no rule that fails on a type change. The change appears as
a `column_type_changed` diagnostic in the check result (a warning that does not
move the verdict), and the harness records it in `results/versions.csv`
(`type_changes`, as `column:old>new`). Version 0.15 adds `column_types`, a
declared type per column with no `*` form; the rerun on 0.15.0 can build it
from the baseline profile of each pair.

## Not in the policy

Quality score floors and drops are left out: the study asks what changed in
the data, and a score mixes in dimensions (timeliness among them) that move
with the clock.
