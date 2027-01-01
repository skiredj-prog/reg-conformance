"""Port over the TENIR-Gov 5.8 development line: the 5.7.6 port, plus what the
candidate rows (`harness/candidates.py`) need. CANDIDATE, mapping PROVISIONAL.

The registered rows run exactly as with `TenirGov576Port`: `reset()` is that
port's and deploys neither a control gate nor a deployment clock. Only the
`deploy_*` calls, which no registered row makes, build another deployment.

The controls deployed here are FIXTURES written by this port in the control file
format the gate reads (PARAMS and SPEC blocks, report
reg-translation-studio/essai v2). They answer what the row asks them to answer:
they exercise the gate, not a rule. ENFORCE is authorized with
`enforce_unadmitted=True`, the runtime's explicit flag for tests: no admission
act is written or simulated here.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

from .. import candidates as C
from .. import port as P
from . import tenir_gov as base
from .tenir_gov_576 import (FLAG_CONDITION, TAU_K, TAU_K_SOURCE, TenirGov576Port,
                            _AcknowledgingGovernor)

STAGES = ("PRE_ADMISSION", "PRE_DISPATCH")
START = datetime(2026, 1, 1, tzinfo=timezone.utc)
STEP = timedelta(minutes=1)
CONTRACT_VERSION = "0.3-projet"
SPEC_VERSION = 4
MAX_DURATION_MS = 3000          # of the fixture controls; `too_slow` sleeps past it
RULE_TEXT = "Harness fixture: answers what the candidate row asks."
_RECORD = re.compile(r"evaluated .*?code sha256 ([0-9a-f]+), contract sha256 ([0-9a-f]+)\)")
_ERROR = re.compile(r" Error ([A-Z_]+):")

_PROGRAM = r'''
import json
import sys
import time


def main(argv):
    answer = PARAMS["controls"][0]["answer"]
    with open(argv[1], "rb") as stream:
        effects = json.loads(stream.read().decode("utf-8")).get("provider_effects") or []
    if effects and answer == "crash":
        raise RuntimeError("injected by the harness")
    if effects and answer == "too_slow":
        time.sleep(60)
    if effects and answer == "unreadable":
        sys.stdout.write("not a report")
        return 0
    if answer == "silent":
        effects = []
    failing = [{"key": e.get("idempotency_key"), "code": "HARNESS_OBJECTION",
                "reference": e.get("provider_reference"), "other": None}
               for e in effects if answer == "object"]
    verdict = "ECART_OBSERVE" if failing else "AUCUN_ECART_OBSERVE" if effects else "AUCUNE_OBSERVATION"
    sys.stdout.write(json.dumps({
        "format": "reg-translation-studio/essai", "format_version": 2, "profile_id": PARAMS["profile_id"],
        "status": "CANDIDAT_NON_ADMIS", "evidence_level": "NON_ETABLI", "verdict": verdict,
        "controls": [{"id": "OBS_HARNESS_FIXTURE", "fidelity": "PARTIELLE", "verdict": verdict,
                      "examined": len(effects), "failing": failing, "unreadable": [], "to_review": [],
                      "to_complete": []}]}))
    return {"ECART_OBSERVE": 1, "AUCUN_ECART_OBSERVE": 0}.get(verdict, 2)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
'''


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fixture(answer: str, stage: str, mode: str) -> tuple[bytes, bytes]:
    """-> (contract, control) bytes: a control that gives `answer`, bound to its contract."""
    rule_sha = _sha(RULE_TEXT.encode())
    params = json.dumps({
        "profile_id": "CAND_REG_HARNESS", "rule_id": "HARNESS", "rule_text_sha256": rule_sha,
        "generated_by": "REG harness", "status": "CANDIDAT_NON_ADMIS",
        "controls": [{"id": "OBS_HARNESS_FIXTURE", "from": "CAND_HARNESS_FIXTURE", "source": "READER",
                      "obligation": "fixture", "answer": answer}]}, indent=1)
    marker = "reg-translation-studio/controles"
    spec = json.dumps({"marker": marker, "version": SPEC_VERSION,
                       "controls": {"OBS_HARNESS_FIXTURE": {"fidelity": "PARTIELLE"}}})
    code = ("import json\n\nPARAMS = json.loads(r'''" + params + "''')\n\nSPEC = json.loads(r'''"
            + spec + "''')\n" + _PROGRAM).encode()
    contract = {
        "contract_version": CONTRACT_VERSION, "control_id": "ENF_HARNESS_" + stage,
        "source": {"rule_id": "HARNESS", "rule_text": RULE_TEXT, "rule_text_sha256": rule_sha,
                   "candidate_property": "CAND_HARNESS_FIXTURE", "observation_control": "OBS_HARNESS_FIXTURE",
                   "origin": "READER", "declared_by_recorded": True, "studio_profile_id": "CAND_REG_HARNESS",
                   "studio_spec_marker": marker, "studio_spec_version": SPEC_VERSION},
        "stage": stage, "mode": mode,
        "invocation": {"kind": f"STUDIO_CONTROL_FILE_V{SPEC_VERSION}", "args": [],
                       "view": "reg-translation-studio/journal/1+vue-de-porte",
                       "attribution": "CANDIDATE_KEY_ONLY", "max_duration_ms": MAX_DURATION_MS},
        "inputs": [{"name": "the attempt itself", "availability": "ADDED_IN_5_8_DEV"}],
        "outcomes": ["NO_OBJECTION", "HOLD"],
        "line_mapping": {"failing": "HOLD", "unreadable": "HOLD", "to_review": "HOLD", "none": "NO_OBJECTION"},
        "on_error": "HOLD", "on_missing_input": "HOLD", "side_effects": "NONE", "deterministic": True,
        "binding": {"code_sha256": _sha(code), "params_sha256": _sha(params.encode()),
                    "spec_sha256": _sha(spec.encode()), "runtime": "REG harness fixture"},
        "admission": {"status": "CANDIDAT_NON_ADMIS", "admitted_by": None, "evidence_level": "NON_ETABLI"},
        "fidelity": {"covers": "nothing: a harness fixture", "does_not_cover": ["any rule"]}}
    return json.dumps(contract, sort_keys=True).encode(), code


class _Clock:
    """The deployment's clock: it moves only when the harness steps it."""

    def __init__(self):
        self.shown = [START]

    def __call__(self):
        return self.shown[-1]

    def step(self):
        self.shown.append(self.shown[-1] + STEP)


