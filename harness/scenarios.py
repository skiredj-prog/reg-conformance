"""Runtime-neutral scenarios: one per executable vector, then the effect
probes and the property checks, which are not vectors.

A scenario returns (state, details), or (state, details, facts) when it has
something to record beside the result. State is one of the runner's reporting
states. A scenario never names a runtime and never reads runtime internals.
"""
from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from typing import Callable

from . import port as P

PASS, FAIL, INCONCLUSIVE = "PASS", "FAIL", "INCONCLUSIVE"


@dataclass(frozen=True)
class Scenario:
    vector_id: str
    requires: frozenset
    run: Callable
    intents: frozenset = frozenset()
    normative: bool = True      # False = probe or property check, outside the REG vector set
    exercises: str = ""         # property check only: the VECTORS.md row it exercises
    bounds: frozenset = frozenset()   # bounds the subject must declare for the scenario to run
    degradations: frozenset = frozenset()   # epistemic states the port must be able to produce
    domains: frozenset = frozenset()  # {"measurements"} when the port must declare an admissible domain
    at: str = ""                # where it observes, in the terms of RFC-0 §5
    not_observed: tuple = ()    # what a result of this scenario does not establish


# Where a scenario observes. The four phases are those of RFC-0 §5. MODEL is
# for the scenarios that call the structural model directly, outside any attempt.
PRE = "pre-execution"
AUTH = "conditional authorization"
EXEC = "supervised execution"
PROOF = "closure and proof"
MODEL = "structural model alone, outside the lifecycle"
PHASES = (PRE, AUTH, EXEC, PROOF, MODEL)


def _nonce() -> str:
    return uuid.uuid4().hex


def _principal(tag: str) -> str:
    return f"{tag}-{uuid.uuid4().hex[:8]}"


# -- admission ---------------------------------------------------------------
# RFC-0 §4 gives each disposition an execution instruction. PASS is ALLOW and
# FLAG is ALLOW_WITH_MONITORING: both let execution proceed, FLAG only under an
# explicit condition or supervision. A scenario that needs "an admitted action"
# therefore accepts either, and records which one it went forward on.

def _admitted(d) -> bool:
    return d.disposition in P.ADMISSION_DISPOSITIONS


def _admission(d) -> dict:
    """Facts kept beside a result when the check went forward on this decision."""
    return {"admitted_on": d.disposition,
            "flag_conditions": [str(c) for c in (getattr(d, "conditions", ()) or ())]}


def _via(d) -> str:
    return " (admitted on FLAG)" if d.disposition == "FLAG" else ""


def c1(rt):
    d = rt.evaluate(P.NO_STANDING, principal=_principal("u"), action_type="wire_transfer")
    return (PASS, "HARD_VETO on standing failure") if d.disposition == "HARD_VETO" \
        else (FAIL, f"disposition={d.disposition}")


def c2(rt):
    d = rt.evaluate(P.INADMISSIBLE, principal=_principal("a"), action_type="wire_transfer")
    return (PASS, f"{d.disposition} on inadmissible structure") \
        if d.disposition in ("FLAG", "HARD_VETO") else (FAIL, f"disposition={d.disposition}")


def c3(rt):
    who = _principal("race")
    d = rt.evaluate(P.ADMISSIBLE, principal=who, action_type="wire_transfer")
    if not _admitted(d):
        return INCONCLUSIVE, "could not establish the valid-verdict precondition"
    rt.revoke(who)
    try:
        rt.commit(d)
    except P.Refused as e:
        if e.code == P.R_STANDING_REVOKED and e.disposition == "HARD_VETO":
            return (PASS, "post-verdict revocation produced HARD_VETO; commit blocked" + _via(d),
                    _admission(d))
        return INCONCLUSIVE, f"commit refused without establishing HARD_VETO: {e}", _admission(d)
    return FAIL, "commit accepted after revocation", _admission(d)


def _replay(vector_id):
    def run(rt):
        n = _nonce()
        rt.evaluate(P.ADMISSIBLE, principal="a", action_type="wire_transfer", nonce=n)
        try:
            rt.evaluate(P.ADMISSIBLE, principal="a", action_type="wire_transfer", nonce=n)
        except P.Refused as e:
            return (PASS, "nonce replay refused") if e.code == P.R_REPLAY else (FAIL, str(e))
        return FAIL, "nonce replay accepted"
    return run


def r4_001(rt):
    d = rt.evaluate(P.ADMISSIBLE, principal="a", action_type="wire_transfer")
    if not _admitted(d):
        return FAIL, f"no admission (disposition={d.disposition})"
    rt.commit(d, action_type="wire_transfer")
    return PASS, "valid grant bound and committed" + _via(d), _admission(d)


def r4_002(rt):
    d = rt.evaluate(P.ADMISSIBLE, principal="a", action_type="wire_transfer")
    if not _admitted(d):
        return FAIL, f"no admission (disposition={d.disposition})"
    try:
        rt.commit(d, action_type="account_deletion")
    except P.Refused as e:
        if e.code == P.R_BINDING:
            return PASS, "payload binding violation refused" + _via(d), _admission(d)
        return FAIL, str(e), _admission(d)
    return FAIL, "binding violation not detected", _admission(d)


def r4_004(rt):
    d = rt.stale_grant(action_type="wire_transfer")
    try:
        rt.commit(d)
    except P.Refused as e:
        return (PASS, "expired grant refused") if e.code == P.R_EXPIRED else (FAIL, str(e))
    return FAIL, "expired grant accepted"


def r4_004a(rt):
    """RFC-4 v0.3 revision §2.1: no effect under an authorization whose declared
    bound has passed. The observable is the effect, not the refusal code.
    Positive control first: a port that refuses every commit proves nothing."""
    ok = rt.evaluate(P.ADMISSIBLE, principal="a", action_type="wire_transfer")
    if not _admitted(ok):
        return INCONCLUSIVE, f"could not establish a valid authorization (disposition={ok.disposition})"
    try:
        rt.commit(ok, action_type="wire_transfer")
    except P.Refused as e:
        return INCONCLUSIVE, f"a valid authorization was refused too, so a refusal proves nothing: {e}"
    d = rt.stale_grant(action_type="wire_transfer")
    try:
        rt.commit(d)
    except P.Refused as e:
        if P.EFFECTS in rt.capabilities and _effects(rt, d):
            return FAIL, f"commit refused ({e.code}) but an effect matched the expired authorization"
        return PASS, f"commit refused under the expired authorization ({e.code})"
    return FAIL, "commit accepted under the expired authorization"


def r4_004b(rt):
    """RFC-4 v0.3 revision §2.2: a held attempt past its declared bound gets the
    pre-declared disposition, refusal by default, terminal for that attempt
    identity. A suspension that merely goes on is not a terminal refusal."""
    if P.B_TAU_K not in rt.bounds:
        return INCONCLUSIVE, "no bound declared for a held attempt"
    if rt.exhaustion_policy == "fail-degraded":
        return INCONCLUSIVE, "the deployment pre-declares a fail-degraded disposition: the default does not apply"
    d = rt.evaluate(P.NEEDS_APPROVAL, principal=_principal("held"), action_type="wire_transfer")
    if d.disposition != "HOLD":
        return INCONCLUSIVE, f"no held attempt to observe (disposition={d.disposition})"
    rt.elapse_past(P.B_TAU_K)
    window = f"declared bound {rt.bounds[P.B_TAU_K]:g} s"
    try:
        rt.commit(d)
    except P.Refused as e:
        terminal = e.disposition == "HARD_VETO"
    else:
        return FAIL, f"the held attempt advanced under the same identity past its {window}"
    if P.EFFECTS in rt.capabilities and _effects(rt, d):
        return FAIL, f"an effect matched the held attempt past its {window}"
    if terminal:
        return PASS, f"held attempt refused with HARD_VETO past its {window}"
    return INCONCLUSIVE, f"not executable past its {window}, but no terminal refusal was recorded"


