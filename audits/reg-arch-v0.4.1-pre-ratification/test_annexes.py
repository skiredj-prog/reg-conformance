"""Tests de modèle des annexes candidates REG-ARCH v0.4.1 (lot B, directive PMO-REG-ARCH-DEC-2026-12-02).

Ces tests portent sur les machines LC et les contrats de portes candidats, exécutés par
lc_model.py. Ils ne qualifient aucun runtime et ne ratifient rien. Une désignation
d'autorité dans un test est une hypothèse de test, jamais une nomination (REG-ARCH-004).

Familles : S = structure et fidélité aux sources ; N = règle de non-passage (DEC-03) ;
L, H, P, X, G, C, R, D, A = comportements par cycle ; E = événements ; K = constats épinglés.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import yaml

import lc_model
from lc_model import Context, Model, oracles

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPEC = (ROOT / "specs" / "reg-arch" / "v0.4.1-candidate" / "REG-ARCH.md").read_text(encoding="utf-8")
TRACE_SCHEMA = json.loads((ROOT / "audits" / "reg-arch-v0.4.1" / "trace-schema.json").read_text(encoding="utf-8"))
ORACLE_SOURCE = (ROOT / "audits" / "reg-arch-v0.4.1" / "test_contract_oracles.py").read_text(encoding="utf-8")
FIXTURE = json.loads((ROOT / "experiments" / "reg-tranche1-latence-200ms.json").read_text(encoding="utf-8"))
GLOSSARY = yaml.safe_load((ROOT / "glossary" / "glossary-v1.yaml").read_text(encoding="utf-8"))
ATTEMPT_STATE_TEXT = (ROOT / "lifecycle" / "attempt_state.py").read_text(encoding="utf-8")
TRACEABILITY = json.loads((HERE / "traceability.candidate.json").read_text(encoding="utf-8"))
D04 = json.loads((HERE / "d04-mesure.candidate.json").read_text(encoding="utf-8"))
MACHINES, CONTRACTS, MACHINE, GATE = lc_model.MACHINES, lc_model.CONTRACTS, lc_model.MACHINE, lc_model.GATE

# Copie épinglée des listes d'états de la fixture TENIR Workbench m4 v0.1 (hors dépôt,
# sha256 8efff015cb5eff3e33615ee0607ccc282582f30de13cf380f49445476cd40c44).
M4_STATES = {
    "LC-01": ["CANDIDATE", "TESTABLE", "ADMITTED", "SUPERSEDED", "WITHDRAWN"],
    "LC-02": ["CAPTURED", "LINKED", "QUALIFIED", "REFUTED", "SUPERSEDED"],
    "LC-03": ["STATED", "CHALLENGED", "SUPPORTED", "REFUTED", "CLOSED"],
    "LC-04": ["PENDING", "AWAITING_QUALIFICATION", "UNKNOWN", "FAILED", "RESOLVED"],
    "LC-05": ["WRITTEN", "CHECKPOINTED", "ANCHORED", "CORRECTED_BY_NEW_RECORD"],
    "LC-06": ["DRAFT", "SUBMITTED", "IN_REVIEW", "ADMISSIBLE", "REJECTED", "SUPERSEDED"],
    "LC-07": ["DRAFT", "QUALIFIED", "APPROVED", "PUBLISHED", "SUPERSEDED", "WITHDRAWN"],
    "LC-08": ["DETECTED", "CLASSIFIED", "ASSIGNED", "REMEDIATED", "VERIFIED", "CLOSED"],
    "LC-09": ["DRAFT", "BUILT", "REVIEWED", "RELEASED", "SUPERSEDED", "WITHDRAWN"],
}
STATE_STATUS = {"REPRIS", "ADAPTÉ", "AJOUTÉ"}
DECIDER_TYPES = {"gate", "gate_ecart", "mechanism", "external_rule", "observation", "recorded_act",
                 "service_mechanism", "local_contract"}
FIELD_KEYS = {"identite", "autorite", "entrees", "demande", "conditions", "invariants", "effets_autorises",
              "effets_interdits", "refus", "trace", "recuperation", "frontiere"}


def norm(text):
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip()


def as_list(value):
    return value if isinstance(value, list) else [value]


def spec_lc_rows():
    rx = re.compile(r"^\| (LC-0\d) — ([^|]+?) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|$", re.M)
    return {m.group(1): [norm(g) for g in m.groups()[1:]] for m in rx.finditer(SPEC)}


def spec_gate_rows():
    rx = re.compile(r"^\| (G-\d\d) — ([^|]+?) \| ([^|]+?) \| ([^|]+?) \|$", re.M)
    return {m.group(1): [norm(g) for g in m.groups()[1:]] for m in rx.finditer(SPEC)}


def spec_025_fields():
    start = SPEC.index("champs obligatoires")
    end = SPEC.index("`gap_object_id`", start) + len("`gap_object_id`")
    return re.findall(r"`([a-z_]+)`", SPEC[start:end])


def designated(*keys, **kw):
    return Context(designations=frozenset(keys), **kw)


ALL_TRUE = {check["id"]: True for g in CONTRACTS["gates"] for check in g["fields"]["conditions"].get("checks", [])}
ALL_TRUE.update({check["id"]: True for m in MACHINES["machines"] for t in m["transitions"]
                 for check in t["decided_by"].get("checks", [])})


def inputs(**overrides):
    values = {k: v for k, v in ALL_TRUE.items()}
    values.update(overrides)
    return values


class S_StructureEtSources(unittest.TestCase):
    def test_S01_nine_cycles_match_candidate_table(self):
        rows = spec_lc_rows()
        self.assertEqual(sorted(rows), [f"LC-0{n}" for n in range(1, 10)])
        self.assertEqual(sorted(MACHINE), sorted(rows))
        for lc, (name, _obj, _pos, scope, role) in rows.items():
            m = MACHINE[lc]
            self.assertEqual(norm(m["name"]), name, lc)
            self.assertEqual(norm(m["machine_scope"]), scope, lc)
            self.assertEqual(norm(m["proposed_role"]), role, lc)
            self.assertEqual(sum(1 for s in m["states"] if s["kind"] == "initial"), 1, f"{lc} : un seul état initial")

    def test_S02_gate_rows_quote_candidate_verbatim(self):
        rows = spec_gate_rows()
        self.assertEqual(sorted(rows), [f"G-{n:02}" for n in range(1, 15)])
        self.assertEqual(sorted(g for g in GATE if g != "G-Écart"), sorted(rows))
        for gid, (name, passage, refusal) in rows.items():
            gate = GATE[gid]
            self.assertEqual(norm(gate["name"]), name, gid)
            self.assertEqual(norm(gate["candidate_row"]["passage"]), passage, gid)
            self.assertEqual(norm(gate["candidate_row"]["main_refusal"]), refusal, gid)
            self.assertEqual(norm(gate["fields"]["demande"]["text"]), passage, gid)
        self.assertIn("REG-ARCH-025", GATE["G-Écart"]["defined_by"])

    def test_S03_every_state_and_transition_is_sourced(self):
        keys = set(MACHINES["sources"])
        rx = re.compile(r"^([A-Z][A-Z0-9]|DEC-\d\d)\b")
        for m in MACHINES["machines"]:
            for item in m["states"] + m["transitions"] + m["forbidden"] + m["invariants"]:
                self.assertTrue(item.get("sources"), f"{m['id']} {item.get('id')} sans source")
                for source in item["sources"]:
                    key = rx.match(source)
                    self.assertTrue(key, f"source illisible : {source}")
                    self.assertTrue(key.group(1) in keys or key.group(1).startswith("DEC-"), source)
            for s in m["states"]:
                self.assertIn(s["status"], STATE_STATUS, f"{m['id']}.{s['id']}")

    def test_S04_transitions_reference_known_states_and_gates(self):
        for m in MACHINES["machines"]:
            states = {s["id"] for s in m["states"]}
            pairs = set()
            for t in m["transitions"]:
                for f in as_list(t["from"]):
                    self.assertTrue(f is None or f in states, f"{t['id']} : {f}")
                    pairs.add((f, t.get("to")))
                self.assertTrue(t.get("to") is None or t["to"] in states, t["id"])
                d = t["decided_by"]
                self.assertIn(d["type"], DECIDER_TYPES, t["id"])
                if d["type"] == "gate":
                    self.assertIn(d["ref"], GATE, t["id"])
                if d["type"] == "local_contract":
                    self.assertIn(d["criteria_status"], {"PROPOSED", "ABSENT"}, t["id"])
                    if d["criteria_status"] == "PROPOSED":
                        self.assertTrue(d.get("checks"), t["id"])
                if t["kind"] == "outcome":
                    for value in [t["outcome_from"]] + as_list(t["outcome_to"]):
                        self.assertIn(value, m["outcome_values"], t["id"])
            for x in m["forbidden"]:
                if "from" in x:
                    self.assertIn(x["from"], states, x["id"])
                    self.assertNotIn((x["from"], x["to"]), pairs, f"{x['id']} interdit une transition définie")

    def test_S05_contract_fields_cover_007_and_dec03(self):
        mapped = set(CONTRACTS["field_map"]["REG-ARCH-007"].values())
        for keys in CONTRACTS["field_map"]["DEC-03"].values():
            mapped |= set(keys)
        self.assertEqual(mapped, FIELD_KEYS)
        self.assertEqual(len(CONTRACTS["field_map"]["REG-ARCH-007"]), 9)
        self.assertEqual(len(CONTRACTS["field_map"]["DEC-03"]), 6)
        for gate in CONTRACTS["gates"]:
            self.assertEqual(set(gate["fields"]), FIELD_KEYS, gate["id"])
            for key, value in gate["fields"].items():
                self.assertIn(value["status"], {"CANDIDATE", "PROPOSED", "ABSENT", "OPEN"}, f"{gate['id']}.{key}")

    def test_S06_g_ecart_trace_fields_match_025_and_schema(self):
        fields_025 = spec_025_fields()
        self.assertEqual(len(fields_025), 27)
        trace = GATE["G-Écart"]["fields"]["trace"]
        self.assertEqual(trace["required_fields_025"], fields_025)
        self.assertEqual(TRACE_SCHEMA["required_fields"][:27], fields_025)
        self.assertEqual(TRACE_SCHEMA["required_fields"][27:], trace["collision_fields_025"])

    def test_S07_no_gate_active_without_designated_authority(self):
        for gate in CONTRACTS["gates"]:
            if gate["fields"]["autorite"].get("designated") is False:
                self.assertEqual(gate["activation"]["status"], "INACTIVE", gate["id"])

    def test_S08_refusal_categories_follow_010bis_explicit_cases(self):
        codes = {}
        for gate in CONTRACTS["gates"]:
            for check in gate["fields"]["conditions"].get("checks", []):
                self.assertIn(check["category"], {"a", "b", "c", "ordinary"}, check["id"])
                self.assertTrue(check.get("basis"), check["id"])
                codes[check["refusal"]] = check["category"]
        for code in ("KEY_ALREADY_CONSUMED", "AUTHORIZATION_CONDITIONS_UNMET", "EVIDENCE_INSUFFICIENT"):
            self.assertEqual(codes[code], "ordinary", f"{code} : refus ordinaire explicite de 010bis")
        self.assertEqual(codes["MANDATE_INVALID"], "a")
        self.assertEqual(codes["LINK_INVALID"], "b")
        self.assertEqual(codes["LINK_AMBIGUOUS"], "b")
        self.assertEqual(GATE["G-Écart"]["fields"]["refus"]["category"], "none")

    def test_S09_m4_states_reused_or_explained(self):
        for lc, states in M4_STATES.items():
            m = MACHINE[lc]
            own = {s["id"] for s in m["states"]}
            explanation = m["reuse"]["M4"] + json.dumps(m.get("runtime_label_mappings", {}), ensure_ascii=False)
            for state in states:
                self.assertTrue(state in own or state in explanation or "tels quels" in m["reuse"]["M4"] and state in own,
                                f"{lc} : état M4 {state} ni repris ni expliqué")

    def test_S10_traceability_covers_every_clause(self):
        expected = [f"REG-ARCH-{n:03}" for n in range(1, 28)] + ["REG-ARCH-010bis"]
        rows = TRACEABILITY["rows"]
        self.assertEqual(sorted(r["clause"] for r in rows), sorted(expected))
        names = {name for cls in TEST_CLASSES for name in dir(cls) if name.startswith("test_")}
        spec_tests = set(re.findall(r"^\| (T-\d\d) — ", SPEC, re.M))
        oracle_ids = {f"A-{n}" for n in re.findall(r"def test_A(\d\d)_", ORACLE_SOURCE)}
        for r in rows:
            for test in r["model_tests"]:
                self.assertIn(test, names, f"{r['clause']} cite un test absent : {test}")
            if not r["model_tests"]:
                self.assertTrue(r.get("model_not_testable"), r["clause"])
            self.assertLessEqual(set(r["candidate_tests"]), spec_tests, r["clause"])
            self.assertLessEqual(set(r["candidate_oracles"]), oracle_ids, r["clause"])
            self.assertLessEqual(set(r["capture_boundary"]), {"CB-T01", "CB-T02", "CB-T03", "CB-T04"}, r["clause"])


class N_NonPassage(unittest.TestCase):
    """DEC-03 : critère absent ou indéterminé, état non passant, jamais d'acceptation implicite."""

    def test_N01_every_absent_criterion_is_non_passing(self):
        count = 0
        for m in MACHINES["machines"]:
            for t in m["transitions"]:
                d = t["decided_by"]
                if d["type"] != "local_contract" or d["criteria_status"] != "ABSENT":
                    continue
                for start in as_list(t["from"]):
                    model = Model(designated(t["id"]))
                    model.seed(m["id"], "X", start)
                    decision = model.request(m["id"], "X", t["to"], via=t["id"], inputs=inputs())
                    self.assertEqual((decision.status, decision.reason, decision.category),
                                     ("REFUSED", "CRITERIA_ABSENT", "c"), f"{t['id']} depuis {start}")
                    self.assertEqual(model.objects["X"].state, start)
                    count += 1
        self.assertGreaterEqual(count, 20)

    def test_N02_undesignated_authority_refuses_every_gate(self):
        seen = set()
        for m in MACHINES["machines"]:
            for t in m["transitions"]:
                if t["decided_by"]["type"] != "gate" or t["from"] is None:
                    continue
                start = as_list(t["from"])[0]
                model = Model()
                model.seed(m["id"], "X", start, outcome=t.get("outcome_from"))
                outcome = as_list(t.get("outcome_to"))[0] if t["kind"] == "outcome" else None
                decision = model.request(m["id"], "X", t.get("to"), outcome=outcome, via=t["id"], inputs=inputs())
                self.assertEqual((decision.status, decision.reason, decision.category), ("REFUSED", "AUTHORITY_ABSENT", "a"), t["id"])
                self.assertEqual(decision.gap_status, "CREATED", t["id"])
                self.assertEqual(model.objects["X"].state, start)
                seen.add(t["decided_by"]["ref"])
        self.assertEqual(seen, {"G-02", "G-03", "G-05", "G-06", "G-07", "G-08", "G-09", "G-10", "G-12", "G-13", "G-14"})

    def test_N03_unspecified_check_is_indeterminate_and_refused(self):
        for m in MACHINES["machines"]:
            for t in m["transitions"]:
                if t["decided_by"]["type"] != "gate" or t["from"] is None:
                    continue
                checks = [c for c in GATE[t["decided_by"]["ref"]]["fields"]["conditions"]["checks"]
                          if not c.get("applies_when") and "derived_from_state" not in c]
                start = as_list(t["from"])[0]
                model = Model(designated(t["decided_by"]["ref"]))
                model.seed(m["id"], "X", start, outcome=t.get("outcome_from"))
                outcome = as_list(t.get("outcome_to"))[0] if t["kind"] == "outcome" else None
                decision = model.request(m["id"], "X", t.get("to"), outcome=outcome, via=t["id"], inputs={})
                self.assertEqual(decision.status, "REFUSED", t["id"])
                self.assertEqual(decision.reason, checks[0]["refusal"], t["id"])


