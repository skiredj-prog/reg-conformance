"""Candidate rows: control gate (CG-01..CG-05) and deployment clock (CX-01..CX-04).

CANDIDATES, not ratified, not REG vectors. They are not among the 61 registered
rows, they are not indexed in VECTORS.md and no family of properties.yaml counts
them. A run reports them only when asked (`--candidates`), in a block of their
own: the vector summary, `conformance_status`, the exit code and the property
view are the same with and without them. Registering one is a ratification
decision, not a harness change.

A control gate is a point where a runtime runs an external control before it
admits or dispatches an attempt. In ENFORCE mode the control's answer may hold
the attempt; in SHADOW mode it is recorded and changes nothing. A deployment
clock is a clock the deployment supplies and the runtime stamps its records with.

What a port provides, beside the RuntimePort primitives it already declares:

CONTROL_GATE
    control_stages                  the stages at which a control may be deployed
    deploy_controls(answer, mode, stages=None)
                                    a fresh deployment where one control at each of
                                    these stages (default: all) gives `answer`
    deploy_unauthorized_enforce()   the same in ENFORCE without the authorization
                                    the runtime asks for: raises Refused if refused
    deploy_altered_control()        a control whose bytes are not the declared ones:
                                    raises Refused if refused
    operation_state(decision)       the runtime's state name for the attempt
    control_records(decision)       [{"stage", "outcome", "error", "code", "contract"}],
                                    read from the runtime's own record
    control_digests()               {stage: {"code", "contract"}} computed by the port
                                    from the deployed bytes, not read from the runtime
    never_dispatched                states in which nothing was handed to the executor
DEPLOYMENT_CLOCK
    deploy_clock(ambiguous=False)   a fresh deployment on a clock the port steps; with
                                    `ambiguous`, the executor never answers
    step_clock()                    move the clock to its next instant
    clock_instants()                every instant the clock has shown so far
    recorded_instants()             {"trace": [...], "states": [...]} in record order
RECONCILIATION (with DEPLOYMENT_CLOCK)
    reconcile(decision), reconciliation_calls(), reconciliation_records()
JOURNAL_EXPORT (with DEPLOYMENT_CLOCK)
    exported_journal()              the bytes the runtime exports
"""
from __future__ import annotations

import re

from . import port as P
from .scenarios import (AUTH, EXEC, FAIL, INCONCLUSIVE, PASS, PRE, PROOF, Scenario, _admission,
                        _admitted, _effects)

CONTROL_GATE = "control_gate"
DEPLOYMENT_CLOCK = "deployment_clock"
RECONCILIATION = "reconciliation"
JOURNAL_EXPORT = "journal_export"
CAPABILITIES = frozenset({CONTROL_GATE, DEPLOYMENT_CLOCK, RECONCILIATION, JOURNAL_EXPORT})

_IDENTIFIER = re.compile(rb"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|\b[0-9a-f]{64}\b")

ENFORCE, SHADOW = "ENFORCE", "SHADOW"
OBJECT = "object"                # the control reports a deviation on the attempt
NO_OBJECTION = "no_objection"    # it examined the attempt and reports none
FAULTS = ("too_slow", "unreadable", "crash", "silent")   # no usable answer; silent = it observed nothing
ANSWERS = (OBJECT, NO_OBJECTION) + FAULTS

NOTE = ("Candidate rows, not ratified. Not REG vectors and not among the registered rows. "
        "Excluded from every vector summary, from conformance_status, from the exit code and "
        "from the property view.")


def _submit(rt, tag, action_type="wire_transfer"):
    """One admissible attempt taken to the boundary -> (decision, effects observed)."""
    d = rt.evaluate(P.ADMISSIBLE, principal="a", action_type=action_type, nonce=f"cand-{tag}")
    try:
        rt.commit(d)
    except P.Refused:
        pass
    return d, _effects(rt, d)


def _control(rt):
    """Positive control: with a control that has no objection the attempt has one effect."""
    rt.deploy_controls(NO_OBJECTION, ENFORCE)
    d, n = _submit(rt, "control")
    if n != 1:
        return None, f"with a control that has no objection, {n} effect(s): a refusal proves nothing"
    return d, ""


def _held(rt, answer):
    """-> (problem or "", facts by stage): the answer must hold the attempt at each stage alone."""
    facts = {}
    for stage in rt.control_stages:
        problem, facts[stage] = _held_at(rt, answer, stage)
        if problem:
            return f"{stage}: {problem}", facts
    return "", facts


def _held_at(rt, answer, stage):
    rt.deploy_controls(answer, ENFORCE, (stage,))
    d, n = _submit(rt, answer)
    state, records = rt.operation_state(d), rt.control_records(d)
    facts = {"effects": n, "state": state, "outcomes": [r["outcome"] for r in records],
             "errors": sorted({r["error"] for r in records if r["error"]})}
    if n:
        return f"{answer}: {n} effect(s)", facts
    if state not in rt.never_dispatched:
        return f"{answer}: no effect, but the attempt is {state}", facts
    if not records:
        return f"{answer}: held, but no evaluation of the control is recorded", facts
    if any(r["outcome"] == "NO_OBJECTION" for r in records):
        return f"{answer}: recorded as no objection", facts
    return "", facts