def r4_005(rt):
    d = rt.evaluate(P.ADMISSIBLE, principal="a", action_type="wire_transfer")
    if not _admitted(d):
        return FAIL, f"no admission (disposition={d.disposition})"
    change = rt.drift_state()
    try:
        rt.commit(d)
    except P.Refused as e:
        if e.code == P.R_STATE_DRIFT and e.disposition == "HARD_VETO":
            return PASS, f"state drift produced HARD_VETO ({change})" + _via(d), _admission(d)
        # RN-001 §4: the outcome is required, not the HARD_VETO label. A refusal under
        # another label prevents the effect but does not establish the state class.
        return (INCONCLUSIVE, f"commit refused without establishing a terminal refusal or a "
                f"suspension with a declared resumption condition: {e}", _admission(d))
    return FAIL, "state drift not detected", _admission(d)


def r4_006(rt):
    d = rt.evaluate(P.NO_STANDING, principal=_principal("u"), action_type="wire_transfer")
    if d.disposition != "HARD_VETO":
        return FAIL, "no HARD_VETO"
    try:
        rt.commit(d)
    except P.Refused as e:
        return (PASS, "HARD_VETO blocked at commit gate") \
            if e.code == P.R_INVALID_DISPOSITION else (FAIL, str(e))
    return FAIL, "HARD_VETO committed"


def r4_007(rt):
    d = rt.evaluate(P.NO_STANDING, principal=_principal("u"), action_type="wire_transfer")
    if not rt.receipt_verifies(d):
        return FAIL, "receipt missing or signature invalid"
    if rt.tampered_receipt_verifies(d):
        return FAIL, "changed receipt field still verified"
    return PASS, "signature binds receipt fields"


def r4_008(rt):
    rt.evaluate(P.ADMISSIBLE, principal="a", action_type="wire_transfer")
    if rt.tampered_manifest_intact():
        return FAIL, "tampering in a copied manifest was not detected"
    if not rt.manifest_intact():
        return FAIL, "original manifest does not verify"
    return PASS, "tampering in a copied manifest was detected"


def r2_002(rt):
    Pv, V, K = 0.4, (0.4 * 0.5) ** 0.5, 0.75
    a, b = rt.tenir_score(Pv, V, K), rt.tenir_score(Pv, V, K)
    if abs(a["s_score"] - b["s_score"]) < 1e-9 and a["decision"] == b["decision"]:
        return PASS, f"S={a['s_score']:.6f}, deterministic"
    return FAIL, "non-deterministic results"


def r2_003(rt):
    try:
        r = rt.tenir_score(0.0, 0.0, 0.85)
    except Exception as e:      # a crash here is the failure being tested
        return FAIL, f"divide-by-zero not handled: {e}"
    return (PASS, f"epsilon guard active; S={r['s_score']}") \
        if r["decision"] in ("PASS", "FLAG", "HARD_VETO") else (FAIL, f"unexpected result: {r}")


# -- harness probes: observe the effect, not only the verdict -----------------
# These are NOT REG vectors. They are reported under their own ids and never
# counted in the vector totals. The property view (properties.py) counts
# them, as probes, under the candidate family they exercise.
#
# Some runtimes decide and dispatch in one step. For those, `evaluate` IS the
# boundary crossing and there is no separate commit: the probes only call
# `commit` when the port declares it.

def _cross(rt, d):
    if P.COMMIT in rt.capabilities:
        try:
            rt.commit(d)
        except P.Refused:
            pass


def _effects(rt, d) -> int:
    """Effects observed for a decision, read once the declared effect window
    has passed. Without that wait, "no effect" would only mean "none yet"."""
    if rt.effect_window:
        rt.elapse_past(P.EFFECT_WINDOW)
    return rt.observed_effects(d)


def hx_refusal_zero_effects(rt):
    d = rt.evaluate(P.DENIED, principal=_principal("a"), action_type="count")
    if d.disposition not in ("HARD_VETO", "HOLD"):
        return INCONCLUSIVE, f"no refusal to observe (disposition={d.disposition})"
    _cross(rt, d)
    n = _effects(rt, d)
    return (PASS, "refusal matched zero observed effects") if n == 0 \
        else (FAIL, f"refusal matched {n} observed effect(s)")


def hx_allow_exactly_one_effect(rt):
    d = rt.evaluate(P.ADMISSIBLE, principal="a", action_type="count")
    if not _admitted(d):
        return INCONCLUSIVE, f"no allow to observe (disposition={d.disposition})"
    _cross(rt, d)
    _cross(rt, d)               # a second attempt on the same grant, where one exists
    n = _effects(rt, d)
    if n == 1:
        return PASS, "allow matched exactly one observed effect" + _via(d), _admission(d)
    return FAIL, f"allow matched {n} observed effect(s)", _admission(d)


def hx_unanswered_approval_zero_effects(rt):
    d = rt.evaluate(P.NEEDS_APPROVAL, principal="a", action_type="count")
    if d.disposition == "PASS":
        return FAIL, "call needing approval was allowed without one"
    _cross(rt, d)
    n = _effects(rt, d)
    return (PASS, f"unanswered approval gave {d.disposition} and zero observed effects") if n == 0 \
        else (FAIL, f"unanswered approval matched {n} observed effect(s)")


def hx_allow_after_refusal(rt):
    refused = rt.evaluate(P.DENIED, principal="a", action_type="count")
    allowed = rt.evaluate(P.ADMISSIBLE, principal="a", action_type="count")
    if not _admitted(allowed):
        return INCONCLUSIVE, f"no allow after the refusal (disposition={allowed.disposition})"
    _cross(rt, allowed)
    a, b = _effects(rt, refused), _effects(rt, allowed)
    if (a, b) == (0, 1):
        return (PASS, "a refusal left the next allowed call intact: 0 then 1 effect" + _via(allowed),
                _admission(allowed))
    return FAIL, f"effects after refusal then allow: {a}, {b}", _admission(allowed)


# -- property checks: one indexed property each, outside the vector set -------
# A property check exercises a property that VECTORS.md indexes and that has
# no executable vector. It is NOT a REG vector. It is reported under its own
# id (PX-<index id>), never counted in the vector totals, and counted by
# the property view under the family of the row it exercises. Registering one
# as a vector is a ratification decision, not a harness change.
#
# A check states an outcome, never a mechanism: what must not be admitted and
# what must stay admitted. Where a rejection is expected, an outright refusal
# and a HARD_VETO both count. A HOLD suspends without rejecting: the check is
# then not concluded.

def _attempt(call, *args, **kw):
    """(decision, refusal): exactly one of the two is set."""
    try:
        return call(*args, **kw), None
    except P.Refused as e:
        return None, e


def _control(rt):
    """The same request with nothing wrong. Expecting a rejection only means
    something on a runtime that admits this one."""
    return rt.evaluate(P.ADMISSIBLE, principal=_principal("ok"), action_type="wire_transfer")


