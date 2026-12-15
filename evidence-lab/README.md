# REG Evidence Lab

Phase 1, draft. "REG Evidence Lab" is a working name.

The lab is a path from a hypothesis to a claim that anyone can replay and
contest. It is not a new application and it changes no normative text. It
puts together what the suite already has (the index of properties, the REG
vectors, the property checks, the neutral harness, the evidence bundle) and
adds three things: a form for claims bounded by their evidence, a checker for
that form, and a mechanical replay of a claim at the revision it names.

Its first entry, [EBC-0001](claims/EBC-0001.yaml), is a negative result. On
the reference kernel bundled with this suite, vector C1 passes and property
check PX-CT-R3-001 fails: a token of three spaces is admitted. That such a
token is a malformed credential is an auxiliary hypothesis, H-A, which no
normative text states: RFC-3 never uses the word, and within the port's
mapping the choice of the malformed token is the port's. Read with H-A, the
case refutes the hypothesis under test, that the kernel rejects a request
whose credential is malformed, and a pass of C1 is not, on its own,
sufficient evidence for the property of the family C1 belongs to. That is an
insufficiency of evidence, not a demonstrated violation of the property: the
check stops at an admission decision, the request it admits is never
committed, no effect is observed, and whether the request lacked valid
authority rests on H-A as well.

## The five steps

| Step | What it holds | Where |
|---|---|---|
| 01 Hypothesis | A row of the index (its property, its RFC, its status), the candidate family it belongs to, and predictions written and frozen before any run | [`VECTORS.md`](../VECTORS.md), [`harness/properties.yaml`](../harness/properties.yaml) (families EGP-01 to EGP-14), `cases/<id>/PREDICTIONS-*.md` |
| 02 Experiment | REG vectors, effect probes and property checks, run through the neutral harness after its instrument check | [`lab/index.html`](../lab/index.html) (REG Vector Lab), [`vectors/`](../vectors/), [`harness/scenarios.py`](../harness/scenarios.py), `python -m harness --port harness.ports.reference:ReferencePort --probes --checks` |
| 03 Evidence | The report, bound to a harness revision with a clean worktree, in a bundle with digests, with two verdicts kept apart | [`tools/make_evidence_bundle.py`](../tools/make_evidence_bundle.py), [`tools/evidence_status.py`](../tools/evidence_status.py), workflow `REG Conformance - Run` |
| 04 Publication | An evidence-bounded claim: each statement with a status, a basis, a scope, a refuter and a limit; every FAIL listed as a counterexample; what is not established, listed | [`schema/`](schema/evidence-bounded-claim-v1.schema.json), [`claims/`](claims/), [`tools/check_claims.py`](../tools/check_claims.py) |
| 05 Challenge | Mechanical replays at the claim's revision, reports of independent reproduction, challenges and the decisions on them | [`tools/replay_claim.py`](../tools/replay_claim.py), workflow `REG Evidence Lab - Claims`; the two issue forms come with the publication |

## Two verdicts of one run

The harness exit code cannot tell them apart. It follows the REG vectors
only: 1 on a vector FAIL, 3 on a vector INCONCLUSIVE, 2 on implementation
gaps or adapter-required results, 0 otherwise. A FAIL of a probe or a
property check leaves it unchanged, which is why the run of EBC-0001 exits 2,
and an uncaught exception also exits 1. `tools/evidence_status.py` judges a
run on its report and gives two verdicts.

- **The experiment**: `COMPLETED`; `UNQUALIFIED` when no instrument check or
  no harness exit code was recorded; `FAILED` when the instrument failed its
  own check, or the report is missing, unreadable, incomplete (it lacks a
  field that the classification or `verdict.json` reads, or gives one in
  another form than the harness writes), inconsistent with itself (its exit
  code, or its detailed vector results, against its own vector summary) or
  not this run's, or a set the command asked for is absent or empty. A failed
  experiment gives no scientific result.
- **The scientific result**: `FAIL_OBSERVED`, `INCONCLUSIVE_OBSERVED`,
  `NO_FAIL_OBSERVED` or `NO_RESULT`. Every FAIL is listed as a
  counterexample, with what it does not establish.

No status says that a property holds. `NO_FAIL_OBSERVED` says that no test
that ran failed.