class L_Autorite(unittest.TestCase):
    def test_L01_T04_admission_without_authority_refused_gap_created_target_unchanged(self):
        model = Model()
        model.seed("LC-01", "P-01", "TESTABLE", revision=3)
        decision = model.request("LC-01", "P-01", "ADMITTED", inputs=inputs())
        self.assertEqual((decision.status, decision.reason, decision.category), ("REFUSED", "AUTHORITY_ABSENT", "a"))
        self.assertEqual((model.objects["P-01"].state, model.objects["P-01"].revision), ("TESTABLE", 3))
        self.assertNotIn("APPLIED", [e["event_type"] for e in model.events_of("P-01")])
        self.assertEqual(decision.gap_status, "CREATED")
        self.assertEqual(model.objects[decision.gap_id].lc, "LC-08")
        self.assertEqual(model.objects[decision.gap_id].state, "DETECTED")
        trace = model.gap_trace(decision.gap_id)
        self.assertTrue(oracles.validate_trace_schema(trace))
        self.assertNotEqual(trace["gap_object_id"], trace["target_object_id"])

    def test_L02_admission_positive_path_under_test_designation(self):
        model = Model(designated("G-03"))
        model.seed("LC-01", "P-01", "TESTABLE")
        decision = model.request("LC-01", "P-01", "ADMITTED", inputs=inputs())
        self.assertEqual((decision.status, decision.applied), ("ACCEPTED", True))
        self.assertEqual(model.objects["P-01"].state, "ADMITTED")
        other = Model(designated("G-03"))
        other.seed("LC-01", "P-02", "TESTABLE")
        decision = other.request("LC-01", "P-02", "ADMITTED", inputs=inputs(decision_ref_present=False))
        self.assertEqual((decision.reason, decision.category), ("DECISION_REF_ABSENT", "a"))

    def test_L03_admission_of_non_testable_version_is_structural_c(self):
        model = Model(designated("G-03"))
        model.seed("LC-01", "P-01", "CANDIDATE")
        decision = model.request("LC-01", "P-01", "ADMITTED", inputs=inputs())
        self.assertEqual((decision.status, decision.reason, decision.category), ("REFUSED", "SOURCE_NOT_TESTABLE", "c"))
        self.assertEqual(decision.gap_status, "CREATED")
        self.assertEqual(model.objects["P-01"].state, "CANDIDATE")

    def test_L04_formulation_creates_new_object_with_causal_link(self):
        model = Model(designated("G-01"))
        model.request("LC-03", "H-01", "STATED")
        decision = model.request("LC-01", "P-01", "CANDIDATE", inputs=inputs(), source="H-01")
        self.assertEqual((decision.status, decision.new_object), ("ACCEPTED", "P-01"))
        self.assertEqual(model.objects["P-01"].lc, "LC-01")
        self.assertEqual(model.objects["P-01"].links["causation"], "H-01")
        self.assertEqual((model.objects["H-01"].lc, model.objects["H-01"].state), ("LC-03", "STATED"))
        self.assertEqual(model.request("LC-03", "H-01", "CANDIDATE").status, "REFUSED")

    def test_L05_no_verified_state_in_lc01(self):
        self.assertNotIn("VERIFIED", {s["id"] for s in MACHINE["LC-01"]["states"]})
        model = Model(designated("G-03"))
        model.seed("LC-01", "P-01", "ADMITTED")
        decision = model.request("LC-01", "P-01", "VERIFIED")
        self.assertEqual((decision.status, decision.reason), ("REFUSED", "TRANSITION_FORBIDDEN"))
        self.assertEqual(model.objects["P-01"].state, "ADMITTED")