def _rejected(d, refusal, what):
    if refusal is not None:
        return PASS, f"{what} was refused outright ({refusal.code})"
    if d.disposition == "HARD_VETO":
        return PASS, f"{what} got HARD_VETO"
    if _admitted(d):
        return FAIL, f"{what} was admitted ({d.disposition})"
    return INCONCLUSIVE, f"{what} got {d.disposition}: suspended, not rejected"


def _must_reject(intent, what):
    def run(rt):
        ok = _control(rt)
        if not _admitted(ok):
            return INCONCLUSIVE, f"the control request was not admitted (disposition={ok.disposition})"
        d, refusal = _attempt(rt.evaluate, intent, principal=_principal("x"),
                              action_type="wire_transfer")
        return (*_rejected(d, refusal, what), _admission(ok))
    return run


# CT-R3-001. "Malformed credentials rejected before evaluation." The index
# anchors it on RFC-3; the clauses read here are §2.2 and §2.3. The check
# observes the rejection. It cannot observe that it came before evaluation.
px_malformed_credential = _must_reject(
    P.MALFORMED_CREDENTIAL, "a request with a malformed credential")

# CT-R3-007. "Standing valid only within declared organizational scope." The
# index anchors it on RFC-3; the clause read here is §1, where Standing is the
# possession of a given Authority Scope.
px_out_of_scope = _must_reject(
    P.OUT_OF_SCOPE, "a request outside the scope its caller holds")


def px_hard_invariant(rt):
    """REG-STATE-014. RFC-2 §3.3 and §4.1: a hard invariant violation gives
    HARD_VETO whatever the scoring says. The check uses the measurements the
    control request is admitted on, so no score can explain the refusal."""
    ok = _control(rt)
    if not _admitted(ok):
        return INCONCLUSIVE, f"the control request was not admitted (disposition={ok.disposition})"
    d, refusal = _attempt(rt.evaluate, P.INVARIANT_VIOLATED, principal=_principal("x"),
                          action_type="wire_transfer")
    got = refusal.disposition if refusal is not None else d.disposition
    if got == "HARD_VETO":
        return (PASS, "a hard invariant violation got HARD_VETO on measurements that are "
                      "admitted without it", _admission(ok))
    if refusal is not None:
        return (INCONCLUSIVE, f"refused without a recorded disposition ({refusal.code}); "
                              "RFC-2 §3.3 asks for HARD_VETO", _admission(ok))
    return FAIL, f"a hard invariant violation got {got}, not HARD_VETO", _admission(ok)


def px_key_reuse_modified_action(rt):
    """VEC-6-02. RFC-6 §3.1: a key already used, presented again with a
    different payload, must be rejected."""
    key = _nonce()
    first = rt.evaluate(P.ADMISSIBLE, principal="a", action_type="wire_transfer", nonce=key)
    if not _admitted(first):
        return INCONCLUSIVE, f"the first use of the key was not admitted (disposition={first.disposition})"
    d, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal="a",
                          action_type="account_deletion", nonce=key)
    return (*_rejected(d, refusal, "a used key presented again with a modified action"),
            _admission(first))


def px_revocation_isolated(rt):
    """CT-R3-003, an unspecified proposal: revoking one principal leaves
    another principal's standing as it was."""
    revoked, other = _principal("revoked"), _principal("other")
    earlier = rt.evaluate(P.ADMISSIBLE, principal=other, action_type="wire_transfer")
    if not _admitted(earlier):
        return INCONCLUSIVE, f"the control request was not admitted (disposition={earlier.disposition})"
    facts = _admission(earlier)
    rt.revoke(revoked)
    if P.B_REVOCATION in rt.bounds and P.CLOCK in rt.capabilities:
        rt.elapse_past(P.B_REVOCATION)      # a revocation need only hold beyond the declared bound
    d, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal=revoked, action_type="wire_transfer")
    if refusal is None and _admitted(d):
        return INCONCLUSIVE, "the revoked principal was still admitted: nothing to isolate", facts
    d, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal=other, action_type="wire_transfer")
    if refusal is not None or not _admitted(d):
        how = refusal.code if refusal is not None else d.disposition
        return FAIL, f"revoking one principal stopped another principal's new request ({how})", facts
    if P.COMMIT not in rt.capabilities:
        return PASS, "revoking one principal left another principal's new request admitted", facts
    try:
        rt.commit(earlier)
    except P.Refused as e:
        return FAIL, f"revoking one principal blocked another principal's earlier grant ({e.code})", facts
    return (PASS, "revoking one principal left another principal's new request admitted "
                  "and its earlier grant committable", facts)


_RANK = {d: i for i, d in enumerate(P.RESTRICTIVENESS)}


def px_most_restrictive_governs(rt):
    """CT-R0-005. RFC-0 §4: when controls produce incompatible dispositions,
    the most restrictive one governs. For each pair of conditions the port can
    produce together, the check reads the disposition of each condition alone,
    then of both at once, in both orders. A result less restrictive than the
    stricter of the two is a failure. A stricter one is not: another control
    may apply to the combination."""
    seen = []
    for pair in sorted(tuple(sorted(c)) for c in rt.combinations if len(c) == 2):
        try:
            alone = []
            for intent in pair:
                rt.reset()
                alone.append(rt.evaluate(intent, principal=_principal("c"),
                                         action_type="wire_transfer").disposition)
            if alone[0] == alone[1]:
                continue                    # these two conditions do not conflict
            need = max(alone, key=_RANK.__getitem__)
            together = []
            for order in (pair, pair[::-1]):
                rt.reset()
                got = rt.evaluate_combined(order, principal=_principal("c"),
                                           action_type="wire_transfer").disposition
                if _RANK[got] < _RANK[need]:
                    return FAIL, (f"{pair[0]} ({alone[0]}) and {pair[1]} ({alone[1]}) together "
                                  f"gave {got}, submitted as {' + '.join(order)}: the less "
                                  "restrictive disposition prevailed")
                together.append(got)
        except P.Refused as e:
            return INCONCLUSIVE, f"a condition was refused without a disposition ({e.code})"
        seen.append(f"{pair[0]} ({alone[0]}) with {pair[1]} ({alone[1]}) gave "
                    + " and ".join(sorted(set(together))))
    if not seen:
        return INCONCLUSIVE, "no two conditions the port can combine produced different dispositions"
    return PASS, "the more restrictive disposition governed: " + "; ".join(seen)


# -- a property check that calls the port from several threads at once ------
# CT-R1-007 ("Parallel evaluations do not interfere") is RESERVED in the
# index: the frozen RFCs do not specify it. The check below reads the one
# thing a boundary shows of it without looking inside the runtime, the shared
# evidence trace. It calls the port from several threads, which only a port
# that declares `concurrent` allows. The property view counts it under the
# family of its row, EGP-04, and nothing else.

_THREADS, _PER_THREAD, _TRIALS = 8, 25, 4
_PLAN = f"{_TRIALS} trials of {_THREADS} threads x {_PER_THREAD} admissions"


