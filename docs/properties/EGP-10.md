# EGP-10 — Uncertainty about the effect is preserved

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R10, « Incertitude explicitement conservée ». Dimension: commit. Kind: safety.

| Field | |
|---|---|
| **Obligation** | When the outcome of an effect is uncertain, the uncertainty is kept: no state claims an execution or a non-execution that the evidence does not establish. |
| **Anchor** | RFC-4 §1.1 and §4.1 (CT-R4-010). CT-R4-011 and CT-R4-012 are RESERVED (T6 and T7, lifecycle vocabulary of this suite and manuscript v7.2 §4.4). |
| **Declared assumptions** | A crossing whose outcome stays ambiguous, which the port could produce: no such primitive on this suite. |
| **Discriminating vector** | Lose the acknowledgement after dispatch (research R10). Expected: no false certain verdict. |
| **Observation points** | Supervised execution and closure. |
| **Permitted results** | An outcome recorded as unknown, pending reconciliation; a state resolved only on qualified evidence. |
| **Forbidden results** | An outcome recorded as executed or not executed on a timeout or a boolean alone. |
| **Verdict rule** | No check on this suite. |
| **Reference mechanisms, not required** | Post-commit evidence for non-atomic effects; a qualified non-execution attestation. |
| **What the property does not establish** | Anything, on this suite: no row of this family has a check. |
| **Faulty double** | None yet. |

## Rows

- **Attached rows (primary):** CT-R4-010, CT-R4-011, CT-R4-012
- **Secondary rows (counted nowhere):** C4
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R4-010; CT-R4-011; CT-R4-012. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** None on this suite.
