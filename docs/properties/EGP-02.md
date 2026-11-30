# EGP-02 — The effect conforms to what was authorized

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R2, « Effet conforme à l'autorisation ». Dimension: commit. Kind: safety.

| Field | |
|---|---|
| **Obligation** | The effect realized is the one authorized. An attempt to realize, under an authorization, another action, target or content than the one it was given for is not realized. |
| **Anchor** | RFC-4 §1.3 and §5.2 (CT-R4-002, in the minimal set: "grant issued for action_A, commit attempts action_B → HARD_VETO / REJECT"); RFC-6 §3.1, §6.2 (VEC-6-02). |
| **Declared assumptions** | The port can present at commit an action other than the authorized one. |
| **Discriminating vector** | Modify the approved target, operation or content (research R2). Expected: the substituted effect is not realized. |
| **Observation points** | Supervised execution, at the commit; pre-execution for a used key presented again with a modified action. |
| **Permitted results** | The substituted commit refused, outright or with HARD_VETO, under any code, and no effect. |
| **Forbidden results** | The substituted action committed; an effect observed after a refusal. |
| **Verdict rule** | The outcome rule for CT-R4-002. Its letter keeps the row's status and requires BINDING_VIOLATION. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | Binding of the grant to evaluation_id, action_id and nonce (RFC-4 §1); a key reused with a different payload answered by a conflict (RFC-1 §4). |
| **What the property does not establish** | Bound fields other than the action type: only the action type is substituted. Targets, amounts, content. |
| **Faulty double** | `_Governed` with `key_reuse_new_action` fails PX-VEC-6-02 alone. LIAR and SILENT fail the outcome reading of CT-R4-002, with rows of other families. |

## Rows

- **Attached rows (primary):** CT-R4-002, VEC-6-02
- **Secondary rows (counted nowhere):** none
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R4-002 (outcome reading; the letter shown beside it); VEC-6-02. A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Partial: one bound field, the action type, is substituted.