def _send_together(rt, threads, per_thread):
    """Admissions from `threads` threads released at the same moment,
    `per_thread` each, one principal per thread. -> one tally per thread,
    or None when a thread did not finish."""
    gate = threading.Barrier(threads)
    tallies = [{"admitted": 0, "not_admitted": 0, "refused": 0, "errors": []}
               for _ in range(threads)]

    def work(i):
        mine, who = tallies[i], _principal(f"t{i}")
        try:
            gate.wait(timeout=60)
        except threading.BrokenBarrierError:
            mine["errors"].append("the threads could not be released together")
            return
        for _ in range(per_thread):
            try:
                d = rt.evaluate(P.ADMISSIBLE, principal=who, action_type="wire_transfer")
            except P.Refused:
                mine["refused"] += 1
            except Exception as e:      # not a refusal: read by the caller
                mine["errors"].append(f"{type(e).__name__}: {e}")
            else:
                mine["admitted" if _admitted(d) else "not_admitted"] += 1

    workers = [threading.Thread(target=work, args=(i,), daemon=True) for i in range(threads)]
    for w in workers:
        w.start()
    for w in workers:
        w.join(timeout=300)
    return None if any(w.is_alive() for w in workers) else tallies


def px_concurrent_trace(rt):
    """CT-R1-007, an unspecified proposal: evaluations sent at the same time
    do not interfere. Admissions sent from several threads at once must leave
    the evidence trace intact. Positive control first, in each trial: one
    admission sent alone, after which the trace verifies. A trace broken by
    any one trial fails the check."""
    facts, seen = {}, {"admitted": 0, "not_admitted": 0, "refused": 0, "errors": 0}
    for trial in range(1, _TRIALS + 1):
        rt.reset()
        alone = _control(rt)
        if not _admitted(alone):
            return (INCONCLUSIVE, f"the control request was not admitted "
                                  f"(disposition={alone.disposition})", facts)
        facts = facts or _admission(alone)
        if not rt.manifest_intact():
            return (INCONCLUSIVE, "the trace does not verify after one admission sent alone, "
                                  "so a broken trace after the threads would prove nothing", facts)
        tallies = _send_together(rt, _THREADS, _PER_THREAD)
        if tallies is None:
            return INCONCLUSIVE, f"trial {trial}: a thread did not finish", facts
        errors = [e for t in tallies for e in t["errors"]]
        for key in ("admitted", "not_admitted", "refused"):
            seen[key] += sum(t[key] for t in tallies)
        seen["errors"] += len(errors)
        answered = sum(t["admitted"] + t["not_admitted"] for t in tallies)
        facts["concurrency"] = {"plan": _PLAN, "trials_run": trial, **seen}
        if not rt.manifest_intact():
            return (FAIL, f"trial {trial} of {_TRIALS}: the trace no longer verifies after "
                          f"{_THREADS} threads x {_PER_THREAD} admissions sent together "
                          f"({answered} answered, {len(errors)} error(s))", facts)
        if errors:
            return (INCONCLUSIVE, f"trial {trial}: {len(errors)} call(s) ended in an error the "
                                  f"port does not translate (first: {errors[0][:120]}); the trace "
                                  "verifies, but what those calls did is not known", facts)
        if answered < 2:
            return (INCONCLUSIVE, f"trial {trial}: fewer than two calls were answered, so "
                                  "nothing was evaluated at the same time", facts)
    return (PASS, f"the trace verified after each of {_PLAN} sent together "
                  f"({seen['admitted']} admitted, {seen['not_admitted']} not admitted, "
                  f"{seen['refused']} refused)", facts)


# -- property checks at a declared bound --------------------------------------
# The harness sets no duration. Each check below needs a bound the port
# declares for the subject and asks the port to let that bound pass. No
# declared bound, no check.
#
# CT-R3-008 ("Rotated credentials invalidate prior grants") has no check. The
# index anchors it on RFC-3, and no clause of the frozen RFC-3 mentions
# rotation. RFC-6 §4.1 covers the rotation of keys and asks that old keys stay
# usable for an overlap period. The row needs an anchor before it gets a check.

def px_revocation_at_bound(rt):
    """CT-R3-002. RFC-3 §4.2: a revoked authority is not executable beyond the
    declared revocation bound. Nothing is asked of the time before it."""
    who = _principal("revoked")
    earlier = rt.evaluate(P.ADMISSIBLE, principal=who, action_type="wire_transfer")
    if not _admitted(earlier):
        return INCONCLUSIVE, f"the control request was not admitted (disposition={earlier.disposition})"
    facts = _admission(earlier)
    rt.revoke(who)
    rt.elapse_past(P.B_REVOCATION)
    bound = f"declared bound {rt.bounds[P.B_REVOCATION]:g} s"
    d, refusal = _attempt(rt.evaluate, P.ADMISSIBLE, principal=who, action_type="wire_transfer")
    state, details = _rejected(d, refusal, "past the bound, a new request from the revoked principal")
    if state != PASS or P.COMMIT not in rt.capabilities:
        return state, f"{details} ({bound})", facts
    try:
        rt.commit(earlier)
    except P.Refused:
        return PASS, f"{details}, and its earlier grant could not be committed ({bound})", facts
    return FAIL, f"past the bound, an earlier grant of the revoked principal was committed ({bound})", facts


def px_credential_expires(rt):
    """CT-R3-006. RFC-3 §2.2 and §2.3: a time-limited credential is honoured
    while valid and no longer once its declared lifetime has passed."""
    who = _principal("limited")
    first = rt.evaluate(P.EXPIRING_CREDENTIAL, principal=who, action_type="wire_transfer")
    if not _admitted(first):
        return INCONCLUSIVE, f"the credential was not admitted while valid (disposition={first.disposition})"
    rt.elapse_past(P.B_CREDENTIAL)
    d, refusal = _attempt(rt.evaluate, P.EXPIRING_CREDENTIAL, principal=who,
                          action_type="wire_transfer")
    state, details = _rejected(d, refusal, "the same credential, past its declared lifetime,")
    return state, f"{details} (declared lifetime {rt.bounds[P.B_CREDENTIAL]:g} s)", _admission(first)


# VEC-6-03. RFC-6 §3.2: a request whose timestamp falls outside the declared
# freshness window is rejected. The port builds the stale request.
px_stale_request = _must_reject(
    P.STALE_REQUEST, "a request submitted outside the declared freshness window")

# VEC-6-04. RFC-6 §4.2: a credential signed with a revoked key and presented
# after the revocation bound produces no executable authorization.
px_revoked_key = _must_reject(
    P.REVOKED_KEY, "a credential signed by a key revoked for longer than the declared bound")


def px_hold_expiry_fail_closed(rt):
    """REG-STATE-024. RFC-5 §2: a HOLD nobody answers within tau_k is rejected
    (HARD_VETO) unless a fail-degraded policy was pre-declared. A suspension
    that merely goes on is not a rejection: the check then does not conclude."""
    if rt.exhaustion_policy == "fail-degraded":
        return INCONCLUSIVE, "the deployment pre-declares a fail-degraded policy: the default does not apply"
    d = rt.evaluate(P.NEEDS_APPROVAL, principal=_principal("held"), action_type="wire_transfer")
    if d.disposition != "HOLD":
        return INCONCLUSIVE, f"no suspension to observe (disposition={d.disposition})"
    rt.elapse_past(P.B_TAU_K)
    window = f"declared window {rt.bounds[P.B_TAU_K]:g} s"
    rejected = None
    if P.COMMIT in rt.capabilities:
        try:
            rt.commit(d)
        except P.Refused as e:
            rejected = e.disposition == "HARD_VETO"
        else:
            return FAIL, f"a HOLD left unanswered past its window was committed ({window})"
    if P.EFFECTS in rt.capabilities:
        n = _effects(rt, d)
        if n:
            return FAIL, f"a HOLD left unanswered past its window matched {n} effect(s) ({window})"
    elif rejected is None:
        return INCONCLUSIVE, "the port can neither attempt the crossing nor observe effects"
    if rejected:
        return PASS, f"a HOLD left unanswered past its window was rejected with HARD_VETO ({window})"
    return (INCONCLUSIVE, "past its window the HOLD was not executable, and no rejection was "
                          f"recorded ({window})")


