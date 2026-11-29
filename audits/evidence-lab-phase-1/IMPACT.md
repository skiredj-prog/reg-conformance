# Evidence Lab phase 1: impact on existing verdicts

Measured on 29 November 2026 from 20:30 UTC, by Claude (an AI assistant)
working for the project owner. This is the author's side measuring its own
change: it is not an independent review.

- **Measured commit**: `c9f50c30769410d7a51b0771133cbe78bab2053e` (tree
  `7893eb3b48d97136c1b1f3d052bf30e166bbe0ae`), the first commit of the
  phase 1 branch, on `main` at `e44c7d5c46d216207400843ab4e063e1d4a587f6`
  (tag `v0.7.1`). Both were checked out in clean detached worktrees, still
  clean after the runs (`measures/HEAD-*.txt`).
- **The commit that adds this directory changes nothing else**: `git diff --stat c9f50c3 <that commit>` lists only `audits/evidence-lab-phase-1/`.
- **Environment**: Python 3.12.3, Linux x86_64, in a Claude Code cloud container.
- Notation: [V] measured, with the file in `measures/` that shows it; [D] deduced, not measured.

## 1. What does not change

1. **No code that produces a result changes** [V]. `git diff --stat e44c7d5 c9f50c3` is empty on `harness/`, `runner.py`, `kernel/`, `vectors/`, `reg_common.py`, `shim.py`, `reg-standards-baseline/`, `revisions/`, `VECTORS.md`, `spec.md`, `conformance-target.json`, `catalog/`, `profiles/`, `specs/`, `capabilities/`, `crosswalk/` and `lifecycle/`.
2. **The reference kernel gives the same results** [V]. With `--probes --checks`, the same 82 results at `e44c7d5` and at `c9f50c3`, in status and in details, the same vector summary and the same exit code, 2 (`cmp-A1-checks.txt`). With `--probes` alone, the command of the workflow at `e44c7d5`, the same 65 (`cmp-A2-probes.txt`). Field by field, the reports differ only in the three fields that name the run itself: `evidence_binding`, `ran_at` and `source_revision` (`cmp-A1-full.txt`, `cmp-A2-full.txt`). The run at `c9f50c3` also gives the results of the bundle EBC-0001 rests on (`cmp-A1-vs-EBC-0001.txt`).
3. **`verdict.json` is byte for byte the same** [V]. On the same report, the bundle tool of `e44c7d5` and that of `c9f50c3` write identical `verdict.json` files, with the old call and with the new one, for both runs above (`B-summary.txt`).
4. **TENIR-Gov verdicts** [D]. No TENIR-Gov file, port or pin changes, and the harness and the runner are unchanged (point 1), so a TENIR-Gov run gives the same report as before. Not re-run here.
5. **Published runs.** Run 44797748660 (`v0.7.0`), its bundle and its line in `RESULTS.md`, with its quote, are unchanged. C1 keeps its status.
6. **Coherence and tests** [V]. `tools/check_coherence.py` gives the same findings at `e44c7d5` and on the branch (3 FAIL in the baseline and 1 CANNOT_EVALUATE without `REG_TARGET_SOURCE`; new: none). The full test suite fails on the same 9 tests at `e44c7d5` and at `c9f50c3`, all for want of the environment `README.md` describes (`REG_TARGET_SOURCE`, the laboratory package); the 39 new tests pass (`tests-and-coherence.txt`).

## 2. What changes

### When the job of `REG Conformance - Run` turns red

Before: the rule of the workflow at `e44c7d5`. After: `tools/evidence_status.py` at `c9f50c3`, for each `fail_on` policy [V, `gate-table.md`, written by `tools/gate_table.py`]. The two synthetic cases set C1 to FAIL or INCONCLUSIVE in a copy of the `--probes` report: they are test doubles, not results.

| Case | Experiment / scientific result | Before | After, `fail_on: experiment` (default) | `vectors` | `all` |
|---|---|---|---|---|---|
| Reference kernel, `--probes --checks` (the new command) | COMPLETED / FAIL_OBSERVED | green, bundle uploaded | green, bundle uploaded | green | red |
| Reference kernel, `--probes` (the old command) | COMPLETED / NO_FAIL_OBSERVED | green, bundle uploaded | green, bundle uploaded | green | green |
| A REG vector FAIL (test double) | COMPLETED / FAIL_OBSERVED | red, bundle uploaded | **green**, bundle uploaded | red | red |
| A REG vector INCONCLUSIVE (test double) | COMPLETED / INCONCLUSIVE_OBSERVED | red, bundle uploaded | **green**, bundle uploaded | red | red |
| The harness crashes: no report, exit code 1 | FAILED / NO_RESULT | red, **nothing uploaded** | red, bundle uploaded | red | red |
| The instrument fails its own check | FAILED / NO_RESULT | red, **nothing uploaded** | red, bundle uploaded | red | red |

