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
check PX-CT-R3-001 fails. A pass of C1 does not establish the property of
the family C1 belongs to: passing a set of tests does not establish every
property those tests stand near.

## The five steps

| Step | What it holds | Where |
|---|---|---|
| 01 Hypothesis | A row of the index (its property, its RFC, its status), the candidate family it belongs to, and predictions written and frozen before any run | [`VECTORS.md`](../VECTORS.md), [`harness/properties.yaml`](../harness/properties.yaml) (families EGP-01 to EGP-14), `cases/<id>/PREDICTIONS-*.md` |
| 02 Experiment | REG vectors, effect probes and property checks, run through the neutral harness after its instrument check | [`lab/index.html`](../lab/index.html) (REG Vector Lab), [`vectors/`](../vectors/), [`harness/scenarios.py`](../harness/scenarios.py), `python -m harness --probes --checks` |
| 03 Evidence | The report, bound to a harness revision with a clean worktree, in a bundle with digests, with two verdicts kept apart | [`tools/make_evidence_bundle.py`](../tools/make_evidence_bundle.py), [`tools/evidence_status.py`](../tools/evidence_status.py), workflow `REG Conformance - Run` |
| 04 Publication | An evidence-bounded claim: each statement with a status, a basis, a scope, a refuter and a limit; every FAIL listed as a counterexample; what is not established, listed | [`schema/`](schema/evidence-bounded-claim-v1.schema.json), [`claims/`](claims/), [`tools/check_claims.py`](../tools/check_claims.py) |
| 05 Challenge | Mechanical replays at the claim's revision, reports of independent reproduction, challenges and the decisions on them | [`tools/replay_claim.py`](../tools/replay_claim.py), workflow `REG Evidence Lab - Claims`, the two issue forms |

## Two verdicts of one run

The harness exit code mixes two things: it is 1 on a FAIL, and also on an
uncaught exception. `tools/evidence_status.py` judges a run on its report and
gives two verdicts.

- **The experiment**: `COMPLETED`; `UNQUALIFIED` when no instrument check or
  no harness exit code was recorded; `FAILED` when the instrument failed its
  own check, or the report is missing, unreadable, incomplete, inconsistent
  with itself or not this run's, or a set the command asked for is absent. A
  failed experiment gives no scientific result.
- **The scientific result**: `FAIL_OBSERVED`, `INCONCLUSIVE_OBSERVED`,
  `NO_FAIL_OBSERVED` or `NO_RESULT`. Every FAIL is listed as a
  counterexample, with what it does not establish.

No status says that a property holds. `NO_FAIL_OBSERVED` says that no test
that ran failed.

The workflow `REG Conformance - Run` runs `--probes --checks`, builds the
bundle in every case, uploads it before the job status is decided, and
records both verdicts in `experiment.json`. A FAIL observed by a test is a
result of the experiment, not a failure of it: by default the job turns red
only when the experiment fails. `fail_on: vectors` restores the rule of the
workflow before phase 1 (red on a REG vector FAIL or INCONCLUSIVE), and
`fail_on: all` extends it to probes and property checks. The policy decides
the colour of the job and nothing else.

## The register

| Claim | Kind | Subject | Statements | Independent reproduction |
|---|---|---|---|---|
| [EBC-0001](claims/EBC-0001.yaml) | negative result | the reference kernel bundled with this suite, at `e44c7d5` (tag `v0.7.1`), evidence level 1, not a production implementation | 4 established, 1 refuted (the hypothesis), 1 not established | not established |

The case's raw files, its frozen predictions and the comparison of each
prediction with what was observed are in [`cases/EBC-0001/`](cases/EBC-0001/).

`python tools/check_claims.py` checks every registered claim against the
files and git objects it cites; its docstring lists the ten rules. A claim
that passes matches its evidence. Passing does not make it true beyond that
evidence.

## Challenge

### Replay a claim

```bash
git clone https://github.com/skiredj-prog/reg-conformance
cd reg-conformance
python -m pip install -r requirements.txt pytest
python tools/replay_claim.py evidence-lab/claims/EBC-0001.yaml --by "your name"
```

The clone must be a full one: the claim's revision has to be in its history.
The tool checks out that revision in a detached worktree outside the
repository's tree and refuses if its tree is not the one the claim names. It
runs the claim's instrument check there and refuses to replay if the check
fails. It then runs the claim's command exactly, builds the bundle with the
bundle tool of that same revision, and compares every result the claim
states with the new report. It writes `replay.json`, the run's logs and the
bundle, and prints `REPRODUCED` (exit 0), `NOT_REPRODUCED` (exit 1) or
`REFUSED` (exit 2).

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
  `accepted_by`. `tools/check_claims.py` refuses any other path to it.

### Report or contest

Open an issue with the form **Reproduce or challenge a registered claim**.
A challenge contests the method, the scope or the evidence of a statement,
or brings a counterexample. It is recorded in the claim's `challenge` block
with its state (`OPEN`, then `UPHELD`, `REJECTED` or `WITHDRAWN`) and the
name of whoever decided it (`decided_by`). A statement named by an upheld
challenge cannot stay `established` or `supported`: the checker refuses the
claim until it is requalified. A decision by the project owner is recorded as
such; it is not an independent review.

### Propose a claim

Open an issue with the form **Propose an evidence-bounded claim**. A
maintainer turns an accepted proposal into a file of `claims/`, and the
checker must pass on it before it is registered.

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
- A hypothesis lab, for hypotheses that are not rows of the index, is not
  part of this phase.
- A public page on the site comes after the review of this phase.