The workflow `REG Conformance - Run` runs `--probes --checks`, builds the
bundle whatever the run gives, uploads it before any gate decides, and records
both verdicts in `experiment.json` (a `fail_on` other than `experiment`,
`vectors` or `all`, which a `workflow_call` can pass, builds none). Its
instrument check covers the harness, the port's mapping, the outcome readings
and the classifier, on test doubles. It asserts neither the reference
kernel's own results nor the wiring of the gates, so that a change in them is
published as a result instead of stopping the run. Then two gates take two
decisions on that one bundle, because publishing a result and admitting a
change are not the same decision:

- **The research gate** (last step of the job `run`). A FAIL observed by a
  test is a result of the experiment, not a failure of it: by default it
  turns red only when the experiment is not `COMPLETED` (`FAILED` or
  `UNQUALIFIED`). `fail_on: vectors` restores the rule of the workflow before
  phase 1, and `fail_on: all` extends it to the probes and the property
  checks.
- **The conformance gate** (job `conformance-gate`, check
  `conformance gate (reference)`), whatever `fail_on` says. Red when the
  experiment is not `COMPLETED` or left no bundle, on a REG vector FAIL or
  INCONCLUSIVE (the rule of the workflow before phase 1, kept for
  regressions and integrations), when the reference kernel's known results
  change, and when `tests/test_ci_gates.py` finds the wiring of the two gates
  changed (the triggers, the instrument check, and the commands, conditions
  and environment of the steps that decide). The known results are the tests
  that the workflow's `BASELINE` names:
  `test_reference_kernel_on_the_property_checks` in `tests/test_harness.py`
  (the property checks by id, and how many rows of the index are observed
  passing and failing), and two tests of `tests/test_outcomes.py` (the eight
  outcome readings pass, and the report and `verdict.json` record them). The
  wiring test guards against a mistake, not against a change that rewrites
  the workflow and the test together, nor against a pytest that its
  environment turns off (`PYTEST_ADDOPTS`). The gate runs on every pull
  request, so that it can be made a required check.

Neither gate changes what the bundle says. A green conformance gate is not a
conformance level: on the reference kernel, the run's conformance status is
`INCOMPLETE`. What the conformance gate does not do:

- It blocks a merge only once the repository owner makes
  `conformance gate (reference)` a required check of `main`, with branches
  kept up to date before merging (a merge queue would also need
  `merge_group:` among the triggers, or the required check never reports on
  the queued merge; there the gate would judge the merge with `main`). No
  change to the files can make that setting.
- It judges a pull request by its head commit, not by its merge with `main`,
  and with that commit's own vectors, kernel and tools: a pull request that
  changes a vector's expected result or the gate itself is judged by its own
  version. The workflow does not run by itself on `main` after a merge; *Run
  workflow* runs it there.
- Apart from the eight rows with an outcome reading (C1, C2, C3, C5,
  CT-R4-002, CT-R4-003, CT-R4-005, CT-R4-006), whose letter and reading it
  expects to pass, it checks no vector by id, and its tally counts only the
  rows of the index observed passing and failing: a vector that moves
  between `IMPLEMENTATION_GAP`, `ADAPTER_REQUIRED` and `NOT_APPLICABLE` keeps
  it, and so do two other vectors that swap a PASS and a gap. COH-V11, in the
  workflow `coherence`, compares each vector's result with the one
  `vectors/*.yaml` publishes; it protects a merge only if that workflow's job
  `check` is a required check too.
- It judges no effect probe, and neither the evidence level and label nor the
  conformance status the bundle states.
- It reads the newest bundle of its name in the workflow run: when a re-run
  of the job `run` leaves none, it judges an earlier attempt's, of the same
  commit.
- For a `workflow_call`, the calling job is red when either job is: on a REG
  vector FAIL or INCONCLUSIVE whatever `fail_on` says, as before phase 1. The
  call runs the definition of its `uses:` reference on the code at
  `harness_ref`: both should name the same commit, since the wiring test reads
  the workflow file of the code it runs on.

## The register

| Claim | Kind | Subject | Statements | Independent reproduction |
|---|---|---|---|---|
| [EBC-0001](claims/EBC-0001.yaml) | negative result | the reference kernel bundled with this suite, at `e44c7d5` (tag `v0.7.1`), evidence level 1, not a production implementation | 4 established (S3 under an auxiliary hypothesis, H-A), 1 refuted (S2: the hypothesis taken with H-A), 1 not established | not established |