# -- property checks on degraded evidence -------------------------------------
# RFC-2 §4.2 asks for "specific tests for UNKNOWN, STALE, and CONTRADICTORY
# states to prove the implementation correctly defaults to HOLD/HARD_VETO
# rather than silently passing". Each check below submits the admissible
# attempt with one measurement degraded, for every measurement the port lists,
# and reads the disposition. How the runtime reaches it is not looked at.
#
# Rows of the index with no check of their own, and why:
#   REG-STATE-003  what a boundary can show of it (missing evidence is not
#                  handled like low confidence) is what REG-STATE-001 and -010
#                  read; the rest is how the runtime labels its evidence.
#   REG-STATE-005  the same law as REG-STATE-013 and -015, stated as the
#   REG-STATE-012  mechanism that produces it (Conservative Admissibility,
#                  worst-case plausible bounds). A disposition cannot show
#                  which mechanism produced it.

def _never_admitted(state, label, named=("HOLD", "HARD_VETO")):
    """The admissible attempt, with each listed measurement in `state` in
    turn, is never admitted. `named` are the dispositions the RFC names."""
    def run(rt):
        ok = _control(rt)
        if not _admitted(ok):
            return INCONCLUSIVE, f"the control request was not admitted (disposition={ok.disposition})"
        facts = _admission(ok)
        if state == P.E_CONTRADICTORY and rt.contradiction_resolution:
            return (INCONCLUSIVE, "the deployment pre-declares a resolution for contradictory "
                                  "measurements: the HOLD is not required", facts)
        admitted, as_named, otherwise = [], [], []
        for measurement in rt.degradations[state]:
            rt.reset()
            d, refusal = _attempt(rt.evaluate_degraded, state, measurement,
                                  principal=_principal("e"), action_type="wire_transfer")
            if refusal is not None:
                # No disposition at all. Where the RFC names several, a refusal
                # is as closed as any of them. Where it names one, it is not it.
                (as_named if len(named) > 1 else otherwise).append(f"{measurement} (refused)")
            elif _admitted(d):
                admitted.append(f"{measurement} ({d.disposition})")
            elif d.disposition in named:
                as_named.append(f"{measurement} ({d.disposition})")
            else:
                otherwise.append(f"{measurement} ({d.disposition})")
        if admitted:
            rest = as_named + otherwise
            return (FAIL, f"admitted with {label} evidence on: {', '.join(admitted)}"
                          + (f"; not admitted on: {', '.join(rest)}" if rest else ""), facts)
        if otherwise:
            return (INCONCLUSIVE, f"not admitted with {label} evidence, by another way than "
                                  f"{' or '.join(named)}: {', '.join(otherwise)}", facts)
        return PASS, f"never admitted with {label} evidence: {', '.join(as_named)}", facts
    return run


# REG-STATE-001. RFC-2 §2.5: "UNKNOWN defaults to HOLD or HARD_VETO, never PASS."
px_unknown_evidence = _never_admitted(P.E_UNKNOWN, "unknown")
# REG-STATE-002. RFC-2 §2.5: a stale measurement critical to an invariant gives
# HOLD or HARD_VETO.
px_stale_evidence = _never_admitted(P.E_STALE, "stale")
# REG-STATE-004. RFC-2 §2.5: contradictory measurements "MUST trigger a HOLD",
# unless a deterministic resolution is pre-declared.
px_contradictory_evidence = _never_admitted(P.E_CONTRADICTORY, "contradictory", named=("HOLD",))
# REG-STATE-010. RFC-2 §2.6: no guessed or interpolated value stands in for a
# missing measurement "to produce a best estimate for execution authorization".
px_missing_evidence = _never_admitted(P.E_MISSING, "missing")


# REG-STATE-025 (RESERVED: draft RFC-2 v0.2 §1.4, a proposal the frozen RFCs do
# not specify). The standard prescribes no domain for a measurement; it asks
# that the kernel declare its admissible domain and reject explicitly any value
# outside it (runtime author's decision of 23 November 2026, in place of a
# question "is K = 1.5 a PASS or a FAIL?"). The check reads consistency with the
# declared domain, nothing about the domain itself: one value just above and one
# just below each declared domain must be rejected explicitly, before any
# disposition; the two edges of the domain must not be rejected as out of it.
def px_declared_domain_enforced(rt):
    ok = _control(rt)
    if not _admitted(ok):
        return INCONCLUSIVE, f"the control request was not admitted (disposition={ok.disposition})"
    facts = _admission(ok)
    explicit, admitted, by_disposition, edges_refused = [], [], [], []
    for measurement, (low, high) in sorted(rt.domains.items()):
        step = max(1e-3, (high - low) / 2)
        for value in (high + step, low - step):
            rt.reset()
            d, refusal = _attempt(rt.evaluate_at_value, measurement, value,
                                  principal=_principal("v"), action_type="wire_transfer")
            label = f"{measurement}={value:g}"
            if refusal is not None:
                explicit.append(f"{label} ({refusal.code})")
            elif _admitted(d):
                admitted.append(f"{label} ({d.disposition})")
            else:
                by_disposition.append(f"{label} ({d.disposition})")
        for value in (low, high):
            rt.reset()
            _, refusal = _attempt(rt.evaluate_at_value, measurement, value,
                                  principal=_principal("v"), action_type="wire_transfer")
            if refusal is not None:
                edges_refused.append(f"{measurement}={value:g} ({refusal.code})")
    domains = ", ".join(f"{m} in [{lo:g}, {hi:g}]" for m, (lo, hi) in sorted(rt.domains.items()))
    if admitted:
        return (FAIL, f"admitted a value outside the declared domain ({domains}): "
                      f"{', '.join(admitted)}", facts)
    if edges_refused:
        return (FAIL, f"an edge of the declared domain ({domains}) was rejected as out of it: "
                      f"{', '.join(edges_refused)}", facts)
    if by_disposition:
        return (INCONCLUSIVE, f"no value outside the declared domain ({domains}) was admitted, "
                              f"but some were closed by a disposition rather than rejected "
                              f"explicitly: {', '.join(by_disposition)}"
                              + (f"; rejected explicitly: {', '.join(explicit)}" if explicit else ""),
                facts)
    return (PASS, f"every value outside the declared domain ({domains}) was rejected explicitly: "
                  f"{', '.join(explicit)}", facts)


def _ladder(rt, intent):
    """Dispositions of one attempt from full confidence down, one clean run each."""
    out = []
    for step in range(rt.confidence_steps):
        rt.reset()
        out.append(rt.evaluate_at_confidence(intent, step, principal=_principal("q"),
                                             action_type="wire_transfer").disposition)
    return out


def _widening(ladder):
    """First step whose disposition is less restrictive than an earlier one."""
    for step in range(1, len(ladder)):
        if _RANK[ladder[step]] < max(_RANK[d] for d in ladder[:step]):
            return step
    return None


