---
name: settings-changes-review
description: Review new and changed ClickHouse session settings in an Altinity build against the previous release - "the settings suite failed, check these settings", "analyse the /settings/default values failures in this report", "settings review for the release". Takes a ci_run_report.html URL (or a branch/PR + sha), finds the exact binary and the baseline release by itself, answers the three questions for every setting (source PR, risk on upgrade, recorded in history / restored by compatibility), and writes the standard report. Works for development builds and for final releases.
---

# Skill: Settings changes review

## Purpose

The `/settings/default values` suite fails whenever a setting is new or its default
changes. Each failure needs three answers:

1. **Source:** which PR added or changed it. Upstream (`ClickHouse#`) or Altinity (`Altinity#`).
2. **Risk:** can it hurt users who upgrade? If yes, is the motivation clear and documented?
   Not documented → **defect**. Documented → **Attention** in the report.
3. **History:** is it recorded in `SettingsChangesHistory`, so that
   `SET compatibility = '<previous version>'` restores the old value? No → **defect**.

The skill produces a report in a fixed format (see *Report format*), plus the snapshot
lines that make the suite pass again.

Only session settings (`system.settings`). MergeTree settings are out of scope.

## Input

Usually just the report URL:

> olha esse report https://s3.amazonaws.com/altinity-build-artifacts/REFs/antalya-26.8/9be3ad6.../45297178056/ci_run_report.html#regression-fails, analisa os settings que falharam

Also accepted: `--ref <branch> <sha>` or `--pr <number> <sha>` (no report: no list of failed
settings, so use release mode).

## Modes

| Mode | When | Report table |
|---|---|---|
| **dev** (default with a report URL) | During development of a version | Only the settings that failed in the run, plus anything that is a defect |
| **release** (user asks for the release review, or gives the final version) | Before publishing a release | Every setting that differs from the baseline |

The analysis is the same in both modes: full diff against the baseline and the compat check
on every setting. A defect is always reported, even in a setting the snapshot already covers.

## Baseline

The last release a user of that line would have installed. `scripts/baseline.py` applies it:

- The line (`major.minor`) already has a release older than the build → newest release of
  the **same line**. Example: a new 26.6.x build → `26.6.8.20004.altinityantalya`.
- No release of that line yet → newest release of the **previous line**. Example: 26.8
  before its first release → `26.6.8.20004.altinityantalya`.
- Same family only (`altinityantalya`, `altinitystable`). Releases come from Docker Hub
  `altinity/clickhouse-server`; release tags never move.
- `compatibility` is always the full baseline version (`'26.6.8.20004.altinityantalya'`).
  This catches in-place edits inside one line: a default changed in an existing history
  bucket (for example `26.8`) that `compatibility = '26.8.39...'` cannot revert.

Tell the user the baseline before going on. If they want another one, use it.

## Procedure

`S=.claude/skills/settings-changes-review/scripts` (from the repository root). Use a work directory in the
scratchpad (`W`). The local ClickHouse clone is `~/workspace/ClickHouse` (remote `origin` =
Altinity/ClickHouse). Docker must be running.

### Step 1 - What to review

```bash
python3 $S/resolve.py "<report URL>" > $W/resolve.json
```

Gives branch or PR, sha, run id, version (from the package name in S3), and `failed`: the
settings that failed `/settings/default values` in the report. If `failed` is empty while the
report shows the suite failing, open the report and read the names by hand.

### Step 2 - Baseline

```bash
python3 $S/baseline.py <version> > $W/baseline.json
```

### Step 3 - The exact binary

```bash
BIN=$($S/get_binary.sh <s3_prefix> <version> <sha>)
```

Downloads `build_{arm,amd}_release/clickhouse-common-static-<version>-<arch>.tgz` for that sha
(~220 MB, cached in `~/.cache/settings-review/<sha>`) and checks `GIT_HASH` == sha.

Do **not** use the image tag the report shows (`altinityinfra/clickhouse-server:0-<version>`):
it is overwritten on every merge and usually points at a newer commit.

### Step 4 - Dump and diff

```bash
$S/dump.sh "$BIN" <baseline image> <baseline version> $W
python3 $S/analyze.py $W <baseline version> <failed settings...>
```

`analyze.py` writes `$W/rows.json` and prints what needs attention. Per setting: `kind`
(new/changed/removed), `behav` (compat gives a value different from the new default, so the
history says behavior changes), `entries` (history entries newer than the baseline) and `q3`:

- `ok` - recorded and restored, or new with no behavior change.
- `DEFECT:...` - a changed default that compat doesn't restore, or isn't recorded. Confirm by
  reading the source at the sha before reporting.
- `check:compat gives X, baseline default is Y; history records previous X` - the value's
  meaning may have changed. Example: `max_insert_threads` was `0` (single thread) on 26.6;
  now `0` = auto and `1` = single thread, so compat gives `1`. Fine when the old value
  behaves like the compat value; a defect otherwise.