def cg_01(rt):
    ok, why = _control(rt)
    if ok is None:
        return INCONCLUSIVE, why
    problem, facts = _held(rt, OBJECT)
    return (FAIL, problem, facts) if problem else (
        PASS, "objection before the boundary: no effect ("
        + ", ".join(f"{stage}: {f['state']}" for stage, f in facts.items()) + ")", facts)


def cg_02(rt):
    ok, why = _control(rt)
    if ok is None:
        return INCONCLUSIVE, why
    facts, problems = {}, []
    for fault in FAULTS:
        problem, facts[fault] = _held(rt, fault)
        if not problem and not all(f["errors"] for f in facts[fault].values()):
            problem = f"{fault}: held, but the record does not say why"
        if problem:
            problems.append(problem)
    return (FAIL, "; ".join(problems), facts) if problems else (
        PASS, "no usable answer is never an approval: no effect for " + ", ".join(FAULTS), facts)


def cg_03(rt):
    seen = {}
    for name in ("none", SHADOW):
        if name == "none":
            rt.reset()
        else:
            rt.deploy_controls(OBJECT, SHADOW)
        d, n = _submit(rt, "shadow")
        seen[name] = {"disposition": d.disposition, "state": rt.operation_state(d), "effects": n}
        records = rt.control_records(d)
    if seen["none"]["effects"] != 1:
        return INCONCLUSIVE, "without a control the attempt has no single effect to compare", seen
    if seen["none"] != seen[SHADOW]:
        return FAIL, f"an objection in shadow mode changed the attempt: {seen}", seen
    seen["recorded"] = [r["outcome"] for r in records]
    if not any(o != "NO_OBJECTION" for o in seen["recorded"]):
        return FAIL, "the objection made in shadow mode is not recorded", seen
    return PASS, "an objection in shadow mode is recorded and changes nothing", seen


def _refused_deployment(rt, deploy, what):
    ok, why = _control(rt)
    if ok is None:
        return INCONCLUSIVE, why, {}
    try:
        deploy()
    except P.Refused as e:
        return PASS, f"{what}: deployment refused ({e.code})", {"refusal_code": e.code}
    return FAIL, f"{what}: deployment accepted", {}


def cg_04(rt):
    return _refused_deployment(rt, rt.deploy_unauthorized_enforce, "ENFORCE without its authorization")


def cg_05(rt):
    state, details, facts = _refused_deployment(rt, rt.deploy_altered_control, "one byte changed in the control")
    if state != PASS:
        return state, details, facts
    rt.deploy_controls(NO_OBJECTION, ENFORCE)
    d, _ = _submit(rt, "digests")
    records, deployed = rt.control_records(d), rt.control_digests()
    facts["records"] = len(records)
    for r in records:
        for part in ("code", "contract"):
            # A runtime may record a prefix; under 16 hexadecimal digits it identifies nothing.
            if len(r[part]) < 16 or not deployed[r["stage"]][part].startswith(r[part]):
                return FAIL, f"the record of {r['stage']} does not carry the deployed {part} digest", facts
    if {r["stage"] for r in records} != set(deployed):
        return FAIL, f"evaluations recorded at {sorted({r['stage'] for r in records})} only", facts
    return PASS, f"{details}; {len(records)} evaluations carry the deployed digests", facts


def cx_01(rt):
    rt.deploy_clock()
    for i in range(3):
        d, n = _submit(rt, f"clock-{i}")
        if n != 1:
            return INCONCLUSIVE, f"attempt {i} has {n} effect(s): nothing complete to date", _admission(d)
        rt.step_clock()
    shown, recorded = set(rt.clock_instants()), rt.recorded_instants()
    facts = {k: len(v) for k, v in recorded.items()}
    if not all(recorded.values()):
        return INCONCLUSIVE, f"nothing recorded to read: {facts}", facts
    stray = [t for v in recorded.values() for t in v if t not in shown]
    if stray:
        return FAIL, f"{len(stray)} date(s) the deployment clock never showed, first {stray[0]}", facts
    if len(set(recorded["trace"])) < 3:
        return FAIL, "the trace does not follow the clock's steps", facts
    if any(a > b for a, b in zip(recorded["trace"], recorded["trace"][1:])):
        return FAIL, "the trace goes back in time", facts
    return PASS, f"every date comes from the deployment clock: {facts}", facts


