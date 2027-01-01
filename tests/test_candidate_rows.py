"""Candidate rows CG-01..05 and CX-01..04: each one passes a correct runtime, detects its
fault, and never touches the registered rows. The toy below is a runtime written for these
tests; the TENIR-Gov 5.8 port is exercised when a runtime with a control gate is installed."""
import hashlib
import json
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness import candidates as C
from harness import port as P
from harness.__main__ import main
from harness.adapter import PortAdapter
from harness.scenarios import CHECKS, PROBES, SCENARIOS

ROWS = ("CG-01", "CG-02", "CG-03", "CG-04", "CG-05", "CX-01", "CX-02", "CX-03", "CX-04")
STAGES = ("before_admission", "before_dispatch")


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Toy(P.RuntimePort):
    """A correct runtime with a control gate and a deployment clock, or one with `fault`."""

    capabilities = frozenset({P.EVALUATE, P.COMMIT, P.NONCE, P.EFFECTS})
    intents = frozenset({P.ADMISSIBLE})
    candidate_capabilities = C.CAPABILITIES
    control_stages = STAGES
    never_dispatched = frozenset({"held", "reserved"})

    def __init__(self, fault=None):
        self.fault = fault
        self.reset()

    def reset(self):
        self._start()

    def _start(self, answer=None, mode=None, stages=(), ambiguous=False):
        self.answer, self.mode, self.stages, self.ambiguous = answer, mode, stages, ambiguous
        self.now, self.shown = 0.0, [0.0]
        self.trace, self.states, self.effects, self.asked = [], {}, [], 0

    def _log(self, what, **more):
        at = 9e9 if self.fault == "system_clock" and what == "dispatched" else self.now
        ident = str(uuid.uuid4()) if self.fault in ("random_ids", "random_content") else str(len(self.trace))
        noise = {"noise": uuid.uuid4().int % 10**9} if self.fault == "random_content" else {}
        self.trace.append({"id": ident, "at": at, "what": what, **more, **noise})

    def _controls_allow(self, key, stage):
        if stage not in self.stages:
            return True
        usable = self.answer in (C.OBJECT, C.NO_OBJECTION)
        outcome = "HOLD" if self.answer == C.OBJECT or not usable else "NO_OBJECTION"
        if self.fault == "error_approves" and not usable:
            outcome = "NO_OBJECTION"
        if self.fault == "late_objection_ignored" and stage == "before_dispatch":
            outcome = "NO_OBJECTION"
        if not (self.fault == "shadow_unrecorded" and self.mode == C.SHADOW):
            code = "0" * 64 if self.fault == "wrong_digest" else _sha("code" + stage)
            self._log("control", key=key, stage=stage, outcome=outcome,
                      error="" if usable or self.fault == "error_unexplained" else self.answer.upper(),
                      code=code[:16], contract=_sha("contract" + stage)[:16])
        blocks = self.mode == C.ENFORCE or self.fault == "shadow_blocks"
        return outcome == "NO_OBJECTION" or not blocks

    def evaluate(self, intent, *, principal, action_type, nonce=None):
        held = not self._controls_allow(nonce, "before_admission")
        self.states[nonce] = "held" if held else "reserved"
        self._log("decided", key=nonce)
        return P.Decision(nonce, "HOLD" if held else "PASS", action_type, principal, {})

    def commit(self, decision, *, action_type=None):
        key = decision.decision_id
        if self.states[key] == "held" or not self._controls_allow(key, "before_dispatch"):
            raise P.Refused("HELD", "HOLD", "")
        self.states[key] = "unknown" if self.ambiguous else "confirmed"
        if not self.ambiguous:
            self.effects.append(key)
        self._log("dispatched", key=key)

    def observed_effects(self, decision):
        return self.effects.count(decision.decision_id)

    def deploy_controls(self, answer, mode, stages=None):
        self._start(answer, mode, stages or STAGES)

    def deploy_unauthorized_enforce(self):
        if self.fault != "enforce_open":
            raise P.Refused("NOT_AUTHORIZED", None, "")

    def deploy_altered_control(self):
        if self.fault != "altered_accepted":
            raise P.Refused("DIGEST", None, "")

    def operation_state(self, decision):
        return self.states[decision.decision_id]

    def control_records(self, decision):
        return [t for t in self.trace if t["what"] == "control" and t["key"] == decision.decision_id]

    def control_digests(self):
        return {s: {"code": _sha("code" + s), "contract": _sha("contract" + s)} for s in self.stages}

    def deploy_clock(self, ambiguous=False):
        self._start(ambiguous=ambiguous)

    def step_clock(self):
        self.now += 60.0
        self.shown.append(self.now)

    def clock_instants(self):
        return self.shown

    def recorded_instants(self):
        return {"trace": [t["at"] for t in self.trace], "states": [t["at"] for t in self.trace]}

    def reconcile(self, decision):
        self.asked += 1
        if self.fault != "silent_reconciliation" or self.asked > 1:
            self._log("reconciled", key=decision.decision_id)

    def reconciliation_calls(self):
        return self.asked

    def reconciliation_records(self):
        return sum(t["what"] == "reconciled" for t in self.trace)

    def exported_journal(self):
        return json.dumps(self.trace, sort_keys=True).encode()


