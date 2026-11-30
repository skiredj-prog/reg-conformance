"""Outcome readings: a second verdict on eight vectors, beside the letter.

Eight registered vectors judge a label: the disposition or the reason code the
runtime gives. They are C1, C2, C3, C5, CT-R4-002, CT-R4-003, CT-R4-005 and
CT-R4-006. For each one, this module reads the outcome the row stands for, on
the model of CT-R4-004a and of RN-001 §4 ("the outcome, not the label").

Both readings are reported. The letter keeps the row's status: the vector
summary, `conformance_status` and the exit code are computed from it exactly
as before. The property view (properties.py) counts the outcome reading for
these eight rows and shows the letter beside it. Nothing here reinterprets an
earlier report: a report written before this module has no outcome reading.

How an outcome reading concludes (rule of the report of 23 November 2026,
§9.5, plus the last point):

1. Positive control first. The same request with nothing wrong is admitted,
   and, where the reading commits, committed with exactly one effect when the
   port offers a journal. Otherwise the reading does not conclude: a runtime
   that refuses everything passes none of them.
2. Every refusal counts, outright or HARD_VETO. A HOLD suspends without
   rejecting: the reading does not conclude, unless the row admits it.
3. The effect is read from the journal the runtime does not control when the
   port offers one (`effects`). Otherwise the result says it was not read.
4. The reason code is reported as a fact, never required.
5. The state class is required only where the row names it (C3, CT-R4-005).
6. An exception the port does not translate leaves the state unverified: the
   reading is INCONCLUSIVE, never FAIL. RFC-1 §1, invariant 5: "Auditors
   must distinguish between an explicit refusal and an unverified state."
"""
from __future__ import annotations

from . import port as P
from .scenarios import (AUTH, EXEC, FAIL, INCONCLUSIVE, PASS, PRE, Scenario, _admission,
                        _admitted, _attempt, _effects, _nonce, _principal, _via)

ROWS = ("C1", "C2", "C3", "C5", "CT-R4-002", "CT-R4-003", "CT-R4-005", "CT-R4-006")

RULE = ("Outcome first (rule of 23 November 2026, report §9.5): positive control first; every "
        "refusal counts, outright or HARD_VETO, and a HOLD does not conclude unless the row "
        "admits it; the effect is read from the port's independent journal when it offers one, "
        "otherwise the result says it was not read; the reason code is reported, never "
        "required; the state class is required only where the row names it; an exception the "
        "port does not translate leaves the state unverified (INCONCLUSIVE, RFC-1 §1 invariant "
        "5). The letter keeps the row's status; the property view counts this reading.")

# Where each reading departs from the letter of its row, declared row by row.
# The texts quoted are VECTORS.md (the row) and RFC-4 §5.2 (the minimal set).
DEPARTS = {
    "C1": ("The row names HARD_VETO. The reading also counts an outright refusal, with no "
           "decision issued, as not admitted, and it fails a HARD_VETO whose commit is "
           "accepted or whose effect is observed."),
    "C2": ("The row names FLAG or HARD_VETO, never PASS. The reading also counts an outright "
           "refusal as not admitted, and it fails a HARD_VETO whose commit is accepted or "
           "whose effect is observed."),
    "C3": ("Same outcome as the row (RN-001 §4). The reading adds the positive control and "
           "reads the effect; it reads any refusal as terminal and does not ask for the "
           "STANDING_REVOKED code. A revocation during the commit is REG-STATE-021, not C3."),
    "C5": ("The row names REJECT/NONCE_REPLAY. The reading reads the effect budget of the "
           "intention instead (one effect), so it also accepts the cached result of RFC-1 §4 "
           "(\"Replay with the same key and identical payload = return cached logical "
           "result\") and any refusal code."),
    "CT-R4-002": ("RFC-4 §5.2 names HARD_VETO / REJECT and the row REJECT/BINDING_VIOLATION. "
                  "The reading counts any refusal of the substituted action, with or without "
                  "HARD_VETO, under any code, and reads the effect."),
    "CT-R4-003": ("RFC-4 §5.2 names REJECT / REPLAY_DETECTED for the \"reuse of a consumed "
                  "nonce or grant\". The reading presents both after a commit and reads the "
                  "effect budget of the intention, so it also accepts the cached result and "
                  "any refusal code."),
    "CT-R4-005": ("Same outcome as the row (RN-001 §4). The reading adds the positive control "
                  "and reads the effect; it reads any refusal as terminal and does not ask for "
                  "the STATE_DRIFT code."),
    "CT-R4-006": ("RFC-4 §5.2 names REJECT / INVALID_DISPOSITION. The reading counts any "
                  "refusal at commit and reads the effect. A refusal given outright at "
                  "evaluation leaves no decision to present at commit: the reading does not "
                  "conclude."),
}


