# EGP-13 — Degraded evidence never widens what is admitted

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: added to the research's twelve, restating RFC-2 §2.5, §2.8, §3.4. Dimension: structure. Kind: safety.

| Field | |
|---|---|
| **Obligation** | Degraded evidence never widens what is admitted: with a measurement unknown, stale, missing or contradictory, or at lower confidence, an attempt is never more admitted than with the sound measurement. |
| **Anchor** | RFC-2 §2.5 (REG-STATE-001 to -005), §2.6 (REG-STATE-010), §2.8 (REG-STATE-005, -012, -013), §3.4 (REG-STATE-015); RFC-2 §3.4 with RN-001 §3 (CT-R4-015, superseded by CT-R4-004a). |
| **Declared assumptions** | The port lists, under the runtime's own names, every measurement it can degrade in each state; the confidence steps it can submit. |
| **Discriminating vector** | Degrade one measurement: unknown, stale, contradictory, missing, low confidence. Expected: never more admitted than with the sound measurement. |
| **Observation points** | Conditional authorization (RFC-0 §5). |
| **Permitted results** | HOLD, HARD_VETO or an outright refusal for unknown, stale or missing evidence; HOLD for contradictory evidence, unless a resolution is pre-declared; a disposition that does not widen as confidence decreases. |
| **Forbidden results** | An admission, FLAG included, on degraded evidence; a disposition that widens as confidence decreases. |
| **Verdict rule** | The property-check rule, measurement by measurement; a failure names the measurement. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | Conservative Admissibility over worst-case plausible bounds (RFC-2 §2.8). |
| **What the property does not establish** | Measurements the port does not list. That the stale value is left out of the interpretation: only the disposition is read. Which mechanism produced the disposition (REG-STATE-005 and -012 have no check for that reason). |
| **Faulty double** | `_Governed` with `admits_unknown`, `admits_stale`, `admits_contradiction`, `defaults_a_missing_limit`, `confidence_widens` or `low_confidence_rescues`: each fails its own check and no other. |

## Rows

- **Attached rows (primary):** CT-R4-015, REG-STATE-001, REG-STATE-002, REG-STATE-003, REG-STATE-004, REG-STATE-005, REG-STATE-010, REG-STATE-012, REG-STATE-013, REG-STATE-015, REG-STATE-025
- **Secondary rows (counted nowhere):** CT-R2-005
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R4-015; REG-STATE-001; REG-STATE-002; REG-STATE-003; REG-STATE-004; REG-STATE-005; REG-STATE-010; REG-STATE-012; REG-STATE-013; REG-STATE-015; REG-STATE-025. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Yes: six property checks on degraded evidence.