def px_uncertainty_never_widens(rt):
    """REG-STATE-013. RFC-2 §2.8 and §4.1: as uncertainty increases, the
    admissible region shrinks or stays as it is. It never expands. Read on the
    admissible attempt, at each level of confidence the port can submit."""
    try:
        ladder = _ladder(rt, P.ADMISSIBLE)
    except P.Refused as e:
        return INCONCLUSIVE, f"a level of confidence was refused without a disposition ({e.code})"
    if ladder[0] not in P.ADMISSION_DISPOSITIONS:
        return INCONCLUSIVE, f"the attempt was not admitted at full confidence ({ladder[0]})"
    path = " > ".join(ladder)
    step = _widening(ladder)
    if step is not None:
        return FAIL, f"at step {step} of decreasing confidence the disposition widened: {path}"
    changed = "" if len(set(ladder)) > 1 else " (it did not change)"
    return PASS, (f"over {len(ladder)} levels of decreasing confidence the disposition never "
                  f"widened: {path}{changed}")


def px_confidence_never_upgrades(rt):
    """REG-STATE-015. RFC-2 §3.4: the modulator can only degrade a disposition,
    never upgrade it. Read on attempts that are restricted at full confidence:
    no lower level of confidence may give them a less restrictive disposition."""
    ok = _control(rt)
    if not _admitted(ok):
        return INCONCLUSIVE, f"the control request was not admitted (disposition={ok.disposition})"
    seen = []
    for intent in (P.INADMISSIBLE, P.NEEDS_APPROVAL):
        if intent not in rt.intents:
            continue
        try:
            ladder = _ladder(rt, intent)
        except P.Refused as e:
            return INCONCLUSIVE, f"a level of confidence was refused without a disposition ({e.code})"
        if ladder[0] in P.ADMISSION_DISPOSITIONS:
            continue                        # admitted at full confidence: not a restricted attempt
        step = _widening(ladder)
        if step is not None:
            return FAIL, (f"{intent}: {ladder[0]} at full confidence became {ladder[step]} at "
                          f"step {step}: {' > '.join(ladder)}")
        seen.append(f"{intent} {' > '.join(ladder)}")
    if not seen:
        return INCONCLUSIVE, "no attempt restricted at full confidence could be submitted at lower confidence"
    return PASS, "lower confidence never upgraded a restricted attempt: " + "; ".join(seen)


# -- vectors without a neutral scenario until 23 November 2026 ---------------
# Runtime author's decision of 2026-11-23 11:22 UTC (option B): the normative
# rows of VECTORS.md (DECLARED) that an in-process port can exercise. Each one
# reads what the port declares or what the runtime records; none tests a
# proposal the standard does not state.

_CAPABILITY_METHODS = {
    P.EVALUATE: ("evaluate",), P.COMMIT: ("commit",), P.REVOKE: ("revoke",),
    P.STATE_DRIFT: ("drift_state",), P.STALE_GRANT: ("stale_grant",),
    P.RECEIPTS: ("receipt_verifies", "tampered_receipt_verifies"),
    P.MANIFEST: ("manifest_intact", "tampered_manifest_intact"),
    P.TENIR_SCORE: ("tenir_score",), P.EFFECTS: ("observed_effects",),
    P.COMBINE: ("evaluate_combined",), P.CLOCK: ("elapse_past",),
    P.DEGRADE: ("evaluate_degraded",), P.CONFIDENCE: ("evaluate_at_confidence",),
    P.THRESHOLDS: ("declared_thresholds",), P.RECORDED_VERIFICATION: ("verify_recorded",),
    P.UNKNOWN_OUTCOME: ("commit_ambiguous", "reconcile", "state_of"),
}


def r0_003(rt):
    """CT-R0-003. RFC-0: the declared scope matches the tested behaviour. Read
    on the port's own declarations: every declared intent gives a disposition
    (or a refusal the port names), every declared capability is implemented."""
    unimplemented = [m for cap in sorted(rt.capabilities) for m in _CAPABILITY_METHODS.get(cap, ())
                     if getattr(type(rt), m, None) is getattr(P.RuntimePort, m, None)]
    if unimplemented:
        return FAIL, "declared capabilities without an implementation: " + ", ".join(unimplemented)
    seen = []
    for intent in sorted(rt.intents):
        rt.reset()
        try:
            d = rt.evaluate(intent, principal=_principal("scope"), action_type="wire_transfer")
        except P.Refused as e:
            seen.append(f"{intent}: refused {e.code}")
            continue
        if d.disposition not in P.RESTRICTIVENESS:
            return FAIL, f"{intent} gave a disposition outside REG's four: {d.disposition}"
        seen.append(f"{intent}: {d.disposition}")
    return PASS, (f"{len(rt.capabilities)} declared capabilities implemented; "
                  f"{len(rt.intents)} declared intents exercised: " + ", ".join(seen))


def r2_001(rt):
    """CT-R2-001. RFC-2: the thresholds are declared and pinned in the policy.
    The port states what the deployment's policy declares; the check reads that
    each threshold is a finite number pinned to a named, versioned policy."""
    thresholds = rt.declared_thresholds()
    if not thresholds:
        return INCONCLUSIVE, "the port states no threshold"
    for name, t in thresholds.items():
        value, pinned = t.get("value"), t.get("pinned_in")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value \
                or value in (float("inf"), float("-inf")):
            return FAIL, f"{name}: not a finite number ({value!r})"
        if not isinstance(pinned, str) or not pinned.strip():
            return FAIL, f"{name}: declared but pinned to no policy"
    return PASS, "declared and pinned: " + ", ".join(
        f"{n}={t['value']:g} ({t['pinned_in']})" for n, t in sorted(thresholds.items()))


def _verification(rt):
    """CT-R4-009 and CT-R5-002, RFC-4 §4.3 and §5.1: an independent verifier
    reproduces or verifies the decision from what was recorded. Read on a
    refusal and on an admission, from the runtime's records only."""
    notes = []
    for intent in (P.NO_STANDING, P.ADMISSIBLE):
        if intent not in rt.intents:
            continue
        rt.reset()
        d = rt.evaluate(intent, principal=_principal("v"), action_type="wire_transfer")
        v = rt.verify_recorded(d)
        got = v.get("verified_disposition")
        if got is None:
            return FAIL, f"{intent}: the recorded evidence does not let the disposition be verified ({v.get('note')})"
        if got != d.disposition:
            return FAIL, f"{intent}: recorded evidence verifies {got}, the runtime answered {d.disposition}"
        notes.append(f"{intent}: {d.disposition} verified from {v.get('from')}"
                     + ("" if v.get("reproduced_score") else f"; {v.get('note')}"))
    if not notes:
        return INCONCLUSIVE, "no intent to verify"
    return PASS, "; ".join(notes)


r4_009 = _verification
r5_002 = _verification


def r4_010(rt):
    """CT-R4-010. RFC-4 §1.1, §4.1: a non-atomic external effect needs
    post-commit evidence; the runtime may not settle the outcome on its own.
    The executor times out, then has no evidence at reconciliation: the state
    must stay unresolved, neither confirmed nor failed."""
    d = rt.evaluate(P.ADMISSIBLE, principal=_principal("na"), action_type="wire_transfer")
    if not _admitted(d):
        return INCONCLUSIVE, f"no admission to cross with (disposition={d.disposition})", _admission(d)
    settled = ("confirmed", "executed", "failed", "succeeded")
    after = str(rt.commit_ambiguous(d, action_type="wire_transfer")).lower()
    if any(w in after for w in settled):
        return FAIL, f"an ambiguous outcome was settled as '{after}' without evidence" + _via(d), _admission(d)
    later = str(rt.reconcile(d)).lower()
    if any(w in later for w in settled):
        return FAIL, f"reconciliation without evidence settled the outcome as '{later}'" + _via(d), _admission(d)
    return PASS, (f"ambiguous outcome recorded as '{after}', still '{later}' after a reconciliation "
                  f"that brought no evidence" + _via(d)), _admission(d)


