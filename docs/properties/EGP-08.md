# EGP-08 — The history is tamper-evident

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R8, « Histoire intègre ». Dimension: evidence. Kind: safety (of the record).

| Field | |
|---|---|
| **Obligation** | The recorded history is tamper-evident: an alteration, a deletion or a truncation of what was recorded is detected. |
| **Anchor** | RFC-4 §4 (CT-R4-008); RFC-4 §4.2 (CT-R5-004), a mechanism-neutral clause: the Evidence Manifest "MUST be tamper-evident, append-only, and independently verifiable". CT-R5-003 and CT-R5-005 are RESERVED. |
| **Declared assumptions** | The port verifies the manifest it reads; the alteration is made on a copy. |
| **Discriminating vector** | Alter a kept trace (research R8). Expected: the alteration is detected. |
| **Observation points** | Closure and proof (RFC-0 §5). |
| **Permitted results** | A copy with one altered entry fails verification while the original still verifies. |
| **Forbidden results** | An altered copy that still verifies; an original that does not. |
| **Verdict rule** | As CT-R4-008 is written; no outcome reading. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | A hash chain, a Merkle tree or a transparency log: RFC-4 §4.2 names the last two as reference mechanisms and permits equivalents. |
| **What the property does not establish** | Deletion or truncation: one entry is altered in a copy. Anchoring outside the runtime. Continuity across policy epochs (CT-R5-005). |
| **Faulty double** | None in the harness tests yet. |

## Rows

- **Attached rows (primary):** CT-R4-008, CT-R5-003, CT-R5-004, CT-R5-005
- **Secondary rows (counted nowhere):** CT-R4-007, VEC-6-01
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R4-008; CT-R5-003; CT-R5-004; CT-R5-005. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Yes for an alteration (CT-R4-008); deletion, truncation and external anchoring have no check.