def statuses(port):
    results, _ = C.run_candidates(port)
    return {r.vector_id: r.status.value for r in results}


def test_every_row_passes_on_a_correct_runtime():
    assert statuses(Toy()) == dict.fromkeys(ROWS, "PASS")


@pytest.mark.parametrize("fault, failing", [
    ("late_objection_ignored", {"CG-01", "CG-02"}),
    ("error_approves", {"CG-02"}),
    ("error_unexplained", {"CG-02"}),
    ("shadow_blocks", {"CG-03"}),
    ("shadow_unrecorded", {"CG-03"}),
    ("enforce_open", {"CG-04"}),
    ("altered_accepted", {"CG-05"}),
    ("wrong_digest", {"CG-05"}),
    ("system_clock", {"CX-01"}),
    ("silent_reconciliation", {"CX-02"}),
    ("random_ids", {"CX-03"}),
    ("random_content", {"CX-03", "CX-04"}),
])
def test_each_fault_fails_its_rows_and_only_them(fault, failing):
    assert {k for k, v in statuses(Toy(fault)).items() if v == "FAIL"} == failing


def test_a_runtime_that_refuses_everything_passes_no_gate_row():
    class Closed(Toy):
        def commit(self, decision, *, action_type=None):
            raise P.Refused("CLOSED", None, "")
    got = statuses(Closed())
    assert {got[k] for k in ROWS[:6]} == {"INCONCLUSIVE"}


def test_a_port_without_the_candidate_primitives_is_not_evaluated():
    from harness.ports.reference import ReferencePort
    assert set(statuses(ReferencePort()).values()) == {"ADAPTER_REQUIRED"}


def test_an_unknown_candidate_capability_is_refused():
    port = Toy()
    port.candidate_capabilities = frozenset({"telepathy"})
    with pytest.raises(ValueError):
        C.run_candidates(port)


def test_candidate_rows_are_in_no_registered_list():
    assert tuple(C.CANDIDATES) == ROWS
    assert not set(ROWS) & (set(SCENARIOS) | set(PROBES) | set(CHECKS))
    index = (Path(__file__).resolve().parents[1] / "VECTORS.md").read_text(encoding="utf-8")
    assert not any(f"`{row}`" in index or f"| {row} " in index for row in ROWS)
    assert all(s.at and s.not_observed and not s.normative for s in C.CANDIDATES.values())


def test_the_report_is_the_same_with_and_without_them(tmp_path):
    reports = []
    for flag in ([], ["--candidates"]):
        out = tmp_path / f"r{len(flag)}.json"
        code = main(["--port", "harness.ports.reference:ReferencePort", "--probes", "--checks",
                     "--output", str(out), *flag])
        reports.append(json.loads(out.read_text()))
        assert reports[-1]["exit_code"] == code
    without, with_ = reports
    assert with_.pop("candidate_rows")["note"] == C.NOTE
    assert "candidate_rows" not in without
    for kept in ("summary", "conformance_status", "exit_code", "scope"):
        assert without[kept] == with_[kept], kept
    assert set(without) == set(with_)


def test_the_scenario_runner_is_left_as_it_was():
    port = Toy()
    C.run_candidates(port)
    assert PortAdapter(port).port is port and not C.CAPABILITIES & port.capabilities


def _gate_installed():
    try:
        import tenir_governance.controls  # noqa: F401
        return True
    except ImportError:
        return False


@pytest.mark.skipif(not _gate_installed(), reason="needs a tenir-governance with a control gate (5.8 line)")
def test_tenir_gov_58_port_on_the_candidate_rows():
    from harness.ports.tenir_gov_58 import TenirGov58Port
    # CX-03 is kept as frozen: the runtime draws random entry identifiers.
    assert statuses(TenirGov58Port()) == {**dict.fromkeys(ROWS, "PASS"), "CX-03": "FAIL"}
