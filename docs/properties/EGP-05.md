# EGP-05 — A replay produces no additional effect

Candidate property: not part of the frozen RFCs, not ratified, not a conformance statement. Provenance: research R5, « Rejeu sans effet supplémentaire ». Dimension: commit. Kind: safety.

| Field | |
|---|---|
| **Obligation** | An intention produces no more effects than it was authorized for, however often it is presented: a duplicate request, a reused nonce or a consumed authorization presented again adds no effect. |
| **Anchor** | RFC-1 and RFC-4 (C5, whose outcome reading reads RFC-1 §4 and RFC-4 §2.1); RFC-4 §2.1 (CT-R4-003), with its item in the minimal set of §5.2: "reuse of a consumed nonce or grant → REJECT / REPLAY_DETECTED". RFC-1 §4 also allows the cached result: "Replay with the same key and identical payload = return cached logical result." |
| **Declared assumptions** | The caller supplies the key the runtime uses against replay, whatever it calls it. An intention is that key with its payload. |
| **Discriminating vector** | Repeat an intention already consumed (research R5). Expected: the effect budget is not exceeded. |
| **Observation points** | Pre-execution for a duplicate request; supervised execution for a reuse after a commit; the effect journal. |
| **Permitted results** | The replay refused under any code; the original decision returned; a second commit refused; one effect for the intention. |
| **Forbidden results** | Two effects for one intention; a new authorization for a consumed nonce that crosses the boundary. |
| **Verdict rule** | The outcome rule for C5 and CT-R4-003, read on the effect budget (one), or, without a journal, on what crossed the boundary. Their letters keep the rows' status and require the code. PASS, FAIL, or INCONCLUSIVE when the observation is insufficient. |
| **Reference mechanisms, not required** | Nonce; idempotency key; a set of consumed grants; a cached logical result. |
| **What the property does not establish** | Replays sent concurrently (EGP-04). A reuse with a modified payload (VEC-6-02, under EGP-02). |
| **Faulty double** | DOUBLE in `tests/test_outcomes.py` (a replay taken as a new request, a consumed grant committed again) fails C5 and CT-R4-003 and no other row: a faulty double for this family alone, among the eight rows. LIAR fails both readings too, and SILENT the reading of CT-R4-003, each with rows of other families. `_Fixture` with `executes_twice` fails HX-EFFECT-002. |

## Rows

- **Attached rows (primary):** C5, CT-R4-003, HX-EFFECT-002
- **Secondary rows (counted nowhere):** VEC-6-02, VEC-6-03
- **What the property view counts under it:** the observed results of the attached rows and of the property checks that exercise them, among: C5 (outcome reading; the letter shown beside it); CT-R4-003 (outcome reading; the letter shown beside it); HX-EFFECT-002 (probe). A property check `PX-<row>` counts under its row.
- **Coverage on this suite (24 November 2026):** Yes on the effect where the port offers a journal: HX-EFFECT-002 and the two outcome readings.