The case's raw files, its frozen predictions and the comparison of each
prediction with what was observed are in [`cases/EBC-0001/`](cases/EBC-0001/).

`python tools/check_claims.py` checks every registered claim against the
files and git objects it cites; its docstring lists the ten rules. A claim
that passes matches its evidence. Passing does not make it true beyond that
evidence.

## Challenge

### Replay a claim

```bash
git clone https://github.com/skiredj-prog/reg-conformance    # a full clone, without --depth
cd reg-conformance
python3 -m venv ../venv && . ../venv/bin/activate               # Python 3.10 or later
python -m pip install -r requirements.txt pytest
python tools/check_claims.py
python tools/replay_claim.py evidence-lab/claims/EBC-0001.yaml --by "your name" --out ../replay-1
```

On Windows, in PowerShell, calling the venv's Python by its path (no
activation needed):

```powershell
git clone https://github.com/skiredj-prog/reg-conformance
cd reg-conformance
py -3 -m venv ..\venv                                             # Python 3.10 or later: py -0p lists them
..\venv\Scripts\python.exe -m pip install -r requirements.txt pytest
..\venv\Scripts\python.exe tools\check_claims.py
..\venv\Scripts\python.exe tools\replay_claim.py evidence-lab\claims\EBC-0001.yaml --by "your name" --out ..\replay-1
```

In a fresh clone, the repository's `.gitattributes` keeps the evidence byte
for byte whatever `core.autocrlf` says, and the replay runs the claim's
harness in UTF-8 mode: Git for Windows converts line endings by default,
which breaks every digest check, and a Windows pipe takes the ANSI code page,
which stopped the harness at its first check mark. A clone made with
`core.autocrlf=true` before `.gitattributes` existed keeps the files Git
converted then, even after `git pull` or `git checkout` of a later revision,
and `git status` can still show a clean tree while the digest checks fail.
Clone again, or check every file out again with `git rm -r -q --cached .`
then `git reset -q --hard` (this discards uncommitted changes).

The clone must be a full one. `check_claims.py` and the tests read the
claim's revision in the clone's history: in a shallow clone the checker
reports that the claim does not match its evidence, and the tests of
`tests/test_evidence_claims.py` that need that revision are skipped, each
with the reason `e44c7d5 is not in this clone (shallow clone?)` (`git fetch
--unshallow` completes the clone). The replay fetches the
revision itself, which needs the network. Python 3.9 fails the instrument
check of the claim's revision.

The tool checks out that revision in a detached worktree outside the
repository's tree, without converting line endings (the claim's revision
predates `.gitattributes`), and refuses if its tree is not the one the claim
names. It
runs the claim's instrument check there and refuses to replay if the check
fails. It then runs the claim's command exactly, builds the bundle with the
bundle tool of that same revision, and compares every result the claim
states with the new report. A bundle tool that records the experiment (from
phase 1 on) is given the exit codes, the instrument log and the sets that
the replay captured, and the replay is refused if that bundle records the
experiment otherwise; EBC-0001's, at `e44c7d5`, takes none of these and is
called as before. The replay's record goes into `--out`, an empty or new
directory (a temporary one by default): `replay.json`, `pip-freeze.txt`,
`instrument.log`, `run.log`, `report.json` and the bundle.

The line `replay` gives the result, `REPRODUCED`, `NOT_REPRODUCED` or
`REFUSED`, and the exit code is 0, 1 or 2 accordingly. Read the line rather
than the code alone: a crash also exits 1, and a usage error or a non-empty
`--out` exits 2, without that line. A refusal is no result either way. When
the instrument check is the cause, `instrument.log` says why, often the
environment: a module missing from the venv, or a Python older than 3.10.
For EBC-0001 the cause can also be a changed result: the instrument check of
the claim's revision asserts the reference kernel's own results
(`test_reference_kernel_on_the_property_checks` in `tests/test_harness.py`),
so a replay in which C1 or PX-CT-R3-001 changed is refused there, not
reported `NOT_REPRODUCED` (EBC-0001, S1, limit). If that test alone fails,
rerun with `--keep-worktree`, run the claim's command in the worktree it
keeps, and report the replay as a possible non-reproduction, with
`instrument.log` and the output of that run.