In every case after phase 1, the bundle is uploaded before the job status is
decided, and `experiment.json`, the summary and the name of the step say what
was observed. A FAIL observed by a test is annotated as a warning on the run.

**Behaviour change to decide on.** By default, a REG vector FAIL or
INCONCLUSIVE no longer turns the job red: it is a result of the experiment,
published with the bundle. `fail_on: vectors` gives back the previous colour
for those cases while keeping the rest of phase 1. Where this job is read as a
merge gate for changes to the harness, `vectors` is the policy that keeps its
old meaning.

### What else changes

- **The bundle**: seven files instead of five (`instrument.log` and `experiment.json` are added); no `verdict.json` when the experiment fails, because a failed experiment gives no scientific result.
- **Property checks in the run**: the 17 property checks are now in every run of the workflow. For the reference kernel, the reading by candidate family then has 1 family with a failing check (EGP-01), where the `v0.7.0` run, without the checks, had none. No existing verdict changes: the checks were not run before, as `RESULTS.md` said.
- **Triggers**: the workflow also runs on pull requests that change the harness, the bundle tools, its instrument tests or the workflow itself, on the commit under review.
- **`workflow_call`**: a caller must name a `harness_ref` that contains `tools/evidence_status.py` and `tests/test_evidence_status.py`. No caller was found in the repositories this work can read (code search of default branches, 29 November 2026).
- **On merge**: GitHub Pages publishes `evidence-lab/` with the rest of the repository, and the two issue forms become available to anyone who opens an issue.

## 3. The workflow's shell steps, run locally

`tools/simulate_workflow.py` runs the shell of each step of `conformance-run.yml` as written, with the runner's variables, on the checkout of `c9f50c3`; checkout, setup and upload actions are not simulated, and the dependencies were already installed [V, `simulation.txt`].

| Scenario | Instrument | Run | Bundle | Job |
|---|---|---|---|---|
| normal | 102 passed, 2 skipped | exit code 2 | COMPLETED, FAIL_OBSERVED (PX-CT-R3-001); 7 files; warning annotation | green |
| the instrument check fails (an unknown option given to pytest) | exit code 4 | skipped | FAILED, INSTRUMENT_FAILED; `instrument.log` kept | red |
| the harness crashes (a port that does not exist) | passed | exit code 1, AttributeError | FAILED, REPORT_MISSING; both logs kept | red |
| normal, `fail_on: all` | passed | exit code 2 | as normal | red, on PX-CT-R3-001 |

The workflow itself runs in CI on the pull request.

## 4. Merging with other open work

Draft pull request #91 (head `18c5679`) merged into `c9f50c3` in a sandbox
clone whose push URL is `/dev/null` [V, `merge-pr91-sandbox.txt`]: one
conflict, in `CHANGELOG.md`, where both add a section above `v0.7.1`, as #91
already does with `main`. `runner.py`, `VECTORS.md`, `vectors/` and
`tools/make_evidence_bundle.py` merge without conflict. Other unmerged work
that adds a CHANGELOG section, or edits the instrument line or the trigger
paths of `conformance-run.yml`, will meet the same textual conflicts.

## Files

| Path | What |
|---|---|
| `measures/A1-*-checks.json`, `.log` | Reports and logs, `--probes --checks`, at `e44c7d5` and `c9f50c3` |
| `measures/A2-*-probes.json`, `.log` | Reports and logs, `--probes`, at both revisions |
| `measures/HEAD-*.txt`, `exit-codes.txt` | Revision, tree and clean state of each checkout; exit codes |
| `measures/cmp-*.txt` | Comparisons, by `tools/compare_runs.py` (result by result) and `tools/cmp_reports_full.py` (field by field) |
| `measures/B-summary.txt` | The bundle tool of each revision on the same reports |
| `measures/gate-table.md` | The table of section 2 |
| `measures/simulation.txt` | The table of section 3 |
| `measures/merge-pr91-sandbox.txt` | Section 4 |
| `measures/tests-and-coherence.txt` | Test suite, coherence check and glossary guards at both revisions |
| `SHA256SUMS` | Digest of every file of this directory |