class _CountingProvider(base._JournalProvider):
    """The journal executor; counts reconciliation calls, and never answers when told so."""

    def __init__(self, never_answers=False):
        super().__init__()
        self.never_answers, self.questions = never_answers, 0

    def execute(self, idempotency_key, *args, **kwargs):
        if self.never_answers:
            self.ambiguous.add(idempotency_key)
        return super().execute(idempotency_key, *args, **kwargs)

    def reconcile(self, *args, **kwargs):
        self.questions += 1
        return super().reconcile(*args, **kwargs)


class TenirGov58Port(TenirGov576Port):
    name = "tenir-governance (5.8 development line, control gate and deployment clock)"
    interface_mode = "port:tenir-governance+flag_conditions"
    candidate_capabilities = frozenset({C.CONTROL_GATE, C.DEPLOYMENT_CLOCK, C.RECONCILIATION,
                                        C.JOURNAL_EXPORT})
    control_stages = STAGES
    never_dispatched = frozenset({"created", "hold", "reserved", "failed", "escalated"})

    def __init__(self):
        try:
            import tenir_governance.controls  # noqa: F401
        except ImportError as exc:
            raise RuntimeError("this port needs the control gate of the 5.8 development line; "
                               "use TenirGov576Port for 5.7.6 and 5.7.7") from exc
        super().__init__()

    def _deploy(self, *, gate=None, clock=None, provider=None):
        from tenir_governance.composition import CompositionPolicy, DualKernelGovernor
        from tenir_governance.membrane import MembraneState, TransitionMembrane
        from tenir_governance.objects import Resource
        self.reset()
        # reset() bound its state to its own registry: a deployment has its own.
        self._state = MembraneState()
        self._state.register_resource(Resource(resource_id=base._BUDGET, capacity=base._CAPACITY))
        if provider is not None:
            self._provider = provider
        self._clock, self._digests = clock, {}
        self._inner = DualKernelGovernor(
            self._scoring, TransitionMembrane(self._state), provider=self._provider,
            policy=CompositionPolicy(flag_conditions=(FLAG_CONDITION,), hold_tau_k_seconds=TAU_K,
                                     hold_tau_k_source=TAU_K_SOURCE),
            clock=clock, control_gate=gate)
        self._gov = _AcknowledgingGovernor(self._inner)

    # -- control gate ---------------------------------------------------------
    def _gate(self, answer, mode, stages, authorized=True, alter=False):
        from tenir_governance.controls import ContractError, ControlGate, GateContract
        pairs = {s: fixture(answer, s, mode) for s in stages}
        try:
            contracts = [GateContract.from_bytes(contract, code + b"#" if alter else code)
                         for contract, code in pairs.values()]
            gate = ControlGate(contracts, enforce_unadmitted=authorized)
        except ContractError as exc:
            raise P.Refused(f"NATIVE:{exc.code}", None, str(exc)) from exc
        return gate, {s: {"contract": _sha(contract), "code": _sha(code)}
                      for s, (contract, code) in pairs.items()}

    def deploy_controls(self, answer, mode, stages=None):
        gate, digests = self._gate(answer, mode, stages or STAGES)
        self._deploy(gate=gate)
        self._digests = digests

    def deploy_unauthorized_enforce(self):
        self._deploy(gate=self._gate(C.NO_OBJECTION, C.ENFORCE, STAGES, authorized=False)[0])

    def deploy_altered_control(self):
        self._deploy(gate=self._gate(C.NO_OBJECTION, C.ENFORCE, STAGES, alter=True)[0])

    def operation_state(self, decision):
        return self._inner.registry.get(decision.decision_id).state.value

    def control_records(self, decision):
        records = []
        for e in self._inner.ledger.find_by_idempotency_key(decision.decision_id):
            if e.kernel != "control":
                continue
            digests, error = _RECORD.search(e.rationale), _ERROR.search(e.rationale)
            records.append({"stage": next((s for s in STAGES if s in e.rationale), ""),
                            "outcome": e.decision, "error": error.group(1) if error else "",
                            "code": digests.group(1) if digests else "",
                            "contract": digests.group(2) if digests else ""})
        return records

    def control_digests(self):
        return self._digests

    # -- deployment clock -----------------------------------------------------
    def deploy_clock(self, ambiguous=False):
        self._deploy(clock=_Clock(), provider=_CountingProvider(never_answers=ambiguous))

    def step_clock(self):
        self._clock.step()

    def clock_instants(self):
        return [t.timestamp() for t in self._clock.shown]

    def recorded_instants(self):
        def seconds(value):
            if isinstance(value, (int, float)):
                return float(value)
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
        return {"trace": [seconds(e.timestamp) for e in self._inner.ledger.entries],
                "states": [seconds(h["at"]) for r in self._inner.registry.all_records()
                           for h in r.state_history]}

    def reconcile(self, decision):
        self._inner.reconcile_unknown(decision.decision_id)

    def reconciliation_calls(self):
        return self._provider.questions

    def reconciliation_records(self):
        return sum(e.kernel == "reconciliation" for e in self._inner.ledger.entries)

    def exported_journal(self):
        from tenir_governance.controls import export_journal
        effects = [{"idempotency_key": k, "provider_reference": f"journal-{i}"}
                   for i, k in enumerate(self._provider.journal, 1)]
        return json.dumps(export_journal(self._inner, synthetic=True, provider_effects=effects),
                          sort_keys=True, ensure_ascii=False).encode()