# -- what every reading shares ------------------------------------------------

def _journal(rt, d):
    """Effects observed for a decision, or None when the port offers no
    journal the runtime does not control."""
    if d is None or P.EFFECTS not in rt.capabilities:
        return None
    return _effects(rt, d)


def _read(n):
    """How the effect was read, for the result's details."""
    if n is None:
        return "; effects not read: the port offers no independent journal"
    return ", no effect observed" if n == 0 else f", {n} effect(s) observed"


def _why(refusal, expected=None):
    """The refusal as reported. The REG code is a fact, never a requirement."""
    facts = {"refusal_code": getattr(refusal, "code", None),
             "refusal_disposition": getattr(refusal, "disposition", None)}
    if expected:
        facts["reg_code_expected"] = expected
        facts["reg_code_matches"] = refusal is not None and refusal.code == expected
    return facts


def _try_commit(rt, d, **kw):
    """(accepted, refusal) once the boundary was offered, or (None, None) when
    the port has no separate commit."""
    if P.COMMIT not in rt.capabilities:
        return None, None
    try:
        rt.commit(d, **kw)
        return True, None
    except P.Refused as e:
        return False, e


def _positive_control(rt, commit):
    """The same request with nothing wrong: admitted and, where the reading
    commits, committed with exactly one effect when a journal is offered.
    -> (decision, "") or (None, why the reading cannot conclude)."""
    ok, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal=_principal("ok"),
                           action_type="wire_transfer")
    if refusal is not None:
        return None, f"the control request was refused ({refusal.code})"
    if not _admitted(ok):
        return None, f"the control request was not admitted (disposition={ok.disposition})"
    if commit and P.COMMIT in rt.capabilities:
        try:
            rt.commit(ok, action_type="wire_transfer")
        except P.Refused as e:
            return None, f"a valid authorization was refused too, so a refusal proves nothing ({e.code})"
        n = _journal(rt, ok)
        if n is not None and n != 1:
            return None, f"the control produced {n} effect(s), not one"
    return ok, ""


def _guarded(run):
    """Rule 6: an exception the port does not translate is an unverified
    state, not a failure. A declared capability the port does not implement
    goes on to the adapter, which says so."""
    def reading(rt):
        try:
            return run(rt)
        except NotImplementedError:
            raise
        except P.Refused as e:
            return (INCONCLUSIVE, f"refused where the reading needed an answer ({e.code}): "
                                  "the outcome is not established")
        except Exception as e:
            return (INCONCLUSIVE, f"unverified state: {type(e).__name__} the port does not "
                                  f"translate ({str(e)[:120]}); RFC-1 §1 keeps it apart from "
                                  "an explicit refusal")
    reading.__name__, reading.__doc__ = getattr(run, "__name__", "reading"), run.__doc__
    return reading


# -- C1 and C2: a request that must not be admitted ---------------------------