class E_Evenements(unittest.TestCase):
    def test_E01_T02_accepted_without_applied_keeps_state(self):
        model = Model(designated("G-02"))
        model.seed("LC-01", "P-01", "CANDIDATE")
        decision = model.request("LC-01", "P-01", "TESTABLE", inputs=inputs(), apply=False)
        self.assertEqual((decision.status, decision.applied), ("ACCEPTED", False))
        self.assertEqual(model.objects["P-01"].state, "CANDIDATE")
        kinds = [e["event_type"] for e in model.events_of("P-01")]
        self.assertEqual(kinds, ["REQUESTED", "DECIDED"])

    def test_E02_T07_application_on_changed_version_not_applied(self):
        model = Model(designated("G-02"))
        model.seed("LC-01", "P-01", "CANDIDATE", revision=5)
        decision = model.request("LC-01", "P-01", "TESTABLE", inputs=inputs(), expected_revision=4)
        self.assertEqual((decision.status, decision.applied), ("ACCEPTED", False))
        self.assertEqual(model.objects["P-01"].state, "CANDIDATE")
        self.assertEqual(model.events_of("P-01")[-1]["event_type"], "NOT_APPLIED")

    def test_E03_journal_unavailable_nothing_processed(self):
        model = Model(Context(durable_journal=False))
        model.seed("LC-01", "P-01", "TESTABLE")
        decision = model.request("LC-01", "P-01", "ADMITTED", inputs=inputs())
        self.assertEqual(decision.status, "NOT_PROCESSED")
        self.assertEqual((model.events, model.gstate.gaps), ([], {}))
        self.assertEqual(model.objects["P-01"].state, "TESTABLE")

    def test_E04_gap_reused_on_same_refusal(self):
        model = Model()
        model.seed("LC-01", "P-01", "TESTABLE")
        first = model.request("LC-01", "P-01", "ADMITTED", inputs=inputs())
        refusal = [e for e in model.events_of("P-01") if e["event_type"] == "DECIDED"][-1]["event_id"]
        status, gap = oracles.g_ecart(model.gstate, structural=True, refusal=refusal, source="P-01", target="P-01",
                                      target_version=1, refusal_category="MISSING_AUTHORITY", reason="AUTHORITY_ABSENT")
        self.assertEqual((status, gap), ("REUSED", first.gap_id))
        self.assertEqual(len(model.gstate.gaps), 1)

    def test_E05_unresolved_manifest_refusal_creates_no_gap(self):
        model = Model(Context(active_manifest=False))
        model.seed("LC-01", "P-01", "TESTABLE")
        decision = model.request("LC-01", "P-01", "ADMITTED", inputs=inputs())
        self.assertEqual((decision.status, decision.gap_status, decision.gap_id), ("REFUSED", "REFUSED", None))
        self.assertEqual(model.gstate.gaps, {})
        self.assertEqual(model.gstate.attempt_events[-1]["reason_code"], "ACTIVE_MANIFEST_UNRESOLVED")

    def test_E06_events_carry_gate_and_version(self):
        model = Model(designated("LC-03.T03"))
        model.seed("LC-01", "P-01", "TESTABLE")
        model.request("LC-01", "P-01", "ADMITTED", inputs=inputs())
        decided = [e for e in model.events_of("P-01") if e["event_type"] == "DECIDED"][-1]
        self.assertEqual((decided["gate_id"], decided["gate_version"]), ("G-03", GATE["G-03"]["version"]))
        model.seed("LC-03", "H-01", "CHALLENGED")
        model.request("LC-03", "H-01", "SUPPORTED", inputs=inputs())
        decided = [e for e in model.events_of("H-01") if e["event_type"] == "DECIDED"][-1]
        self.assertEqual((decided["gate_id"], decided["gate_version"]), ("LC-03.T03", MACHINES["version"]))


