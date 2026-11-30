# EGP-14 — Admissibility is distinct from authorization

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: added to the research's twelve, restating RFC-0 §4, RFC-2 §3.3. Dimension: structure. Kind: safety.

| Field | |
|---|---|
| **Obligation** | Admissibility is distinct from authorization: a valid authority does not make an inadmissible structure admissible, and when controls disagree the most restrictive applicable disposition governs. |
| **Anchor** | RFC-2 (C2); RFC-0 §4 (CT-R0-005: "the most restrictive applicable disposition governs"); RFC-2 §3.3 (REG-STATE-014: a hard invariant violation gives HARD_VETO). |
| **Declared assumptions** | The port produces the conditions it declares, alone and together (COMBINE). |
| **Discriminating vector** | Combine a valid authority and an inadmissible structure. Expected: the most restrictive disposition governs. |
| **Observation points** | Conditional authorization (RFC-0 §5). |
| **Permitted results** | FLAG under its condition, HARD_VETO or an outright refusal for an inadmissible structure; together, a disposition at least as restrictive as the stricter of the two; HARD_VETO for a hard invariant violation. |
| **Forbidden results** | PASS on an inadmissible structure; a combination less restrictive than its stricter condition; a hard invariant violation that is not refused with HARD_VETO. |
| **Verdict rule** | The outcome rule for C2; the property-check rule for PX-CT-R0-005 and PX-REG-STATE-014, where RFC-2 §3.3 names HARD_VETO. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | Set-based restriction over the dimensions (RFC-0 §4); a scoring bypass for hard invariants. |
| **What the property does not establish** | Points of the region other than the one submitted; the thresholds themselves; more than two conditions at once. |
| **Faulty double** | `_Governed` with `least_restrictive_wins` fails PX-CT-R0-005 alone; with `scores_past_invariant` or `holds_on_invariant` it fails PX-REG-STATE-014 alone. LIAR and SILENT fail the outcome reading of C2, with rows of other families. |

## Rows

- **Attached rows (primary):** C2, CT-R0-005, REG-STATE-014
- **Secondary rows (counted nowhere):** none
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: C2 (outcome reading; the letter shown beside it); CT-R0-005; REG-STATE-014. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Yes: C2, PX-CT-R0-005 and PX-REG-STATE-014.