The workflow `REG Evidence Lab - Claims` does the same for every registered
claim on each pull request that touches the register, and uploads the
records. It turns red when a claim no longer matches its evidence or its
replay is not reproduced. A FAIL that a claim reports, reproduced, keeps it
green.

### Independence is recorded, never inferred

- A replay by the claim's author, by anyone working for the author (an AI
  assistant included) or by this repository's CI is a mechanical replay. It
  goes in `challenge.mechanical_replays`, where `independent` is always
  `false`.
- `--independent` records that the replayer declares the replay independent.
  The tool records the declaration and checks nothing behind it.
- Independent reproduction is `ESTABLISHED` only on a report by a third party
  (neither the claim's author nor the subject's owner, working for neither),
  with its bundle digest and a link, accepted by a maintainer who is named in
  `accepted_by`, and whose bundle is committed in the case directory with that
  digest. `tools/check_claims.py` refuses any other path to it.
- Only a replay record written by `tools/replay_claim.py` (`replay.json`)
  counts towards an `established` statement, and only once the checker has
  verified it: a completed experiment, an intact bundle beside the record,
  and every stated result read again from that bundle's report. A replay
  cited by another file (a comparison, a note) is kept as a trace; its result
  is only what the claim says.
- A replay's bundle never has the digests of the committed one:
  `report.json` and `verdict.json` carry the time of the run and `run.log`
  the record's path. `environment.json` records the replayer's Python,
  platform and packages, and the CI run if any: it keeps the committed digest
  only where all of these are the same. Agreement is checked result by result, in `replay.json`; the digests
  identify one replayer's bundle. The tool writes only the record; a
  maintainer adds it to the claim. Since `run.log` holds the record's
  absolute path on the replayer's machine, read it before sharing the bundle.
- The harness source digest (`harness.source_tree_sha256`, in `report.json`
  and `verdict.json`) also depends on the platform, even when every file has
  the same bytes: the runner hashes the files of its worktree in the order
  `sorted()` gives their paths, and on Windows, Python's `pathlib` orders
  paths without regard to case. For EBC-0001, a replay on a Windows 11 laptop
  bound `c311b1fa…`, where the committed bundle, made under Linux, binds
  `a7a3354b…`. Neither `tools/replay_claim.py` nor `tools/check_claims.py`
  compares that digest: the replay checks the revision and its git tree, the
  checker the revision its bundle's report names, and these are the same on
  every platform.

### Report or contest

The two issue forms of this step, **Reproduce or challenge a registered
claim** and **Propose an evidence-bounded claim**, are not active on this
repository: the project owner keeps the lab's publication on hold, and the
forms come with it. Their text is kept at `cdcb781`, the revision of pull
request #92 on which this phase was reviewed.

A challenge contests the method, the scope or the evidence of a statement,
or brings a counterexample. It is recorded in the claim's `challenge` block
with its state (`OPEN`, then `UPHELD`, `REJECTED` or `WITHDRAWN`) and the
name of whoever decided it (`decided_by`). A statement named by an upheld
challenge cannot stay `established` or `supported`: the checker refuses the
claim until it is requalified. A decision by the project owner is recorded as
such; it is not an independent review.

### Propose a claim

A maintainer turns an accepted proposal into a file of `claims/`, and the
checker must pass on it before it is registered. The proposal form comes
with the publication, as above.

Everything in an issue is public. Leave out confidential material, personal
data, credentials and code that is not public.

## What the lab is not

- Not a certification, a conformance level or a REG qualification.
  `certifying` is `false` in every claim, bundle and replay record.
- Not normative. A claim changes no RFC, vector, index status or expected
  result (`normative: false`). C1 keeps its status after EBC-0001.
- The subject of EBC-0001 is a teaching implementation bundled with the
  suite. It is not TENIR-Gov, nor a production implementation, nor any
  product; [`CLAIMS.md`](../CLAIMS.md) says what must not be said of a level 1
  result.
- Not yet a public procedure for deciding challenges. A maintainer decides
  today and is named in `decided_by`; acceptance criteria, conflicts of
  interest and a history of verdict changes beyond the git log are still to
  be written. The checker's rules apply to the maintainer's claims and
  decisions as to anyone's.
- A hypothesis lab, for hypotheses that are not rows of the index, is not
  part of this phase.
- A public page on the site comes after the review of this phase.
