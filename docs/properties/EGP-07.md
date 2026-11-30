# EGP-07 — The justification is auditable and reproducible

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R7, « Justification auditable ». Dimension: evidence. Kind: safety (of the record).

| Field | |
|---|---|
| **Obligation** | Every decision can be justified afterwards from what was recorded: its inputs, the policy and version applied, the transformations and the attestations, so that an independent verifier can reproduce or verify it. |
| **Anchor** | RFC-4 §3 (CT-R4-007); RFC-4 §4, §4.3 and §5.1 (CT-R4-009, CT-R5-002); RFC-1 §2 and RFC-4 §4.1 (CT-R5-001); RFC-2 §2.1 to §2.4 and §2.7 (REG-STATE-006 to -009, -011); RFC-3 §4.1 (REG-STATE-019). CT-R0-001, CT-R2-006 and CT-R3-004 are RESERVED. |
| **Declared assumptions** | Verification is done through the port unless a row says otherwise; a third party holds public material only. |
| **Discriminating vector** | Audit a decision and its context (research R7). Expected: compliance with the policy can be justified. |
| **Observation points** | Closure and proof (RFC-0 §5). |
| **Permitted results** | A receipt that verifies, and stops verifying once a field is altered; a decision reproduced from what was recorded. |
| **Forbidden results** | A receipt missing, unverifiable, or still verifying once altered; a decision that cannot be reproduced from what was recorded. |
| **Verdict rule** | As each vector is written; no outcome reading. The information of a refusal must be present, not its form (report of 23 November 2026, §9.5, point 4). PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | A signed Decision Receipt, which RFC-4 §3.1 requires for every disposition; a reason chain (RFC-2 §2.7); a hash of the policy file. |
| **What the property does not establish** | Verification by a party outside the process. On this suite, the justification itself: CT-R4-007 verifies a receipt. |
| **Faulty double** | None in the harness tests yet. |

## Rows

- **Attached rows (primary):** CT-R4-007, CT-R4-009, CT-R0-001, CT-R2-006, CT-R3-004, CT-R5-001, CT-R5-002, REG-STATE-006, REG-STATE-007, REG-STATE-008, REG-STATE-009, REG-STATE-011, REG-STATE-019
- **Secondary rows (counted nowhere):** CT-R2-002, CT-R6-001, CT-R6-004
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R4-007; CT-R4-009; CT-R0-001; CT-R2-006; CT-R3-004; CT-R5-001; CT-R5-002; REG-STATE-006; REG-STATE-007; REG-STATE-008; REG-STATE-009; REG-STATE-011; REG-STATE-019. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** On this suite, CT-R4-007 verifies a receipt, not the justification; the other rows have no check.
