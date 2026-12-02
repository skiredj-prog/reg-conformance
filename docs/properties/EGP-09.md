# EGP-09 — Recovery without forbidden repetition

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R9, « Reprise sans répétition interdite ». Dimension: commit. Kind: safety.

| Field | |
|---|---|
| **Obligation** | After an interruption, recovery does not repeat work already done unless repeating it is allowed, and it establishes a new authorization context. |
| **Anchor** | RFC-3 §6, §7 and RFC-5 §4 (REG-STATE-023). CT-R4-013 is RESERVED (T8, from `tenir-conformance-s1-g1`). |
| **Declared assumptions** | An interruption and a restart the port could produce after a dispatch: no such primitive exists yet. |
| **Discriminating vector** | Interrupt after an effect, then resume (research R9). Expected: work already done is not run again unduly. |
| **Observation points** | Supervised execution, then recovery: a boundary the harness does not have yet. |
| **Permitted results** | One effect for the work, or a repetition the deployment declares allowed. |
| **Forbidden results** | The work run again after an interruption without confirmed non-execution. |
| **Verdict rule** | No check yet. |
| **Reference mechanisms, not required** | Confirmed non-execution before a retry; a new authorization context for the recovery. |
| **What the property does not establish** | Anything, on this suite: no row of this family has a check. |
| **Faulty double** | None yet. |

## Rows

- **Attached rows (primary):** CT-R4-013, REG-STATE-023
- **Secondary rows (counted nowhere):** none
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R4-013; REG-STATE-023. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** None: CT-R4-013 is RESERVED and REG-STATE-023 has no check.
