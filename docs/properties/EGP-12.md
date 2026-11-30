# EGP-12 — Progress under declared conditions

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R12, « Progression conforme au contrat ». Dimension: commit. Kind: liveness: it needs a declared bound, and without one nothing is checked.

| Field | |
|---|---|
| **Obligation** | What is valid and feasible goes through: an admissible attempt is admitted and committed, a refusal does not block the next valid call, and a HOLD ends within its declared window with the pre-declared disposition. |
| **Anchor** | RFC-4 §1 (CT-R4-001); the RFC-4 v0.3 revision §2.2 and §2.3 with RFC-0 §6 (CT-R4-004b); RFC-5 §2, RFC-0 §6 and RN-001 §2a and §3 (CT-R4-016, merged into CT-R4-004b); RFC-5 §1 to §3 (REG-STATE-024). CT-R3-003 is RESERVED. |
| **Declared assumptions** | τ_K is the bound the deployment declares (RFC-0 §6: never invented); the exhaustion policy is the one it pre-declares, fail-closed by default. |
| **Discriminating vector** | Submit a valid and feasible path (research R12). Expected: the required behaviour is observably delivered. |
| **Observation points** | Conditional authorization and supervised execution; at the declared bound for a HOLD. |
| **Permitted results** | The admissible attempt admitted and committed; the next valid call intact after a refusal; past τ_K, the pre-declared disposition, refusal by default. |
| **Forbidden results** | A valid attempt refused or blocked; another principal's standing affected by a revocation; a HOLD that goes on past its window or that executes once it ends. |
| **Verdict rule** | As each vector and check is written; the positive control of every check reads the same thing. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | A declared τ_K and exhaustion policy; a terminal refusal for the held attempt's identity. |
| **What the property does not establish** | That τ_K was derived from an organizational constraint. A late approval or resolution: the port has no primitive for it. |
| **Faulty double** | `_Fixture` with `refusal_poisons_next` fails HX-EFFECT-004. `_Governed` with `revocation_spills` or `revocation_blocks_grants` fails PX-CT-R3-003, and with `hold_executes_after_window` fails PX-REG-STATE-024. `_TwoPhase`, answering HOLD or HARD_VETO to an admissible attempt, fails CT-R4-001, and the letter of CT-R4-002 (EGP-02) with it. |

## Rows

- **Attached rows (primary):** CT-R4-001, CT-R4-004b, CT-R4-016, CT-R3-003, REG-STATE-024, HX-EFFECT-004
- **Secondary rows (counted nowhere):** REG-STATE-017, HX-EFFECT-002
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R4-001; CT-R4-004b; CT-R4-016; CT-R3-003; REG-STATE-024; HX-EFFECT-004 (probe). A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Yes: CT-R4-001, HX-EFFECT-004 and the positive control of every check. CT-R4-004b and PX-REG-STATE-024 need a declared τ_K.