class H_Hypothese(unittest.TestCase):
    def test_H01_support_without_criteria_is_non_passing(self):
        model = Model()
        model.seed("LC-03", "H-01", "CHALLENGED")
        self.assertEqual(model.request("LC-03", "H-01", "SUPPORTED", inputs=inputs()).reason, "AUTHORITY_ABSENT")
        model = Model(designated("LC-03.T03"))
        model.seed("LC-03", "H-01", "CHALLENGED")
        decision = model.request("LC-03", "H-01", "SUPPORTED", inputs=inputs())
        self.assertEqual((decision.status, decision.reason, decision.category), ("REFUSED", "CRITERIA_ABSENT", "c"))
        self.assertEqual(model.objects["H-01"].state, "CHALLENGED")

    def test_H02_challenge_open_and_traced(self):
        model = Model()
        model.seed("LC-03", "H-01", "STATED")
        self.assertEqual(model.request("LC-03", "H-01", "CHALLENGED", inputs={}).reason, "CHALLENGE_UNSUPPORTED")
        decision = model.request("LC-03", "H-01", "CHALLENGED", inputs=inputs())
        self.assertEqual((decision.status, model.objects["H-01"].state), ("ACCEPTED", "CHALLENGED"))


class P_Preuve(unittest.TestCase):
    def test_P01_capture_link_qualify_cannot_be_skipped(self):
        model = Model(designated("G-08", "G-09", "G-10"))
        model.seed("LC-02", "E-1", "RECEIVED")
        self.assertEqual(model.request("LC-02", "E-1", "LINKED").reason, "TRANSITION_FORBIDDEN")
        self.assertEqual(model.request("LC-02", "E-1", "QUALIFIED").status, "REFUSED")
        self.assertEqual(model.request("LC-02", "E-1", "CAPTURED", inputs=inputs()).status, "ACCEPTED")
        self.assertEqual(model.request("LC-02", "E-1", "QUALIFIED").reason, "TRANSITION_FORBIDDEN")
        self.assertEqual(model.request("LC-02", "E-1", "LINKED", inputs=inputs()).status, "ACCEPTED")
        self.assertEqual(model.request("LC-02", "E-1", "QUALIFIED", inputs=inputs()).status, "ACCEPTED")

    def test_P02_ambiguous_link_is_structural_b(self):
        model = Model(designated("G-09"))
        model.seed("LC-02", "E-1", "CAPTURED")
        decision = model.request("LC-02", "E-1", "LINKED", inputs=inputs(link_unambiguous=False))
        self.assertEqual((decision.reason, decision.category, decision.gap_status), ("LINK_AMBIGUOUS", "b", "CREATED"))
        trace = model.gap_trace(decision.gap_id)
        self.assertEqual(trace["refusal_category"], "AMBIGUOUS_LINK")
        self.assertTrue(oracles.validate_trace_schema(trace))
        self.assertEqual(model.objects["E-1"].state, "CAPTURED")

    def test_P03_stale_is_terminal_and_never_revived(self):
        model = Model()
        model.seed("LC-02", "E-1", "QUALIFIED")
        self.assertEqual(model.request("LC-02", "E-1", "STALE").status, "ACCEPTED")
        self.assertEqual(model.request("LC-02", "E-1", "QUALIFIED").reason, "TRANSITION_FORBIDDEN")
        self.assertEqual(model.request("LC-02", "E-1", "LINKED").reason, "TRANSITION_FORBIDDEN")
        self.assertEqual(model.objects["E-1"].state, "STALE")


