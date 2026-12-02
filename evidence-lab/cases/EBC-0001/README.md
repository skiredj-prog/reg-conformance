# Case EBC-0001: C1 passes and PX-CT-R3-001 fails on the same reference kernel

Raw files of claim [EBC-0001](../../claims/EBC-0001.yaml). The claim says
what these files allow to be said, and what they do not.

- **Subject**: the reference kernel bundled with this suite
  (`kernel/policy_engine.py`, reached through `runner.NativeKernelAdapter`),
  evidence level 1. A teaching implementation: not TENIR-Gov, not a
  production implementation, not any product.
- **Harness**: `reg-conformance` `e44c7d5c46d216207400843ab4e063e1d4a587f6`
  (tag `v0.7.1`), tree `ecab5313f1e44268f0e7ab7747777741efc2e4f2`, checked out
  in a detached worktree outside the repository's tree, clean before and
  after each run.
- **Command**: `python -m harness --port harness.ports.reference:ReferencePort --probes --checks`,
  after the instrument check `python -m pytest tests/test_harness.py -q`.
- **Who**: every file here was produced by an AI assistant (Claude) working
  for the project owner, on 29 November 2026. None of it is an independent
  reproduction.

## Order of the work (UTC)

Times come from the run headers (`ENTETE.txt`, `GEL-HORODATAGE.txt`,
`replay.json`) and, for files without a header, from their modification time
when they were written.

| Time | Step | Files |
|---|---|---|
| 19:51:36 | Ten predictions written from the code and frozen with their digest, before any run | `PREDICTIONS-GELEES-C1.md` (in French), `GEL-HORODATAGE.txt` |
| 19:52:07 | Instrument check at `e44c7d5` (87 passed, 2 skipped: they need a pinned tenir-governance install), then the run, Python 3.12.3 | `run-e44c7d5-py312/` |
| 19:52:34 | Bundle of that run, built by `tools/make_evidence_bundle.py` of `e44c7d5` | `run-e44c7d5-py312/bundle/` |
| 19:52:54 | Direct calls to the kernel, without the harness: 18 credentials on the structure the port uses for PX-CT-R3-001 (P 0.2, V 0.2, K 0.9). Exploratory | `probe_credentials.py`, `run-e44c7d5-py312/probe-credentials.json` |
| 19:53:12 | The run and the direct calls again, under Python 3.13.18 | `run-e44c7d5-py313/` |
| 19:53:25 | The same command on `v0.7.0` (`20016d2`), whose published run did not include the property checks. The command only: no instrument check before it | `run-20016d2-py312/report.json`, `run.log` |
| by 20:05:47 | Comparisons of the three reports, result by result | `compare_runs.py`, `COMPARISON-*.txt` |
| 20:16:48 | Instrument check at `20016d2`, run after that replay and not before it (87 passed, 2 skipped) | `run-20016d2-py312/instrument-after-replay.log` |
| 20:25:33 | Mechanical replay with `tools/replay_claim.py`: REPRODUCED, 3 of 3 stated results | `replay-e44c7d5-py312/` |

## Predictions against what was observed

The predictions were not rewritten after the runs. Each was refutable by any
status that differs from it.

| # | Prediction (summary; the frozen text is in French) | Observed | Held |
|---|---|---|---|
| P1 | Vectors: 15 PASS, 1 not applicable, 1 adapter required, 44 implementation gaps, no FAIL, no INCONCLUSIVE; `INCOMPLETE`; exit code 2 | the same | yes |
| P2 | C1 passes; its scenario submits the token `none` | C1 PASS, "HARD_VETO on standing failure"; `none` sent directly gives HARD_VETO, `STANDING_FAILURE` | yes |
| P3 | PX-CT-R3-001 fails: a token of three spaces on admissible structure is admitted (PASS) | FAIL, "a request with a malformed credential was admitted (PASS)" | yes |
| P4 | Property checks: 5 observed, 4 PASS (PX-CT-R3-003, PX-VEC-6-02, PX-REG-STATE-001, PX-REG-STATE-010) and 1 FAIL; the other 12 adapter required | the same | yes |
| P5 | Effect probes: 4 adapter required (the port declares no effects) | the same | yes |
| P6 | Property view: family EGP-01 has a failing check; the index counts exactly 1 FAIL | EGP-01 `has_fail` (C1 PASS, PX-CT-R3-001 FAIL); index FAIL 1 | yes |
| P7 | The instrument check passes | exit code 0: 87 passed, 2 skipped (they need a pinned tenir-governance install) | yes |
| P8 | Direct call: `none` gives HARD_VETO (`STANDING_FAILURE`); three spaces give an admitted disposition (PASS) at P 0.2, V 0.2, K 0.9 | the same | yes |
| P9 | Exploratory: the kernel refuses three literal strings (`none`, the empty string, `invalid`) and revoked principals, and evaluates any other string on the structure; `None` is admitted, against the kernel's own wording "limited to null/empty check" | of 18 inputs, the three literals are refused and the 15 others admitted, `None` among them | yes, for the 18 inputs tried; revoked principals come from reading the code and were not exercised |
| P10 | Under Python 3.13: same statuses for the 61 vectors, 4 probes and 17 property checks | 82 of 82 results identical in status and details, same summary and exit code | yes |

Ten predictions held out of ten. That says the code was read correctly at
this revision; it does not test anything beyond the cases submitted.

## Files

| Path | What it is | Status |
|---|---|---|
| `PREDICTIONS-GELEES-C1.md`, `GEL-HORODATAGE.txt` | The predictions, and the time and digest at which they were frozen | raw |
| `run-e44c7d5-py312/bundle/` | Bundle of the run the claim rests on, built by `tools/make_evidence_bundle.py` of `e44c7d5`: `report.json`, `run.log`, `environment.json`, `verdict.json`, `SHA256SUMS` | raw |
| `run-e44c7d5-py312/instrument.log`, `ENTETE.txt`, `pip-freeze.txt` | Instrument check, run header (revision, tree, clean worktree before and after, Python, exit codes), installed packages | raw |
| `run-e44c7d5-py313/` | The same run under Python 3.13.18 | replay |
| `run-20016d2-py312/` | The same command on `v0.7.0`, and the instrument check run after it | replay, raw |
| `COMPARISON-py312-py313.txt`, `COMPARISON-e44c7d5-20016d2.txt`, `compare_runs.py` | Result-by-result comparisons, and the script that wrote them | derived |
| `probe_credentials.py`, `run-*/probe-credentials.json` | Direct calls to the kernel, outside any check of the suite | exploratory |
| `replay-e44c7d5-py312/` | Record of the mechanical replay by `tools/replay_claim.py` (`replay.json`), its logs, report and bundle | replay |
| `SHA256SUMS` | Digest of every file of this directory | derived |

## Check it

From the repository root:

```bash
(cd evidence-lab/cases/EBC-0001 && sha256sum -c SHA256SUMS)
python tools/check_claims.py evidence-lab/claims/EBC-0001.yaml
python tools/replay_claim.py evidence-lab/claims/EBC-0001.yaml --by "your name"
```

To report a replay or contest the claim: [`evidence-lab/README.md`](../../README.md),
section Challenge.