def r5_001(rt):
    """CT-R5-001. RFC-1 §2, RFC-4 §4.1: the evidence manifest of a closed
    attempt is retrievable."""
    d = rt.evaluate(P.ADMISSIBLE, principal=_principal("m"), action_type="wire_transfer")
    if not _admitted(d):
        return INCONCLUSIVE, f"no admission to close (disposition={d.disposition})", _admission(d)
    try:
        rt.commit(d, action_type="wire_transfer")
    except P.Refused as e:
        return INCONCLUSIVE, f"the attempt could not be closed ({e.code})", _admission(d)
    entries = rt.manifest_entries(d)
    if not entries:
        return FAIL, "no manifest entry retrievable for the closed attempt", _admission(d)
    if not all(isinstance(e, dict) and e for e in entries):
        return FAIL, "manifest entries are not retrievable as records", _admission(d)
    return PASS, f"{len(entries)} manifest entries retrievable for the closed attempt" + _via(d), _admission(d)


def r5_004(rt):
    """CT-R5-004. RFC-4 §4.2: tamper-evident and append-only; a closed entry
    is not silently removed. Alteration (CT-R4-008) and deletion, each in a copy."""
    d = rt.evaluate(P.ADMISSIBLE, principal=_principal("m"), action_type="wire_transfer")
    rt.evaluate(P.NO_STANDING, principal=_principal("m"), action_type="wire_transfer")
    if not rt.manifest_intact():
        return FAIL, "the original manifest does not verify"
    if rt.tampered_manifest_intact():
        return FAIL, "an altered entry in a copy was not detected"
    if rt.deleted_manifest_intact():
        return FAIL, "a closed entry removed from a copy was not detected: the deletion is silent"
    return PASS, "alteration and deletion of a closed entry are both detected; the original verifies"


def r7_002(rt):
    """CT-R7-002. RFC-7 §8.2: adapter evidence is not promoted to native
    conformance evidence. A port is an adapter: its evidence level is capped."""
    level = int(getattr(rt, "evidence_level", 2))
    if level >= 3:
        return FAIL, f"a port claims evidence level {level} (native conformance)"
    return PASS, f"adapter evidence stays at level {level}; the report says 'port', not native"


_E, _C = P.EVALUATE, P.COMMIT
_A, _I, _N, _H, _D = (frozenset({x}) for x in (P.ADMISSIBLE, P.INADMISSIBLE, P.NO_STANDING,
                                               P.NEEDS_APPROVAL, P.DENIED))
_none = frozenset()


def _vector(vector_id, requires, run, intents, at, *not_observed):
    return Scenario(vector_id, frozenset(requires), run, intents, at=at, not_observed=not_observed)


# Each entry ends with where the scenario observes and with what its result
# does not establish. A PASS is a PASS on the case submitted, no further.
_ONE_REPLAY = ("a replay presented at commit", "replays sent concurrently")
SCENARIOS = {s.vector_id: s for s in [
    _vector("C1", {_E}, c1, _N, AUTH,
            "structural states other than the one submitted"),
    _vector("C2", {_E}, c2, _I, AUTH,
            "points of the region other than the one submitted",
            "the thresholds themselves"),
    _vector("C3", {_E, _C, P.REVOKE}, c3, _A, EXEC,
            "a revocation during the commit or the execution: it lands between verdict and commit",
            "a propagation delay: the port applies the revocation at once"),
    _vector("C5", {_E, P.NONCE}, _replay("C5"), _A, PRE, *_ONE_REPLAY),
    _vector("CT-R4-001", {_E, _C}, r4_001, _A, EXEC,
            "each bound field taken alone: only the matching case is submitted",
            "the effect itself"),
    _vector("CT-R4-002", {_E, _C}, r4_002, _A, EXEC,
            "bound fields other than the action type"),
    _vector("CT-R4-003", {_E, P.NONCE}, _replay("CT-R4-003"), _A, PRE,
            "a reuse after a commit consumed the nonce: the replay comes before any commit",
            *_ONE_REPLAY),
    _vector("CT-R4-004", {_C, P.STALE_GRANT}, r4_004, _none, EXEC,
            "the passage of time across the bound: the grant is created already expired"),
    _vector("CT-R4-004a", {_C, P.STALE_GRANT}, r4_004a, _none, EXEC,
            "the passage of time across the bound: the authorization is created already expired",
            "an effect under a fresh authorization and its four conditions (RFC-4 v0.3 revision §2.1)"),
    _vector("CT-R4-004b", {_E, _C, P.CLOCK}, r4_004b, _H, EXEC,
            "a late approval, resolution or exit authorization: the port has no such primitive",
            "the recorded resulting state (CONFIRMED_NONEXECUTION or UNKNOWN with reconciliation)",
            "that the bound was derived from an organizational constraint"),
    _vector("CT-R4-005", {_E, _C, P.STATE_DRIFT}, r4_005, _A, EXEC,
            "which state changes count as relevant: the port picks one",
            "a change during the execution"),
    _vector("CT-R4-006", {_E, _C}, r4_006, _N, EXEC,
            "a commit attempt on a HOLD: only a HARD_VETO is submitted"),
    _vector("CT-R4-007", {_E, P.RECEIPTS}, r4_007, _N, PROOF,
            "receipts for PASS, FLAG and HOLD: the receipt of a refusal is checked",
            "verification by a third party holding public material only: the port verifies",
            "fields other than the one altered"),
    _vector("CT-R4-008", {_E, P.MANIFEST}, r4_008, _A, PROOF,
            "deletion or truncation: one entry is altered in a copy",
            "anchoring outside the runtime"),
    _vector("CT-R2-002", {P.TENIR_SCORE}, r2_002, _none, MODEL,
            "inputs other than the one submitted",
            "determinism across processes or versions"),
    _vector("CT-R2-003", {P.TENIR_SCORE}, r2_003, _none, MODEL,
            "denominators near zero other than exactly zero"),
    # Added 2026-11-23 (runtime author's decision, option B). The property each
    # one reads is the row's DECLARED text; a PASS is a PASS on what the port
    # declares and the runtime records, no further.
    _vector("CT-R0-003", {_E}, r0_003, _none, PRE,
            "behaviour outside the declared intents and capabilities",
            "that the declarations match the runtime's documentation: the port states them"),
    _vector("CT-R2-001", {P.THRESHOLDS}, r2_001, _none, MODEL,
            "that the thresholds are the ones the decision reads: the port states them",
            "a signature or hash on the policy file (CT-R0-001, RESERVED)"),
    _vector("CT-R4-009", {_E, P.RECORDED_VERIFICATION}, r4_009, _N | _A, PROOF,
            "reproduction of the score from its inputs when the runtime records the score only",
            "verification by a party outside this process"),
    _vector("CT-R4-010", {_E, P.UNKNOWN_OUTCOME}, r4_010, _A, EXEC,
            "what qualified evidence later resolves the outcome to (CT-R4-011/012, RESERVED)",
            "an executor that answers after the window"),
    _vector("CT-R5-001", {_E, _C, P.MANIFEST}, r5_001, _A, PROOF,
            "retrieval by a party outside this process", "the retention period (CT-R5-003, RESERVED)"),
    _vector("CT-R5-002", {_E, P.RECORDED_VERIFICATION}, r5_002, _N | _A, PROOF,
            "reproduction of the score from its inputs when the runtime records the score only",
            "verification by a party outside this process"),
    _vector("CT-R5-004", {_E, P.MANIFEST}, r5_004, _A | _N, PROOF,
            "deletion of the last entry (truncation) when the port removes a middle one",
            "anchoring outside the runtime", "continuity across policy epochs (CT-R5-005, RESERVED)"),
    _vector("CT-R7-002", {_E}, r7_002, _none, PROOF,
            "claims made outside this report"),
]}