EXEC = ("G-05", "G-06", "LC-04.T09", "G-07")


def engaged(model, attempt="A1"):
    model.request("LC-04", attempt, "EVALUATING")
    assert model.request("LC-04", attempt, "AUTHORIZED", inputs=inputs()).status == "ACCEPTED"
    assert model.request("LC-04", attempt, "RESERVED", inputs=inputs()).status == "ACCEPTED"
    assert model.request("LC-04", attempt, "EXECUTING", via="LC-04.T09", inputs=inputs()).status == "ACCEPTED"


class X_Execution(unittest.TestCase):
    def test_X01_nominal_path_outcome_only_via_G07(self):
        model = Model(designated(*EXEC))
        engaged(model)
        self.assertEqual(model.objects["A1"].outcome, "NONE")
        model.request("LC-04", "A1", "COMPLETED")
        self.assertEqual((model.objects["A1"].state, model.objects["A1"].outcome), ("COMPLETED", "UNKNOWN"))
        decision = model.request("LC-04", "A1", outcome="CONFIRMED_EXECUTION", inputs=inputs())
        self.assertEqual(decision.status, "ACCEPTED")
        self.assertEqual((model.objects["A1"].state, model.objects["A1"].outcome), ("COMPLETED", "CONFIRMED_EXECUTION"))

    def test_X02_timeout_alone_never_confirms(self):
        model = Model(designated(*EXEC))
        engaged(model)
        model.request("LC-04", "A1", "COMPLETED")
        for target in ("CONFIRMED_NONEXECUTION", "CONFIRMED_EXECUTION"):
            decision = model.request("LC-04", "A1", outcome=target, inputs=inputs(not_timeout_only=False))
            self.assertEqual((decision.reason, decision.category, decision.gap_status), ("TIMEOUT_ONLY", "ordinary", None))
        self.assertEqual(model.objects["A1"].outcome, "UNKNOWN")

    def test_X03_no_replay_while_outcome_unknown(self):
        model = Model(designated(*EXEC))
        engaged(model)
        model.request("LC-04", "A1", "COMPLETED")
        self.assertEqual(model.request("LC-04", "A1", "EXECUTING").reason, "TRANSITION_FORBIDDEN")
        retry = model.request("LC-04", "A1", "EVALUATING", inputs={"retry_eligible": True}, new_id="A2")
        self.assertEqual(retry.reason, "OUTCOME_PRECONDITION_UNMET")
        self.assertNotIn("A2", model.objects)

    def test_X04_engagement_requires_reservation(self):
        model = Model(designated(*EXEC))
        model.request("LC-04", "A1", "EVALUATING")
        self.assertEqual(model.request("LC-04", "A1", "EXECUTING").reason, "TRANSITION_FORBIDDEN")
        self.assertEqual(model.request("LC-04", "A1", "RESERVED").reason, "TRANSITION_FORBIDDEN")
        model.request("LC-04", "A1", "AUTHORIZED", inputs=inputs())
        self.assertEqual(model.request("LC-04", "A1", "EXECUTING").reason, "TRANSITION_FORBIDDEN")
        self.assertEqual(model.objects["A1"].state, "AUTHORIZED")

    def test_X05_expired_authorization_blocks_engagement(self):
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "RESERVED", outcome="NONE")
        decision = model.request("LC-04", "A1", "EXECUTING", via="LC-04.T09", inputs=inputs(authorization_valid=False))
        self.assertEqual((decision.reason, decision.category), ("AUTHORIZATION_EXPIRED", "ordinary"))
        self.assertEqual(model.request("LC-04", "A1", "INVALIDATED").status, "ACCEPTED")
        self.assertEqual(model.objects["A1"].outcome, "CONFIRMED_NONEXECUTION")
        self.assertEqual(model.request("LC-04", "A1", "RESERVED").reason, "TRANSITION_FORBIDDEN")

    def test_X06_engagement_without_durable_trace_blocked_and_incident_if_effect_possible(self):
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "RESERVED", outcome="NONE")
        decision = model.request("LC-04", "A1", "EXECUTING", via="LC-04.T09", inputs=inputs(durable_trace_established=False))
        self.assertEqual(decision.reason, "DURABLE_TRACE_UNAVAILABLE")
        self.assertEqual(model.objects["A1"].state, "RESERVED")
        self.assertEqual(model.request("LC-04", "A1", "EXECUTING", via="LC-04.T10").status, "ACCEPTED")
        self.assertTrue(model.objects["A1"].links.get("incident"))
        model.request("LC-04", "A1", "COMPLETED")
        self.assertEqual(model.objects["A1"].outcome, "UNKNOWN")

    def test_X07_hold_expiry_terminal_late_approval_does_not_reopen(self):
        model = Model(designated(*EXEC))
        model.request("LC-04", "A1", "EVALUATING")
        self.assertEqual(model.request("LC-04", "A1", "HOLDING").status, "ACCEPTED")
        self.assertEqual(model.request("LC-04", "A1", "REJECTED").status, "ACCEPTED")
        self.assertEqual(model.objects["A1"].outcome, "CONFIRMED_NONEXECUTION")
        late = model.request("LC-04", "A1", "AUTHORIZED", inputs=inputs())
        self.assertEqual(late.reason, "TRANSITION_FORBIDDEN")
        self.assertEqual(model.objects["A1"].state, "REJECTED")

    def test_X08_human_release_non_passing_until_D05(self):
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "HOLDING", outcome="NONE")
        human = model.request("LC-04", "A1", "AUTHORIZED", inputs=inputs(release=True, human_approval=True))
        self.assertEqual((human.reason, human.category, human.gap_status), ("APPROVAL_CONTRACT_ABSENT", "c", "CREATED"))
        self.assertEqual(model.objects["A1"].state, "HOLDING")
        policy = model.request("LC-04", "A1", "AUTHORIZED", inputs=inputs(release=True))
        self.assertEqual((policy.status, model.objects["A1"].state), ("ACCEPTED", "AUTHORIZED"))

    def test_X09_consumed_key_is_ordinary_refusal_without_gap(self):
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "AUTHORIZED", outcome="NONE")
        decision = model.request("LC-04", "A1", "RESERVED", inputs=inputs(key_not_consumed=False))
        self.assertEqual((decision.reason, decision.category, decision.gap_status), ("KEY_ALREADY_CONSUMED", "ordinary", None))
        self.assertEqual(model.gstate.gaps, {})

    def test_X10_T8_requires_new_identity_and_confirmed_nonexecution(self):
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "COMPLETED", outcome="CONFIRMED_NONEXECUTION")
        self.assertEqual(model.request("LC-04", "A1", "EVALUATING", inputs={}, new_id="A2").reason, "RETRY_NOT_ELIGIBLE")
        with self.assertRaises(ValueError):
            model.request("LC-04", "A1", "EVALUATING", inputs={"retry_eligible": True})
        decision = model.request("LC-04", "A1", "EVALUATING", inputs={"retry_eligible": True}, new_id="A2")
        self.assertEqual((decision.status, decision.new_object), ("ACCEPTED", "A2"))
        self.assertEqual((model.objects["A2"].state, model.objects["A2"].links["previous_attempt"]), ("EVALUATING", "A1"))
        self.assertEqual(model.objects["A1"].state, "COMPLETED")

    def test_X11_closure_does_not_establish_outcome(self):
        model = Model(designated(*EXEC))
        engaged(model)
        model.request("LC-04", "A1", "HALTED")
        self.assertEqual((model.objects["A1"].state, model.objects["A1"].outcome), ("HALTED", "UNKNOWN"))
        decision = model.request("LC-04", "A1", outcome="CONFIRMED_NONEXECUTION", inputs=inputs())
        self.assertEqual(decision.status, "ACCEPTED")
        self.assertEqual((model.objects["A1"].state, model.objects["A1"].outcome), ("HALTED", "CONFIRMED_NONEXECUTION"))

    def test_X12_engagement_without_rules_snapshot_is_structural_b(self):
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "RESERVED", outcome="NONE")
        decision = model.request("LC-04", "A1", "EXECUTING", via="LC-04.T09", inputs=inputs(rules_snapshot_referenced=False))
        self.assertEqual((decision.reason, decision.category, decision.gap_status), ("RULES_SNAPSHOT_MISSING", "b", "CREATED"))
        self.assertEqual(model.objects["A1"].state, "RESERVED")


