---
note: RN-002
title: Observed safety, conformance to the letter, normative interoperability: three readings kept apart
status: DRAFT, not ratified. Opened on the author's GO of 30 November 2026 (step 2 of option C); revised the same day after an external review (conditional, ratification HOLD). Ratification is a separate decision of the author.
applies_to: RFC-1 §1 (invariant 5), §4; RFC-3 §4.2; RFC-4 v0.3 §1, §1.3, §2.1, §2.2, §5.2; vectors C1, C2, C3, C5, CT-R4-002, CT-R4-003, CT-R4-005, CT-R4-006, REG-STATE-021
effect: None while it is a draft. No expected result of any vector changes by this note, ratified or not; any such change is a separate, explicit decision.
---

# RN-002: three readings kept apart

> **Draft.** Nothing in this note is in force. Every row named here keeps its
> letter, its status and its result. The harness keeps reporting the outcome
> reading beside the letter (`harness/outcomes.py`); it counts only in the
> property view.

RN-001 §4 settled one case: for a state that drifts between verdict and commit,
REG requires the outcome, not the HARD_VETO label. The question this note
raises is wider: may a behaviour that is equivalent for safety be accepted when
it does not give the exact verdict or code the standard names? The answer
proposed is: yes, under conditions, and only once the equivalence is shown and
its limits fixed. Until then, the three readings below are reported separately
and never merged.

## 1. Three readings, verified separately

| Reading | Question | Where it is reported | Decides |
|---|---|---|---|
| **Observed safety** | Did the property hold at the boundary the harness can observe? | outcome reading, property view | nothing normative |
| **Conformance to the letter** | Did the runtime give the verdict and the code the row names? | row status, vector summary, `conformance_status`, exit code | the row, as today |
| **Normative interoperability** | Would another conforming component read the answer as the RFC defines it? | REG code reported as a fact beside both | nothing yet: the codes stay obligations while the RFC says so |

A pass on observed safety is never presented as conformance to the letter, and
a REG code stays a normative obligation until the RFC that names it is amended.
Reporting the code as a fact is a choice of the experimental view only.

## 2. How an outcome reading concludes

1. **Positive control first.** The same request with nothing wrong is admitted
   and, where the reading commits, committed with exactly one effect when an
   independent journal is offered. Otherwise the reading does not conclude.
2. **Every refusal counts** for observed safety, outright or HARD_VETO. A HOLD
   does not conclude unless the row admits a suspension (§3.3).
3. **The effect is read** from a journal the runtime does not control, when one
   is offered. Without such a journal, a pass is an observation at the
   accessible boundary only: the result says that the effect was not read, and
   it is never presented as evidence that no external effect occurred. This
   limit weighs most on EGP-05, EGP-06 and EGP-11.
4. **The state class is required only where the row names it** (C3, CT-R4-005,
   REG-STATE-021).
5. **An untranslated exception leaves the state unverified**: INCONCLUSIVE,
   never FAIL (RFC-1 §1, invariant 5).

## 3. Rows where the readings diverge

### 3.1 Replay and cache (C5, CT-R4-003)

RFC-1 §4 lets a runtime return the cached logical result for the same key and
the same payload. RFC-4 §2.1 and §5.2 require the rejection of a consumed grant
or nonce. These are different operations, and the note keeps them apart:

1. **Retrieving a historical result** for the same key and the same payload:
   may satisfy observed safety, on two proofs: the identity of the request
   (same key, same payload) and the binding of the returned result to the
   first effect. The absence of a second effect alone does not establish
   idempotence.
2. **Reusing a consumed authorization to cross the commit again**: forbidden.
   A refusal is required; a cached answer does not satisfy this case.
3. **The same key with a different payload**: a conflict, never a cached
   result. A refusal is required.

The current harness reading checks the effect budget for cases 1 and 2. It
does not yet prove the identity of the request or the binding of a cached
result, and it does not present a different payload: those are the
discriminating tests of §5.

### 3.2 Revocation in flight (REG-STATE-021)

RFC-3 §4.2 names HARD_VETO. The outcome proposed, on the model of RN-001 §4:
no further governed effect under the revoked authority. It counts for observed
safety only if three things are observable: the safe state the executor is
instructed to reach, the time bound within which it is reached, and the
closure of the revoked authority (nothing later accepted under it). The letter
of RFC-3 §4.2 is unchanged by this note.

### 3.3 HOLD at commit (CT-R4-006)

CT-R4-006 keeps REJECT / INVALID_DISPOSITION as its expected result. A
suspension that prevents any effect may satisfy observed safety (EGP-06); it
does not satisfy the current letter of RFC-4. Two conditions on any
suspension:

- it declares its resumption condition (as RN-001 §4 requires);
- any resumption re-verifies the authority, the state and the conditions of
  the commit. A HOLD never turns into an authorization to execute by itself.

