"""Interpréteur de modèle des machines LC et des contrats de portes candidats.

Ce module exécute lc-machines.candidate.json et gate-contracts.candidate.json pour
des tests de modèle. Ce n'est ni une implémentation de REG-ARCH, ni une preuve de
conformité d'un runtime : un résultat ici porte sur le modèle, à un SHA donné.

La création d'Écart n'est pas réécrite : elle appelle l'oracle g_ecart de la
candidate (audits/reg-arch-v0.4.1/test_contract_oracles.py), sans le modifier.
"""
from __future__ import annotations

import importlib.util
import json
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORACLES_PATH = HERE.parent / "reg-arch-v0.4.1" / "test_contract_oracles.py"


def _load_oracles():
    spec = importlib.util.spec_from_file_location("reg_arch_v041_oracles", ORACLES_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


oracles = _load_oracles()
MACHINES = json.loads((HERE / "lc-machines.candidate.json").read_text(encoding="utf-8"))
CONTRACTS = json.loads((HERE / "gate-contracts.candidate.json").read_text(encoding="utf-8"))
MACHINE = {m["id"]: m for m in MACHINES["machines"]}
GATE = {g["id"]: g for g in CONTRACTS["gates"]}

EVALUATED_TYPES = {"gate", "local_contract"}
UNREFUSABLE_TYPES = {"mechanism", "external_rule", "observation", "recorded_act", "service_mechanism"}
# Correspondance avec l'énumération refusal_category de trace-schema.json.
# « Liaison insuffisante » (010bis b) n'y a pas de valeur : constat C-10 du registre, épinglé par K01.
SCHEMA_CATEGORY = {"a": "MISSING_AUTHORITY", "b": "AMBIGUOUS_LINK", "c": "MISSING_CRITERIA"}
INVALID_AUTHORITY_CODES = {"MANDATE_INVALID", "MANDATE_CHAIN_INVALID", "MANDATE_CEILING_EXCEEDED", "MANDATE_SUSPENDED",
                           "APPROVAL_NOT_AUTHENTICATED", "APPROVAL_RECORD_INCOMPLETE", "APPROVAL_CHANNEL_NOT_ADMITTED",
                           "APPROVAL_TRUST_ROOT_NOT_ADMITTED"}
AMBIGUOUS_LINK_CODES = {"LINK_AMBIGUOUS"}


def _as_list(value):
    if value is None:
        return [None]
    return value if isinstance(value, list) else [value]


def schema_category(category, reason):
    if category == "a":
        return "INVALID_AUTHORITY" if reason in INVALID_AUTHORITY_CODES else "MISSING_AUTHORITY"
    if category == "b":
        return "AMBIGUOUS_LINK" if reason in AMBIGUOUS_LINK_CODES else "INSUFFICIENT_LINK"
    return SCHEMA_CATEGORY.get(category)


@dataclass
class Context:
    """Hypothèses d'un test. Une désignation ici est une hypothèse de test, jamais une nomination."""
    designations: frozenset = frozenset()
    durable_journal: bool = True
    active_manifest: bool = True


@dataclass
class Obj:
    id: str
    lc: str
    state: str
    revision: int = 1
    outcome: str | None = None
    links: dict = field(default_factory=dict)


@dataclass
class Decision:
    status: str                     # ACCEPTED, REFUSED ou NOT_PROCESSED
    transition: str | None = None
    applied: bool = False
    reason: str | None = None
    category: str | None = None     # a, b, c, ordinary
    gap_status: str | None = None   # CREATED, REUSED, REFUSED, ABORTED, NO_DURABLE_RECORDER…
    gap_id: str | None = None
    new_object: str | None = None


class Model:
    def __init__(self, ctx: Context | None = None):
        self.ctx = ctx or Context()
        self.objects: dict[str, Obj] = {}
        self.events: list[dict] = []
        self.gstate = oracles.State()

    # ── recherche ────────────────────────────────────────────────────────────
    def _match(self, machine, obj, to, outcome, via):
        found = []
        for t in machine["transitions"]:
            if via and t["id"] != via:
                continue
            current = None if obj is None else obj.state
            if current not in _as_list(t["from"]):
                continue
            if t["kind"] == "outcome":
                if outcome is None or obj is None or obj.outcome != t.get("outcome_from"):
                    continue
                if outcome not in _as_list(t.get("outcome_to")):
                    continue
            elif t.get("to") != to:
                continue
            found.append(t)
        return found

    def _forbidden(self, machine, obj, to, outcome):
        for x in machine["forbidden"]:
            if "outcome_from" in x:
                if obj is not None and obj.outcome == x["outcome_from"] and outcome == x["outcome_to"]:
                    return x
            elif obj is not None and x["from"] == obj.state and x["to"] == to:
                return x
        return None

    # ── évaluation ───────────────────────────────────────────────────────────
    def _authority_key(self, t):
        d = t["decided_by"]
        return d["ref"] if d["type"] == "gate" else t["id"]

    def _evaluate(self, t, obj, inputs):
        d = t["decided_by"]
        kind = d["type"]
        if kind in UNREFUSABLE_TYPES:
            if t.get("requires_outcome") and (obj is None or obj.outcome != t["requires_outcome"]):
                return "OUTCOME_PRECONDITION_UNMET", "ordinary"
            if t.get("creates_new_identity") and not inputs.get("retry_eligible"):
                return "RETRY_NOT_ELIGIBLE", "ordinary"
            return None, None
        if kind == "gate_ecart":
            return "RESERVED_TO_G_ECART", "ordinary"
        if kind == "gate":
            checks = GATE[d["ref"]]["fields"]["conditions"].get("checks", [])
            authority_required = True
        else:
            authority = d.get("authority", {})
            authority_required = authority.get("required", True)
            if d.get("criteria_status") == "ABSENT":
                if authority_required and self._authority_key(t) not in self.ctx.designations:
                    return "AUTHORITY_ABSENT", "a"
                return "CRITERIA_ABSENT", "c"
            checks = d.get("checks", [])
        if authority_required and self._authority_key(t) not in self.ctx.designations:
            return "AUTHORITY_ABSENT", "a"
        for check in checks:
            when = check.get("applies_when")
            if when and not inputs.get(when):
                continue
            if check.get("criterion") == "ABSENT":
                return check["refusal"], "c"
            if "derived_from_state" in check:          # tiré de l'état courant, pas d'une déclaration
                satisfied = obj is not None and obj.state in check["derived_from_state"]
            else:
                satisfied = inputs.get(check["id"]) is True   # absent ou faux : indéterminé, donc non passant
            if not satisfied:
                return check["refusal"], check["category"]
        return None, None

    def decide_link(self, gate_id, subject_id, inputs=None):
        """Évalue une porte de liaison (G-04, G-11) qui ne change l'état d'aucun cycle."""
        inputs = inputs or {}
        if not self.ctx.durable_journal:
            return Decision("NOT_PROCESSED", reason="DURABLE_JOURNAL_UNAVAILABLE")
        t = {"id": f"{gate_id}:link", "decided_by": {"type": "gate", "ref": gate_id}}
        obj = self.objects.get(subject_id)
        requested = self._event("REQUESTED", subject_id, t)
        reason, category = self._evaluate(t, obj, inputs)
        if reason:
            decided = self._event("DECIDED", subject_id, t, decision="REFUSED", reason=reason, category=category,
                                  causation_event_ids=[requested["event_id"]])
            result = Decision("REFUSED", t["id"], reason=reason, category=category)
            if category in {"a", "b", "c"}:
                self._attempt_gap(result, decided, obj, subject_id)
            return result
        self._event("DECIDED", subject_id, t, decision="ACCEPTED", causation_event_ids=[requested["event_id"]])
        return Decision("ACCEPTED", t["id"])

    # ── journal ──────────────────────────────────────────────────────────────
    def _event(self, event_type, obj_id, t, **extra):
        gate_id = t["decided_by"].get("ref") if t and t["decided_by"]["type"] == "gate" else (t["id"] if t else None)
        record = {"event_id": f"ev-{len(self.events) + 1}", "event_type": event_type, "object_id": obj_id,
                  "transition": t["id"] if t else None, "gate_id": gate_id,
                  "gate_version": (GATE[gate_id]["version"] if gate_id in GATE else MACHINES["version"]) if gate_id else None}
        record.update(extra)
        self.events.append(record)
        return record

    def events_of(self, obj_id):
        return [e for e in self.events if e["object_id"] == obj_id]

    # ── API ──────────────────────────────────────────────────────────────────
    def seed(self, lc, obj_id, state, outcome=None, revision=1):
        """Place un objet dans un état donné, pour préparer un test (pas une transition)."""
        self.objects[obj_id] = Obj(obj_id, lc, state, revision, outcome)
        return self.objects[obj_id]

    def request(self, lc, obj_id, to=None, *, outcome=None, via=None, inputs=None, apply=True,
                expected_revision=None, new_id=None, source=None):
        inputs = inputs or {}
        machine = MACHINE[lc]
        obj = self.objects.get(obj_id)
        if not self.ctx.durable_journal:
            return Decision("NOT_PROCESSED", reason="DURABLE_JOURNAL_UNAVAILABLE")
        candidates = self._match(machine, obj, to, outcome, via)
        if not candidates:
            forbidden = self._forbidden(machine, obj, to, outcome)
            reason = "TRANSITION_FORBIDDEN" if forbidden else "TRANSITION_UNDEFINED"
            self._event("REQUESTED", obj_id, None, to=to, outcome=outcome)
            self._event("DECIDED", obj_id, None, decision="REFUSED", reason=reason, category="ordinary",
                        rule=forbidden["id"] if forbidden else None)
            return Decision("REFUSED", reason=reason, category="ordinary")
        if len(candidates) > 1:
            raise ValueError(f"demande ambiguë, préciser via= parmi {[c['id'] for c in candidates]}")
        t = candidates[0]
        creating = obj is None or t.get("creates_new_identity")
        if t.get("creates_new_identity") and (not new_id or new_id == obj_id):
            raise ValueError("une nouvelle tentative exige une nouvelle identité (new_id distinct)")
        requested = self._event("REQUESTED", obj_id, t, to=to, outcome=outcome)
        if creating and new_id and new_id != obj_id and new_id in self.objects:
            # Une identité existante n'est jamais réécrite par une création (RC-02).
            self._event("DECIDED", obj_id, t, decision="REFUSED", reason="IDENTITY_ALREADY_EXISTS", category="ordinary",
                        causation_event_ids=[requested["event_id"]])
            return Decision("REFUSED", t["id"], reason="IDENTITY_ALREADY_EXISTS", category="ordinary")
        reason, category = self._evaluate(t, obj, inputs)
        if reason:
            decided = self._event("DECIDED", obj_id, t, decision="REFUSED", reason=reason, category=category,
                                  causation_event_ids=[requested["event_id"]])
            result = Decision("REFUSED", t["id"], reason=reason, category=category)
            if category in {"a", "b", "c"}:
                self._attempt_gap(result, decided, obj, obj_id)
            return result
        decided = self._event("DECIDED", obj_id, t, decision="ACCEPTED", causation_event_ids=[requested["event_id"]])
        result = Decision("ACCEPTED", t["id"])
        if not apply:
            return result
        if obj is not None and expected_revision is not None and expected_revision != obj.revision:
            self._event("NOT_APPLIED", obj_id, t, reason="EXPECTED_VERSION_CHANGED",
                        causation_event_ids=[decided["event_id"]])
            return result
        self._apply(t, obj, obj_id, lc, outcome, new_id, source, decided)
        result.applied = True
        if t.get("creates_new_identity") or obj is None:
            result.new_object = new_id or obj_id
        return result

    def _apply(self, t, obj, obj_id, lc, outcome, new_id, source, decided):
        effects = t.get("effects") if isinstance(t.get("effects"), dict) else {}
        if obj is None or t.get("creates_new_identity"):
            target_id = new_id or obj_id
            created = Obj(target_id, lc, t["to"], 1, effects.get("outcome"))
            if source:
                created.links["causation"] = source
            if obj is not None:
                created.links["previous_attempt"] = obj.id
            self.objects[target_id] = created
            self._event("APPLIED", target_id, t, state=created.state, causation_event_ids=[decided["event_id"]])
            return
        if t["kind"] == "outcome":
            obj.outcome = outcome
        else:
            obj.state = t["to"]
            if "outcome" in effects:
                obj.outcome = effects["outcome"]
        if effects.get("incident"):
            obj.links["incident"] = True
        obj.revision += 1
        self._event("APPLIED", obj_id, t, state=obj.state, outcome_value=obj.outcome,
                    causation_event_ids=[decided["event_id"]])

    def _attempt_gap(self, result, decided, obj, obj_id):
        status, gap_id = oracles.g_ecart(
            self.gstate, structural=True, refusal=decided["event_id"],
            active_version="0.4.1" if self.ctx.active_manifest else None,
            source=(obj.links.get("causation") if obj else None) or obj_id, target=obj_id,
            target_version=obj.revision if obj else 0,
            refusal_category=schema_category(result.category, result.reason), reason=result.reason)
        result.gap_status, result.gap_id = status, gap_id
        if gap_id and gap_id not in self.objects:
            self.objects[gap_id] = Obj(gap_id, "LC-08", "DETECTED", 1, None, {"causation": decided["event_id"]})

    def gap_trace(self, gap_id):
        return self.gstate.gaps.get(gap_id)