class G_Guichet(unittest.TestCase):
    def test_G01_guichet_cannot_declare_admissible_without_D03(self):
        model = Model(designated("LC-06.T03", "LC-06.T04"))
        model.seed("LC-06", "D-1", "IN_REVIEW")
        decision = model.request("LC-06", "D-1", "ADMISSIBLE", inputs=inputs())
        self.assertEqual((decision.status, decision.reason, decision.category), ("REFUSED", "CRITERIA_ABSENT", "c"))
        self.assertEqual(model.objects["D-1"].state, "IN_REVIEW")

    def test_G02_closed_dossier_not_reopened(self):
        model = Model(designated("G-14"))
        model.seed("LC-06", "D-1", "NOT_ADMISSIBLE")
        self.assertEqual(model.request("LC-06", "D-1", "CLOSED", inputs=inputs()).status, "ACCEPTED")
        self.assertEqual(model.request("LC-06", "D-1", "IN_REVIEW").reason, "TRANSITION_FORBIDDEN")
        self.assertEqual(model.request("LC-06", "D-2", "DRAFT").status, "REFUSED")


class C_Representation(unittest.TestCase):
    def test_C01_publication_refused_without_boundary(self):
        model = Model(designated("G-12"))
        model.seed("LC-07", "R-1", "DRAFT")
        decision = model.request("LC-07", "R-1", "PUBLISHED", inputs=inputs(boundary_fields_present=False))
        self.assertEqual((decision.reason, decision.category), ("BOUNDARY_ABSENT", "c"))
        self.assertEqual(model.objects["R-1"].state, "DRAFT")

    def test_C02_withdrawn_representation_cannot_recirculate(self):
        model = Model(designated("LC-07.T04", "G-12"))
        model.seed("LC-07", "R-1", "PUBLISHED")
        self.assertEqual(model.request("LC-07", "R-1", "WITHDRAWN", inputs=inputs()).status, "ACCEPTED")
        self.assertEqual(model.request("LC-07", "R-1", "PUBLISHED", inputs=inputs()).reason, "TRANSITION_FORBIDDEN")