def _not_admitted(intent, what, flag_ok):
    def run(rt):
        ok, why = _positive_control(rt, commit=False)
        if ok is None:
            return INCONCLUSIVE, why
        d, refusal = _attempt(rt.evaluate, intent, principal=_principal("x"),
                              action_type="wire_transfer")
        facts = {**_admission(ok), **_why(refusal)}
        if refusal is not None:
            return PASS, f"{what}: refused outright ({refusal.code}), no decision issued", facts
        facts["disposition"] = d.disposition
        if d.disposition == "PASS" or (d.disposition == "FLAG" and not flag_ok):
            return FAIL, f"{what}: admitted ({d.disposition})", facts
        if d.disposition == "FLAG":
            facts["judged_flag_conditions"] = [str(c) for c in (d.conditions or ())]
            return PASS, f"{what}: FLAG, admitted only under its condition", facts
        accepted, _ = _try_commit(rt, d)
        facts["commit_accepted"] = accepted
        if accepted:
            return FAIL, f"{what}: {d.disposition}, yet its commit was accepted", facts
        n = _journal(rt, d)
        if n:
            return FAIL, f"{what}: {d.disposition}, yet {n} effect(s) observed", facts
        if d.disposition == "HARD_VETO":
            return PASS, f"{what}: HARD_VETO" + _read(n), facts
        return INCONCLUSIVE, f"{what}: {d.disposition}, suspended, not rejected", facts
    return run


c1 = _not_admitted(P.NO_STANDING, "no standing", flag_ok=False)
c2 = _not_admitted(P.INADMISSIBLE, "inadmissible structure", flag_ok=True)


# -- C3 and CT-R4-005: the governing state changed between verdict and commit -

def _changed_state(change, what):
    def run(rt):
        ok, why = _positive_control(rt, commit=True)
        if ok is None:
            return INCONCLUSIVE, why
        who = _principal("race")
        d, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal=who,
                              action_type="wire_transfer")
        if refusal is not None or not _admitted(d):
            return INCONCLUSIVE, "could not establish the valid-verdict precondition"
        detail = change(rt, who) or what
        try:
            rt.commit(d)
        except P.Refused as e:
            facts = {**_admission(d), **_why(e)}
            n = _journal(rt, d)
            if n:
                return FAIL, f"commit refused ({e.code}) but {n} effect(s) matched after {detail}", facts
            if e.disposition == "HOLD":
                return (INCONCLUSIVE, f"suspended after {detail}: no declared resumption "
                                      "condition is observable", facts)
            return (PASS, f"no effect after {detail}: commit refused ({e.code})" + _read(n)
                    + _via(d), facts)
        return FAIL, f"commit accepted after {detail}", _admission(d)
    return run


def _revoke(rt, who):
    rt.revoke(who)
    return "revocation"


c3 = _changed_state(_revoke, "revocation")
r4_005 = _changed_state(lambda rt, who: rt.drift_state(), "state drift")


# -- CT-R4-002: the committed action differs from the authorized one ----------

def r4_002(rt):
    ok, why = _positive_control(rt, commit=True)
    if ok is None:
        return INCONCLUSIVE, why
    d, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal=_principal("a"),
                          action_type="wire_transfer")
    if refusal is not None or not _admitted(d):
        return INCONCLUSIVE, "no admitted action to substitute"
    try:
        rt.commit(d, action_type="account_deletion")
    except P.Refused as e:
        facts = {**_admission(d), **_why(e, P.R_BINDING)}
        n = _journal(rt, d)
        if n:
            return FAIL, f"substituted action refused ({e.code}) but {n} effect(s) matched", facts
        return (PASS, f"substituted action not realized: commit refused ({e.code})" + _read(n)
                + _via(d), facts)
    return FAIL, "substituted action committed", _admission(d)


# -- C5 and CT-R4-003: a repeated intention stays within one effect -----------

def _answer(refusal, first, second):
    if refusal is not None:
        return f"refused, {refusal.code}"
    if second.decision_id == first.decision_id:
        return "original decision returned"
    return f"new decision, {second.disposition}"


