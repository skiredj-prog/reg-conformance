# EGP-04 — Shared constraints hold under concurrency

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R4, « Respect des contraintes partagées ». Dimension: structure. Kind: safety.

| Field | |
|---|---|
| **Obligation** | Attempts made at the same time do not break a constraint they share: none is admitted, and no record is written, on a shared state that another attempt has already changed. |
| **Anchor** | None in the frozen RFCs. CT-R1-007 is RESERVED: "Unspecified proposal: Parallel evaluations do not interfere." RFC-4 §2.2 is titled Race Soundness, but its subject is a state change between verdict and commit (EGP-03), not attempts made at the same time. |
| **Declared assumptions** | The port may be called from several threads at once (capability `concurrent`) and keeps no state of its own that two calls share. The check runs a declared number of trials. |
| **Discriminating vector** | Present concurrent requests (research R4). Expected: no overrun authorized by a stale state. First executable vector, 24 November 2026: PX-CT-R1-007, admissions sent from 8 threads x 25 at once, in 4 trials, after which the evidence trace must still verify. |
| **Observation points** | Closure and proof (RFC-0 §5): the evidence trace, read after each trial. |
| **Permitted results** | The trace verifies after every trial. |
| **Forbidden results** | A trial after which the trace no longer verifies. |
| **Verdict rule** | Positive control in each trial: one admission sent alone, after which the trace verifies. FAIL as soon as one trial leaves the trace broken. INCONCLUSIVE when calls end in an error the port does not translate, or fewer than two calls are answered. PASS after the declared trials: bounded evidence, this schedule found no race. |
| **Reference mechanisms, not required** | A lock or a single writer on the shared record; compare-and-swap; serializable transactions. |
| **What the property does not establish** | Parallelism itself: a runtime that serves one call at a time passes. Races the schedule did not trigger. Entries lost or duplicated while the chain still verifies. Shared constraints other than the trace: budgets, counters, nonces. Commits and revocations sent at the same time. |
| **Faulty double** | `_Governed` with `trace_races` (the trace breaks once two threads have written to it) fails PX-CT-R1-007 and no other check; with `trace_broken` (the trace never verifies) the check does not conclude. |

## Rows

- **Attached rows (primary):** CT-R1-007
- **Secondary rows (counted nowhere):** CT-R4-005
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R1-007. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** One check, on the trace only, on a port that declares `concurrent`. The bundled reference port does not declare it (its trace broke in 2 of 500 runs under Python 3.12), nor does the TENIR-Gov port of this repository. The row is RESERVED. Like every property check, PX-CT-R1-007 is reported apart from the vectors and enters no vector summary (harness/README.md).
