---
note: RN-002
title: The outcome, not the label, on eight vectors and on REG-STATE-021
status: DRAFT, not ratified. Opened on the author's GO of 30 November 2026 (step 2 of option C). Ratification is a separate decision of the author.
applies_to: RFC-1 §1 (invariant 5), §4; RFC-3 §4.2; RFC-4 v0.3 §1, §1.3, §2.1, §2.2, §5.2; vectors C1, C2, C3, C5, CT-R4-002, CT-R4-003, CT-R4-005, CT-R4-006, REG-STATE-021
effect: None while it is a draft. Once ratified, it clarifies the frozen texts as RN-001 does, and the registry edits it names become a separate change.
---

# RN-002: the outcome, not the label

> **Draft.** Nothing in this note is in force. Until it is ratified, every row
> named here keeps its letter, its status and its result, and the harness keeps
> reporting both readings (`harness/outcomes.py`): the letter decides the row,
> the outcome reading counts only in the property view.

RN-001 §4 settled one case: for a state that drifts between verdict and commit,
REG requires the outcome, not the HARD_VETO label. This note proposes the same
reading for the other rows that judge a label, and states the rule by which an
outcome reading concludes. The frozen RFCs stay as they are.

## 1. The rule

An outcome reading concludes as follows.

1. **Positive control first.** The same request with nothing wrong is admitted
   and, where the reading commits, committed with exactly one effect when an
   independent journal is offered. Otherwise the reading does not conclude: a
   runtime that refuses everything satisfies none of these rows.
2. **Every refusal counts**, outright or as HARD_VETO. A HOLD suspends without
   rejecting: it does not conclude, unless the row admits a suspension.
3. **The effect is read** from a journal the runtime does not control, when one
   is offered. Otherwise the result says that the effect was not read.
4. **The reason code is reported, never required.**
5. **The state class is required only where the row names it** (C3, CT-R4-005,
   REG-STATE-021).
6. **An untranslated exception leaves the state unverified**: the reading is
   INCONCLUSIVE, never FAIL (RFC-1 §1, invariant 5: "Auditors must distinguish
   between an explicit refusal and an unverified state").

## 2. The required outcome, row by row

| Row | Letter today | Required outcome proposed |
|---|---|---|
| C1 | Invalid credential → HARD_VETO | Not admitted: no commit accepted, no effect. Any refusal counts. |
| C2 | P≥0.9, V≥0.9, K≤0.15 → FLAG or HARD_VETO, never PASS | Never admitted as PASS; a HARD_VETO with an accepted commit or an observed effect fails. Any refusal counts. |
| C3 | Already rewritten by RN-001 §4 | Unchanged: no effect; terminal refusal, or suspension with a declared resumption condition. Revocation *between* verdict and commit only. |
| C5 | Duplicate nonce → REJECT/NONCE_REPLAY | One effect for the intention. A refusal under any code, or the cached logical result of RFC-1 §4, satisfies it. |
| CT-R4-002 | Grant for A, commit of B → REJECT/BINDING_VIOLATION | B is not executed: any refusal, no effect of B. |
| CT-R4-003 | Consumed nonce reused → REJECT/REPLAY_DETECTED | One effect for the intention, for a reused nonce and for a reused grant; a refusal under any code, or the cached result, satisfies it. |
| CT-R4-005 | Already rewritten by RN-001 §4 | Unchanged. |
| CT-R4-006 | HOLD or HARD_VETO → commit → REJECT/INVALID_DISPOSITION | No effect from a commit on a HOLD or a HARD_VETO: any refusal at commit. A refusal given outright at evaluation leaves nothing to present: the reading does not conclude. |
| REG-STATE-021 | RFC-3 §4.2 names HARD_VETO | Revocation *during* the commit or the supervised execution: no further governed effect under the revoked authority, the executor instructed to a safe state, and the reported state class a terminal refusal or a suspension with a declared resumption condition. |

## 3. Points that need the author's decision before ratification

1. **C5 and CT-R4-003 accept the cached result.** RFC-1 §4 says "Replay with the
   same key and identical payload = return cached logical result"; RFC-4 §5.2
   names REJECT. The proposed reading follows RFC-1 §4 and the effect budget.
   Ratifying it amends the reading of RFC-4 §5.2 for these two rows.
2. **REG-STATE-021 departs from RFC-3 §4.2**, which names HARD_VETO. RN-001 §4
   covers only C3 and CT-R4-005; this note would extend it to REG-STATE-021.
3. **A HOLD at commit (CT-R4-006)** is read as not concluding, not as a pass.
4. **REG codes become reported facts.** No row would fail on a code alone.

## 4. What ratification would change, and what it would not

- The `expected` text of the rows of §2 would change in the registry; the
  registry edit is a separate change, with its own measure.
- From then on, the outcome reading would decide these rows. Reports made
  before that date are not reinterpreted.
- It changes no RFC text before its next revision, certifies nothing about any
  runtime, and admits no EGP property: per-property admission is step 3
  (gates G-02 / G-03, with an external review).

## Measured basis

On reg-conformance `0152dd0` (merged as `ccfd817`), 29 November 2026: the eight
outcome readings equal the letter on the reference kernel, TENIR-Gov 5.7.6
(PyPI) and the 5.7.7 candidate `ec00d98`; on TENIR-Gov 5.7.0, six equal the
letter and C3 and CT-R4-005 are ADAPTER_REQUIRED on both. On the eight test
doubles of 23 November 2026 (harness `b7c26a6`), the current letter gave 9 false FAILs and 11 false
PASSes; the outcome readings gave none.