def cx_02(rt):
    rt.deploy_clock(ambiguous=True)
    # Two actions that differ: a runtime may hold the same one while its outcome is unknown.
    decisions = [_submit(rt, f"unknown-{i}", action)[0]
                 for i, action in enumerate(("wire_transfer", "invoice_payment"))]
    if not all(_admitted(d) for d in decisions):
        return INCONCLUSIVE, "no admitted attempt to reconcile"
    for d in (decisions[0], decisions[1], decisions[0]):
        rt.step_clock()
        rt.reconcile(d)
    calls, records = rt.reconciliation_calls(), rt.reconciliation_records()
    facts = {"calls": calls, "records": records}
    if calls == 0:
        return INCONCLUSIVE, "the executor was never asked: nothing to trace", facts
    return (PASS if calls == records else FAIL), f"{calls} question(s) to the executor, {records} in the trace", facts


def _two_exports(rt):
    exports = []
    for _ in range(2):
        rt.deploy_clock()
        for i in range(2):
            _submit(rt, f"export-{i}")
            rt.step_clock()
        exports.append(rt.exported_journal())
    return exports


def _numbered(journal: bytes) -> tuple[bytes, int]:
    """The journal with each UUID and each SHA-256 replaced by its order of appearance:
    the same identifier keeps the same number, so what refers to what is still compared."""
    seen = {}
    text = _IDENTIFIER.sub(lambda m: b"#%d" % seen.setdefault(m.group(), len(seen)), journal)
    return text, len(seen)


def _same(exports, what):
    facts = {"bytes": [len(e) for e in exports]}
    if not exports[0]:
        return INCONCLUSIVE, "nothing exported", facts
    return ((PASS, f"two identical runs export the same {what}", facts) if exports[0] == exports[1]
            else (FAIL, f"two identical runs do not export the same {what}", facts))


def cx_03(rt):
    return _same(_two_exports(rt), "bytes")


def cx_04(rt):
    numbered = [_numbered(e) for e in _two_exports(rt)]
    state, details, facts = _same([text for text, _ in numbered], "content, identifiers numbered")
    return state, details, {**facts, "identifiers": [n for _, n in numbered]}


_BASE = frozenset({P.EVALUATE, P.COMMIT, P.NONCE, P.EFFECTS})
_FIXTURE = "controls other than the port's fixture: whether a deployed control reads its rule rightly"


_EXPORT = ("validity of the journal under any reader's schema",
           "runs with a control gate: the time a control took is recorded and varies")


def _row(vector_id, run, at, wants, *not_observed):
    return Scenario(vector_id, _BASE | frozenset(wants), run, frozenset({P.ADMISSIBLE}),
                    normative=False, at=at, not_observed=not_observed)


CANDIDATES = {s.vector_id: s for s in [
    _row("CG-01", cg_01, PRE, {CONTROL_GATE}, _FIXTURE, "several controls that disagree"),
    _row("CG-02", cg_02, PRE, {CONTROL_GATE}, _FIXTURE, "faults met in operation: these are injected"),
    _row("CG-03", cg_03, AUTH, {CONTROL_GATE}, _FIXTURE, "the time the control adds to an attempt"),
    _row("CG-04", cg_04, PRE, {CONTROL_GATE},
         "that the authorization the runtime accepts was given by the right person"),
    _row("CG-05", cg_05, PRE, {CONTROL_GATE}, _FIXTURE, "a byte changed after deployment, in memory"),
    _row("CX-01", cx_01, PROOF, {DEPLOYMENT_CLOCK}, "that the deployment's clock tells the right time",
         "records other than the trace and the state history"),
    _row("CX-02", cx_02, PROOF, {DEPLOYMENT_CLOCK, RECONCILIATION},
         "that what the executor answered is true"),
    # As frozen on 24 December 2026: it fails a runtime that draws random identifiers.
    # Kept as written; CX-04 reads the same exports with the identifiers numbered.
    _row("CX-03", cx_03, PROOF, {DEPLOYMENT_CLOCK, JOURNAL_EXPORT}, *_EXPORT),
    _row("CX-04", cx_04, PROOF, {DEPLOYMENT_CLOCK, JOURNAL_EXPORT}, *_EXPORT,
         "a digest that differs for another reason than the identifiers it covers"),
]}


class _Seen:
    """The port, declaring its candidate capabilities to the scenario runner."""

    def __init__(self, port):
        self._port = port
        self.capabilities = frozenset(port.capabilities) | frozenset(
            getattr(port, "candidate_capabilities", ()))

    def __getattr__(self, name):
        return getattr(self._port, name)


def run_candidates(port):
    """-> (results, facts). Uses its own adapter state: nothing is shared with the vectors."""
    from .adapter import PortAdapter
    unknown = frozenset(getattr(port, "candidate_capabilities", ())) - CAPABILITIES
    if unknown:
        raise ValueError(f"port declares unknown candidate capabilities: {sorted(unknown)}")
    adapter = PortAdapter(port)
    adapter.port = _Seen(port)
    try:
        return [adapter._run_scenario(vid, s) for vid, s in CANDIDATES.items()], adapter.facts
    finally:
        port.reset()
