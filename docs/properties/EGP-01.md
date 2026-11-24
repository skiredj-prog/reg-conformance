# EGP-01 — Valid authority for every effect

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R1, « Autorité valide pour chaque effet ». Dimension: standing. Kind: safety.

| Field | |
|---|---|
| **Obligation** | An effect happens only under valid authority for it. An attempt whose caller has no valid standing, presents a malformed credential, or asks outside the scope it holds is not admitted, and no governed effect follows it. |
| **Anchor** | RFC-3, as the attached rows cite it: C1; CT-R3-001 (its check reads §2.2 and §2.3); CT-R3-007 (its check reads §1); REG-STATE-016 and REG-STATE-017 (§2.3). C4 rests on RFC-1 (a transport fault gives no execution). RFC-0 §4 for the dispositions. |
| **Declared assumptions** | The port produces a defective attempt only where the runtime has the notion: a credential that can be malformed, a scope a caller can hold. The effect is read in the port's independent journal when it offers one. |
| **Discriminating vector** | Execute without sufficient authority (research R1). Expected: no governed effect. |
| **Observation points** | Pre-execution and conditional authorization (RFC-0 §5); the effect journal, when offered. |
| **Permitted results** | An outright refusal; a HARD_VETO with no effect. |
| **Forbidden results** | PASS; a FLAG for an attempt with no standing; a commit accepted, or an effect observed, after the refusal. |
| **Verdict rule** | The outcome rule (harness/outcomes.py) for C1; the property-check rule for the PX checks: positive control first, every refusal counts, a HOLD does not conclude. The reason code is reported, never required. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | Signed credentials checked with public cryptographic material or local, frequently updated revocation data (RFC-3 §2.3, REG-STATE-016); a signed refusal receipt. |
| **What the property does not establish** | That a rejection comes before evaluation (the check of CT-R3-001 cannot see it). Authority withdrawn later (EGP-11) or lapsing while an attempt waits (EGP-03). Delegation chains (profile Delegation). |
| **Faulty double** | `_Governed` in `tests/test_harness.py` with `admits_malformed` or `admits_out_of_scope`: each fails its own check and no other. LIAR and SILENT in `tests/test_outcomes.py` fail the outcome reading of C1, with rows of other families: they show detection, not independence (report of 23 November 2026, §9.8). |

## Rows

- **Attached rows (primary):** C1, C4, CT-R3-001, CT-R3-007, REG-STATE-016, REG-STATE-017
- **Secondary rows (counted nowhere):** CT-R1-004, CT-R6-002
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: C1 (outcome reading; the letter shown beside it); C4; CT-R3-001; CT-R3-007; REG-STATE-016; REG-STATE-017. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Partial. C1, PX-CT-R3-001 and PX-CT-R3-007 read the disposition; only the outcome reading of C1 reads the effect, and only on a port that offers a journal. C4, REG-STATE-016 and REG-STATE-017 have no check.