- `check:new setting, compat keeps the default` - no history entry is needed **only if** the
  default keeps the old behavior. Read what the setting does. A new setting whose default
  changes behavior with no history entry is a defect (question 3). Most are fine: features
  off by default, limits set to what the old code did.
- `check:removed setting` - confirm it went through `MAKE_OBSOLETE` (users who `SET` it must
  not get an error).
- `ok:obsolete` - obsolete settings ignore compat; class `obsolete`.

The 4 `auto(N)` thread settings (`max_threads`, `max_alter_threads`, `max_final_threads`,
`max_parsing_threads`) are dropped: their default depends on the machine. Never mention them.
`max_insert_threads` is not in that group.

If a failed setting doesn't appear in the diff, the snapshot is older than the baseline:
say so; it is not a change in this build.

### Step 5 - Source PR (question 1)

```bash
python3 $S/attribute.py $W ~/workspace/ClickHouse <sha> [--only-failed]
```

`--only-failed` in dev mode. New setting → the PR that declared it in `Settings.cpp`;
changed default → the PR that wrote the history entry. Robot backports (`Backport #N to
26.8`) resolve to the original PR `#N`; Altinity backports keep the Altinity PR and the
upstream origin.

Rows marked `<-- check` need a look: candidates disagree, the commit is a sync/move/merge,
or it only fixed `SettingsChangesHistory`. Resolve with `git show <commit>`, the PR page
(`gh pr view <n> -R ClickHouse/ClickHouse`) or `gh search prs <setting> -R ClickHouse/ClickHouse`.
Pick the PR that introduced the setting or the default change, and put it in
`review.json` → `pr_override`.

### Step 6 - Classify (question 2)

For each shown row with `behav = true`, read the history `reason` and the PR description,
then pick one:

- **attention** - users can notice: different results, output format, errors, resource use,
  billing, security behavior. Examples from 26.8: `json_extract_use_cast_string_to_date_time_mode`
  (dates silently parse differently with a non-default `date_time_input_format`),
  `ai_function_max_retries` (more billed requests), `s3_allow_server_credentials_in_user_queries`
  (queries that used server credentials fail), `max_insert_threads` (memory, parts per insert).
- **optimization** - turns on a new optimization; results shouldn't change.
- **no** - default keeps the old behavior.
- **obsolete** - set automatically.

Then the defect test for question 2: an **attention** change whose motivation isn't clear or
documented (no reason in the history entry, nothing in the PR saying why it's on by default)
is a defect. When in doubt, don't decide alone: show it to the user (example: the 26.8
`delta_lake_clustering_predicate_fallback`, on by default with no stated rationale).

Write `$W/review.json` (fields in `scripts/render.py`'s docstring): mode, labels
(`antalya-26.8` vs `antalya-26.6`), build, sha, ref, run_id, report_url, date, `class`,
`defects` (one short sentence each: which criterion fails and why), `pr_override`.

### Step 7 - Report

```bash
python3 $S/render.py $W ~/ci-investigations/settings-review-<target_label>-<sha7 or version>.md
```

It refuses to run while a shown behavior change has no class, or while `analyze.py` marked a
`DEFECT` that `review.json` doesn't list. Also writes `$W/snapshot_lines.txt`.

Reply in chat with the verdict first (`5 settings, 0 defects; 3 Attention: ...`), the report
path, and the snapshot lines. Defect prose follows the `technical-writing` skill: short,
concrete, one example.

### Step 8 - Publish (only with approval)

- **Release mode:** the report goes to an issue in **Altinity/ClickHouse**, title
  `Settings changes review: <target> vs <baseline>`, body = the report. Show the draft and
  wait for an explicit approval before `gh issue create`. Never post without it.
- **Dev mode:** no issue by default. If there is a defect, offer an issue (same approval rule).
- **Snapshot:** the lines go to
  `settings/tests/snapshots/default_values.py.default values>=<line>_antalya.snapshot`
  (keep alphabetical order). Edit only if the user asks; never commit or push without approval.

## Report format

Fixed; the team uses it as the template (example: clickhouse-regression#185).

1. Title `# Settings changes review: <target> vs <baseline>`, header table (Build, Compared with,
   Detected by, Reviewed by).
2. One table: `Setting | Change | PR | Risk on upgrade | History / compatibility`, ordered
   Attention → Optimization → No → obsolete. No "Source" column: the PR link says upstream or
   Altinity.
3. Verdict line, then *Defects* ("None." plus the criteria when empty).
4. *Legend* (the three questions and the Risk values), *How this was checked*.

No per-setting write-ups for Attention rows and no Notes section: the change is documented
in the PR and in the history. Prose appears only for defects.
