| Scenario | `fail_on` | Instrument exit | Experiment / scientific result | Research gate | Job `run` | Vectors rule | Known results | Wiring | Job `conformance-gate` |
|---|---|---|---|---|---|---|---|---|---|
| The candidate as committed | experiment | 0 | COMPLETED / FAIL_OBSERVED | success | success | success | success | success | success |
| The candidate as committed | vectors | 0 | COMPLETED / FAIL_OBSERVED | success | success | success | success | success | success |
| The candidate as committed | all | 0 | COMPLETED / FAIL_OBSERVED | failure | failure | success | success | success | success |
| A REG vector regression: receipts no longer verify (CT-R4-007 FAIL) | experiment | 0 | COMPLETED / FAIL_OBSERVED | success | success | failure | failure | success | failure |
| A kernel fix: a blank token is refused (PX-CT-R3-001 PASS) | experiment | 0 | COMPLETED / NO_FAIL_OBSERVED | success | success | success | failure | success | failure |
| A vector that passed becomes a gap (CT-R2-002) | experiment | 0 | COMPLETED / FAIL_OBSERVED | success | success | success | failure | success | failure |
| An outcome-reading regression: a consumed grant is committed again (CT-R4-003) | experiment | 0 | COMPLETED / FAIL_OBSERVED | success | success | success | failure | success | failure |
| A change to the gates' wiring (paths-ignore on pull_request) | experiment | 0 | COMPLETED / FAIL_OBSERVED | success | success | success | success | failure | failure |
| The instrument fails its own check | experiment | 4 | FAILED / NO_RESULT | failure | failure | failure | success | failure | failure |
| The harness crashes (unknown port) | experiment | 0 | FAILED / NO_RESULT | failure | failure | failure | success | success | failure |
| The run job's checkout fails: no bundle | experiment | step skipped | no bundle | failure | failure | failure | success | success | failure |
