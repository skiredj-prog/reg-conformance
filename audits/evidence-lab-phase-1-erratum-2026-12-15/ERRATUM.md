# Evidence Lab phase 1: erratum of 15 December 2026

Written by Claude (AI assistant, author of the code of pull request #92) after
the cubic review of that pull request on `3e9f561ec4b2abc94d6301d52e167e2ac4abade3`
(15 December 2026, 14:01 UTC: 50 remarks, 5 at level P1). Not an independent
review, and not a decision of the project owner.

The files below are sealed: they sit under a `SHA256SUMS`, and their digests
are cited elsewhere (claims, measures, the decisions of the review). They are
not rewritten. This erratum says what in them is wrong or incomplete, so that
nobody reads them for more than they hold. The remark numbers are the order of
the cubic review.

Status of each entry: **[V]** checked by running it, **[L]** checked by reading
the code at `3e9f561`, **[T]** the remark as cubic wrote it, read and judged
plausible, not reproduced.

## 1. The claim checker at `3e9f561` and the measures that relied on it

The four P1 defects of `tools/check_claims.py` and `tools/evidence_status.py`
fixed in the same commit as this erratum were present in every measure that ran
the checker or the classifier before it: a self-declared `REPRODUCED` could
establish a statement, a path outside the repository could stand as evidence, a
bundle could record a failed experiment, and a probe or check set given in part
was a completed experiment [V]. The measures in `audits/evidence-lab-phase-1/`
and `audits/evidence-lab-phase-1-addendum-1/` that say "the claim matches its
evidence" or "experiment COMPLETED" say it under those rules. Nothing shows
that EBC-0001 is wrong: it passes the corrected checker. What those measures do
not show is that the checker would have refused worse.

## 2. `audits/evidence-lab-phase-1-addendum-1/`

- `ADDENDUM-1.md`, line 29, "No code that produces a result differs from
  `main`" (cubic P1, `tools/measure_final.sh` line 24) [V]. The list of paths
  that follows is exact, and `git diff` is empty on it. The heading is wider
  than its proof: `tools/` and `.github/workflows/` differ from `main` (11
  files, +1 839 −37 between `ccfd817` and `3e9f561`) and they produce
  `experiment.json`, `verdict.json` and the colour of the gates. Read it as
  "no file of the harness, the kernel, the vectors or the specifications
  differs from `main`". Section 3 of the same measure compares the two bundle
  tools' `verdict.json` separately (identical).
- `measures/C-bundles.txt`, lines 4 and 5: trailing spaces, so `git diff
  --check` reports them (n° 8) [T].
- `measures/C-tests-and-coherence.txt`, line 16: the recorded `actionlint`
  command leaves out the `-shellcheck` option the measure used (n° 10) [T].
- `tools/limit_swap.sh` (n° 25, 26), `tools/sim_gates.py` (n° 27, 28),
  `tools/measure_final.sh` (n° 35, 36), `tools/mutate_gates.py` (n° 40),
  `tools/merge_pr91_sandbox.sh` (n° 43, 44): measurement scripts that can
  report success after a step fails, model unknown actions as successful, share
  one checkout between jobs, hard-code the harness exit code 2, or mishandle a
  clean merge [T]. Their outputs were read by hand when they were written; they
  are not instruments for a later measure without these fixes.

## 3. `audits/evidence-lab-phase-1/`

- `IMPACT.md`, line 57, "On merge…": the site is no longer published by a merge
  (GitHub Pages serves the branch `published-site` since 10 December 2026) and
  the two issue forms were removed from the pull request on 12 December 2026;
  both stay under the owner's publication hold (n° 12) [V].
- `tools/cmp_reports_full.py`: it skips the whole `evidence_binding`, stable
  provenance included (profile, RFC digests), and treats a missing field as
  equal to a `null` one (n° 15, 16) [T].
- `measures/tests-and-coherence.txt`, line 8: the "or" joins two causes that
  are both needed; `REG_TARGET_SOURCE` explains the three coherence failures,
  the laboratory dependency the six lifecycle failures (n° 19) [T].
- `measures/simulation.txt`, line 13: its last four lines continue the
  `normal` run with `fail_on: all`, not the `harness_crashes` scenario they
  follow (n° 20) [T].
- `tools/simulate_workflow.py`: a relative `SIM_DIR` breaks it, and a generic
  branch takes the headline fallback before its special case (n° 41, 42) [T].
- `measures/merge-pr91-sandbox.txt`, line 5, called impossible by cubic
  (n° 11): **refuted** [V]. Merged again on 15 December 2026 in a throwaway
  clone, `18c5679` into `c9f50c3` leaves only `CHANGELOG.md` in conflict, as
  recorded.

## 4. `evidence-lab/cases/EBC-0001/`

- `PREDICTIONS-GELEES-C1.md`, line 17: the instrument check behind it was
  `87 passed, 2 skipped` (two tests need `tenir-governance` installed), not a
  check where every test ran (n° 13) [T].
- `PREDICTIONS-GELEES-C1.md`, line 19, P9: no revoked principal is submitted by
  the probe. What P9 says of revocations is read from the code, not exercised;
  the prediction holds for the 18 entries tried (n° 14) [T].
- `run-e44c7d5-py313/probe-credentials.json`, line 126: the `10,000 characters`
  row records a 39-character prefix without saying that it is cut, nor the
  length or digest of the full input (n° 9) [T].
- `probe_credentials.py`: it imports the working tree but records only `HEAD`
  and its tree, so a dirty checkout would be attributed to the revision; a new
  output directory is not created before writing (n° 32, 33) [T].
- `compare_runs.py`: a duplicate result id overwrites the first, and a third
  path or a missing one is not refused (n° 23, 24) [T].

None of these changes a result the claim states: the claim's results are read
from its bundle by the corrected checker, and they pass.

## 5. Not in this erratum

- n° 7 (the evidence workflow installs unpinned dependencies): true [L], but
  every workflow of the repository does the same. It is a policy of the
  repository, left to the owner.
- n° 22 (a test without `@needs_history`): **refuted** [L], the decorator is
  on line 74 of `tests/test_evidence_claims.py`.
