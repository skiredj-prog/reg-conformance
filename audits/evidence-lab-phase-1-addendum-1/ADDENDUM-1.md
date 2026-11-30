# Evidence Lab phase 1, addendum 1: after the review of pull request #92 and the merge of #93

Measured on 30 November 2026 between 01:02 and 01:09 UTC, by Claude (an AI
assistant) working for the project owner. This is the author's side measuring
its own change: it is not an independent review.

- **Measured commit**: `d1e83cf94dcc26470eadef5b7678a3f8fef97104` (tree
  `5fbdf0ca4f4579fd83fe25a6fa3ea8f0c19c20da`), the last code commit of the
  phase 1 branch: the answer to points 1 to 3 of the project owner's review
  (29 November, 21:43Z), on a merge of `main` at
  `ccfd8172bd2458618e27ef7ac47fef808b9725b1` (#93). It is compared with `main`
  at `ccfd817` and with the head of the branch before that answer,
  `16f45a67cf163349aec7847087e4f8cd0aa2d3df`. Each revision was checked out in
  a clean detached worktree; the one of `d1e83cf` was still clean after the
  runs (`measures/C-HEAD-d1e83cf.txt`).
- **The commit that adds this directory** changes nothing else but one line of
  `CHANGELOG.md`, which names it: `git diff --stat d1e83cf <that commit>`.
- **`audits/evidence-lab-phase-1/` is unchanged** [V, `C-diffstat.txt`]:
  `IMPACT.md` and its files describe `c9f50c3` as measured then; this file
  describes `d1e83cf`.
- **Environment**: Python 3.12.3, Linux x86_64, in a Claude Code cloud
  container. Windows is simulated on Linux (a pipe in the cp1252 code page,
  `core.autocrlf=true`): nothing in this directory ran on Windows.
- Notation: [V] measured, with the file in `measures/` that shows it; [D]
  deduced, not measured.

## 1. What does not change

1. **No code that produces a result differs from `main`** [V, `C-diffstat.txt`]. `git diff --stat ccfd817 d1e83cf` is empty on `harness/`, `runner.py`, `kernel/`, `vectors/`, `reg_common.py`, `shim.py`, `reg-standards-baseline/`, `revisions/`, `VECTORS.md`, `spec.md`, `conformance-target.json`, `catalog/`, `profiles/`, `specs/`, `capabilities/`, `crosswalk/`, `lifecycle/`, `docs/properties/` and `tests/test_outcomes.py`.
2. **The sealed case and the frozen measure are unchanged** [V, `C-diffstat.txt`]. `git diff --stat 16f45a6 d1e83cf -- evidence-lab/cases audits/evidence-lab-phase-1` is empty.
3. **The reference kernel gives the same results as on `main`** [V]. With `--probes --checks`, the same 83 results at `ccfd817` and at `d1e83cf`, in status and in details, the same vector summary and the same exit code, 2; C1 passes and PX-CT-R3-001 fails at both (`C-cmp-A1-checks.txt`). Field by field, the two reports differ only in `evidence_binding`, `ran_at` and `source_revision`, the fields that name the run (`C-cmp-A1-full.txt`).
4. **`verdict.json` is byte for byte the same** [V, `C-bundles.txt`]. On the same report, the bundle tool of `main`, called as the workflow of `main` calls it, and that of `d1e83cf`, called as its own workflow does, write identical `verdict.json` files.
5. **The register still matches its evidence** [V]. `tools/check_claims.py`: 1 of 1 (`C-check-claims.txt`). `tools/replay_claim.py` at `e44c7d5`: REPRODUCED, 3 of 3 stated results (`C-replay.txt`); a mechanical replay on the author's side, not an independent one.
6. **TENIR-Gov verdicts** [D]. No TENIR-Gov file, port or pin changes, and the code that produces a result is that of `main` (point 1). Not re-run here.
7. **Coherence and tests** [V, `C-tests-and-coherence.txt`]. `tools/check_coherence.py` prints the same line on `main` and at `d1e83cf` (3 FAIL, all in its baseline, and 1 CANNOT_EVALUATE without `REG_TARGET_SOURCE`; new: none). The full test suite fails on the same 9 tests on `main` and at `d1e83cf`, for want of the environment that `README.md` describes; 265 tests pass at `d1e83cf`, 218 on `main`. `actionlint`, with ShellCheck, finds nothing in `conformance-run.yml`.

## 2. What changes: two decisions on the same run

Point 3 of the review asks for « une protection explicite contre les
régressions normatives, distincte du verdict expérimental ». At `d1e83cf`,
`REG Conformance - Run` takes two decisions on the same run:

- the **research gate**, last step of job `run`, follows `fail_on` (by
  default `experiment`: red only when the experiment is not COMPLETED);
- the **conformance gate**, job `conformance-gate`, check
  `conformance gate (reference)`, whatever `fail_on` says, has three steps
  that decide: no REG vector FAIL or INCONCLUSIVE in the bundle (the rule
  before phase 1); the reference kernel's known results, that is the tests
  named by `BASELINE`, which the instrument check leaves out; the wiring of
  both gates (`tests/test_ci_gates.py`).

### The same changes, before and after [V]

`tools/sim_gates.py` runs both jobs of `conformance-run.yml` locally, as a
runner would: each `run:` step under bash with the flags GitHub uses, with
the step's environment and the outputs of earlier steps. The `uses:` steps
are modelled (checkout, Python setup, upload and download of the bundle),
and the dependencies were installed beforehand. Each scenario is a copy of
the revision with one change, committed (`tools/measure_final.sh`,
`tools/mutations/`), run with that revision's own workflow and code
(`C-simulation*.txt`, tables by `tools/gate_table_both.py` in
`C-gate-table.md`, `C-gate-table-main.md`, `C-gate-table-16f45a6.md`).

| Change | `main` `ccfd817` (one job) | `16f45a6` (one job) | `d1e83cf`: job `run` (research gate) | `d1e83cf`: `conformance gate (reference)` |
|---|---|---|---|---|
| None | green; bundle without `experiment.json` | green; COMPLETED / FAIL_OBSERVED | green; COMPLETED / FAIL_OBSERVED | green |
| A REG vector regression: receipts no longer verify (CT-R4-007 FAIL) | red: the instrument check fails; nothing run, nothing published | red: the instrument check fails; bundle published, FAILED / NO_RESULT | green: COMPLETED / FAIL_OBSERVED, published | **red**: vector rule, known results |
| A kernel fix: a blank token is refused (PX-CT-R3-001 PASS) | red, as above | red, as above | green: COMPLETED / NO_FAIL_OBSERVED, published | **red**: known results |
| A vector that passed becomes a gap (CT-R2-002) | red, as above | red, as above | green: COMPLETED / FAIL_OBSERVED, published | **red**: known results |
| An outcome reading regresses: a consumed grant is committed again (CT-R4-003) | red, as above | not measured: no outcome reading at `16f45a6` | green: COMPLETED / FAIL_OBSERVED, published | **red**: known results |

Before, a change in the reference kernel's results stopped the run at its
instrument check: no result of it was published (`main`), or none was
concluded (`16f45a6`). At `d1e83cf`, the result is published as a result,
and the same change turns the conformance gate red. A scientific result and
the admission of a change are two decisions, taken by two jobs.

The other scenarios, at `d1e83cf` (`C-gate-table.md`, `C-limit-swap.txt`):

| Scenario | Job `run` | `conformance gate (reference)` | Steps of the gate that fail |
|---|---|---|---|
| As committed, `fail_on: vectors` | green | green | none |
| As committed, `fail_on: all` | red, on PX-CT-R3-001 | green | none |
| A change to the gates' wiring (`paths-ignore` on `pull_request`) | green | red | wiring |
| The instrument fails its own check (an unknown pytest option, a change to the workflow) | red; bundle published, FAILED / NO_RESULT | red | vector rule (no result); wiring (the instrument command changed) |
| The harness crashes (a port that does not exist, a change to the workflow) | red; bundle published, FAILED / NO_RESULT | red | vector rule (no report) only: the wiring check does not read the run step's command |
| The run job's checkout fails: no bundle | red | red | vector rule (no bundle) |
| Two vectors outside the eight rows with an outcome reading swap a PASS and a gap (CT-R2-002 becomes a gap, CT-R0-001 a PASS) | green | **green** | none: a limit, below |

### Limits of the conformance gate

- [D] It blocks a merge only once the repository owner makes `conformance gate (reference)` a required check of `main`, with branches required to be up to date before merging; no file carries that setting. A merge queue would also need the `merge_group` trigger.
- [D] It judges a pull request on its head commit, with the pull request's own vectors, kernel, tools and tests. A change that alters the reference kernel's known results and updates the tests of `BASELINE` with them turns it green: the gate makes such a change visible in the diff of those tests; it does not forbid it.
- [V, `C-limit-swap.txt`] Outside the eight rows with an outcome reading, it checks no vector by id, and its tally counts only the index rows observed PASS and FAIL. Two vectors that swap a PASS and a gap go through: job `run` and the conformance gate are green. On the same copies, `tools/check_coherence.py` reports two new findings for the swap, COH-V11 and COH-V12, against none without it (these copies have no release tag, so COH-P09 cannot be evaluated in either of them, unlike in a clone). The workflow `coherence` protects a merge only if its job `check` is a required check too.
- [V, `C-gate-table.md`] The wiring check reads the triggers, the instrument check and the steps that decide, not the run step's command: the scenario that changes the port leaves the wiring check green, and the vector rule turns the gate red only because the run leaves no report.
- [D] It judges no effect probe, neither the evidence level nor its label, nor the conformance status the bundle declares. A green conformance gate is not a conformance level.
- [D] `tests/test_ci_gates.py` guards against a mistake, not against a change that rewrites the workflow and that test together, nor against a pytest that its environment changes.
- [D] A `workflow_call` runs the definition of its `uses:` reference on the code of `harness_ref`: both must name the same commit.

### The wiring test on mutations of the workflow [V, `C-guard-mutations.txt`]

`tools/mutate_gates.py` makes 35 mutations of `conformance-run.yml` (a
trigger removed or filtered, a step that decides skipped, allowed to fail or
made to swallow its exit code, the baseline or the instrument command
changed, the research gate's command or `fail_on` changed, another shell,
`PYTEST_ADDOPTS` added, and others) and 4 equivalent rewritings.
`tests/test_ci_gates.py` fails on each of the 35 and passes on each of the 4;
unexpected outcomes: 0.

## 3. Windows, simulated on Linux [V]

| Case | Tools of `16f45a6` | Tools of `d1e83cf` |
|---|---|---|
| A pipe in the cp1252 code page, `PYTHONUTF8` unset (`C-windows-cp1252.txt`) | replay REFUSED (REPORT_MISSING): the claim's harness stops | REPRODUCED, 3 of 3 |
| A fresh clone with `core.autocrlf=true` (`C-windows-crlf.txt`) | 81 files of `evidence-lab/` and `audits/` written with CRLF; `check_claims.py`: 0 of 1 | none written with CRLF; 1 of 1 |
| The replay's worktree under `core.autocrlf=true` (`C-windows-replay-autocrlf.txt`) | REPRODUCED, but the report binds `rfc-3.md` `56f1ee184174` and a harness source `b4c1f9ce6f9c`, where the committed bundle binds `959035a287c4` and `a7a3354b633b` | REPRODUCED, with the committed digests |

An older clone (`C-windows-old-clone.txt`), made at `16f45a6` with
`core.autocrlf=true` and checked out at `d1e83cf` two seconds later: 79 files
still written with CRLF, `git status` shows a clean tree, and
`check_claims.py` gives 0 of 1. After `git rm -r -q --cached .` then
`git reset -q --hard`: no file with CRLF, 1 of 1.

The rehearsal on Windows itself, from a fresh clone at the final SHA, is
point 4 of the review; it is not in this directory.

## 4. Merging with other open work [V, `C-merge-pr91-sandbox.txt`]

- `ccfd817` is an ancestor of `d1e83cf`: merging this branch into `main` at `ccfd817` is a fast-forward.
- Draft pull request #91 (head `18c5679`), merged in a sandbox clone whose push URL is `/dev/null`, conflicts with `main` at `ccfd817` on four files: `CHANGELOG.md` (1 hunk), `VECTORS.md` (1 hunk, the vector table, to which #93 added the `property` column), `harness/__main__.py` (1 hunk) and `tests/test_harness.py` (6 hunks). With `d1e83cf`, it conflicts on the same four files, with the same number of hunks: merging this branch adds no conflicting file to #91 beyond those that #93 gave it.

## Files

| Path | What |
|---|---|
| `measures/C-HEAD-d1e83cf.txt` | Revision, tree, parent and clean state of the measured checkout |
| `measures/C-diffstat.txt` | Section 1, points 1 and 2 |
| `measures/C-A1-*-checks.json`, `.log`, `C-exit-codes.txt` | Reports, logs and exit codes, `--probes --checks`, at `ccfd817` and `d1e83cf` |
| `measures/C-cmp-A1-*.txt` | Comparisons, by `audits/evidence-lab-phase-1/tools/compare_runs.py` (result by result) and `cmp_reports_full.py` (field by field) |
| `measures/C-bundles.txt` | The bundle tool of each revision on the same report |
| `measures/C-check-claims.txt`, `C-replay.txt` | The register and a replay |
| `measures/C-simulation.txt`, `C-simulation-main.txt`, `C-simulation-before.txt`, `C-gate-table*.md` | Section 2: the simulated jobs, step by step, and their tables |
| `measures/C-limit-swap.txt` | Section 2: the swap of a PASS and a gap, and the coherence check on it |
| `measures/C-guard-mutations.txt` | Section 2: the wiring test on mutations of the workflow |
| `measures/C-windows-*.txt` | Section 3 |
| `measures/C-merge-pr91-sandbox.txt` | Section 4 |
| `measures/C-tests-and-coherence.txt` | Section 1, point 7 |
| `tools/measure_final.sh` | Writes every file of `measures/` but the two below; it calls the tools listed after it |
| `tools/limit_swap.sh`, `tools/merge_pr91_sandbox.sh` | Write `C-limit-swap.txt` and `C-merge-pr91-sandbox.txt` |
| `tools/sim_gates.py`, `tools/gate_table_both.py` | The simulation of both jobs, and its tables |
| `tools/mutate_gates.py`, `tools/mutations/*.patch` | The mutations of the workflow, and the changes of the scenarios |
| `SHA256SUMS` | Digest of every other file of this directory |

The scripts name the paths of the container they ran in; to run them
elsewhere, change the paths set at their top.