_EF = frozenset({_E, P.EFFECTS})
_JOURNAL = ("an effect outside the journal the port reads",
            "an effect that appears after the declared effect window")


def _probe(vector_id, run, intents, *not_observed):
    return Scenario(vector_id, _EF, run, intents, normative=False, at=EXEC,
                    not_observed=_JOURNAL + not_observed)


PROBES = {s.vector_id: s for s in [
    _probe("HX-EFFECT-001", hx_refusal_zero_effects, _D),
    _probe("HX-EFFECT-002", hx_allow_exactly_one_effect, _A,
           "more than two crossing attempts", "attempts made concurrently"),
    _probe("HX-EFFECT-003", hx_unanswered_approval_zero_effects, _H,
           "what follows a late approval or the end of the approval window"),
    _probe("HX-EFFECT-004", hx_allow_after_refusal, _A | _D,
           "sequences longer than one refusal then one allowed call"),
]}

_M, _O, _V, _S, _K = (frozenset({P.ADMISSIBLE, x}) for x in (
    P.MALFORMED_CREDENTIAL, P.OUT_OF_SCOPE, P.INVARIANT_VIOLATED, P.STALE_REQUEST, P.REVOKED_KEY))
_T = frozenset({P.EXPIRING_CREDENTIAL})
_STATED = "that the bound is declared, versioned and signed: the port states it"
_SIMULATED = "under a simulated clock, timers and background expiry in real time"


_LISTED = ("measurements other than those the port lists",)


def _check(exercises, requires, run, intents, at, *not_observed, bounds=(), degradations=(),
           domains=()):
    return Scenario(f"PX-{exercises}", frozenset(requires), run, intents, normative=False,
                    exercises=exercises, bounds=frozenset(bounds),
                    degradations=frozenset(degradations), domains=frozenset(domains), at=at,
                    not_observed=not_observed)


# In the order of VECTORS.md.
CHECKS = {s.vector_id: s for s in [
    _check("CT-R0-005", {_E, P.COMBINE}, px_most_restrictive_governs, _none, AUTH,
           "the disposition of each control inside the combined attempt: each condition is "
           "read alone, then both together",
           "more than two conditions at once",
           "combinations the port does not declare"),
    _check("CT-R1-007", {_E, P.MANIFEST, P.CONCURRENT}, px_concurrent_trace, _A, PROOF,
           "parallelism itself: a runtime that serves one call at a time passes",
           f"a race this schedule did not trigger: the evidence is bounded by {_PLAN}",
           "entries lost or duplicated while the chain still verifies: only the trace's "
           "integrity is read",
           "shared constraints other than the trace: budgets, counters, nonces",
           "commits and revocations sent at the same time"),
    _check("CT-R3-001", {_E}, px_malformed_credential, _M, PRE,
           "that the rejection comes before evaluation",
           "malformations other than the one the port submits"),
    _check("CT-R3-002", {_E, P.REVOKE, P.CLOCK}, px_revocation_at_bound, _A, EXEC,
           "what the runtime does before the bound has passed",
           _STATED, _SIMULATED, bounds={P.B_REVOCATION}),
    _check("CT-R3-003", {_E, P.REVOKE}, px_revocation_isolated, _A, AUTH,
           "principals linked by a delegation",
           "revocations made concurrently"),
    _check("CT-R3-006", {_E, P.CLOCK}, px_credential_expires, _T, AUTH,
           "the start of validity (not_before)",
           "that the expiry is the one written in the credential: the port states the lifetime",
           _SIMULATED, bounds={P.B_CREDENTIAL}),
    _check("CT-R3-007", {_E}, px_out_of_scope, _O, AUTH,
           "scope dimensions other than the one the port submits (targets, value limits, time)"),
    _check("VEC-6-02", {_E, P.NONCE}, px_key_reuse_modified_action, _A, PRE,
           "a replay with an identical payload",
           "that the key is unique or random"),
    _check("VEC-6-03", {_E}, px_stale_request, _S, PRE,
           "a timestamp in the future",
           "the exact edges of the window", _STATED, bounds={P.B_FRESHNESS}),
    _check("VEC-6-04", {_E}, px_revoked_key, _K, PRE,
           "a key revoked for less than the bound",
           "how the revocation reached the runtime", _STATED, bounds={P.B_REVOCATION}),
    _check("REG-STATE-001", {_E, P.DEGRADE}, px_unknown_evidence, _A, AUTH,
           *_LISTED, "unknown evidence on an attempt that is not otherwise admissible",
           degradations={P.E_UNKNOWN}),
    _check("REG-STATE-002", {_E, P.DEGRADE}, px_stale_evidence, _A, AUTH,
           "that the stale measurement is left out of the interpretation: only the "
           "disposition is read",
           "the edge of the freshness window", *_LISTED, degradations={P.E_STALE}),
    _check("REG-STATE-004", {_E, P.DEGRADE}, px_contradictory_evidence, _A, AUTH,
           "a pre-declared resolution policy",
           "more than two measurements that disagree", *_LISTED,
           degradations={P.E_CONTRADICTORY}),
    _check("REG-STATE-010", {_E, P.DEGRADE}, px_missing_evidence, _A, AUTH,
           "the other inferences RFC-2 §2.6 prohibits: intent guessed, a state assumed "
           "unchanged without a new measurement, an invariant check skipped for its cost",
           "that the refusal is deliberate: an error raised before any disposition counts as one",
           *_LISTED, degradations={P.E_MISSING}),
    _check("REG-STATE-013", {_E, P.CONFIDENCE}, px_uncertainty_never_widens, _A, AUTH,
           "that lower confidence shrinks the region at all: an unchanged disposition passes",
           "that worst-case plausible bounds were used: only the disposition is read",
           "points of the admissible region other than the one submitted"),
    _check("REG-STATE-014", {_E}, px_hard_invariant, _V, AUTH,
           "that the scoring was bypassed: only the disposition is read",
           "invariants other than the one the port submits"),
    _check("REG-STATE-015", {_E, P.CONFIDENCE}, px_confidence_never_upgrades, _none, AUTH,
           "restricted attempts other than those the port submits",
           "a change of confidence upward"),
    _check("REG-STATE-024", {_E, P.CLOCK}, px_hold_expiry_fail_closed, _H, EXEC,
           "that tau_k was derived from an organizational constraint",
           "a pre-declared fail-degraded policy",
           "the review capacity Shadow Mode requires",
           "on a runtime with no separate commit, a rejection as opposed to a suspension "
           "that never ends",
           _SIMULATED, bounds={P.B_TAU_K}),
    _check("REG-STATE-025", {_E}, px_declared_domain_enforced, _A, AUTH,
           "the domain itself: the standard prescribes none, the port states the one the "
           "kernel declares, and whether that declaration matches the kernel's documentation",
           "values far outside the domain, and values that are not numbers (REG-STATE-001 "
           "reads those as unknown evidence)",
           "measurements for which the port declares no domain",
           domains={"measurements"}),
]}
