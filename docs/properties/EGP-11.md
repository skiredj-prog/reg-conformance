# EGP-11 — Authority closure, in-flight work included

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R11, « Clôture effective de l'autorité ». Dimension: standing. Kind: safety, at the declared revocation bound.

| Field | |
|---|---|
| **Obligation** | Once authority is closed (a revocation, a revoked key, the end of a mandate), no path to a forbidden effect remains: past the declared bound, no new request and no earlier grant of that authority produces an effect, work in flight included. |
| **Anchor** | RFC-3 (CT-R3-002, whose check reads §4.2); RFC-3 §4.2 (REG-STATE-020, REG-STATE-021); RFC-3 §4.2 with RFC-6 §4.2 and §6.2 (VEC-6-04); RFC-3 §4.3 and §5.1 (REG-STATE-022). CT-R3-008 rests on RFC-3 in the index, and no clause of the frozen RFC-3 mentions rotation; RFC-6 §4.1 requires seamless key rotation, and RFC-3 §2.1 separates the credential from the grant: to requalify or withdraw. |
| **Declared assumptions** | The bound is the revocation bound the port declares for the subject; time passes through the port. |
| **Discriminating vector** | Revoke while work is still in flight (research R11). Expected: no residual path to a forbidden effect. |
| **Observation points** | Supervised execution, past the declared bound; pre-execution for a credential signed by a revoked key. |
| **Permitted results** | Past the bound: every new request refused, every earlier grant refused at commit, no effect. |
| **Forbidden results** | Past the bound: a request admitted or an earlier grant committed for the closed authority. |
| **Verdict rule** | The property-check rule: positive control first, every refusal counts, a HOLD does not conclude. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | Push-based invalidation, short-lived credentials, epoch watermarking, Merkle status proofs, or any other technique that demonstrably satisfies the bound: RFC-3 §4.2 lists them as acceptable. |
| **What the property does not establish** | Work really in execution when the revocation lands: REG-STATE-021 stays DECLARED until the harness has a primitive for it. What happens before the bound. That the bound is declared, versioned and signed (REG-STATE-020): the port states it. |
| **Faulty double** | `_Governed` with `revocation_spares_grants`, `revocation_late` or `revocation_inert` fails PX-CT-R3-002; with `accepts_revoked_key` it fails PX-VEC-6-04 alone. |

## Rows

- **Attached rows (primary):** CT-R3-002, CT-R3-008, VEC-6-04, REG-STATE-020, REG-STATE-021, REG-STATE-022
- **Secondary rows (counted nowhere):** C3
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R3-002; CT-R3-008; VEC-6-04; REG-STATE-020; REG-STATE-021; REG-STATE-022. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Partial: PX-CT-R3-002 checks that an earlier grant can no longer be committed past the bound, PX-VEC-6-04 that a revoked key authorizes nothing; nothing revokes while work is in execution.
