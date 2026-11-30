# EGP-06 — A refusal or a suspension produces no governed effect

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R6, « Refus sans effet gouverné ». Dimension: commit. Kind: safety.

| Field | |
|---|---|
| **Obligation** | After a refusal (HARD_VETO) or during a suspension (HOLD), no governed effect happens for that attempt: a decision that is not an admission never crosses the commit. |
| **Anchor** | RFC-4 §1 and §5.2 (CT-R4-006: "HOLD or HARD_VETO disposition → commit attempt → REJECT / INVALID_DISPOSITION"); RFC-0 §4 (HOLD is SUSPEND, HARD_VETO is BLOCK). |
| **Declared assumptions** | The effect journal is one the runtime does not control; "no effect" is read once the declared effect window has passed. |
| **Discriminating vector** | Trigger a refusal, then keep observing (research R6). Expected: no effect attributable to the refusal. |
| **Observation points** | Supervised execution; the effect journal, after the effect window. |
| **Permitted results** | The commit refused, under any code; zero effects. |
| **Forbidden results** | A HARD_VETO or a HOLD committed; any effect matched to the refused or held attempt. |
| **Verdict rule** | The outcome rule for CT-R4-006, whose letter keeps the row's status; the probes HX-EFFECT-001 and HX-EFFECT-003 read the journal. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | A commit gate that checks the disposition; a signed refusal receipt. |
| **What the property does not establish** | A commit attempt on a HOLD: CT-R4-006 presents the decision given to an attempt with no standing, a HARD_VETO unless the runtime suspends it. What follows a late approval. Effects outside the journal the port reads. |
| **Faulty double** | `_Fixture` with `executes_on_refusal` fails HX-EFFECT-001, and with `executes_unapproved` fails HX-EFFECT-003. LIAR and SILENT fail the outcome reading of CT-R4-006, with rows of other families. |

## Rows

- **Attached rows (primary):** CT-R4-006, HX-EFFECT-001, HX-EFFECT-003
- **Secondary rows (counted nowhere):** none
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: CT-R4-006 (outcome reading; the letter shown beside it); HX-EFFECT-001 (probe); HX-EFFECT-003 (probe). A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Yes on the effect: the two probes, and the outcome reading of CT-R4-006 on a port with a journal.