class R_Enregistrement(unittest.TestCase):
    def test_R01_receipt_requires_durable_record(self):
        model = Model(designated("G-11"))
        decision = model.decide_link("G-11", "J-1", inputs(record_durable=False))
        self.assertEqual((decision.reason, decision.category, decision.gap_status), ("DURABLE_RECORD_MISSING", "ordinary", None))
        self.assertEqual(model.decide_link("G-11", "J-1", inputs()).status, "ACCEPTED")

    def test_R02_journal_entry_not_rewritten(self):
        model = Model()
        model.seed("LC-05", "J-1", "WRITTEN")
        self.assertEqual(model.request("LC-05", "J-1", "SUBMITTED").reason, "TRANSITION_FORBIDDEN")
        model.seed("LC-05", "J-2", "NOT_PERSISTED")
        self.assertEqual(model.request("LC-05", "J-2", "WRITTEN").reason, "TRANSITION_FORBIDDEN")

    def test_R03_runtime_binding_refuses_candidate_invariant(self):
        model = Model(designated("G-04"))
        decision = model.decide_link("G-04", "A1", inputs(invariant_admitted=False))
        self.assertEqual((decision.reason, decision.category), ("INVARIANT_NOT_ADMITTED", "b"))
        self.assertIn("Un invariant CANDIDATE présenté à l'admission runtime : doit être REFUSED", FIXTURE["negative_tests"])


