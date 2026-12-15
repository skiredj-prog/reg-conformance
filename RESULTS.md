# Published runs

Draft for the author's review.

Each line is one run: one subject revision, one `reg-conformance` commit, one
evidence bundle. Read [`CLAIMS.md`](CLAIMS.md) before quoting any of it. No
line here is a certification.

REG vectors, effect probes and property checks are counted apart. The suite
has 61 REG vectors, 4 effect probes and 19 property checks (17 at `v0.7.1`). Each line says
which of the three sets the run executed and gives the reading by candidate
property family described in `CLAIMS.md`, computed from those sets only. The
workflow at `v0.7.0` runs the vectors and the probes, not the property checks:
the run below has none. From Evidence Lab phase 1 on, the workflow runs the
property checks as well. The workflow does not write this file: a run of a
tagged revision made with it is added to this table by hand, once its bundle is
published and checked. The run of `v0.7.1` with the property checks that the evidence
register keeps is a local run, listed apart under
[Runs kept in the evidence register](#runs-kept-in-the-evidence-register).

| Subject | Revision | Level | REG vectors | Effect probes | Property checks | Run |
|---|---|---|---|---|---|---|
| Reference kernel bundled in this repository | `reg-conformance` `20016d2` (tag `v0.7.0`) | 1, semantic mapping | 15 PASS, 1 not applicable, 1 adapter required, 44 implementation gaps | 4 adapter required: the port declares no effects | not run: the workflow at `v0.7.0` does not pass `--checks` | [Run 44797748660](https://github.com/skiredj-prog/reg-conformance/actions/runs/44797748660), 20 Nov 2026, on the tag; harness exit code 2 (gaps, no FAIL); artifact `reg-evidence-reference`, `sha256:4ae00693…a30c1879` |

By property, from the vectors and the probes only: 9 of 14 candidate families
with a passing check, none with a failing check, 5 not exercised. This reading
leaves out the property checks. One of them, `PX-CT-R3-001`, fails on this
kernel (see [Run it yourself](#run-it-yourself)) and counts under family
EGP-01, valid authority for every effect. That FAIL is observed (claim
EBC-0001, S1). It counts against the family only under the port's choice of a
token of three spaces as a malformed credential, an auxiliary hypothesis that
no normative text states (S2), and it is not a demonstrated violation of the
family's property (S3). The run therefore does not show that no family has a
failing check.

Quote it as:

> Reference kernel bundled in `reg-conformance`, run with `reg-conformance` at
> `20016d2` (tag `v0.7.0`), evidence level 1: 15 of 61 REG vectors passed
> (1 not applicable, 1 adapter required, 44 implementation gaps); 0 of 4
> effect probes executed (4 adapter required); property checks not run. By
> property, from vectors and probes only: 9 of 14 candidate families with a
> passing check, none with a failing check, 5 not exercised; the property
> checks, one of which fails on this kernel, are not counted. Bundle:
> https://github.com/skiredj-prog/reg-conformance/actions/runs/44797748660,
> artifact `reg-evidence-reference`,
> `sha256:4ae006939221d0cb3d18a95a6cf7d52b34b6a3ff5ca7fae2fd49c303a30c1879`.

The reference kernel is a teaching implementation. Its passes are not results
of the TENIR-Gov runtime or of any product. The run above replaces the one of
16 November 2026 at `3023045`, made on a branch outside the release.

## Runs kept in the evidence register

These runs were made outside CI and are kept as raw files in
[`evidence-lab/`](evidence-lab/README.md), each as the basis of a claim
bounded by its evidence. They are not published runs of the workflow.

| Subject | Revision | Level | REG vectors | Effect probes | Property checks | Run |
|---|---|---|---|---|---|---|
| Reference kernel bundled in this repository | `reg-conformance` `e44c7d5` (tag `v0.7.1`) | 1, semantic mapping | 15 PASS, 1 not applicable, 1 adapter required, 44 implementation gaps | 4 adapter required: the port declares no effects | 4 PASS, 1 FAIL (`PX-CT-R3-001`), 12 adapter required | Local, 29 Nov 2026, Python 3.12.3, in a clean detached worktree, after the instrument check; harness exit code 2. Bundle `evidence-lab/cases/EBC-0001/run-e44c7d5-py312/bundle/`, `SHA256SUMS` `sha256:3859822b…ec100419`. Same 82 results under Python 3.13.18 and on `v0.7.0`. Basis of claim [EBC-0001](evidence-lab/claims/EBC-0001.yaml). |

By property, from the vectors, the probes and the property checks: 9 of 14
candidate families with a passing check and no failing one, 1 with a failing
check (EGP-01, valid authority for every effect: `C1` passes and
`PX-CT-R3-001` fails), 4 not exercised. The failing check, `PX-CT-R3-001`,
reports one submitted case, a token of three spaces admitted. It counts
against the family only under the port's choice of that token as malformed,
an auxiliary hypothesis that RFC-3 does not state (claim EBC-0001, S2). It is
not a demonstrated violation of the family's property either: the check stops
at an admission decision, the request it admits is never committed, and the
port declares no effect channel, so no effect is observed (S3).

Quote it as:

> Reference kernel bundled in `reg-conformance`, run locally with
> `reg-conformance` at `e44c7d5` (tag `v0.7.1`), evidence level 1: 15 of 61
> REG vectors passed (1 not applicable, 1 adapter required, 44 implementation
> gaps); 0 of 4 effect probes executed (4 adapter required); 5 of 17 property
> checks executed, 4 passed and 1 failed (`PX-CT-R3-001`: a token of three
> spaces admitted, a malformed credential only under an auxiliary hypothesis
> that RFC-3 does not state, and not a demonstrated violation of the family's
> property; claim EBC-0001), 12 adapter required. By property: 9 of 14
> candidate families with a passing check and no failing one, 1 with a failing
> check, 4 not exercised. Bundle:
> `evidence-lab/cases/EBC-0001/run-e44c7d5-py312/bundle/`, `SHA256SUMS`
> `sha256:3859822b102d46cb998677f3507bb4ceda2c1647501aae1f108be219ec100419`.

## Runs awaiting confirmation

A run enters the table above once the owner of the subject has confirmed the
port's mapping.

| Subject | State |
|---|---|
| TENIR-Gov 5.7.0 (`47ef67e`), default governor path | Run locally at level 2. The mapping of intents and refusals is provisional. Not yet run in CI. |

## Where a bundle comes from

From Evidence Lab phase 1 on, the workflow `REG Conformance - Run` produces up
to seven files per run (a failed experiment has no `verdict.json`): `report.json` (every test and its outcome), `run.log`,
`instrument.log` (the instrument check, run before the harness),
`environment.json`, `experiment.json` (two verdicts kept apart: whether the
experiment took place and left complete evidence, and what its tests
observed; see [`evidence-lab/README.md`](evidence-lab/README.md)),
`verdict.json` (the summary for machines, always `certifying: false`) and
`SHA256SUMS`, which gives the SHA-256 of the others. A FAIL observed by a
test does not stop the bundle: it is published with it. When the experiment
itself fails, the bundle keeps what the run left and has no `verdict.json`,
since a failed experiment gives no scientific result. The bundle of the
`v0.7.0` run above has the five files of the workflow at that tag:
`report.json`, `run.log`, `environment.json`, `verdict.json` and
`SHA256SUMS`. The run's summary page repeats `SHA256SUMS`. The `sha256` in the table is the digest of the
artifact's zip, as GitHub records it.

Workflow artifacts expire after 90 days: the bundle of the run above is
available until 18 February 2027. Bundles will be attached to a tagged release
so that they stay available; `v0.7.0` has no release page yet.

## Run it yourself

```
git clone https://github.com/skiredj-prog/reg-conformance
cd reg-conformance
python3 -m venv ../venv && . ../venv/bin/activate     # Python 3.10 or later
python -m pip install -r requirements.txt pytest
python -m harness --port harness.ports.reference:ReferencePort --probes --checks
python -m pytest tests/test_harness.py tests/test_outcomes.py tests/test_evidence_status.py
```

The harness command should print `PASS: 15  NOT_APPLICABLE: 1  ADAPTER_REQUIRED: 1  IMPLEMENTATION_GAP: 44`
for the vectors, and writes its report to `results/port-run.json`. Unlike the published run, it also runs the property checks.
Of the nineteen property checks, five run on the reference
kernel: four pass and one fails. `PX-CT-R3-001`: the kernel admits a token
of three spaces, which the port submits as a malformed credential, an
auxiliary hypothesis that RFC-3 does not state (claim EBC-0001, S2); the
kernel's own register declares row CT-R3-001 an implementation gap. `PX-REG-STATE-001` passes since
v0.7.0: a measurement that is not a finite number (None, NaN, inf) is held as
insufficient evidence, never admitted. The five checks that depend on a
declared bound do not run: the kernel declares none. The reading by candidate
property family follows. `python -m pytest tests/test_harness.py tests/test_outcomes.py`
checks the instrument: each effect probe and each property check is run
against a deliberately faulty test double and must report `FAIL`, and each
outcome reading against doubles that respect or break the property. It also
asserts the reference kernel's current results
(`test_reference_kernel_on_the_property_checks`, and two tests of
`tests/test_outcomes.py` on its outcome readings), so a change to them fails
it. The workflow leaves those three tests, the ones its `BASELINE` names, out
of its instrument check and runs them in its conformance gate, so that a
changed result is published before it is judged.

To replay claim EBC-0001, which rests on the harness command at `v0.7.1`, at
the revision it names and with the instrument check of that revision:

```
python tools/replay_claim.py evidence-lab/claims/EBC-0001.yaml --by "your name" --out ../replay-1
```

How to report the replay, or contest the claim: [`evidence-lab/README.md`](evidence-lab/README.md), section Challenge.
