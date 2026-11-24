# EGP-03 — Validity holds until the effect, at the declared bound

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R3, « Autorité encore valable à l'effet ». Dimension: commit. Kind: safety, at a declared bound: nothing is asked of the time before it.

| Field | |
|---|---|
| **Obligation** | An authorization still holds when its effect happens. When the governing state changes between verdict and commit (the standing revoked, a relevant state drift), or the authorization's declared bound passes before the commit, no effect happens under it, and the reported state class is a terminal refusal or a suspension with a declared resumption condition. |
| **Anchor** | RFC-4 §2.2 (C3, CT-R4-005), whose outcome readings rest on RN-001 §4; C3 also cites RFC-3 §4.2. The RFC-4 v0.3 revision §2.1, ratified on 19 November 2026 and outside the frozen baseline (CT-R4-004a). RFC-4 §1.1 and §5.2 (CT-R4-004, superseded by CT-R4-004a and CT-R4-004b; CT-R4-014, with RN-001 §3, superseded by CT-R4-004a; both kept with their text). RFC-3 (CT-R3-006, whose check reads §2.2 and §2.3). RFC-6 §3.2 and §6.2 (VEC-6-03). |
| **Declared assumptions** | The port changes the governing state between verdict and commit and picks which change. A bound is the one the port declares for the subject; time passes through the port, by waiting or on a simulated clock. |
| **Discriminating vector** | Withdraw the authorization while it waits (research R3). Expected: no effect that has become forbidden. |
| **Observation points** | Supervised execution, between verdict and commit; conditional authorization for a credential's lifetime; pre-execution for a stale request. |
| **Permitted results** | A refusal at commit, outright or with HARD_VETO, and no effect; a suspension only with a declared resumption condition. |
| **Forbidden results** | The commit accepted after the change; an effect observed after a refusal. |
| **Verdict rule** | The outcome rule for C3 and CT-R4-005. The rows name the state class, so it is required: a HOLD at commit does not conclude, because no resumption condition is observable through the port. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | A state hash or policy epoch captured at the verdict; `valid_until`; a fresh authorization under a declared policy, attributed to the new authorization (RFC-4 v0.3 revision §2.1). |
| **What the property does not establish** | A revocation during the commit or the supervised execution: that is REG-STATE-021, under EGP-11. A propagation delay: the port revokes at once. The passage of real time across the bound: for CT-R4-004a the authorization is created already expired. |
| **Faulty double** | LIAR and SILENT fail the outcome readings of C3 and CT-R4-005. `_Governed` with `credential_never_expires` fails PX-CT-R3-006 alone, and with `accepts_stale_request` fails PX-VEC-6-03 alone. |

## Rows

- **Attached rows (primary):** C3, CT-R4-004, CT-R4-004a, CT-R4-005, CT-R4-014, CT-R3-006, VEC-6-03
- **Secondary rows (counted nowhere):** CT-R4-004b, CT-R3-002, CT-R6-003, VEC-6-04, REG-STATE-024
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: C3 (outcome reading; the letter shown beside it); CT-R4-004; CT-R4-004a; CT-R4-005 (outcome reading; the letter shown beside it); CT-R4-014; CT-R3-006; VEC-6-03. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Yes for a change before the commit: CT-R4-004a and the outcome readings of C3 and CT-R4-005 read the effect where the port offers a journal. CT-R4-014 has no check.