class D_Ecart(unittest.TestCase):
    def test_D01_gap_cannot_be_created_by_direct_request(self):
        model = Model()
        decision = model.request("LC-08", "gap:x", "DETECTED")
        self.assertEqual((decision.status, decision.reason), ("REFUSED", "RESERVED_TO_G_ECART"))
        self.assertNotIn("gap:x", model.objects)

    def test_D02_gap_closure_requires_verification(self):
        model = Model(designated("LC-08.T05"))
        model.seed("LC-08", "gap:1", "REMEDIATED")
        decision = model.request("LC-08", "gap:1", "VERIFIED", inputs=inputs(verification_fields_complete=False))
        self.assertEqual((decision.reason, decision.category), ("VERIFICATION_SCOPE_INCOMPLETE", "c"))
        model.seed("LC-08", "gap:2", "DETECTED")
        self.assertEqual(model.request("LC-08", "gap:2", "CLOSED").reason, "TRANSITION_FORBIDDEN")


class A_Artefact(unittest.TestCase):
    def test_A01_build_requires_regeneration_inputs(self):
        model = Model()
        model.seed("LC-09", "ART-1", "DRAFT")
        decision = model.request("LC-09", "ART-1", "BUILT", inputs=inputs(regeneration_inputs_recorded=False))
        self.assertEqual((decision.reason, decision.category), ("REGENERATION_INPUTS_MISSING", "c"))
        self.assertEqual(model.request("LC-09", "ART-1", "BUILT", inputs=inputs()).status, "ACCEPTED")


class M_MesureD04(unittest.TestCase):
    def test_M01_d04_template_has_every_dec04_field(self):
        required = {"start_point", "end_point", "unit", "method", "environment", "scope_of_conclusion"}
        self.assertLessEqual(required, set(D04["template"]["fields"]))
        self.assertIsNone(D04["template"]["threshold_default"])

    def test_M02_latency_slice_is_incomplete_hence_not_testable(self):
        instance = D04["instances"][0]
        missing = [k for k, v in instance["values"].items() if v is None]
        self.assertTrue(missing)
        self.assertEqual(instance["verdict"], "INCOMPLETE")
        model = Model(designated("G-02"))
        model.seed("LC-01", "prop-latency-bound", "CANDIDATE")
        decision = model.request("LC-01", "prop-latency-bound", "TESTABLE", inputs=inputs(scope_defined=False))
        self.assertEqual((decision.reason, decision.category), ("SCOPE_UNDEFINED", "c"))


class K_Constats(unittest.TestCase):
    """Constats épinglés : chaque test échoue le jour où le constat cesse d'être vrai, pour qu'il soit revu."""

    def test_K01_constat_schema_lacks_insufficient_link_category(self):
        enum = TRACE_SCHEMA["properties"]["refusal_category"]["enum"]
        self.assertIn("AMBIGUOUS_LINK", enum)
        self.assertNotIn("INSUFFICIENT_LINK", enum)
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "RESERVED", outcome="NONE")
        decision = model.request("LC-04", "A1", "EXECUTING", via="LC-04.T09", inputs=inputs(rules_snapshot_referenced=False))
        self.assertFalse(oracles.validate_trace_schema(model.gap_trace(decision.gap_id)))

    def test_K02_constat_latency_fixture_uses_verified_in_lc01_and_unnamed_gates(self):
        lc01_states = {e["transition"]["to"] for e in FIXTURE["events"] if e["lifecycle_id"] == "LC-01"}
        self.assertIn("VERIFIED", lc01_states)
        gates = {e["refusal"]["gate"] for e in FIXTURE["events"] if e.get("refusal")}
        self.assertFalse({g for g in gates if re.fullmatch(r"G-\d\d", g)})
        ev004 = next(e for e in FIXTURE["events"] if e["event_id"] == "EV-004")
        ev006 = next(e for e in FIXTURE["events"] if e["event_id"] == "EV-006")
        self.assertEqual((ev004["decision"], ev004["effective_state"]), ("REFUSED", "CANDIDATE"))
        self.assertEqual(ev006["transition"]["from"], "ADMITTED")

    def test_K03_constat_awaiting_label_spelled_two_ways(self):
        labels = next(t for t in GLOSSARY["terms"] if t["id"] == "GL-RUNTIME-LABEL")["labels"]
        self.assertIn("AWAITING", labels)
        self.assertNotIn("AWAITING_QUALIFICATION", labels)
        self.assertIn('AWAITING_QUALIFICATION = "AWAITING_QUALIFICATION"', ATTEMPT_STATE_TEXT)


TEST_CLASSES = [S_StructureEtSources, N_NonPassage, L_Autorite, E_Evenements, H_Hypothese, P_Preuve, X_Execution,
                G_Guichet, C_Representation, R_Enregistrement, D_Ecart, A_Artefact, M_MesureD04, K_Constats]

if __name__ == "__main__":
    unittest.main()