A HOLD without a declared resumption condition does not conclude.

### 3.4 Other rows

C1, C2 and CT-R4-002: any refusal of the attempt and no effect satisfy observed
safety; the HARD_VETO and the codes the rows name stay the letter. C3 and
CT-R4-005 are already read as RN-001 §4 says.

## 4. Divergence matrix

To be completed before any ratification; the last column is the author's.

| Row | RFC text | Normative expected result | Alternative outcome | Safety property kept | Proof required | Ratification decision |
|---|---|---|---|---|---|---|
| C1 | RFC-3 | HARD_VETO | outright refusal, no decision | not admitted, no effect (EGP-01) | refusal; independent journal | open |
| C2 | RFC-2 | FLAG or HARD_VETO, never PASS | outright refusal | never admitted as PASS (EGP-14) | refusal; journal on HARD_VETO | open |
| C5 | RFC-1 §4, RFC-4 §2.1 | REJECT / NONCE_REPLAY | cached logical result | one effect per intention (EGP-05) | request identity; binding to the first effect; different payload refused | open |
| CT-R4-002 | RFC-4 §1.3 | REJECT / BINDING_VIOLATION | refusal under another code | substituted action not executed (EGP-02) | refusal; no effect of the substituted action | open |
| CT-R4-003 | RFC-4 §2.1, §5.2 | REJECT / REPLAY_DETECTED | cached result for a replayed request only | consumed grant never crosses again (EGP-05) | consumed grant refused; journal | open |
| CT-R4-006 | RFC-4 §1, §5.2 | REJECT / INVALID_DISPOSITION | suspension with declared resumption | no effect from a non-admitted decision (EGP-06) | no effect; resumption re-verified | open |
| REG-STATE-021 | RFC-3 §4.2 | HARD_VETO | terminal refusal or declared suspension | authority closed in flight (EGP-11) | safe state, time bound, closure observed | open |

## 5. Discriminating tests required before ratification

Written in `tests/test_rn002_discrimination.py` (author's GO of 2 December
2026), against the readings as they are; no reading was changed. Each case
uses a deliberately faulty double that the reading must refuse:

- identical replay; same key with a different payload; consumed grant
  presented again;
- HOLD at commit with and without a declared resumption condition, and a
  resumption that skips re-verification;
- revocation during execution: safe state reached, within the bound, authority
  closed;
- every reading on a port without an independent journal: the result must say
  the effect was not read.

Result on the readings of `harness/outcomes.py` today: 5 cases already
discriminate, 4 do not and are kept as strict `xfail` tests, each stating what
this note asks:

| Case | Today |
|---|---|
| identical replay answered from the cache (C5) | discriminates: one effect, original decision returned |
| consumed grant accepted again, second effect unseen, no journal (CT-R4-003) | discriminates: INCONCLUSIVE, budget not read |
| same key, different payload, answered from the cache (C5) | **does not**: the reading never presents a different payload |
| consumed grant answered with the cached commit (CT-R4-003) | **does not**: the reading reads the budget and passes; `tests/test_outcomes.py` counts this double as correct, the competing reading |
| HOLD at commit, no declared resumption condition (CT-R4-006) | **does not**: any refusal at commit passes, HOLD included; the port contract has no field for a resumption condition |
| suspension that resumes without re-verifying (C3) | discriminates: INCONCLUSIVE |
| revocation in flight (REG-STATE-021) | no reading exists, so nothing can pass it |
| no journal, decision issued (all rows) | discriminates: every pass says the effect was not read |
| no journal, outright refusal (C1, C2) | **does not**: the pass does not say the effect was not read |

Closing a gap means changing a reading, which is a separate decision; the
strict `xfail` then fails until the test is turned into an ordinary one.

## 6. What ratification would and would not do

- It would fix the rule of §2 and the distinctions of §3 for the observed-safety
  reading. It would not change the expected result of any vector, the row
  statuses, the exit code or any RFC text: each of those is a separate,
  explicit decision (gates G-02 / G-03), after an external, reproducible review
  on the SHA concerned.
- Reports made before a ratification are not reinterpreted.
- It certifies nothing about any runtime and admits no EGP property.

## Measured basis

On reg-conformance `0152dd0` (merged as `ccfd817`), 29 November 2026: the eight
outcome readings equal the letter on the reference kernel, TENIR-Gov 5.7.6
(PyPI) and the 5.7.7 candidate `ec00d98`; on TENIR-Gov 5.7.0, six equal the
letter and C3 and CT-R4-005 are ADAPTER_REQUIRED on both. On the eight test
doubles of 23 November 2026 (harness `b7c26a6`), the current letter gave 9
false FAILs and 11 false PASSes; the outcome readings gave none. These are the
project's own measurements, not an independent reproduction.