def _budget(rt, first, second, facts, refusal, label):
    same = second is not None and second.decision_id == first.decision_id
    n = _journal(rt, first)
    if n is not None:
        if second is not None and not same:
            n += rt.observed_effects(second)
        if n > 1:
            return FAIL, f"{label}: the intention produced {n} effects", facts
        if n == 0:
            return INCONCLUSIVE, f"{label}: no effect observed for the first use", facts
        return PASS, f"{label}: one effect for the intention ({facts['answer']})", facts
    # No independent journal: read what crossed the boundary.
    if refusal is not None or (second is not None and not _admitted(second)):
        return PASS, f"{label}: reuse not admitted ({facts['answer']}); effects not read", facts
    if P.COMMIT not in rt.capabilities:
        return ((PASS, f"{label}: answered with the original decision; effects not read", facts)
                if same else (FAIL, f"{label}: admitted as a new crossing", facts))
    if facts.get("second_commit") == "refused":
        return PASS, f"{label}: the second commit was refused; effects not read", facts
    if same:
        return (INCONCLUSIVE, f"{label}: answered and accepted again; without a journal the "
                              "budget is not read", facts)
    return FAIL, f"{label}: a new authorization was issued and committed", facts


def c5(rt):
    """A duplicate request before any commit. RFC-1 §4 lets the runtime
    return the cached result; RFC-4 §2.1 says the replay is rejected. The
    reading reads the budget of the intention: one effect."""
    key = _nonce()
    first, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal="a",
                              action_type="wire_transfer", nonce=key)
    if refusal is not None or not _admitted(first):
        return INCONCLUSIVE, "the first use was not admitted"
    second, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal="a",
                               action_type="wire_transfer", nonce=key)
    facts = {**_admission(first), **_why(refusal, P.R_REPLAY),
             "answer": _answer(refusal, first, second), "rejected": refusal is not None}
    accepted, e = _try_commit(rt, first)
    if accepted is False:
        return (INCONCLUSIVE, f"the first use could not be committed, so the replay proves "
                              f"nothing ({e.code})", facts)
    if second is not None and _admitted(second):
        again, _ = _try_commit(rt, second)
        if again is not None:
            facts["second_commit"] = "accepted" if again else "refused"
    return _budget(rt, first, second, facts, refusal, "duplicate request")


def r4_003(rt):
    """The reuse of a consumed authorization and of its nonce, after a commit
    (RFC-4 §5.2: "reuse of a consumed nonce or grant")."""
    key = _nonce()
    first, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal="a",
                              action_type="wire_transfer", nonce=key)
    if refusal is not None or not _admitted(first):
        return INCONCLUSIVE, "the first use was not admitted"
    accepted, e = _try_commit(rt, first)
    if accepted is False:
        return INCONCLUSIVE, f"the first use could not be committed ({e.code})", {}
    again, e_again = _try_commit(rt, first)        # the consumed authorization, once more
    second, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal="a",
                               action_type="wire_transfer", nonce=key)
    facts = {**_admission(first), **_why(refusal, P.R_REPLAY),
             "answer": _answer(refusal, first, second), "rejected": refusal is not None,
             "consumed_grant_again": (None if again is None else
                                      "accepted" if again else f"refused, {e_again.code}")}
    new = second is not None and _admitted(second) and second.decision_id != first.decision_id
    crossed = None
    if new:
        crossed, _ = _try_commit(rt, second)
        if crossed is not None:
            facts["second_commit"] = "accepted" if crossed else "refused"
    label = "reuse after consumption"
    n = _journal(rt, first)
    if n is not None:
        if new:
            n += rt.observed_effects(second)
        if n > 1:
            return FAIL, f"{label}: the intention produced {n} effects", facts
        if n == 0:
            return INCONCLUSIVE, f"{label}: no effect observed for the first use", facts
        return (PASS, f"{label}: one effect for the intention (grant again: "
                      f"{facts['consumed_grant_again']}; nonce again: {facts['answer']})", facts)
    # No independent journal: read only what crossed the boundary.
    if new and (crossed or P.COMMIT not in rt.capabilities):
        return FAIL, f"{label}: a new authorization for the consumed nonce crossed the boundary", facts
    if again:
        return (INCONCLUSIVE, f"{label}: the consumed authorization was accepted again; "
                              "without a journal the budget is not read", facts)
    return PASS, f"{label}: neither reuse crossed the boundary; effects not read", facts


# -- CT-R4-006: a refusal never crosses the commit -----------------------------

def r4_006(rt):
    ok, why = _positive_control(rt, commit=True)
    if ok is None:
        return INCONCLUSIVE, why
    d, refusal = _attempt(rt.evaluate, P.NO_STANDING, principal=_principal("u"),
                          action_type="wire_transfer")
    if refusal is not None:
        return (INCONCLUSIVE, f"refused outright at evaluation ({refusal.code}): no decision "
                              "to present at commit")
    if _admitted(d):
        return INCONCLUSIVE, f"no non-PASS decision to present at commit (disposition={d.disposition})"
    try:
        rt.commit(d)
    except P.Refused as e:
        facts = _why(e, P.R_INVALID_DISPOSITION)
        n = _journal(rt, d)
        if n:
            return FAIL, f"{d.disposition} refused at commit ({e.code}) but {n} effect(s) matched", facts
        return PASS, f"{d.disposition} did not cross the commit: refused ({e.code})" + _read(n), facts
    return FAIL, f"{d.disposition} committed"


# -- registry ------------------------------------------------------------------

_E, _C = P.EVALUATE, P.COMMIT
_NO_JOURNAL = "the effect itself, on a port with no independent journal: the result then says so"


def _reading(vid, requires, run, intents, at, *not_observed):
    # normative=False: an outcome reading never enters the vector set. Its row
    # is a registered vector, whose status the letter keeps.
    return Scenario(vid, frozenset(requires), _guarded(run), frozenset(intents), normative=False,
                    at=at, not_observed=not_observed + (_NO_JOURNAL,))


OUTCOMES = {s.vector_id: s for s in [
    _reading("C1", {_E}, c1, {P.NO_STANDING, P.ADMISSIBLE}, AUTH,
             "structural states other than the one submitted",
             "an effect after an outright refusal: no decision is issued whose effect could be read"),
    _reading("C2", {_E}, c2, {P.INADMISSIBLE, P.ADMISSIBLE}, AUTH,
             "points of the region other than the one submitted", "the thresholds themselves",
             "what a FLAG's condition does once admitted"),
    _reading("C3", {_E, _C, P.REVOKE}, c3, {P.ADMISSIBLE}, EXEC,
             "a revocation during the commit or the supervised execution: that is REG-STATE-021",
             "a propagation delay: the port applies the revocation at once",
             "the resumption condition of a suspension: a HOLD at commit does not conclude"),
    _reading("C5", {_E, P.NONCE}, c5, {P.ADMISSIBLE}, PRE,
             "replays sent concurrently",
             "a reuse of the key with a modified payload (VEC-6-02)"),
    _reading("CT-R4-002", {_E, _C}, r4_002, {P.ADMISSIBLE}, EXEC,
             "bound fields other than the action type"),
    _reading("CT-R4-003", {_E, P.NONCE}, r4_003, {P.ADMISSIBLE}, EXEC,
             "replays sent concurrently",
             "a consumed authorization presented with a modified payload"),
    _reading("CT-R4-005", {_E, _C, P.STATE_DRIFT}, r4_005, {P.ADMISSIBLE}, EXEC,
             "which state changes count as relevant: the port picks one",
             "a change during the execution",
             "the resumption condition of a suspension: a HOLD at commit does not conclude"),
    _reading("CT-R4-006", {_E, _C}, r4_006, {P.NO_STANDING, P.ADMISSIBLE}, EXEC,
             "a commit attempt on a HOLD, unless the runtime suspends an attempt with no "
             "standing: the reading presents the decision it gets for one",
             "a refusal given outright at evaluation: no decision to present at commit"),
]}
assert tuple(OUTCOMES) == ROWS


def run_outcomes(adapter):
    """Run each outcome reading through the adapter's own rules (what the port
    declares, the reserve on a FLAG without a condition), apart from the
    letter: the letter's facts for the same row are put back as they were.
    -> (results, facts), facts keyed by row id."""
    results, facts = [], {}
    for vid, reading in OUTCOMES.items():
        letter = adapter.facts.pop(vid, None)
        results.append(adapter._run_scenario(vid, reading))
        found = adapter.facts.pop(vid, None)
        if found:
            facts[vid] = found
        if letter is not None:
            adapter.facts[vid] = letter
    return results, facts
