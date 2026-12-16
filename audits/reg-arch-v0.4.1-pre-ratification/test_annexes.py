"""Tests de modèle des annexes candidates REG-ARCH v0.4.1 (lots A, B et C, directive PMO-REG-ARCH-DEC-2026-12-02).

Ces tests portent sur les machines LC et les contrats de portes candidats, exécutés par
lc_model.py, sur le contrat d'approbation D-05, évalué par approval_model.py, et sur la
cohérence des autres pièces candidates. Ils ne qualifient aucun runtime et ne ratifient rien.
Une désignation d'autorité dans un test est une hypothèse de test, jamais une nomination
(REG-ARCH-004).

Familles : S = structure et fidélité aux sources ; N = règle de non-passage (DEC-03) ;
L, H, P, X, G, C, R, D, A = comportements par cycle ; E = événements ; K = constats épinglés ;
M = mesure D-04 ; Z = registre des contradictions ; V = mandats D-01 ; Q = règles du guichet D-03 ;
B = approbation D-05 ; W = note 5.1.1 ; F = matrice D-06 ; O = conservation D-07 ; U = menace D-08 ;
I = validation D-09 ; Y = ébauche de déclaration de raffinement LC-04 → TENIR-Gov 5.7.6 ;
J = synthèse D-01 à D-09 (matrice, liste ratifier / différer / exclure, périmètre de la candidate).
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import threading
import unittest
import zlib
from pathlib import Path

import yaml

import approval_model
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

    def test_S11_every_initial_state_has_a_creation_transition(self):
        for machine in MACHINES["machines"]:
            initial = {s["id"] for s in machine["states"] if s["kind"] == "initial"}
            created = {t["to"] for t in machine["transitions"] if t["from"] is None}
            with self.subTest(lc=machine["id"]):
                self.assertEqual(initial, created)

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

    def test_S12_declared_bases_are_the_tested_versions(self):
        current = {"lc_machines_version": MACHINES["version"], "gate_contracts_version": CONTRACTS["version"]}
        for path in sorted(HERE.glob("*.candidate.json")):
            base = json.loads(path.read_text(encoding="utf-8")).get("base", {})
            for key, version in current.items():
                if key in base:
                    with self.subTest(file=path.name, key=key):
                        self.assertEqual(base[key], version)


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

    def test_X13_new_attempt_never_overwrites_an_existing_identity(self):
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "COMPLETED", outcome="CONFIRMED_NONEXECUTION")
        model.seed("LC-04", "A2", "EXECUTING", outcome="NONE")
        decision = model.request("LC-04", "A1", "EVALUATING", inputs={"retry_eligible": True}, new_id="A2")
        self.assertEqual((decision.status, decision.reason, decision.category), ("REFUSED", "IDENTITY_ALREADY_EXISTS", "ordinary"))
        self.assertEqual((model.objects["A2"].state, model.objects["A2"].outcome), ("EXECUTING", "NONE"))
        self.assertNotIn("previous_attempt", model.objects["A2"].links)
        self.assertEqual([e["event_type"] for e in model.events_of("A1")][-2:], ["REQUESTED", "DECIDED"])
        # Une création initiale qui viserait une identité existante est refusée de même.
        model.seed("LC-06", "D-1", "IN_REVIEW")
        self.assertEqual(model.request("LC-06", "D-9", "DRAFT", new_id="D-1").reason, "IDENTITY_ALREADY_EXISTS")
        self.assertEqual(model.objects["D-1"].state, "IN_REVIEW")

    def test_X14_engagement_rechecks_the_approval_and_the_operation(self):
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A1", "RESERVED", outcome="NONE")
        changed = model.request("LC-04", "A1", "EXECUTING", via="LC-04.T09",
                                inputs=inputs(operation_unchanged_since_authorization=False))
        self.assertEqual((changed.reason, changed.category, changed.gap_status),
                         ("OPERATION_CHANGED_AFTER_AUTHORIZATION", "ordinary", None))
        # La revérification de l'approbation ne vaut que pour une autorisation fondée sur une approbation.
        unrelated = model.request("LC-04", "A1", "EXECUTING", via="LC-04.T09", inputs=inputs(approval_still_valid=False), apply=False)
        self.assertEqual(unrelated.status, "ACCEPTED")
        invalidated = model.request("LC-04", "A1", "EXECUTING", via="LC-04.T09",
                                    inputs=inputs(authorized_by_approval=True, approval_still_valid=False))
        self.assertEqual((invalidated.reason, invalidated.category), ("APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT", "ordinary"))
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
        # Une demande sur un autre SHA ouvre un nouveau dossier ; le dossier clos reste clos (010).
        opened = model.request("LC-06", "D-2", "DRAFT")
        self.assertEqual((opened.status, opened.new_object), ("ACCEPTED", "D-2"))
        self.assertEqual(model.objects["D-1"].state, "CLOSED")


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


REGISTER = json.loads((HERE / "contradictions.candidate.json").read_text(encoding="utf-8"))


def annex_ids(path):
    """Identifiants (champ id) présents dans une annexe JSON."""
    found = set()

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("id"), str):
                found.add(node["id"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(json.loads((HERE / path).read_text(encoding="utf-8")))
    return found


class Z_Registre(unittest.TestCase):
    """Registre des contradictions et exceptions : citations du dépôt vérifiées à leur ligne."""

    def test_Z01_repository_quotes_are_verbatim_at_their_line(self):
        for entry in REGISTER["entries"]:
            for quote in entry["citations"]:
                source = REGISTER["sources"][quote["src"]]
                if not source["in_repository"]:
                    continue
                with self.subTest(entry=entry["id"], src=quote["src"], line=quote["line"]):
                    lines = (ROOT / source["path"]).read_text(encoding="utf-8").splitlines()
                    self.assertIn(quote["text"], lines[quote["line"] - 1])

    def test_Z02_entries_are_complete_and_never_decided_by_default(self):
        ids = [e["id"] for e in REGISTER["entries"]]
        self.assertEqual(ids, [f"C-{n:02d}" for n in range(1, len(ids) + 1)])
        required = {"titre", "nature", "verification", "citations", "lecture", "impact", "traitement_propose",
                    "decision", "proprietaire", "prochaine_action", "statut"}
        for entry in REGISTER["entries"]:
            with self.subTest(entry=entry["id"]):
                self.assertFalse(required - entry.keys())
                self.assertIn(entry["verification"], {"V", "I"})
                self.assertIn(entry["statut"], {"OUVERT", "RÉSOLU"})
                self.assertTrue(entry["citations"])
                if entry["statut"] == "RÉSOLU":
                    self.assertTrue(entry.get("resolution"), "une résolution cite l'arbitrage du propriétaire")
                for quote in entry["citations"]:
                    self.assertIn(quote["src"], REGISTER["sources"])
        for key, source in REGISTER["sources"].items():
            with self.subTest(source=key):
                self.assertTrue(source.get("sha256") or source.get("extracted_text_sha256"))

    def test_Z03_pinned_findings_and_k_tests_match(self):
        k_tests = {name.split("_")[1] for name in dir(K_Constats) if name.startswith("test_K")}
        pinned = {k for e in REGISTER["entries"] for k in e.get("epingle_par", [])}
        self.assertEqual(pinned, k_tests)
        for entry in REGISTER["entries"]:
            if entry.get("epingle_par"):
                self.assertEqual(entry["statut"], "OUVERT", entry["id"])

    def test_Z04_exceptions_point_to_existing_annex_elements(self):
        self.assertEqual([x["id"] for x in REGISTER["exceptions"]],
                         [f"X-{n:02d}" for n in range(1, len(REGISTER["exceptions"]) + 1)])
        for exception in REGISTER["exceptions"]:
            for ref in exception["annexes"]:
                with self.subTest(exception=exception["id"], ref=ref):
                    path, _, anchor = ref.partition("#")
                    self.assertTrue((HERE / path).is_file())
                    if anchor:
                        self.assertIn(anchor, annex_ids(path))


MANDATES = json.loads((HERE / "d01-mandats.candidate.json").read_text(encoding="utf-8"))
GUICHET = json.loads((HERE / "d03-guichet.candidate.json").read_text(encoding="utf-8"))
APPROVAL = json.loads((HERE / "d05-approbation.candidate.json").read_text(encoding="utf-8"))
DEC01_VALUES = {"métier", "architecture-risque", "catalogue", "qualification", ""}


def assert_repository_quotes(case, quotes):
    for key, quote in quotes.items():
        if "path" not in quote:
            continue
        with case.subTest(quote=key):
            lines = (ROOT / quote["path"]).read_text(encoding="utf-8").splitlines()
            case.assertIn(quote["text"], lines[quote["line"] - 1])


class V_Mandats(unittest.TestCase):
    """Matrice des mandats D-01, côté REG-ARCH : complète, sans nomination inventée."""

    def test_V01_every_gate_and_authority_transition_has_a_row(self):
        cited = " ".join(row["porte_cycle"] for row in MANDATES["rows"])
        for gate in CONTRACTS["gates"]:
            self.assertIn(gate["id"] + " ;", cited)
        for machine in MACHINES["machines"]:
            for t in machine["transitions"]:
                decider = t["decided_by"]
                if decider["type"] == "local_contract" and decider.get("authority", {}).get("required"):
                    self.assertIn(t["id"], cited)

    def test_V02_rows_fill_the_agreed_columns(self):
        self.assertEqual(len(MANDATES["columns"]), 10)
        self.assertEqual([r["id"] for r in MANDATES["rows"]], [f"M-RA-{n:02d}" for n in range(1, len(MANDATES["rows"]) + 1)])
        for row in MANDATES["rows"]:
            with self.subTest(row=row["id"]):
                for key in MANDATES["column_keys"]:
                    self.assertIn(key, row)
                value = row["autorite_dec01"]
                self.assertTrue(value in DEC01_VALUES or (value.startswith("hors modèle (") and value.endswith(")")), value)
                self.assertEqual(set(row["mandat"]), {"source", "perimetre", "validite"})
                self.assertTrue(row["ancrage"])

    def test_V03_no_designation_is_invented(self):
        designated_rows = [r["id"] for r in MANDATES["rows"] if r["designation"].startswith("Désignée")]
        self.assertEqual(designated_rows, [r["id"] for r in MANDATES["rows"] if "GOV-01" in r["acteur_role"]])
        # M-RA-25 (approbation de REG-ARCH), M-RA-24 (titulaire de D-01b, 10 décembre 2026) et, depuis le
        # 14 décembre 2026, M-RA-03 et M-RA-16 (D-01a : le propriétaire, réglage par défaut paramétrable).
        self.assertEqual(designated_rows, ["M-RA-03", "M-RA-16", "M-RA-24", "M-RA-25"])

    def test_V04_admission_is_the_owner_by_default_and_g03_stays_inactive(self):
        # D-01a, 14 décembre 2026 : « Toi directement », précisé « les approvers doivent rester custumazable » :
        # réglage par défaut, aucun mandat octroyé, porte toujours INACTIVE.
        row = next(r for r in MANDATES["rows"] if r["porte_cycle"].startswith("G-03 ;"))
        self.assertEqual(row["autorite_dec01"], "hors modèle (propriétaire)")
        self.assertIn("paramétrable par organisation", row["designation"])
        self.assertIn("aucun mandat à octroyer", row["mandat"]["source"])
        self.assertEqual(GATE["G-03"]["activation"]["status"], "INACTIVE")
        self.assertIs(GATE["G-03"]["fields"]["autorite"]["designated"], True)
        holder = next(q for q in MANDATES["questions_for_owner"] if q["id"] == "Q-D01-01")["titulaire_d01a"]
        self.assertEqual((holder["texte"], holder["date"]), ("Toi directement", "2026-12-14T21:31:28Z"))
        self.assertEqual(holder["precision"]["texte"], "les approvers doivent rester custumazable ... j'avais deja dis ca")
        self.assertRegex(holder["trace"], r"sha256 [0-9a-f]{64}")
        self.assertTrue(holder["portee"].startswith("[I] Réglage par défaut"))
        # Le statut général ne contredit pas la décision (relevé de la PMO du 14 décembre 2026, 21:56 UTC).
        self.assertNotIn("D-01a reste ouverte", MANDATES["status"])
        # 15 décembre 2026 : cumul permis de l'admission et de la validation des rattachements, rôles distincts.
        cumul = next(q for q in MANDATES["questions_for_owner"] if q["id"] == "Q-D01-02")["cumul_avec_d01a"]
        self.assertEqual((cumul["texte"], cumul["date"]), ("Non, je peux cumuler", "2026-12-15T12:25:10Z"))
        self.assertIn("SR-2", cumul["portee"])
        self.assertEqual([(e["element"], e["etat"]) for e in MANDATES["etat_d01a"]["elements"]],
                         [("Désignation par défaut", "DECIDED"), ("Politique d'admission", "OPEN"),
                          ("Paramétrage par organisation", "REQUIRED"), ("Activation de G-03", "INACTIVE"),
                          ("Ratification", "HOLD")])
        side = MANDATES["translation_side"]
        self.assertEqual(side["status"], "LIVRÉ")
        self.assertRegex(side["sha256"], r"^[0-9a-f]{64}$")
        self.assertIn("sha256 ", side["source"])

    def test_V05_boundary_owners_proposed_by_022_have_a_row_and_a_question(self):
        # Les responsables que le tableau du §9 propose (dernière colonne, après « ; ») ont une ligne
        # qui cite 022, sans désignation, et une question au propriétaire qui nomme cette ligne.
        section = SPEC[SPEC.index("## 9. Registre d'extériorité"):SPEC.index("## 10.")]
        table = [[norm(c) for c in line.strip().strip("|").split("|")] for line in section.splitlines()
                 if line.startswith("| ") and not line.startswith("| ---")]
        owners = [cells[3].rsplit(";", 1)[1].strip() for cells in table[1:]]
        self.assertEqual(len(owners), 3)
        rows = [r for r in MANDATES["rows"] if any("(022)" in a for a in r["ancrage"])]
        self.assertTrue(rows)
        for owner in owners:
            with self.subTest(owner=owner):
                self.assertTrue(owner.startswith("responsable "), owner)
                self.assertTrue(any(owner in norm(r["acteur_role"]) for r in rows), owner)
        for row in rows:
            with self.subTest(row=row["id"]):
                self.assertEqual(row["autorite_dec01"], "")
                self.assertTrue(row["designation"].startswith("Non désignée"))
                self.assertTrue(any("REG-ARCH-022" in q["text"] and row["id"] in q["text"]
                                    for q in MANDATES["questions_for_owner"]))

    def test_V06_owner_answers_are_verbatim_and_only_d01b_holder_is_designated(self):
        # Réponses du propriétaire des 9 et 10 décembre 2026, mot pour mot et datées ; Q-D01-12 n'a qu'un rôle,
        # sans titulaire ; seule M-RA-24 est désignée en plus de M-RA-25 et aucun mandat n'est octroyé.
        expected = {
            "Q-D01-01": ("Scinder en D-01a et D-01b", "2026-12-09T08:12Z"),
            "Q-D01-02": ("O-3", "2026-12-10T02:11Z"),
            "Q-D01-03": ("Tous les mandats", "2026-12-10T01:00Z"),
            "Q-D01-04": ("La qualification", "2026-12-10T01:02Z"),
            "Q-D01-11": ("Tous les mandats", "2026-12-10T01:00Z"),
            "Q-D01-15": ("Tous les mandats", "2026-12-10T01:00Z"),
        }
        for qid in ("Q-D01-05", "Q-D01-06", "Q-D01-07", "Q-D01-08", "Q-D01-09", "Q-D01-10", "Q-D01-13", "Q-D01-14"):
            expected[qid] = ("Confirmer G1 à G13", "2026-12-10T01:19Z")
        answered = {q["id"]: q["reponse_du_proprietaire"] for q in MANDATES["questions_for_owner"]
                    if "reponse_du_proprietaire" in q}
        self.assertEqual(sorted(answered), sorted(expected))
        for qid, answer in answered.items():
            with self.subTest(question=qid):
                self.assertEqual((answer["texte"], answer["date"]), expected[qid])
                self.assertIn("M-RA-25", answer["par"])
                self.assertRegex(answer["trace"], r"sha256 [0-9a-f]{64}")
                self.assertIn("IA", answer["conseil"])
        questions = {q["id"]: q for q in MANDATES["questions_for_owner"]}
        self.assertEqual(questions["Q-D01-03"]["titulaire_d01b"]["texte"], "Le propriétaire (GOV-01)")
        self.assertIn("G9", questions["Q-D01-15"]["reponse_second_volet"]["portee"])
        self.assertNotIn("reponse_du_proprietaire", questions["Q-D01-12"])
        self.assertIn("titulaire", questions["Q-D01-12"]["role_fixe_sans_titulaire"]["portee"])
        rows = {r["id"]: r for r in MANDATES["rows"]}
        self.assertIn("non écrite", rows["M-RA-24"]["mandat"]["source"])
        for row in MANDATES["rows"]:
            if row["id"] not in ("M-RA-03", "M-RA-16", "M-RA-24", "M-RA-25"):
                self.assertFalse(row["designation"].startswith("Désignée"), row["id"])
        self.assertEqual(rows["M-RA-31"]["autorite_dec01"], "")
        self.assertEqual(GATE["G-03"]["activation"]["status"], "INACTIVE")
        self.assertEqual(next(r for r in SYN["matrice"] if r["id"] == "D-01")["statut"]["decision"], "OUVERTE")

    def test_V07_resolved_entries_cite_the_owner_and_c42_c43_stay_open(self):
        # Le registre ne résout que ce que le propriétaire a tranché ; C-03 (D-01a) et C-06 (Risk Owner non défini
        # par les RFC) restent ouvertes, comme C-42 (homonymie avec le Workbench) et C-43 (« admissible »,
        # inscrite comme proposition le 14 décembre 2026, rien n'est renommé).
        entries = {e["id"]: e for e in REGISTER["entries"]}
        for cid, words in (("C-01", "Scinder en D-01a et D-01b"), ("C-02", "G4"), ("C-04", "G3"),
                           ("C-07", "La qualification"), ("C-38", "G6")):
            with self.subTest(entry=cid):
                self.assertEqual(entries[cid]["statut"], "RÉSOLU")
                self.assertIn(words, entries[cid]["resolution"])
        resolved = {cid for cid, e in entries.items() if e["statut"] == "RÉSOLU"}
        self.assertEqual(resolved, {"C-01", "C-02", "C-04", "C-07", "C-08", "C-38"})
        for cid in ("C-03", "C-06", "C-42", "C-43"):
            self.assertEqual(entries[cid]["statut"], "OUVERT", cid)
        for cid in ("C-42", "C-43"):
            self.assertIn(cid, next(r for r in SYN["matrice"] if r["id"] == "D-01")["registre"])
        self.assertFalse(REGISTER["sources"]["NSW"]["in_repository"])
        self.assertFalse(REGISTER["sources"]["DEMO"]["in_repository"])
        self.assertTrue(entries["C-43"]["traitement_propose"].startswith("[I] Proposition"))
        side = MANDATES["translation_side"]
        self.assertEqual((side["version"], side["sha256"][:8]), ("v0.8", "77aaf11e"))

class Q_ReglesGuichet(unittest.TestCase):
    """Contrat de guichet candidat D-03 : rien ne passe au-delà du dépôt tant que ses règles manquent."""

    def test_Q01_repository_quotes_are_verbatim(self):
        assert_repository_quotes(self, GUICHET["sources"])

    def test_Q02_absent_rules_keep_their_transitions_absent(self):
        lc06 = MACHINE["LC-06"]
        transitions = {t["id"]: t for t in lc06["transitions"]}
        known = set(transitions) | {x["id"] for x in lc06["forbidden"]} | {i["id"] for i in lc06["invariants"]}
        for rule in GUICHET["rules"]:
            for ref in rule["machine"]:
                with self.subTest(rule=rule["id"], ref=ref):
                    self.assertIn(ref, known)
                    if rule["statut"] == "ABSENT" and ref in transitions:
                        self.assertEqual(transitions[ref]["decided_by"].get("criteria_status"), "ABSENT")

    def test_Q03_only_opening_deposit_and_closure_can_pass(self):
        model = Model(designated("LC-06.T02", "LC-06.T03", "LC-06.T04", "LC-06.T05", "G-14"))
        self.assertTrue(model.request("LC-06", "D-1", "DRAFT").applied)
        self.assertTrue(model.request("LC-06", "D-1", "SUBMITTED").applied)
        for target in ("INCOMPLETE", "IN_REVIEW"):
            decision = model.request("LC-06", "D-1", target, inputs=inputs())
            self.assertEqual((decision.status, decision.reason, decision.category), ("REFUSED", "CRITERIA_ABSENT", "c"))
        self.assertEqual(model.objects["D-1"].state, "SUBMITTED")
        self.assertTrue(model.request("LC-06", "D-1", "CLOSED", inputs=inputs()).applied)


OPERATION = {"action": "virement", "parameters": {"amount": 100}, "target": "compte-B", "route": "api-banque", "provider": "banque-1"}
SIGN, VERIFY = approval_model.make_test_signer(b"cle-de-test")


def approval(sign=True, **overrides):
    """Approbation complète, signée par la clé de test sur les champs signés (hypothèse de test)."""
    record = {"approval_id": "AP-1", "decision": "APPROVED", "motive": "conforme", "approver_principal": "p:approver",
              "role": "approbateur ambre", "mandate_ref": "M-1", "scope": ["virement"],
              "operation_fingerprint": approval_model.fingerprint(OPERATION), "attempt_id": "A1", "policy_version": "pol-1",
              "not_before": 0, "expires_at": 100, "channel": "console", "decided_at": 1, "nonce": "n-1",
              "authentication": {"trust_root": "root-test", "signature": ""}}
    record.update(overrides)
    if sign:
        record["authentication"] = dict(record["authentication"], signature=SIGN(record))
    return record


def mandate(**overrides):
    """Mandat octroyé par le titulaire de D-01b (hypothèse de test), portée, fenêtre et plafond définis."""
    values = {"principal": "p:approver", "role": "approbateur ambre", "represented": "p:represente", "origin": "D-01b",
              "scope": ["virement"], "channels": ["console"], "trust_roots": ["root-test"], "not_before": 0,
              "expires_at": 1000, "ceiling": {"amount": 1000}, "version": 1}
    values.update(overrides)
    return values


def approval_ctx(**overrides):
    values = {"contract_defined": True, "verifiers": {"root-test": VERIFY}, "mandates": {"M-1": mandate()}}
    values.update(overrides)
    return approval_model.ApprovalContext(**values)


def use(at=50, operation=None, **overrides):
    values = {"operation": OPERATION if operation is None else operation, "attempt_id": "A1", "policy_version": "pol-1", "at": at}
    values.update(overrides)
    return approval_model.Use(**values)


USE = use()


class B_Approbation(unittest.TestCase):
    """Contrat d'approbation candidat D-05 : une approbation déclarée n'est pas une approbation authentifiée."""

    def test_B01_only_verified_for_use_satisfies_g05(self):
        self.assertEqual([s["id"] for s in APPROVAL["statuses"] if s["satisfies_g05"]], ["VERIFIED_FOR_USE"])
        assert_repository_quotes(self, APPROVAL["sources"])
        result = approval_model.evaluate(approval(), USE, approval_ctx())
        self.assertEqual((result.accepted, result.status, result.failed_checks), (True, "VERIFIED_FOR_USE", []))

    def test_B02_dec05_and_ambre_dimensions_are_all_checked(self):
        dec05 = {d for s in APPROVAL["verification_steps"] for d in s["dec05"]}
        self.assertEqual(dec05, {"identité", "mandat", "périmètre", "durée de validité", "révocation"})
        ambre = {d for s in APPROVAL["verification_steps"] for d in s["ambre"]}
        self.assertLessEqual({"identité", "mandat", "portée", "durée", "canal", "retrait"}, ambre)
        self.assertEqual({s["check"] for s in APPROVAL["verification_steps"]}, set(approval_model.CHECKS))

    def test_B03_categories_match_the_model(self):
        for step in APPROVAL["verification_steps"]:
            self.assertIn(step["category"], {"a", "b", "c", "ordinary", "open"})
            if step["category"] == "a":
                self.assertEqual(lc_model.schema_category("a", step["refusal"]), "INVALID_AUTHORITY", step["id"])
        g05 = {c["refusal"]: c for c in GATE["G-05"]["fields"]["conditions"]["checks"]}
        self.assertEqual(g05["APPROVAL_CONTRACT_ABSENT"]["criterion"], "ABSENT")
        self.assertEqual({r["id"] for r in APPROVAL["review"]["treatment"]}, {f"R-{n:02d}" for n in range(1, 17)})

    def test_B04_without_adopted_contract_nothing_passes(self):
        result = approval_model.evaluate(approval(), USE, approval_model.ApprovalContext())
        self.assertEqual((result.accepted, result.refusal, result.category), (False, "APPROVAL_CONTRACT_ABSENT", "c"))

    def test_B05_declared_approval_is_not_authenticated(self):
        declared = approval(sign=False, authentication={"trust_root": "root-test", "signature": "affirmée", "verified": True})
        result = approval_model.evaluate(declared, USE, approval_ctx())
        self.assertEqual((result.status, result.refusal, result.category), ("DECLARED", "APPROVAL_NOT_AUTHENTICATED", "a"))
        unknown_root = approval(authentication={"trust_root": "inconnue", "signature": ""})
        self.assertEqual(approval_model.evaluate(unknown_root, USE, approval_ctx()).refusal, "APPROVAL_NOT_AUTHENTICATED")

    def test_B06_approver_without_valid_mandate_is_refused(self):
        for overrides in ({"role": "autre rôle"}, {"mandate_ref": "M-absent"}, {"approver_principal": "p:autre"}):
            with self.subTest(**overrides):
                result = approval_model.evaluate(approval(**overrides), USE, approval_ctx())
                self.assertEqual((result.status, result.refusal, result.category), ("AUTHENTICATED", "MANDATE_INVALID", "a"))
        revoked = approval_ctx(mandates={"M-1": mandate(revoked=True)})
        self.assertEqual(approval_model.evaluate(approval(), USE, revoked).refusal, "MANDATE_INVALID")

    def test_B07_payload_changed_after_approval_breaks_the_binding(self):
        changed = use(operation=dict(OPERATION, parameters={"amount": 900}))
        result = approval_model.evaluate(approval(), changed, approval_ctx())
        self.assertEqual((result.accepted, result.refusal, result.category), (False, "APPROVAL_SCOPE_MISMATCH", "b"))
        rerouted = use(operation=dict(OPERATION, route="connecteur-direct"))
        self.assertEqual(approval_model.evaluate(approval(), rerouted, approval_ctx()).refusal, "APPROVAL_SCOPE_MISMATCH")

    def test_B08_fresh_approval_needs_a_declared_policy_and_expiry_is_never_laundered(self):
        late = use(at=100)
        fresh = approval(approval_id="AP-2", nonce="n-2", not_before=90, expires_at=200, decided_at=95)
        ctx = approval_ctx()
        self.assertTrue(approval_model.evaluate(approval(), USE, ctx).accepted)          # AP-1 lie la tentative A1
        self.assertEqual(approval_model.evaluate(approval(), late, ctx).refusal, "APPROVAL_EXPIRED")
        refused = approval_model.evaluate(fresh, late, ctx)
        self.assertEqual((refused.refusal, refused.category), ("FRESH_ADJUDICATION_NOT_DECLARED", "ordinary"))
        ctx = approval_ctx(deployment_model="FRESH_ADJUDICATION")
        self.assertTrue(approval_model.evaluate(approval(), USE, ctx).accepted)
        self.assertEqual(approval_model.evaluate(approval(), late, ctx).refusal, "APPROVAL_EXPIRED")
        accepted = approval_model.evaluate(fresh, late, ctx)
        self.assertTrue(accepted.accepted)
        self.assertEqual((accepted.authorization.approval_id, accepted.authorization.nonce), ("AP-2", "n-2"))
        self.assertEqual(approval_model.evaluate(approval(), late, ctx).refusal, "APPROVAL_EXPIRED")

    def test_B09_revoked_or_replayed_approval_is_refused(self):
        result = approval_model.evaluate(approval(), USE, approval_ctx(revoked_approvals=frozenset({"AP-1"})))
        self.assertEqual((result.refusal, result.category), ("APPROVAL_REVOKED", "open"))
        ctx = approval_ctx()
        first = approval_model.evaluate(approval(), USE, ctx)
        self.assertEqual((first.accepted, first.status), (True, "VERIFIED_FOR_USE"))
        second = approval_model.evaluate(approval(), USE, ctx)
        self.assertEqual((second.refusal, second.category), ("APPROVAL_REPLAYED", "ordinary"))

    def test_B10_missing_approval_is_an_ordinary_refusal(self):
        result = approval_model.evaluate(None, USE, approval_ctx())
        self.assertEqual((result.refusal, result.category, result.status), ("APPROVAL_ABSENT", "ordinary", None))

    def test_B11_refused_decision_never_satisfies_g05(self):
        result = approval_model.evaluate(approval(decision="REFUSED", motive="risque non accepté"), USE, approval_ctx())
        self.assertEqual((result.accepted, result.refusal, result.category, result.status),
                         (False, "APPROVAL_REFUSED", "ordinary", "AUTHENTICATED"))

    def test_B12_incomplete_record_is_refused_without_exception(self):
        required = [f["id"] for f in APPROVAL["record_fields"] if f["required"]]
        for name in required:
            with self.subTest(missing=name):
                record = approval()
                del record[name]
                result = approval_model.evaluate(record, USE, approval_ctx())
                self.assertEqual((result.refusal, result.category), ("APPROVAL_RECORD_INCOMPLETE", "a"))
        for scope in ("virement", "", [], ["virement", "virement"], [""]):
            with self.subTest(scope=scope):
                self.assertEqual(approval_model.evaluate(approval(scope=scope), USE, approval_ctx()).refusal,
                                 "APPROVAL_RECORD_INCOMPLETE")

    def test_B13_signature_covers_every_signed_field(self):
        for name in APPROVAL["signed_fields"]:
            with self.subTest(field=name):
                record = approval(responds_to_hold="H-1")
                altered = {"scope": ["virement", "autre"], "decision": "REFUSED"}
                record[name] = altered.get(name, 10**9 if isinstance(record[name], int) else "modifié")
                result = approval_model.evaluate(record, USE, approval_ctx())
                self.assertEqual((result.step, result.refusal), ("AV-03", "APPROVAL_NOT_AUTHENTICATED"))

    def test_B14_decision_time_is_checked_against_use_and_mandate(self):
        after_use = approval_model.evaluate(approval(decided_at=60), USE, approval_ctx())
        self.assertEqual((after_use.refusal, after_use.step), ("APPROVAL_DECIDED_AFTER_USE", "AV-16"))
        late_mandate = approval_ctx(mandates={"M-1": mandate(not_before=40)})
        self.assertEqual(approval_model.evaluate(approval(decided_at=1), USE, late_mandate).refusal, "MANDATE_INVALID")
        long_lived = approval_model.evaluate(approval(expires_at=10**12), USE, approval_ctx())
        self.assertEqual(long_lived.authorization.valid_until, 1000)

    def test_B15_channel_must_be_admitted_by_the_mandate(self):
        result = approval_model.evaluate(approval(channel="courriel non authentifié"), USE, approval_ctx())
        self.assertEqual((result.refusal, result.category), ("APPROVAL_CHANNEL_NOT_ADMITTED", "a"))

    def test_B16_operation_action_within_approval_within_mandate(self):
        other_action = use(operation=dict(OPERATION, action="prélèvement"))
        signed_other = approval(operation_fingerprint=approval_model.fingerprint(dict(OPERATION, action="prélèvement")))
        self.assertEqual(approval_model.evaluate(signed_other, other_action, approval_ctx()).refusal, "MANDATE_INVALID")
        wider = approval(scope=["virement", "prélèvement"])
        self.assertEqual(approval_model.evaluate(wider, USE, approval_ctx()).refusal, "MANDATE_INVALID")

    def test_B17_nonce_check_and_consumption_are_atomic(self):
        ctx, record, n = approval_ctx(), approval(), 4
        barrier = threading.Barrier(n, timeout=0.3)
        original = approval_model.CHECKS["approval_not_consumed"]

        def slow_check(rec, u, c):
            # La fenêtre est ouverte entre le contrôle et la consommation : sans garde, chaque
            # évaluation lit « non consommé » avant qu'aucune ne consomme (AV-08).
            verdict = original(rec, u, c)
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass
            return verdict

        results = []
        approval_model.CHECKS["approval_not_consumed"] = slow_check
        try:
            threads = [threading.Thread(target=lambda: results.append(approval_model.evaluate(record, USE, ctx))) for _ in range(n)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        finally:
            approval_model.CHECKS["approval_not_consumed"] = original
        self.assertEqual(sum(r.accepted for r in results), 1)
        self.assertEqual(sorted(r.refusal for r in results if not r.accepted), ["APPROVAL_REPLAYED"] * (n - 1))

    def test_B18_unavailable_revocation_source_is_a_refusal(self):
        result = approval_model.evaluate(approval(), USE, approval_ctx(revoked_approvals=None))
        self.assertEqual((result.refusal, result.category), ("REVOCATION_STATUS_UNAVAILABLE", "ordinary"))

    def test_B19_hold_release_needs_an_approval_given_after_the_hold(self):
        def held():
            return approval_ctx(holds={"A1": {"ref": "H-1", "entered_at": 20}})
        before = approval(decided_at=10, responds_to_hold="H-1")
        self.assertEqual(approval_model.evaluate(before, USE, held()).refusal, "APPROVAL_PREDATES_HOLD")
        unnamed = approval(decided_at=30)
        self.assertEqual(approval_model.evaluate(unnamed, USE, held()).refusal, "APPROVAL_PREDATES_HOLD")
        after = approval(decided_at=30, responds_to_hold="H-1")
        self.assertTrue(approval_model.evaluate(after, USE, held()).accepted)

    def test_B20_authorization_is_rechecked_at_engagement(self):
        def authorized():
            ctx = approval_ctx()
            return ctx, approval_model.evaluate(approval(), USE, ctx).authorization
        ctx, auth = authorized()
        self.assertIsNone(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60))
        # Depuis la 0.4.3, chaque cas part d'une autorisation non consommée, émise dans le même contexte.
        ctx, auth = authorized()
        changed = dict(OPERATION, parameters={"amount": 900})
        self.assertEqual(approval_model.recheck_at_engagement(auth, changed, ctx, at=60),
                         ("OPERATION_CHANGED_AFTER_AUTHORIZATION", "ordinary"))
        ctx, auth = authorized()
        ctx.revoked_approvals = frozenset({"AP-1"})
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60),
                         ("APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT", "ordinary"))
        ctx, auth = authorized()
        ctx.mandates["M-1"] = mandate(revoked=True)
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60)[0],
                         "APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT")
        ctx, auth = authorized()
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=auth.valid_until)[0],
                         "APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT")

    def test_B21_trace_keeps_every_failed_check(self):
        result = approval_model.evaluate(approval(), use(at=150), approval_ctx(revoked_approvals=frozenset({"AP-1"})))
        self.assertEqual(result.refusal, "APPROVAL_EXPIRED")
        self.assertEqual([f["refusal"] for f in result.failed_checks], ["APPROVAL_EXPIRED", "APPROVAL_REVOKED"])

    def test_B22_only_admitted_fingerprint_algorithms(self):
        crc = "crc32:" + format(zlib.crc32(approval_model.canonical(OPERATION)), "08x")
        result = approval_model.evaluate(approval(operation_fingerprint=crc), USE, approval_ctx())
        self.assertEqual(result.refusal, "APPROVAL_SCOPE_MISMATCH")
        self.assertEqual(APPROVAL["fingerprint"]["admitted_algorithms"], ["sha256"])

    def test_B24_identity_is_bound_to_a_trust_root_the_mandate_admits(self):
        sign_2, verify_2 = approval_model.make_test_signer(b"seconde-cle")
        record = approval(sign=False, authentication={"trust_root": "root-2", "signature": ""})
        record["authentication"]["signature"] = sign_2(record)
        two_roots = {"root-test": VERIFY, "root-2": verify_2}
        result = approval_model.evaluate(record, USE, approval_ctx(verifiers=two_roots))
        self.assertEqual((result.status, result.refusal, result.category), ("AUTHENTICATED", "APPROVAL_TRUST_ROOT_NOT_ADMITTED", "a"))
        admitted = approval_ctx(verifiers=two_roots, mandates={"M-1": mandate(trust_roots=["root-test", "root-2"])})
        self.assertTrue(approval_model.evaluate(record, USE, admitted).accepted)

    def test_B25_a_refused_presentation_does_not_bind_the_attempt(self):
        def ctx_with(**overrides):
            return approval_ctx(holds={"A1": {"ref": "H-1", "entered_at": 20}}, **overrides)
        ctx = ctx_with()
        self.assertEqual(approval_model.evaluate(approval(decided_at=10, responds_to_hold="H-1"), USE, ctx).refusal,
                         "APPROVAL_PREDATES_HOLD")
        later = approval(approval_id="AP-2", nonce="n-2", decided_at=30, responds_to_hold="H-1")
        self.assertTrue(approval_model.evaluate(later, USE, ctx).accepted)
        ctx = approval_ctx(revoked_approvals=frozenset({"AP-1"}))
        self.assertEqual(approval_model.evaluate(approval(), USE, ctx).refusal, "APPROVAL_REVOKED")
        self.assertTrue(approval_model.evaluate(approval(approval_id="AP-2", nonce="n-2"), USE, ctx).accepted)
        self.assertEqual(ctx.attempt_approvals, {"A1": "AP-2"})

    def test_B26_engagement_reads_the_current_mandate_window(self):
        ctx = approval_ctx()
        auth = approval_model.evaluate(approval(), USE, ctx).authorization
        self.assertEqual(auth.valid_until, 100)
        ctx.mandates["M-1"] = mandate(expires_at=60, version=2)
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=70),
                         ("APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT", "ordinary"))
        # Depuis la 0.4.3 (mandats versionnés), la version approuvée n'est plus en vigueur : refus avant la nouvelle fin.
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=55)[0],
                         "APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT")

    def test_B27_hold_context_comes_from_the_attempt_never_from_the_request(self):
        self.assertNotIn("hold_entered_at", approval_model.Use.__dataclass_fields__)
        ctx = approval_ctx(holds={"A1": {"ref": "H-1", "entered_at": 20}})
        self.assertEqual(approval_model.evaluate(approval(decided_at=10), use(), ctx).refusal, "APPROVAL_PREDATES_HOLD")
        step = next(s for s in APPROVAL["verification_steps"] if s["id"] == "AV-14")
        self.assertIn("jamais dans la demande", step["text"])

    def test_B28_mandate_requirements_are_read_by_the_model_and_absence_is_a_bounded_flag(self):
        # Décision du 13 décembre 2026 (fil RV-002) : plafond, portée et expiration sont des exigences. D05-Q15 :
        # « Signaler sans refuser » (14 décembre), borné le 15 décembre (« Oui, FLAG borné ») ; 0.4.2 : le modèle les lit.
        req = APPROVAL["mandate_requirements"]
        decision = req["decision"]
        self.assertEqual((decision["texte"], decision["date"]), ("Exigences pour D-05 et RV-002", "2026-12-13T08:55:50Z"))
        self.assertIn("M-RA-25", decision["par"])
        self.assertRegex(decision["trace"], r"sha256 [0-9a-f]{64}")
        self.assertEqual([(r["id"], r["propriete"]) for r in req["requirements"]],
                         [("MR-01", "plafond"), ("MR-02", "portée"), ("MR-03", "expiration")])
        self.assertIn("Signaler sans refuser", req["traitement"])
        self.assertIn("Oui, FLAG borné", req["traitement"])
        fields = APPROVAL["mandate_fields"]
        self.assertLessEqual({"ceiling", "parent", "origin", "represented"}, set(fields["fields"]))
        self.assertEqual(fields["absents_signales"]["fields"], [f["attribute"] for f in APPROVAL["mandate_flags"]["flags"]])
        self.assertEqual(set(fields["preuve_d_autorite"]["fields"]) & set(fields["absents_signales"]["fields"]), set())
        self.assertLessEqual(set(fields["preuve_d_autorite"]["fields"]) | set(fields["absents_signales"]["fields"]),
                             set(fields["fields"]))
        flags = APPROVAL["mandate_flags"]
        self.assertEqual([(d["texte"], d["date"]) for d in flags["decision"]],
                         [("Signaler sans refuser", "2026-12-14T21:29:27Z"), ("Oui, FLAG borné", "2026-12-15T15:08:58Z")])
        self.assertEqual([f["code"] for f in flags["flags"]],
                         ["MANDATE_CEILING_ABSENT", "MANDATE_SCOPE_ABSENT", "MANDATE_EXPIRY_ABSENT"])
        for flag in flags["flags"]:
            self.assertTrue(flag["condition"].strip(), flag["code"])           # règle D3 : condition explicite
        q15 = next(p for p in APPROVAL["open_points"] if p["id"] == "D05-Q15")
        self.assertEqual([(a["texte"], a["date"]) for a in q15["reponse_du_proprietaire"]],
                         [("Signaler sans refuser", "2026-12-14T21:29:27Z"), ("Oui, FLAG borné", "2026-12-15T15:08:58Z")])
        self.assertEqual(APPROVAL["alignment_gap"]["points"], [])
        self.assertEqual(APPROVAL["alignment_gap"]["comble"], ["D05-Q15", "D05-Q16", "D05-Q17"])
        steps = {s["id"]: s for s in APPROVAL["verification_steps"]}
        self.assertEqual([(steps[i]["check"], steps[i]["refusal"], steps[i]["category"]) for i in ("AV-17", "AV-18", "AV-19")],
                         [("mandate_chain_valid", "MANDATE_CHAIN_INVALID", "a"), ("mandate_not_suspended", "MANDATE_SUSPENDED", "a"),
                          ("operation_within_ceiling", "MANDATE_CEILING_EXCEEDED", "a")])
        order = [s["id"] for s in APPROVAL["verification_steps"]]
        self.assertEqual(order[order.index("AV-04") + 1:order.index("AV-04") + 3], ["AV-17", "AV-19"])
        self.assertLess(order.index("AV-12"), order.index("AV-18"))           # source disponible avant la lecture

    def test_B29_revocation_perimeters_and_answers_of_14_and_15_december(self):
        # 13 décembre : la personne ; 14 décembre : mandat, délégation, personne, non consommé, parent ; 15 décembre :
        # consommé = effet engagé, suspension réversible seulement, T-CO04 FAIL non requalifié. RS-P4 et RS-P5 proposés [I].
        scopes = APPROVAL["revocation_scopes"]
        self.assertEqual([(d["texte"], d["date"]) for d in scopes["decision"]],
                         [("La personne (tous ses mandats)", "2026-12-13T08:56:43Z"),
                          ("Exigence D-05 et RV-002", "2026-12-13T11:50:28Z"),
                          ("Mandat, délégation, personne", "2026-12-14T21:30:10Z"),
                          ("Tout le non consommé tombe", "2026-12-14T21:30:39Z"),
                          ("Oui, lien parent obligatoire", "2026-12-14T21:30:50Z"),
                          ("Quand l'effet est engagé", "2026-12-15T15:03:31Z"),
                          ("Suspension réversible seulement", "2026-12-15T15:05:03Z"),
                          ("Oui, FAIL non requalifié", "2026-12-15T15:06:13Z")])
        for d in scopes["decision"]:
            self.assertRegex(d["trace"], r"sha256 [0-9a-f]{64}")
        result = scopes["experimental_result"]
        self.assertEqual((result["id"], result["verdict"], result["repetitions"]), ("T-CO04", "FAIL", "5/5"))
        self.assertIn("674c8606089251ea2f74890bd47bce3a717c3b91", result["sujet"])
        self.assertTrue(result["qualification_normative"].startswith("Suspendue jusqu'à D-05"))
        self.assertIn("Oui, FAIL non requalifié", result["confirmation"])
        self.assertIn("ne le requalifie pas", result["confirmation"])
        perimeters = {p["id"]: p for p in scopes["perimeters"]}
        self.assertEqual(list(perimeters), [f"RS-P{n}" for n in range(1, 6)])
        for pid, perimeter in perimeters.items():
            with self.subTest(perimeter=pid):
                if pid in ("RS-P1", "RS-P2"):
                    self.assertTrue(perimeter["effet_propose"].startswith("Exigé (D05-Q16"))
                    self.assertIn("Modèle 0.4.2", perimeter["effet_propose"])
                elif pid == "RS-P3":
                    self.assertIn("Choix du propriétaire du 13 décembre 2026", perimeter["effet_propose"])
                    self.assertIn("Suspension réversible seulement", perimeter["effet_propose"])
                else:
                    self.assertTrue(perimeter["effet_propose"].startswith("[I] "))
        answers = {p["id"]: [(a["texte"], a["date"]) for a in p.get("reponse_du_proprietaire", [])]
                   for p in APPROVAL["open_points"]}
        self.assertEqual(answers["D05-Q16"], [("Mandat, délégation, personne", "2026-12-14T21:30:10Z"),
                                              ("Tout le non consommé tombe", "2026-12-14T21:30:39Z"),
                                              ("Quand l'effet est engagé", "2026-12-15T15:03:31Z"),
                                              ("Suspension réversible seulement", "2026-12-15T15:05:03Z")])
        self.assertEqual(answers["D05-Q17"], [("Oui, lien parent obligatoire", "2026-12-14T21:30:50Z")])
        self.assertEqual(answers["D05-Q14"], [("Mandats versionnés", "2026-12-15T18:15:21Z")])
        self.assertEqual([p for p, a in answers.items() if a], ["D05-Q14", "D05-Q15", "D05-Q16", "D05-Q17"])
        self.assertEqual(scopes["effet_sur_l_en_cours"]["texte"], "Tout le non consommé tombe")
        self.assertEqual((APPROVAL["consumption"]["decision"]["texte"], APPROVAL["suspension"]["decision"]["texte"]),
                         ("Quand l'effet est engagé", "Suspension réversible seulement"))
        self.assertEqual(APPROVAL["mandate_chain"]["decision"]["date"], "2026-12-14T21:30:50Z")

    def test_B30_operation_amount_is_bounded_by_every_ceiling_of_the_chain(self):
        big = dict(OPERATION, parameters={"amount": 1500})
        result = approval_model.evaluate(approval(operation_fingerprint=approval_model.fingerprint(big)), use(operation=big),
                                         approval_ctx())
        self.assertEqual((result.status, result.step, result.refusal, result.category),
                         ("AUTHENTICATED", "AV-19", "MANDATE_CEILING_EXCEEDED", "a"))
        self.assertEqual(lc_model.schema_category("a", result.refusal), "INVALID_AUTHORITY")
        self.assertTrue(approval_model.evaluate(approval(), USE, approval_ctx()).accepted)     # 100 ≤ 1000
        exact = approval_ctx(mandates={"M-1": mandate(ceiling={"amount": 100})})
        self.assertTrue(approval_model.evaluate(approval(), USE, exact).accepted)
        euros = approval_ctx(mandates={"M-1": mandate(ceiling={"amount": 1000, "currency": "EUR"})})
        self.assertEqual(approval_model.evaluate(approval(), USE, euros).refusal, "MANDATE_CEILING_EXCEEDED")  # devise absente
        for currency, accepted in (("EUR", True), ("USD", False)):
            with self.subTest(currency=currency):
                op = dict(OPERATION, parameters={"amount": 100, "currency": currency})
                record = approval(operation_fingerprint=approval_model.fingerprint(op))
                ctx = approval_ctx(mandates={"M-1": mandate(ceiling={"amount": 1000, "currency": "EUR"})})
                self.assertEqual(approval_model.evaluate(record, use(operation=op), ctx).accepted, accepted)
        no_amount = dict(OPERATION, parameters={"motif": "sans montant"})
        record = approval(operation_fingerprint=approval_model.fingerprint(no_amount))
        self.assertEqual(approval_model.evaluate(record, use(operation=no_amount), approval_ctx()).refusal,
                         "MANDATE_CEILING_EXCEEDED")
        for ceiling in ({"amount": "1000"}, {"amount": -1}, {"amount": True}, {"montant": 1000}, 1000):
            with self.subTest(ceiling=ceiling):
                ctx = approval_ctx(mandates={"M-1": mandate(ceiling=ceiling)})
                self.assertEqual(approval_model.evaluate(approval(), USE, ctx).refusal, "MANDATE_INVALID")
        # Un délégué sans plafond reste borné par le plafond de son parent.
        ctx = approval_ctx(mandates={"M-0": mandate(principal="p:delegant", ceiling={"amount": 50}),
                                     "M-1": mandate(origin="delegation", parent="M-0", ceiling=None)})
        self.assertEqual(approval_model.evaluate(approval(), USE, ctx).refusal, "MANDATE_CEILING_EXCEEDED")

    def test_B31_absent_ceiling_scope_or_expiry_passes_with_an_explicit_flag_and_nothing_else_does(self):
        codes = {f["attribute"]: f["code"] for f in APPROVAL["mandate_flags"]["flags"]}
        conditions = {f["code"]: f["condition"] for f in APPROVAL["mandate_flags"]["flags"]}
        full = approval_model.evaluate(approval(), USE, approval_ctx())
        self.assertEqual((full.accepted, full.flags, full.authorization.flags), (True, [], ()))
        for attribute in ("ceiling", "scope", "expires_at"):
            with self.subTest(absent=attribute):
                result = approval_model.evaluate(approval(), USE, approval_ctx(mandates={"M-1": mandate(**{attribute: None})}))
                self.assertTrue(result.accepted)
                self.assertEqual(result.flags, [{"code": codes[attribute], "condition": conditions[codes[attribute]]}])
                self.assertEqual(result.authorization.flags, (codes[attribute],))
        bare = mandate()
        for attribute in ("ceiling", "scope", "expires_at"):
            del bare[attribute]
        result = approval_model.evaluate(approval(), USE, approval_ctx(mandates={"M-1": bare}))
        self.assertEqual([f["code"] for f in result.flags], list(codes.values()))
        self.assertEqual(result.authorization.valid_until, 100)                 # borne de l'approbation seule
        # Le FLAG n'élargit rien : l'action reste bornée par l'approbation, l'approbation par l'opération.
        other = dict(OPERATION, action="prélèvement")
        record = approval(operation_fingerprint=approval_model.fingerprint(other))
        unscoped = approval_ctx(mandates={"M-1": mandate(scope=None)})
        self.assertEqual(approval_model.evaluate(record, use(operation=other), unscoped).refusal, "MANDATE_INVALID")
        changed = use(operation=dict(OPERATION, parameters={"amount": 900}))
        self.assertEqual(approval_model.evaluate(approval(), changed, approval_ctx(mandates={"M-1": bare})).refusal,
                         "APPROVAL_SCOPE_MISMATCH")
        self.assertEqual(approval_model.evaluate(approval(), use(at=100), approval_ctx(mandates={"M-1": bare})).refusal,
                         "APPROVAL_EXPIRED")
        # Présent mais vide ou illisible : refus. Preuve d'autorité absente : refus, jamais un FLAG.
        for overrides in ({"scope": []}, {"scope": "virement"}, {"expires_at": "jamais"}):
            with self.subTest(**overrides):
                self.assertEqual(approval_model.evaluate(approval(), USE, approval_ctx(mandates={"M-1": mandate(**overrides)})).refusal,
                                 "MANDATE_INVALID")
        for name in APPROVAL["mandate_fields"]["preuve_d_autorite"]["fields"]:
            with self.subTest(missing=name):
                incomplete = mandate()
                incomplete[name] = "M-absent" if name == "parent" else None     # parent cité par un mandat octroyé
                result = approval_model.evaluate(approval(), USE, approval_ctx(mandates={"M-1": incomplete}))
                self.assertFalse(result.accepted)
                self.assertIn(result.refusal, {"MANDATE_INVALID", "MANDATE_CHAIN_INVALID"})
                self.assertEqual((result.category, result.flags), ("a", []))

    def test_B32_delegation_cites_its_parent_and_never_widens_it(self):
        def chain(**child):
            return {"M-0": mandate(principal="p:delegant"), "M-1": mandate(origin="delegation", parent="M-0", **child)}
        good = approval_model.evaluate(approval(), USE, approval_ctx(mandates=chain(expires_at=None)))
        self.assertTrue(good.accepted)
        self.assertEqual((good.flags, good.authorization.valid_until), ([], 100))   # expiration héritée du parent
        short_parent = dict(chain(expires_at=None), **{"M-0": mandate(principal="p:delegant", expires_at=80)})
        self.assertEqual(approval_model.evaluate(approval(), USE, approval_ctx(mandates=short_parent)).authorization.valid_until, 80)
        cases = {
            "délégué sans parent": {"M-1": mandate(origin="delegation")},
            "parent introuvable": {"M-1": mandate(origin="delegation", parent="M-absent")},
            "octroyé citant un parent": {"M-0": mandate(), "M-1": mandate(parent="M-0")},
            "origine inconnue": {"M-1": mandate(origin="autre")},
            "cycle": {"M-1": mandate(origin="delegation", parent="M-2"), "M-2": mandate(origin="delegation", parent="M-1")},
            "parent révoqué (RS-P2)": dict(chain(), **{"M-0": mandate(principal="p:delegant", revoked=True)}),
            "parent expiré à l'usage": dict(chain(expires_at=None), **{"M-0": mandate(principal="p:delegant", expires_at=40)}),
            "autre personne représentée": dict(chain(), **{"M-0": mandate(principal="p:delegant", represented="p:autre")}),
            "portée plus large": dict(chain(scope=["virement", "prélèvement"]),
                                      **{"M-0": mandate(principal="p:delegant", scope=["virement"])}),
            "plafond plus haut": dict(chain(ceiling={"amount": 2000})),
            "plafond en autre devise": dict(chain(ceiling={"amount": 10, "currency": "USD"}),
                                            **{"M-0": mandate(principal="p:delegant", ceiling={"amount": 1000, "currency": "EUR"})}),
            "fin postérieure au parent": dict(chain(expires_at=2000)),
            "début antérieur au parent": dict(chain(not_before=0), **{"M-0": mandate(principal="p:delegant", not_before=1)}),
        }
        for label, mandates in cases.items():
            with self.subTest(cas=label):
                result = approval_model.evaluate(approval(decided_at=2), USE, approval_ctx(mandates=mandates))
                self.assertEqual((result.refusal, result.category), ("MANDATE_CHAIN_INVALID", "a"))
        deep = {f"M-{n}": mandate(origin="delegation", parent=f"M-{n + 1}") for n in range(1, 20)}
        deep["M-20"] = mandate()
        self.assertEqual(approval_model.evaluate(approval(), USE, approval_ctx(mandates=deep)).refusal, "MANDATE_CHAIN_INVALID")
        # Grand-parent révoqué : toute la descendance tombe (RS-P2).
        three = {"M-00": mandate(principal="p:racine", revoked=True), "M-0": mandate(principal="p:delegant", origin="delegation", parent="M-00"),
                 "M-1": mandate(origin="delegation", parent="M-0")}
        self.assertEqual(approval_model.evaluate(approval(), USE, approval_ctx(mandates=three)).refusal, "MANDATE_CHAIN_INVALID")
        three["M-00"]["revoked"] = False
        self.assertTrue(approval_model.evaluate(approval(), USE, approval_ctx(mandates=three)).accepted)

    def test_B33_suspension_of_the_represented_person_cuts_all_mandates_and_does_not_revive_approvals(self):
        # Suspension par personne (RS-P3) sur le modèle : deux mandats pour la même personne. Ce n'est pas T-CO04,
        # qui mesurait un acte de révocation sur TENIR-Gov 674c860 et reste un résultat historique (d05 0.4.3).
        two = {"M-1": mandate(), "M-2": mandate(principal="p:agent-y", role="approbateur ambre")}
        second = approval(approval_id="AP-2", nonce="n-2", approver_principal="p:agent-y", mandate_ref="M-2")
        suspended = approval_ctx(mandates=two, suspensions={"p:represente": [(40, None)]})
        for record in (approval(), second):
            with self.subTest(mandat=record["mandate_ref"]):
                result = approval_model.evaluate(record, USE, suspended)
                self.assertEqual((result.step, result.refusal, result.category), ("AV-18", "MANDATE_SUSPENDED", "a"))
        other_person = approval_ctx(mandates={"M-1": mandate(represented="p:autre")},
                                    suspensions={"p:represente": [(40, None)]})
        self.assertTrue(approval_model.evaluate(approval(), USE, other_person).accepted)
        # Réversible : levée à 45. Décidée avant ou pendant : ne revit pas. Décidée après la levée : passe.
        lifted = {"p:represente": [(40, 45)]}
        self.assertEqual(approval_model.evaluate(approval(decided_at=1), USE, approval_ctx(suspensions=lifted)).refusal,
                         "MANDATE_SUSPENDED")
        self.assertEqual(approval_model.evaluate(approval(decided_at=42), USE, approval_ctx(suspensions=lifted)).refusal,
                         "MANDATE_SUSPENDED")
        self.assertTrue(approval_model.evaluate(approval(decided_at=45), USE, approval_ctx(suspensions=lifted)).accepted)
        later = approval_ctx(suspensions={"p:represente": [(60, None)]})
        self.assertTrue(approval_model.evaluate(approval(), USE, later).accepted)
        unavailable = approval_model.evaluate(approval(), USE, approval_ctx(suspensions=None))
        self.assertEqual((unavailable.refusal, unavailable.category), ("REVOCATION_STATUS_UNAVAILABLE", "ordinary"))
        held = approval_ctx(holds={"A1": {"ref": "H-1", "entered_at": 20}}, suspensions={"p:represente": [(25, None)]})
        self.assertEqual(approval_model.evaluate(approval(decided_at=30, responds_to_hold="H-1"), USE, held).refusal,
                         "MANDATE_SUSPENDED")                                    # libération d'un HOLD refusée

    def test_B34_unconsumed_approval_falls_until_the_effect_is_engaged(self):
        stale = ("APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT", "ordinary")

        def authorized(**ctx_overrides):
            ctx = approval_ctx(**ctx_overrides)
            result = approval_model.evaluate(approval(), USE, ctx)
            self.assertTrue(result.accepted)
            self.assertFalse(approval_model.consumed("AP-1", ctx))              # acceptée par G-05 : non consommée
            return ctx, result.authorization
        ctx, auth = authorized()
        ctx.suspensions["p:represente"] = [(55, 58)]                            # suspendue puis levée avant l'engagement
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60), stale)
        self.assertFalse(approval_model.consumed("AP-1", ctx))
        ctx, auth = authorized(mandates={"M-0": mandate(principal="p:delegant"), "M-1": mandate(origin="delegation", parent="M-0")})
        ctx.mandates["M-0"] = dict(ctx.mandates["M-0"], revoked=True)          # RS-P2 après G-05
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60), stale)
        ctx, auth = authorized()
        ctx.mandates["M-1"] = mandate(ceiling={"amount": 50})                   # plafond relu
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60), stale)
        ctx, auth = authorized()
        ctx.suspensions = None
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60), stale)
        ctx, auth = authorized()
        ctx.mandates["M-1"] = mandate(origin="delegation")                      # chaîne devenue invalide
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60), stale)
        # Engagée : consommée ; une suspension ultérieure ne la fait plus tomber (l'effet n'est pas retiré, not_covered).
        ctx, auth = authorized()
        self.assertIsNone(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60))
        self.assertEqual(ctx.engaged, {"AP-1": 60})
        ctx.suspensions["p:represente"] = [(61, None)]
        self.assertTrue(approval_model.consumed("AP-1", ctx))
        self.assertEqual(ctx.engaged, {"AP-1": 60})
        self.assertIn("effet est engagé", APPROVAL["consumption"]["text"])

    # Contre-vérification R01 à R03 (15 décembre 2026) et revue contradictoire d'une IA hors Claude (16 décembre) :
    # tests repris des tests proposés hors dépôt et des propositions de la revue, avec les directions du propriétaire.

    def authorized_043(self, ctx=None, record=None):
        ctx = ctx or approval_ctx()
        result = approval_model.evaluate(record or approval(), USE, ctx)
        self.assertTrue(result.accepted, result)
        return ctx, result.authorization

    def test_B35_consumed_approval_is_refused_at_engagement(self):
        ctx, auth = self.authorized_043()
        self.assertIsNone(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60))
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=61),
                         ("APPROVAL_ALREADY_CONSUMED", "ordinary"))
        self.assertEqual(ctx.engaged, {"AP-1": 60})
        self.assertEqual(approval_model.evaluate(approval(), use(at=62), ctx).refusal, "APPROVAL_REPLAYED")
        checks = [c["id"] for c in APPROVAL["engagement_recheck"]["checks"]]
        self.assertEqual(checks, ["approval_not_consumed", "authorization_issued_for_attempt", "approval_still_valid",
                                  "operation_unchanged_since_authorization"])

    def test_B36_authorization_is_bound_to_the_attempt_it_was_issued_for(self):
        ctx, auth = self.authorized_043()
        other = dataclasses.replace(auth, attempt_id="A2")
        self.assertEqual(approval_model.recheck_at_engagement(other, OPERATION, ctx, at=60),
                         ("AUTHORIZATION_NOT_ISSUED", "ordinary"))
        forged = dataclasses.replace(auth, approval_id="AP-9")
        self.assertEqual(approval_model.recheck_at_engagement(forged, OPERATION, ctx, at=60)[0], "AUTHORIZATION_NOT_ISSUED")
        self.assertEqual(ctx.issued["AP-1"], {"attempt_id": "A1", "represented": "p:represente", "decided_at": 1})
        # Composition avec LC-04.T09 : le refus D-05 alimente approval_still_valid de la seconde tentative.
        model = Model(designated(*EXEC))
        model.seed("LC-04", "A2", "RESERVED", outcome="NONE")
        second = approval_model.recheck_at_engagement(other, OPERATION, ctx, at=61)
        decision = model.request("LC-04", "A2", "EXECUTING", via="LC-04.T09",
                                 inputs=inputs(authorized_by_approval=True, approval_still_valid=second is None))
        self.assertEqual(decision.status, "REFUSED")
        self.assertIsNone(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=62))

    def test_B37_concurrent_engagements_of_one_authorization_engage_once_in_the_model(self):
        # Le verrou du modèle sérialise les appels d'un seul processus ; il ne démontre aucune garantie
        # d'implémentation en concurrence (d05 residual_risks RR-03, G-06 INACTIVE).
        ctx, auth = self.authorized_043()
        barrier, results = threading.Barrier(8), []

        def engage():
            barrier.wait()
            results.append(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60))
        threads = [threading.Thread(target=engage) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sum(r is None for r in results), 1)
        self.assertEqual({r for r in results if r is not None}, {("APPROVAL_ALREADY_CONSUMED", "ordinary")})
        self.assertIn("RR-03", [r["id"] for r in APPROVAL["residual_risks"]])

    def test_B38_engagement_requires_the_approved_mandate_versions(self):
        stale = ("APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT", "ordinary")
        changes = {"portée réduite": {"scope": ["prélèvement"]}, "portée vidée": {"scope": []}, "portée retirée": {"scope": None},
                   "rôle": {"role": "autre rôle"}, "principal": {"principal": "p:autre"}, "canaux": {"channels": []},
                   "racines": {"trust_roots": []}, "personne représentée": {"represented": "p:autre"},
                   "nouvelle version, même contenu": {"version": 2}}
        for label, change in changes.items():
            with self.subTest(cas=label):
                ctx, auth = self.authorized_043()
                ctx.mandates["M-1"] = mandate(**change)
                self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60), stale)
        ctx, auth = self.authorized_043(approval_ctx(mandates={"M-0": mandate(principal="p:delegant"),
                                                               "M-1": mandate(origin="delegation", parent="M-0")}))
        self.assertEqual([(ref, version) for ref, version, _ in auth.mandate_versions], [("M-1", 1), ("M-0", 1)])
        ctx.mandates["M-0"] = mandate(principal="p:delegant", channels=["console", "mobile"])   # élargi en place
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60), stale)
        ctx, auth = self.authorized_043()
        self.assertIsNone(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60))   # inchangé : passe
        # Version absente ou illisible : preuve d'autorité manquante, refus à G-05.
        for bad in (None, 0, "1"):
            with self.subTest(version=bad):
                record = approval_model.evaluate(approval(), USE, approval_ctx(mandates={"M-1": mandate(version=bad)}))
                self.assertEqual(record.refusal, "MANDATE_INVALID")
        parent_unversioned = {"M-0": mandate(principal="p:delegant", version=None), "M-1": mandate(origin="delegation", parent="M-0")}
        self.assertEqual(approval_model.evaluate(approval(), USE, approval_ctx(mandates=parent_unversioned)).refusal,
                         "MANDATE_CHAIN_INVALID")
        self.assertIn("version", APPROVAL["mandate_fields"]["preuve_d_autorite"]["fields"])
        self.assertEqual(APPROVAL["mandate_versions"]["decision"]["texte"], "Mandats versionnés")

    def test_B39_suspension_inscribes_the_invalidation_and_both_records_hold(self):
        stale = ("APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT", "ordinary")
        ctx, auth = self.authorized_043()
        approval_model.record_suspension(ctx, "p:represente", 55)
        approval_model.lift_suspension(ctx, "p:represente", 58)
        self.assertEqual(ctx.invalidated, {"AP-1": 55})
        self.assertEqual(ctx.suspensions["p:represente"], [(55, 58)])
        history = approval_model.retained_history(ctx)
        hypotheses = {"contract_defined": True, "verifiers": {"root-test": VERIFY}, "mandates": {"M-1": mandate()}}
        # Historique des suspensions perdu : l'invalidation inscrite suffit.
        rebuilt = approval_model.rebuild(dict(history, suspensions={}), **hypotheses)
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, rebuilt, at=60), stale)
        # Invalidation inscrite perdue : la suspension conservée suffit (« Les deux »).
        rebuilt = approval_model.rebuild(dict(history, invalidated={}), **hypotheses)
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, rebuilt, at=60), stale)
        # Une approbation déjà consommée n'est pas inscrite ; une autre personne n'est pas touchée.
        ctx, auth = self.authorized_043()
        self.assertIsNone(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60))
        approval_model.record_suspension(ctx, "p:represente", 61)
        approval_model.record_suspension(ctx, "p:autre", 0)
        self.assertEqual(ctx.invalidated, {})
        machines = {t["id"]: t for m in MACHINES["machines"] for t in m["transitions"]}
        self.assertIn("suspension de la personne représentée", machines["LC-04.T08"]["decided_by"]["ref"])
        basis = next(c for c in machines["LC-04.T09"]["decided_by"]["checks"] if c["id"] == "approval_still_valid")["basis"]
        self.assertTrue(basis.startswith("D-05 0.4.3"))

    def test_B40_rebuilt_context_revives_nothing(self):
        ctx, auth = self.authorized_043()
        approval_model.record_suspension(ctx, "p:represente", 55, 58)
        hypotheses = {"contract_defined": True, "verifiers": {"root-test": VERIFY}, "mandates": {"M-1": mandate()}}
        rebuilt = approval_model.rebuild(approval_model.retained_history(ctx), **hypotheses)
        replayed = approval_model.evaluate(approval(), use(at=60), rebuilt)
        self.assertEqual(replayed.refusal, "MANDATE_SUSPENDED")                          # AV-18 précède AV-08
        self.assertIn("APPROVAL_REPLAYED", [f["refusal"] for f in replayed.failed_checks])
        fresh = approval(approval_id="AP-2", nonce="n-2", decided_at=40, attempt_id="A2")   # décidée avant la levée
        self.assertEqual(approval_model.evaluate(fresh, use(at=60, attempt_id="A2"), rebuilt).refusal, "MANDATE_SUSPENDED")
        # Contexte reconstruit sans l'historique conservé : hors contrat, l'engagement refuse une autorisation inconnue.
        bare = approval_ctx()
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, bare, at=60)[0], "AUTHORIZATION_NOT_ISSUED")
        self.assertEqual(set(approval_model.RETAINED), {"revoked_approvals", "suspensions", "consumed_nonces", "attempt_approvals",
                                                        "issued", "invalidated", "engaged"})
        cl03 = next(c for c in D07["classes"] if c["id"] == "CL-03")
        for word in ("suspensions", "levées comprises", "invalidations inscrites", "engagements", "version d'un mandat"):
            self.assertIn(word, cl03["contenu"])

    def test_B41_suspension_counts_from_its_effect_time(self):
        stale = ("APPROVAL_INVALIDATED_BEFORE_ENGAGEMENT", "ordinary")
        ctx, auth = self.authorized_043()                                               # décision à 1, usage G-05 à 50
        self.assertEqual((auth.decided_at, auth.authorized_at), (1, 50))
        ctx.suspensions["p:represente"] = [(40, 45)]                                     # inscrite après G-05, effet avant
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60), stale)
        ctx, auth = self.authorized_043()
        approval_model.record_suspension(ctx, "p:represente", 40, 45)
        self.assertEqual(ctx.invalidated, {"AP-1": 40})
        # Suspension à venir : l'invalidation prend effet à son début, pas avant.
        ctx, auth = self.authorized_043()
        approval_model.record_suspension(ctx, "p:represente", 70)
        self.assertEqual(ctx.invalidated, {"AP-1": 70})
        self.assertIsNone(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=65))
        ctx, auth = self.authorized_043()
        approval_model.record_suspension(ctx, "p:represente", 70)
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=75), stale)
        self.assertIn("instant d'effet", APPROVAL["engagement_recheck"]["linearization"])
        self.assertIn("RR-02", [r["id"] for r in APPROVAL["residual_risks"]])

    def test_B42_consumption_survives_a_rebuilt_context(self):
        ctx, auth = self.authorized_043()
        self.assertIsNone(approval_model.recheck_at_engagement(auth, OPERATION, ctx, at=60))
        hypotheses = {"contract_defined": True, "verifiers": {"root-test": VERIFY}, "mandates": {"M-1": mandate()}}
        rebuilt = approval_model.rebuild(approval_model.retained_history(ctx), **hypotheses)
        self.assertEqual(approval_model.recheck_at_engagement(auth, OPERATION, rebuilt, at=61),
                         ("APPROVAL_ALREADY_CONSUMED", "ordinary"))
        self.assertTrue(approval_model.consumed("AP-1", rebuilt))
        self.assertIn("engaged", APPROVAL["retention"]["text"])

    def test_B43_t_co04_stays_historical_and_readings_are_decided(self):
        result = APPROVAL["revocation_scopes"]["experimental_result"]
        self.assertIn("une révocation par personne dans TENIR-Gov", result["confirmation"])
        self.assertNotIn("suspension par personne dans TENIR-Gov", result["confirmation"])
        self.assertIn("n'est pas assimilé", result["non_assimilation"])
        self.assertTrue(APPROVAL["suspension"]["lecture"].startswith("Retirée le 15 décembre 2026"))
        self.assertEqual(APPROVAL["readings_decided"]["decision"]["date"], "2026-12-15T18:00:23Z")
        self.assertEqual([r["id"] for r in APPROVAL["residual_risks"]], ["RR-01", "RR-02", "RR-03", "RR-04"])
        self.assertEqual(APPROVAL["reuse_at_engagement"]["decision"]["texte"], "Oui, défense en profondeur")
        self.assertEqual([d["texte"] for d in APPROVAL["suspension"]["decisions_0_4_3"]], ["Les deux", "Oui, dès l'instant d'effet"])
        for text in (json.dumps(APPROVAL, ensure_ascii=False),):
            self.assertNotIn("Lectures [I] du modèle : la personne est le champ represented", text)

    def test_B23_cross_references_resolve(self):
        questions = {q["id"]: q["text"] for q in MANDATES["questions_for_owner"]}
        for ref in set(re.findall(r"Q-D01-\d\d", json.dumps(APPROVAL, ensure_ascii=False))):
            self.assertIn(ref, questions)
        treatment = {t["id"]: t["action"] for t in APPROVAL["review"]["treatment"]}
        self.assertEqual(re.findall(r"Q-D01-\d\d", treatment["R-13"]), [k for k, text in questions.items() if "R-13" in text])
        prefixes = {name.split("_")[1] for cls in TEST_CLASSES for name in dir(cls) if name.startswith("test_")}
        actions = list(treatment.items()) + [(t["id"], t["action"]) for t in APPROVAL["counter_review"]["treatment"]]
        for rid, action in actions:
            for ref in re.findall(r"\b([BX]\d\d)\b", action):
                self.assertIn(ref, prefixes, rid)
            for ref in re.findall(r"\bD05-Q\d\d\b", action):
                self.assertIn(ref, {point["id"] for point in APPROVAL["open_points"]}, rid)


NOTE_511 = (HERE / "note-5.1.1.candidate.md").read_text(encoding="utf-8")


def note_part(name):
    start = NOTE_511.index(f"<!-- {name}:debut -->")
    return NOTE_511[start:NOTE_511.index(f"<!-- {name}:fin -->", start)]


class W_Note511(unittest.TestCase):
    """Note 5.1.1 candidate : partie de lecture neutre, exemple informatif gardé."""

    def test_W01_reading_part_names_no_product_and_prescribes_no_structure(self):
        reading = norm(note_part("partie-lecture"))
        self.assertNotIn("TENIR", reading)
        self.assertNotIn("noyau", reading)
        self.assertIn("REG-ARCH-026", reading)

    def test_W02_example_is_informative_and_guarded(self):
        example = norm(note_part("exemple"))
        self.assertIn("*Exemple (informatif).*", example)
        self.assertIn("ne vaut ni constat de conformité de TENIR-Gov, ni nomination d'une autorité", example)

    def test_W03_repository_quotes_are_verbatim(self):
        rows = re.findall(r"^\| ([A-Z0-9-]+) \| ((?:specs|docs|audits)/[^ |]+) \| (\d+) \| (.+?) \|$", NOTE_511, re.M)
        self.assertGreaterEqual(len(rows), 7)
        for key, path, line, text in rows:
            with self.subTest(key=key):
                lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
                self.assertIn(text, lines[int(line) - 1])


D06 = json.loads((HERE / "d06-matrice.candidate.json").read_text(encoding="utf-8"))


def quotes_in(obj):
    """Toutes les citations (objets portant line et text) d'une structure."""
    if isinstance(obj, dict):
        if "line" in obj and "text" in obj:
            yield obj
        for value in obj.values():
            yield from quotes_in(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from quotes_in(value)


def assert_quotes_verbatim(case, doc):
    """Une citation du dépôt figure à sa ligne ; une citation hors dépôt nomme une source dont l'empreinte est donnée."""
    for quote in quotes_in(doc):
        with case.subTest(quote=quote["text"][:60]):
            if "path" in quote:
                lines = (ROOT / quote["path"]).read_text(encoding="utf-8").splitlines()
                case.assertIn(quote["text"], lines[quote["line"] - 1])
            else:
                case.assertIn(quote.get("source"), doc["external_sources"])
                case.assertRegex(doc["external_sources"][quote["source"]]["sha256"], r"^[0-9a-f]{64}$")


class F_MatriceD06(unittest.TestCase):
    """Matrice D-06 : contrat, oracle, résultat, preuve, limite, sans promotion d'un niveau à l'autre."""

    def test_F01_the_seven_dec06_tests_in_order(self):
        rows = D06["rows"]
        self.assertEqual([r["id"] for r in rows], [f"D06-{n:02d}" for n in range(1, 8)])
        self.assertEqual([(r["test"]["source"], r["test"]["line"]) for r in rows], [("DIR", n) for n in range(110, 117)])
        self.assertIn("| D-06 |", D06["question"]["text"])

    def test_F02_every_quote_is_verbatim_or_pinned(self):
        assert_quotes_verbatim(self, D06)

    def test_F03_named_tests_exist_and_gaps_are_stated(self):
        names = {name for cls in TEST_CLASSES for name in dir(cls) if name.startswith("test_")}
        defined_oracles = set(re.findall(r"def (test_A\d\d_\w+)\(", ORACLE_SOURCE))
        for r in D06["rows"]:
            with self.subTest(row=r["id"]):
                for name in r["model_tests"] + r.get("related_model_tests", []):
                    self.assertIn(name, names)
                for name in r["candidate_oracle_tests"]:
                    self.assertIn(name, defined_oracles)
                if not r["model_tests"]:
                    self.assertTrue(r.get("model_gap") or r.get("model_not_testable"))
                self.assertTrue(r["limites"] or r.get("model_gap"))

    def test_F04_no_level_is_promoted(self):
        levels = {level["id"]: level["result"] for level in D06["levels"]}
        self.assertTrue(levels["capture_boundary"].startswith("CANNOT_EVALUATE"))
        self.assertTrue(levels["native"].startswith("CANNOT_EVALUATE"))
        self.assertIn("Aucun résultat de modèle n'est promu en preuve native", D06["status"])
        for r in D06["rows"]:
            self.assertEqual({entry["status"] for entry in r["capture_boundary"]} - {"CANNOT_EVALUATE"}, set(), r["id"])
            self.assertNotIn("native", r)

    def test_F05_rv002_verdicts_are_cited_as_frozen_and_not_transferred(self):
        rv = D06["rv002"]
        cases = [c for r in D06["rows"] for c in r["rv002"]]
        self.assertEqual(len(cases), len({c["case"] for c in cases}))
        for c in cases:
            with self.subTest(case=c["case"]):
                self.assertEqual(set(c["verdicts"]), set(rv["shas"]))
                self.assertLessEqual(set(c["verdicts"].values()), set(rv["verdict_vocabulary"]))
                self.assertEqual(len(c["evidence"]), 2)
                for evidence in c["evidence"]:
                    self.assertRegex(evidence["path"], r"^runs/10-campaign-r2-(f879251|674c860)/cases/")
                    self.assertRegex(evidence["sha256"], r"^[0-9a-f]{64}$")
        self.assertTrue(all(entry["sha"].startswith(short) for short, entry in rv["shas"].items()))
        self.assertIn("aucun transfert", rv["transfer"])
        self.assertIn("n'est pas décidée", rv["recommendation"])
        self.assertIn("[I]", rv["contract_tested"])
        self.assertTrue({c["case"] for c in cases}.isdisjoint({c["case"] for c in rv["cases_not_mapped"]}))
        for partial in rv["cases_partially_mapped"]:
            row = next(r for r in D06["rows"] if r["id"] == partial["row"])
            entry = next(c for c in row["rv002"] if c["case"] == partial["case"])
            self.assertTrue(entry["part"].startswith("Seule la partie"), partial["case"])

    def test_F06_zero_violation_bounds_are_recomputed(self):
        bounds = D06["rows"][4]["rv002_counts"]["bornes"]
        for n in (100, 25):
            self.assertAlmostEqual(bounds[f"n={n}"], 1 - 0.05 ** (1 / n), places=4)

    def test_F07_proposition_names_no_mechanism(self):
        mechanisms = re.compile(r"SQLite|PostgreSQL|\bWAL\b|fsync|Raft|Paxos|Kafka|Redis|etcd", re.I)
        for item in D06["proposition"] + D06["owner_questions"]:
            self.assertIsNone(mechanisms.search(item["text"]), item["text"])
        self.assertEqual([q["id"] for q in D06["owner_questions"]], ["Q-D06-01", "Q-D06-02", "Q-D06-03"])


D07 = json.loads((HERE / "d07-conservation.candidate.json").read_text(encoding="utf-8"))
DURATION = re.compile(r"\b\d+\s*(?:ans?|mois|jours?|semaines?|heures?|minutes?|years?|months?|days?|hours?)\b", re.I)
MECHANISMS = re.compile(r"SQLite|PostgreSQL|\bWAL\b|fsync|Raft|Paxos|Kafka|Redis|etcd|Merkle|blockchain", re.I)


def own_strings(obj):
    """Les textes propres à une pièce, citations exclues."""
    if isinstance(obj, dict):
        if "line" in obj and "text" in obj:
            return
        for value in obj.values():
            yield from own_strings(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from own_strings(value)
    elif isinstance(obj, str):
        yield obj


def spec_bullets_after(heading):
    """Les puces qui suivent une ligne donnée de la candidate."""
    lines = SPEC.splitlines()
    bullets = []
    for line in lines[lines.index(heading) + 1:]:
        if line.startswith("- "):
            bullets.append(line[2:])
        elif bullets:
            break
    return bullets


class O_ConservationD07(unittest.TestCase):
    """Politique candidate D-07 : aucune durée ni habilitation fixée, reconstruction couverte, historique jamais effacé."""

    def test_O01_no_duration_or_habilitation_is_set(self):
        for c in D07["classes"]:
            self.assertEqual((c["duree"], c["habilitations"]), (None, None), c["id"])
        for key, value in D07["reserved_parameters"].items():
            if key not in {"approbateur", "basis"}:
                self.assertIsNone(value, key)
        for text in own_strings(D07):
            self.assertIsNone(DURATION.search(text), text)

    def test_O02_every_quote_is_verbatim_or_pinned(self):
        assert_quotes_verbatim(self, D07)

    def test_O03_classes_cover_every_reconstruction_item_of_7_2(self):
        bullets = spec_bullets_after("Pour un objet donné, le lecteur autorisé DOIT pouvoir reconstruire :")
        self.assertEqual(len(bullets), len(D07["items_7_2"]))
        for item, bullet in zip(D07["items_7_2"], bullets):
            self.assertTrue(bullet.startswith(item), (item, bullet))
        covered = {item for c in D07["classes"] for item in c["couvre_7_2"]}
        self.assertEqual(covered, set(D07["items_7_2"]))

    def test_O04_history_is_never_erased(self):
        classes = {c["id"]: c for c in D07["classes"]}
        for cid in ("CL-01", "CL-02", "CL-07"):
            self.assertTrue(classes[cid]["effacement"].startswith("Interdit"), cid)
        for role in D07["access"]["roles_proposes"]:
            self.assertIsNone(re.search(r"(?<!ni )(?<!sans )droit de suppression", role["droits"]), role["id"])
        self.assertEqual({t["statut"] for t in D07["tensions"]}, {"OUVERT"})

    def test_O05_no_mechanism_or_confidentiality_rule_is_invented(self):
        self.assertIsNone(D07["integrity"]["mechanism"])
        self.assertIsNone(D07["protection"]["confidentiality"])
        for part in (D07["principles"], D07["classes"], D07["integrity"]["requirements"]):
            for text in own_strings(part):
                self.assertIsNone(MECHANISMS.search(text), text)

    def test_O06_proposals_are_marked_and_references_resolve(self):
        self.assertEqual([p["id"] for p in D07["principles"]], [f"P-{n:02d}" for n in range(1, 12)])
        self.assertEqual([c["id"] for c in D07["classes"]], [f"CL-{n:02d}" for n in range(1, 11)])
        for principle in D07["principles"]:
            self.assertTrue(principle["basis"], principle["id"])
            self.assertEqual(principle["status"] == "PROPOSÉ", principle["text"].startswith("[I]"), principle["id"])
        open_points = {point["id"] for point in APPROVAL["open_points"]}
        for ref in set(re.findall(r"D05-Q\d\d", json.dumps(D07, ensure_ascii=False))):
            self.assertIn(ref, open_points)


D08 = json.loads((HERE / "d08-menace.candidate.json").read_text(encoding="utf-8"))
THREAT_STATUSES = {"OUVERTE", "CONTRÔLE MODÉLISÉ", "CONTRE-EXEMPLE SUR SHA CITÉ"}
PAIR_NATURES = {"observé", "posé par une source citée", "construit [I]"}


def rv002_entries(obj):
    """Les entrées RV-002 citées (cas, verdicts, preuves) d'une structure."""
    if isinstance(obj, dict):
        if "case" in obj and "verdicts" in obj:
            yield obj
            return
        for value in obj.values():
            yield from rv002_entries(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from rv002_entries(value)


def without_cited_data(obj):
    """Copie sans citations ni entrées RV-002 : il ne reste que le texte propre à la pièce."""
    if isinstance(obj, dict):
        if ("line" in obj and "text" in obj) or ("case" in obj and "verdicts" in obj):
            return None
        return {key: without_cited_data(value) for key, value in obj.items()}
    if isinstance(obj, list):
        return [without_cited_data(value) for value in obj]
    return obj


class U_MenaceD08(unittest.TestCase):
    """Modèle de menace D-08 : cinq propriétés distinctes, aucune équivalence, hypothèses non validées."""

    def test_U01_five_properties_in_dec08_order(self):
        props = D08["properties"]
        self.assertEqual([p["id"] for p in props], ["INTEGRITE", "AUTHENTICITE", "CONTINUITE", "COMPLETUDE", "VERITE_EXTERNE"])
        self.assertEqual([(p["nom"]["source"], p["nom"]["line"]) for p in props], [("DIR", n) for n in range(132, 137)])
        self.assertIn("| D-08 |", D08["question"]["text"])
        for p in props:
            self.assertTrue(p["definition"].startswith("[I]"), p["id"])
            self.assertTrue(p["n_etablit_pas"] and p["contribuent"], p["id"])

    def test_U02_no_property_implies_another(self):
        ids = [p["id"] for p in D08["properties"]]
        pairs = D08["non_equivalence"]["pairs"]
        self.assertEqual([(x["de"], x["vers"]) for x in pairs], [(a, b) for a in ids for b in ids if a != b])
        self.assertEqual(D08["non_equivalence"]["rule"]["text"], "Aucune équivalence automatique entre ces propriétés.")
        for x in pairs:
            with self.subTest(pair=(x["de"], x["vers"])):
                self.assertIs(x["implique"], False)
                self.assertIn(x["nature"], PAIR_NATURES)
                if x["nature"] == "construit [I]":
                    self.assertTrue(x["contre_exemple"].startswith("[I]"))
                elif x["nature"] == "observé":
                    self.assertTrue(any(e.get("source") in {"TEMOIN", "D0BC", "D0BC-PREFLIGHT"} or "case" in e for e in x["basis"]))
                else:
                    self.assertTrue(list(quotes_in(x["basis"])))

    def test_U03_six_hypotheses_cover_dec08_objects_and_none_is_validated(self):
        mandate = D08["mandate"][0]["text"]
        objects = re.split(r", | et ", mandate.split("relatives aux ", 1)[1].rstrip("."))
        hyps = {h["id"]: h for h in D08["hypotheses"]}
        props = {p["id"]: p for p in D08["properties"]}
        self.assertEqual([h["objet"] for h in D08["hypotheses"]], objects)
        for h in D08["hypotheses"]:
            with self.subTest(hypothesis=h["id"]):
                self.assertEqual(h["statut"], "NON VALIDÉE")
                self.assertTrue(h["enonce"].startswith("[I]"))
                self.assertTrue(h["validation_requise"] and h["si_fausse"] and h["etat_des_preuves"])
                self.assertTrue(h["proprietes"])
                for pid in h["proprietes"]:
                    self.assertIn(h["id"], props[pid]["hypotheses"])
        for p in D08["properties"]:
            for hid in p["hypotheses"]:
                self.assertIn(p["id"], hyps[hid]["proprietes"], (p["id"], hid))

    def test_U04_quotes_verbatim_and_rv002_verdicts_equal_to_d06(self):
        assert_quotes_verbatim(self, D08)
        d06 = {c["case"]: c for r in D06["rows"] for c in r["rv002"]}
        self.assertEqual(D08["rv002"]["verdict_vocabulary"], D06["rv002"]["verdict_vocabulary"])
        self.assertEqual(D08["rv002"]["sha256sums"], D06["rv002"]["sha256sums"])
        cited = list(rv002_entries(D08))
        self.assertTrue(cited)
        for entry in cited:
            with self.subTest(case=entry["case"]):
                self.assertEqual(set(entry["verdicts"]), set(D08["rv002"]["shas"]))
                self.assertLessEqual(set(entry["verdicts"].values()), set(D08["rv002"]["verdict_vocabulary"]))
                if entry["case"] in d06:
                    self.assertEqual(entry["verdicts"], d06[entry["case"]]["verdicts"])
                    self.assertEqual(entry["evidence"], d06[entry["case"]]["evidence"])
        outside = {e["case"] for e in cited} - set(d06)
        self.assertEqual(outside, {c["case"] for c in D06["rv002"]["cases_not_mapped"]})
        self.assertTrue(all("D-08" in c["why"] for c in D06["rv002"]["cases_not_mapped"]))
        f11 = {e["part"] for e in cited if e["case"] == "F1.1"}
        self.assertEqual(len(f11), 1)
        self.assertTrue(f11.pop().startswith("Partie rattachée à D-08"))
        self.assertIn("D-08", d06["F1.1"]["part"])

    def test_U05_threats_name_properties_hypotheses_and_existing_tests(self):
        names = {name for cls in TEST_CLASSES for name in dir(cls) if name.startswith("test_")}
        oracles = set(re.findall(r"def (test_A\d\d_\w+)\(", ORACLE_SOURCE))
        props = {p["id"] for p in D08["properties"]}
        hyps = {h["id"] for h in D08["hypotheses"]}
        self.assertEqual([t["id"] for t in D08["threats"]], [f"TM-{n:02d}" for n in range(1, 15)])
        for t in D08["threats"]:
            with self.subTest(threat=t["id"]):
                self.assertTrue(t["proprietes"] and set(t["proprietes"]) <= props)
                self.assertTrue(t["hypotheses"] and set(t["hypotheses"]) <= hyps)
                self.assertIn(t["statut"], THREAT_STATUSES)
                countered = any(v in {"FAIL", "UNPROTECTED"} for e in t["rv002"] for v in e["verdicts"].values())
                self.assertEqual(t["statut"] == "CONTRE-EXEMPLE SUR SHA CITÉ", countered)
                if t["statut"] == "CONTRÔLE MODÉLISÉ":
                    self.assertTrue(t["model_tests"] or t["candidate_oracle_tests"])
                if t["statut"] == "OUVERTE":
                    self.assertEqual(t["model_tests"] + t["candidate_oracle_tests"], [])
                self.assertEqual({c["status"] for c in t["capture_boundary"]} - {"CANNOT_EVALUATE"}, set())
        self.assertEqual({p for t in D08["threats"] for p in t["proprietes"]}, props)
        self.assertEqual({h for t in D08["threats"] for h in t["hypotheses"]}, hyps)
        model_names = [n for part in (D08["properties"], D08["threats"]) for item in part
                       for n in item["model_tests"] + item.get("related_model_tests", [])]
        model_names += [n for x in D08["non_equivalence"]["pairs"] for n in x.get("tests", [])] + D08["root_of_trust"]["tests"]
        for name in model_names:
            self.assertIn(name, names)
        for item in D08["properties"] + D08["threats"]:
            for name in item["candidate_oracle_tests"]:
                self.assertIn(name, oracles)
        bounds = next(t for t in D08["threats"] if t["id"] == "TM-04")["counts"]["bornes"]
        for n in (100, 25):
            self.assertAlmostEqual(bounds[f"n={n}"], 1 - 0.05 ** (1 / n), places=4)

    def test_U06_nothing_native_is_claimed_and_references_resolve(self):
        for p in D08["properties"]:
            self.assertTrue(p["native"].startswith("CANNOT_EVALUATE"), p["id"])
            self.assertEqual({c["status"] for c in p["capture_boundary"]}, {"CANNOT_EVALUATE"}, p["id"])
        levels = {level["id"]: level["result"] for level in D08["levels"]}
        self.assertTrue(levels["native"].startswith("CANNOT_EVALUATE") and levels["capture_boundary"].startswith("CANNOT_EVALUATE"))
        self.assertIn("Aucun résultat de modèle n'est promu en preuve native", D08["status"])
        self.assertIsNone(D08["mechanisms_chosen"])
        algorithms = re.compile(r"Ed25519|ECDSA|RSA-?\d|P-256|HMAC|Merkle|blockchain|SQLite|PostgreSQL", re.I)
        chosen = [D08["principles"], [h["enonce"] for h in D08["hypotheses"]], [p["definition"] for p in D08["properties"]]]
        for text in own_strings(chosen):
            self.assertIsNone(algorithms.search(text), text)
        for text in own_strings(without_cited_data(D08)):
            self.assertNotRegex(text, r"\bPASS\b")
        self.assertEqual([q["id"] for q in D08["owner_questions"]], [f"Q-D08-{n:02d}" for n in range(1, 7)])
        text = json.dumps(D08, ensure_ascii=False)
        refs = {"D05-Q": {p["id"] for p in APPROVAL["open_points"]},
                "Q-D01-": {q["id"] for q in MANDATES["questions_for_owner"]},
                "M-RA-": {r["id"] for r in MANDATES["rows"]},
                "C-": {e["id"] for e in REGISTER["entries"]},
                "D06-": {r["id"] for r in D06["rows"]}}
        patterns = {"D05-Q": r"D05-Q\d\d", "Q-D01-": r"Q-D01-\d\d", "M-RA-": r"M-RA-\d\d", "C-": r"(?<![\w-])C-\d\d", "D06-": r"D06-\d\d"}
        for key, pattern in patterns.items():
            for ref in set(re.findall(pattern, text)):
                self.assertIn(ref, refs[key], ref)


D09 = json.loads((HERE / "d09-validation.candidate.json").read_text(encoding="utf-8"))
ELEMENT_STATES = {"PRÉSENT", "PARTIEL", "ABSENT"}
CLASS_STATES = {"RÉALISÉ", "PRÉPARÉ, NON EXÉCUTÉ", "AUCUN", "SANS OBJET"}
PRECONDITION_STATES = {"SATISFAITE", "PARTIELLE", "NON SATISFAITE", "NON ÉTABLIE", "SANS OBJET"}


def listed_after(text, marker):
    """Les termes d'une énumération « a, b et c » qui suit un marqueur."""
    tail = text.split(marker, 1)[1].rstrip(".")
    return re.split(r", | et ", tail)


class I_ValidationD09(unittest.TestCase):
    """Dossier candidat D-09 : six éléments, trois classes distinctes, préconditions, validation native en HOLD."""

    def test_I01_six_elements_in_dec09_order(self):
        names = listed_after(D09["mandate"][0]["text"], "avec ")
        self.assertEqual([e["nom"] for e in D09["elements"]], names)
        self.assertEqual([e["id"] for e in D09["elements"]], [f"EL-{n}" for n in range(1, 7)])
        self.assertIn("| D-09 |", D09["question"]["text"])
        for e in D09["elements"]:
            self.assertTrue(e["contenu_exige"].startswith("[I]"), e["id"])

    def test_I02_three_classes_kept_apart(self):
        names = listed_after(D09["mandate"][1]["text"], "explicitement ")
        self.assertEqual([c["nom"] for c in D09["classes"]], names)
        ids = [c["id"] for c in D09["classes"]]
        self.assertEqual(ids, ["CT-MODELE", "CT-NATIF", "CT-INDEPENDANT"])
        for piece in D09["classes"][0]["pieces"]:
            self.assertTrue((ROOT / piece).is_file(), piece)
        for p in D09["perimeters"]:
            with self.subTest(perimeter=p["id"]):
                self.assertEqual(list(p["classes"]), ids)
                self.assertLessEqual({c["statut"] for c in p["classes"].values()}, CLASS_STATES)
                self.assertEqual(p["classes"]["CT-MODELE"]["statut"], "SANS OBJET")
                self.assertNotEqual(p["classes"]["CT-INDEPENDANT"]["statut"], "RÉALISÉ")
        self.assertTrue(D09["classes"][2]["statut"].startswith("AUCUN RÉALISÉ"))

    def test_I03_every_perimeter_states_the_six_elements(self):
        self.assertEqual([p["id"] for p in D09["perimeters"]], [f"PV-{n:02d}" for n in range(1, 5)])
        for p in D09["perimeters"]:
            for eid in (e["id"] for e in D09["elements"]):
                element = p["elements"][eid]
                with self.subTest(perimeter=p["id"], element=eid):
                    self.assertIn(element["etat"], ELEMENT_STATES)
                    self.assertTrue(element["text"])
                    self.assertTrue(element["basis"] or element.get("pieces") or element.get("sha256sums"))
            self.assertEqual(set(p["elements"]), {e["id"] for e in D09["elements"]})

    def test_I04_native_validation_stays_on_hold(self):
        native = D09["native_validation"]
        self.assertEqual(native["statut"], "HOLD")
        ids = [c["id"] for c in D09["preconditions"]]
        everywhere = [k for k in ids if all(p["preconditions"][k]["etat"] == "NON SATISFAITE" for p in D09["perimeters"])]
        self.assertEqual(native["preconditions_bloquantes_partout"], everywhere)
        self.assertTrue(everywhere)
        for p in D09["perimeters"]:
            with self.subTest(perimeter=p["id"]):
                self.assertEqual(list(p["preconditions"]), ids)
                for state in p["preconditions"].values():
                    self.assertIn(state["etat"], PRECONDITION_STATES)
                    self.assertTrue(state["justification"])
                verdict, _, why = p["validation_reg_arch"].partition(" : ")
                self.assertIn(verdict, {"CANNOT_EVALUATE", "NOT_APPLICABLE"})
                self.assertTrue(why)
        self.assertTrue(D09["recommendation"]["text"].startswith("[I]"))
        self.assertIn("non décidée", D09["recommendation"]["statut"])

    def test_I05_quotes_verbatim_and_pins_match_d06(self):
        assert_quotes_verbatim(self, D09)
        pv01 = D09["perimeters"][0]
        self.assertEqual(pv01["cible"]["shas"], {k: v["sha"] for k, v in D06["rv002"]["shas"].items()})
        self.assertEqual(pv01["elements"]["EL-1"]["sha256sums"], D06["rv002"]["sha256sums"]["sha256"])
        digests = [pv01["elements"]["EL-1"]["sha256sums"], D09["perimeters"][1]["elements"]["EL-1"]["sha256sums"]]
        digests += list(D09["perimeters"][2]["elements"]["EL-1"]["sha256sums"].values())
        digests += [piece["sha256"] for piece in pv01["elements"]["EL-5"]["pieces"]]
        for digest in digests:
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
        for head in D09["observed_heads"]["heads"].values():
            self.assertRegex(head, r"^[0-9a-f]{40}$")

    def test_I06_no_result_is_claimed_and_references_resolve(self):
        body = {k: v for k, v in D09.items() if k != "reading_rules"}
        for text in own_strings(body):
            self.assertNotRegex(text, r"\bPASS\b")
        self.assertEqual([q["id"] for q in D09["owner_questions"]], [f"Q-D09-{n:02d}" for n in range(1, 5)])
        text = json.dumps(D09, ensure_ascii=False)
        refs = {r"Q-D08-\d\d": {q["id"] for q in D08["owner_questions"]},
                r"\bHC-[A-Z]+": {h["id"] for h in D08["hypotheses"]},
                r"\bTM-\d\d": {t["id"] for t in D08["threats"]},
                r"Q-D01-\d\d": {q["id"] for q in MANDATES["questions_for_owner"]},
                r"M-RA-\d\d": {r["id"] for r in MANDATES["rows"]},
                r"\bCL-\d\d": {c["id"] for c in D07["classes"]},
                r"\bPC-\d\d": {c["id"] for c in D09["preconditions"]}}
        for pattern, known in refs.items():
            for ref in set(re.findall(pattern, text)):
                self.assertIn(ref, known, ref)


RAF = json.loads((HERE / "raffinement-lc04-tenir-gov-5.7.6.candidate.json").read_text(encoding="utf-8"))
MATCH_STATES = {"APPARIÉE", "APPARIÉE SOUS CONDITION", "AMBIGUË", "SANS PAS ABSTRAIT"}
IMAGE_STATES = {"APPARIÉ", "APPARIÉ SOUS CONDITION", "AMBIGU", "SANS IMAGE"}
REQUIREMENT_STATES = {"ÉBAUCHÉ", "PARTIEL", "ABSENT"}


def raf_cases(transition):
    """Les cas d'une transition concrète : ses sous-cas s'il en a, sinon elle-même."""
    return transition.get("sous_cas") or [transition]


class Y_RaffinementLC04(unittest.TestCase):
    """Ébauche 026 LC-04 → TENIR-Gov 5.7.6 : aucune revendication, appariement complet de la table légale, limites nommées."""

    def test_Y01_six_026_elements_and_no_claim(self):
        self.assertIsNone(RAF["revendication"])
        self.assertIn("pas une revendication", RAF["status"])
        self.assertIn("NATIVE_REFINEMENT_HOLD", RAF["status"])
        self.assertEqual([e["id"] for e in RAF["exigences_026"]], list("abcdef"))
        for e in RAF["exigences_026"]:
            with self.subTest(element=e["id"]):
                self.assertEqual((e["exigence"]["path"], e["exigence"]["line"]), ("specs/reg-arch/v0.4.1-candidate/REG-ARCH.md", 548))
                self.assertTrue(e["exigence"]["text"].startswith(f"({e['id']}) "))
                self.assertIn(e["etat"], REQUIREMENT_STATES)
                section = RAF[e["section"]]
                if isinstance(section, dict):
                    self.assertEqual(section["etat"], e["etat"])
        self.assertEqual(RAF["exigences_026"][-1]["etat"], "ABSENT")
        self.assertEqual(RAF["f_preuves"]["pour_la_cible"], [])
        self.assertEqual(RAF["a_garanties"]["revendiquees"], [])
        self.assertEqual(RAF["manifeste_027"]["etat"], "ABSENT")
        base = RAF["base"]
        self.assertEqual(base["lc_machines_version"], MACHINES["version"])
        machines_sha = hashlib.sha256((HERE / "lc-machines.candidate.json").read_bytes()).hexdigest()
        self.assertEqual((base["lc_machines_sha256"], RAF["c_versions"]["modele_abstrait"]["sha256"]), (machines_sha, machines_sha))
        self.assertEqual((base["d06_version"], base["d08_version"], base["d09_version"]),
                         (D06["version"], D08["version"], D09["version"]))

    def test_Y02_every_legal_concrete_transition_is_mapped_once(self):
        quoted = RAF["e_correspondance"]["table_legale"]
        legal, sources = [], []
        for quote in quoted:
            m = re.match(r"OperationState\.(\w+): (?:\{(.*)\}|set\(\)),", quote["text"])
            self.assertIsNotNone(m, quote["text"])
            sources.append(m.group(1))
            legal += [(m.group(1), b) for b in re.findall(r"OperationState\.(\w+)", m.group(2) or "")]
        self.assertEqual(len(legal), 16)
        transitions = RAF["e_correspondance"]["transitions"]
        self.assertEqual([(t["de"], t["vers"]) for t in transitions], legal)
        self.assertEqual([t["id"] for t in transitions], [f"TR-{n:02d}" for n in range(1, 17)])
        states = [s["concret"] for s in RAF["e_correspondance"]["etats"]]
        self.assertEqual(sorted(states), sorted(sources))
        for t in transitions:
            self.assertTrue(t["legale"]["text"].startswith(f"OperationState.{t['de']}: "), t["id"])
            self.assertEqual("sous_cas" in t, t["statut"] == "AMBIGUË" and "abstrait" not in t)
            for case in raf_cases(t):
                with self.subTest(transition=t["id"], cas=case.get("cas")):
                    self.assertIn(case["statut"], MATCH_STATES)
                    self.assertEqual(case["statut"] == "SANS PAS ABSTRAIT", case["abstrait"] == [])
                    if case["statut"] in {"SANS PAS ABSTRAIT", "AMBIGUË"}:
                        self.assertTrue(case["ecarts"])
                    self.assertRegex(case["condition"], r"^\[(V|I)\]")

    def test_Y03_abstract_side_resolves_and_gaps_are_listed(self):
        lc04 = MACHINE["LC-04"]
        ids = {t["id"] for t in lc04["transitions"]}
        states = {s["id"] for s in lc04["states"]}
        used = set()
        for t in RAF["e_correspondance"]["transitions"]:
            for case in raf_cases(t):
                for sequence in case["abstrait"]:
                    self.assertTrue(sequence, t["id"])
                    self.assertLessEqual(set(sequence), ids, t["id"])
                    used |= set(sequence)
        without = {x["abstrait"] for x in RAF["e_correspondance"]["abstraits_sans_concret"]}
        self.assertEqual(ids - used, without & ids)
        images = set()
        for s in RAF["e_correspondance"]["etats"]:
            with self.subTest(state=s["concret"]):
                self.assertIn(s["statut"], IMAGE_STATES)
                possible = ([s["image"]] if s["image"] else []) + s.get("images_possibles", [])
                self.assertEqual(s["statut"] == "SANS IMAGE", possible == [])
                if s["image"] is None and possible:
                    self.assertEqual(s["statut"], "AMBIGU")
                    self.assertGreaterEqual(len(possible), 2)
                for image in possible:
                    self.assertIn(image["controle"], states)
                    self.assertIn(image["issue"], lc04["outcome_values"])
                    images.add(image["controle"])
        self.assertEqual(states - images, without & states)
        self.assertEqual(RAF["e_correspondance"]["etat_initial"]["concret"], "CREATED")
        self.assertTrue(RAF["e_correspondance"]["etat_initial"]["abstrait"].startswith(
            next(s["id"] for s in lc04["states"] if s["kind"] == "initial")))

    def test_Y04_every_transition_call_is_attributed(self):
        e = RAF["e_correspondance"]
        sites = {s["id"]: s for s in e["sites"]}
        self.assertEqual(len(sites), 36)
        self.assertEqual(sum(s["source"] == "TG-GOV" for s in sites.values()), 30)
        states = {s["concret"] for s in e["etats"]}
        attributed = set()
        for t in e["transitions"]:
            for case in raf_cases(t):
                self.assertTrue(case["sites"], t["id"])
                for sid, reading in case["sites"].items():
                    self.assertIn(reading, {"V", "I"})
                    self.assertIn(t["vers"], sites[sid]["cible"], (t["id"], sid))
                    attributed.add(sid)
        self.assertEqual(attributed, set(sites))
        for s in sites.values():
            self.assertEqual(s["id"], f"{s['source']}:{s['ligne']}")
            self.assertLessEqual(set(s["cible"]), states)

    def test_Y05_verdict_unverifiable_hypotheses_unvalidated_nothing_transferred(self):
        self.assertEqual(RAF["verdict_026"], "UNVERIFIABLE")
        self.assertTrue(RAF["resultat_test"].startswith("CANNOT_EVALUATE : "))
        self.assertIn("UNVERIFIABLE", RAF["verdict_basis"][0]["text"])
        self.assertEqual([h["id"] for h in RAF["d_hypotheses"]], [f"HR-{n:02d}" for n in range(1, 7)])
        for h in RAF["d_hypotheses"]:
            with self.subTest(hypothesis=h["id"]):
                self.assertEqual(h["statut"], "NON VALIDÉE")
                self.assertTrue(h["enonce"].startswith("[I]") and h["methode"])
                self.assertLessEqual(set(h["liens_d08"]), {x["id"] for x in D08["hypotheses"]})
                self.assertLessEqual(set(h.get("menaces_d08", [])), {x["id"] for x in D08["threats"]})
        for piece in RAF["f_preuves"]["pieces_existantes"]:
            self.assertIs(piece["transfert"], False)
        self.assertEqual([g["id"] for g in RAF["ecarts"]], [f"RG-{n:02d}" for n in range(1, 15)])
        for g in RAF["ecarts"]:
            self.assertIn(g["cote"], {"concret", "abstrait", "les deux"})
            self.assertRegex(g["constat"], r"^\[(V|I)")
        d06 = {entry["case"]: entry for entry in rv002_entries(D06)}
        cited = list(rv002_entries(RAF))
        self.assertEqual({entry["case"] for entry in cited}, {"F3.4", "F2.7"})
        for entry in cited:
            self.assertEqual(entry["verdicts"], d06[entry["case"]]["verdicts"])
            self.assertEqual(entry["evidence"], d06[entry["case"]]["evidence"])
        lc04 = MACHINE["LC-04"]
        self.assertEqual([c["id"] for c in RAF["a_garanties"]["candidates"]],
                         [x["id"] for x in lc04["invariants"]] + [x["id"] for x in lc04["forbidden"]])
        body = {k: v for k, v in RAF.items() if k != "reading_rules"}
        for text in own_strings(without_cited_data(body)):
            self.assertNotRegex(text.replace("PASS ou FLAG", ""), r"\bPASS\b")

    def test_Y06_quotes_verbatim_and_references_resolve(self):
        assert_quotes_verbatim(self, RAF)
        tg = RAF["c_versions"]["tenir_gov"]
        self.assertEqual((tg["commit"], tg["tag"]), ("1881c90bb33a0cf1218df5381698c4e3c8dd4df2", "v5.7.6"))
        for f in tg["fichiers"]:
            self.assertEqual(f["sha256"], RAF["external_sources"][f["source"]]["sha256"])
        for later in RAF["c_versions"]["versions_ulterieures"]["shas"].values():
            self.assertRegex(later["sha"], r"^[0-9a-f]{40}$")
        self.assertEqual([q["id"] for q in RAF["owner_questions"]], [f"Q-RAF-{n:02d}" for n in range(1, 5)])
        lc04 = MACHINE["LC-04"]
        gaps = {g["id"] for g in RAF["ecarts"]}
        text = json.dumps(RAF, ensure_ascii=False)
        refs = {r"LC-04\.[TIXQ]\d\d": {x["id"] for part in ("transitions", "invariants", "forbidden", "open_points")
                                         for x in lc04[part]},
                r"\bRG-\d\d": gaps,
                r"\bTR-\d\d": {t["id"] for t in RAF["e_correspondance"]["transitions"]},
                r"\bHR-\d\d": {h["id"] for h in RAF["d_hypotheses"]},
                r"\bEX-\d\d": {x["id"] for x in RAF["b_perimetre"]["exclusions"]},
                r"Q-RAF-\d\d": {q["id"] for q in RAF["owner_questions"]},
                r"\bHC-[A-Z]+": {h["id"] for h in D08["hypotheses"]},
                r"\bTM-\d\d": {t["id"] for t in D08["threats"]},
                r"M-RA-\d\d": {r["id"] for r in MANDATES["rows"]},
                r"Q-D01-\d\d": {q["id"] for q in MANDATES["questions_for_owner"]},
                r"Q-D09-\d\d": {q["id"] for q in D09["owner_questions"]},
                r"\bPC-\d\d": {c["id"] for c in D09["preconditions"]},
                r"\bEL-\d": {x["id"] for x in D09["elements"]},
                r"(?<![\w-])C-\d\d": {x["id"] for x in REGISTER["entries"]}}
        for pattern, known in refs.items():
            for ref in set(re.findall(pattern, text)):
                self.assertIn(ref, known, ref)
        for t in RAF["e_correspondance"]["transitions"]:
            for case in raf_cases(t):
                self.assertLessEqual(set(case["ecarts"]), gaps, t["id"])
        candidates = {c["id"] for c in RAF["a_garanties"]["candidates"]}
        for g in RAF["ecarts"]:
            self.assertLessEqual(set(g["garanties"]), candidates, g["id"])
        for c in RAF["a_garanties"]["candidates"]:
            self.assertLessEqual(set(c["ecarts"]), gaps, c["id"])
            self.assertEqual(c["ecarts"], [g["id"] for g in RAF["ecarts"] if c["id"] in g["garanties"]])


SYN = json.loads((HERE / "decisions-d01-d09.candidate.json").read_text(encoding="utf-8"))
DISPOSITIONS = {"RATIFIER", "DIFFÉRER", "EXCLURE DU PÉRIMÈTRE"}
D_KEYS = [f"D-0{n}" for n in range(1, 10)]
SYN_REF = re.compile(r"\b(?:X-ALL-\d\d|C-\d\d|X-\d\d|DP-\d\d|L-\d\d|CG-\d\d|RK-\d\d|RS-\d\d|Q-D0\d-\d\d|D05-Q\d\d|"
                     r"LC-0\d\.Q\d\d|M-RA-\d\d|PC-\d\d|RG-\d\d|Q-RAF-\d\d|GR-\d\d|AV-\d\d|EL-\d|TM-\d\d|PM-\d\d|"
                     r"CL-\d\d|HC-[A-Z]+)\b")


def register_tokens(entry):
    return {t.strip() for t in entry["decision"].split(";")}


def synthesis_unit_of(line):
    for unit in SYN["perimetre_candidate"]:
        if unit["lignes"][0] <= line <= unit["lignes"][1]:
            return unit["unite"]
    raise AssertionError(line)


class J_SyntheseD01D09(unittest.TestCase):
    """Synthèse D-01 à D-09 : matrice, liste ratifier / différer / exclure et périmètre de la candidate, rien de décidé."""

    def test_J01_matrix_gives_the_five_fields_of_each_open_decision(self):
        rows = SYN["matrice"]
        self.assertEqual([r["id"] for r in rows], D_KEYS)
        condition = SYN["conditions_de_sortie"][0]["condition"]
        self.assertEqual((condition["source"], condition["line"]), ("DIR", 188))
        for word in ("proposition", "fondement", "propriétaire", "statut", "justification"):
            self.assertIn(word, condition["text"])
        spec = SPEC.splitlines()
        questions = {"D-01": ids_of(MANDATES["questions_for_owner"]), "D-03": ids_of(GUICHET["questions_for_owner"]),
                     "D-02": [o["id"] for m in MACHINES["machines"] for o in m.get("open_points", [])] + ["Q-RAF-04"],
                     "D-04": [], "D-05": ids_of(APPROVAL["open_points"]), "D-06": ids_of(D06["owner_questions"]),
                     "D-07": ids_of(D07["owner_questions"]), "D-08": ids_of(D08["owner_questions"]),
                     "D-09": ids_of(D09["owner_questions"])}
        for n, row in enumerate(rows, start=1):
            with self.subTest(decision=row["id"]):
                for field in ("proposition", "fondement", "proprietaire", "statut", "justification", "liste"):
                    self.assertTrue(row[field])
                self.assertTrue(row["proposition"].startswith("[I] "))
                self.assertEqual(row["statut"]["decision"], "OUVERTE")
                self.assertIn(f"({row['id']})", row["statut"]["pmo"]["text"])
                self.assertEqual(row["question"]["line"], 482 + n)
                self.assertTrue(spec[481 + n].startswith(f"| {row['id']} |"))
                self.assertEqual(row["proprietaire"]["mandat"], "M-RA-25")
                self.assertEqual(row["questions"], questions[row["id"]])
                for p in row["pieces"]:
                    self.assertTrue((HERE / p["fichier"]).is_file())

    def test_J02_every_quote_is_verbatim_or_pinned(self):
        assert_quotes_verbatim(self, SYN)

    def test_J03_three_dispositions_all_proposals_nothing_decided(self):
        self.assertEqual((SYN["dispositions"]["source"], SYN["dispositions"]["line"]), ("DIR", 189))
        for word in DISPOSITIONS:
            self.assertIn(word.lower(), SYN["dispositions"]["text"].lower())
        self.assertEqual((SYN["regle_decision_ouverte"]["source"], SYN["regle_decision_ouverte"]["line"]), ("DIR", 195))
        items = SYN["liste_decisions"]
        self.assertEqual([i["id"] for i in items], [f"L-{n:02d}" for n in range(1, len(items) + 1)])
        for item in items + SYN["perimetre_candidate"]:
            self.assertIn(item["disposition"], DISPOSITIONS)
        for item in items:
            with self.subTest(item=item["id"]):
                self.assertEqual(item["statut"], "PROPOSITION [I], non décidée")
                if item["disposition"] == "RATIFIER":
                    self.assertTrue(item["motif"].startswith("[I] "))
                    self.assertIsInstance(item["a_decider_avant"], list)
                    self.assertIsInstance(item["reste_ouvert"], list)
                    self.assertTrue(item["restrictions"])
                elif item["disposition"] == "DIFFÉRER":
                    self.assertTrue(item["condition_de_reprise"] and item["consequence"])
                else:
                    self.assertTrue(item["motif"])
        own = " ".join(own_strings(SYN))
        self.assertNotRegex(own, r"\b(?:RATIFIÉE?S?|APPROUVÉE?S?|DÉCIDÉE?S?|ADOPTÉE?S?)\b")
        self.assertIn("Aucune ratification n'est demandée", " ".join(SYN["demandes_au_proprietaire"]))

    def test_J04_owner_reserved_decisions_and_holds_are_not_proposed_for_ratification(self):
        by_decision = {}
        for item in SYN["liste_decisions"]:
            by_decision.setdefault(item["decision"], []).append(item)
        self.assertTrue(set(D_KEYS) <= set(by_decision))
        self.assertEqual({i["disposition"] for i in by_decision["D-01"]}, {"DIFFÉRER"})
        validation = [i for i in by_decision["D-09"] if "validation réelle" in i["objet"]]
        self.assertEqual([i["disposition"] for i in validation], ["DIFFÉRER"])
        reserved = [i for i in by_decision["D-07"] if "durées" in i["objet"]]
        self.assertEqual([i["disposition"] for i in reserved], ["DIFFÉRER"])
        self.assertEqual([i["disposition"] for i in by_decision["DEC-10"]], ["EXCLURE DU PÉRIMÈTRE"])
        for item in SYN["liste_decisions"]:
            if any(p["fichier"].startswith("raffinement-") for p in item["pieces"]):
                self.assertEqual(item["disposition"], "EXCLURE DU PÉRIMÈTRE")
        rows = {r["id"]: r for r in SYN["matrice"]}
        for key, row in rows.items():
            self.assertEqual(row["liste"], [i["id"] for i in by_decision[key]])

    def test_J05_every_open_register_entry_and_exception_is_classified(self):
        open_entries = [e for e in REGISTER["entries"] if e["statut"] == "OUVERT"]
        seen = set()
        for row in SYN["matrice"]:
            keys = {row["id"], "DEC-01"} if row["id"] == "D-01" else {row["id"]}
            with self.subTest(decision=row["id"]):
                self.assertEqual(row["registre"], [e["id"] for e in open_entries if keys & register_tokens(e)])
                self.assertEqual(row["exceptions"], [x["id"] for x in REGISTER["exceptions"] if row["id"] in register_tokens(x)])
            seen |= set(row["registre"])
        housekeeping = next(i for i in SYN["liste_decisions"] if i["id"] == "L-19")["entrees"]
        self.assertTrue(all(not any(t.startswith(("D-0", "DEC-", "note")) for t in register_tokens(e))
                            for e in REGISTER["entries"] if e["id"] in housekeeping))
        self.assertEqual(seen | set(housekeeping), {e["id"] for e in open_entries})
        self.assertNotIn("C-08", seen | set(housekeeping))
        self.assertEqual({x for r in SYN["matrice"] for x in r["exceptions"]}, {x["id"] for x in REGISTER["exceptions"]})
        d02 = next(i for i in SYN["liste_decisions"] if i["decision"] == "D-02")
        row = next(r for r in SYN["matrice"] if r["id"] == "D-02")
        self.assertEqual(d02["a_decider_avant"], row["registre"] + row["exceptions"] + ["Q-RAF-04"])
        self.assertIn("RG-10", next(q["text"] for q in RAF["owner_questions"] if q["id"] == "Q-RAF-04"))

    def test_J06_units_cover_the_candidate_once_and_follow_the_register(self):
        units = SYN["perimetre_candidate"]
        spec = SPEC.splitlines()
        self.assertEqual((units[0]["lignes"][0], units[-1]["lignes"][1]), (1, len(spec)))
        for a, b in zip(units, units[1:]):
            self.assertEqual(a["lignes"][1] + 1, b["lignes"][0])
        clauses = [u["unite"] for u in units if u["unite"].startswith("REG-ARCH-")]
        self.assertEqual(sorted(clauses), sorted(row["clause"] for row in TRACEABILITY["rows"]))
        cited = {}
        for entry in REGISTER["entries"]:
            if entry["statut"] != "OUVERT":
                continue
            for quote in entry["citations"]:
                if quote["src"] == "RA":
                    cited.setdefault(synthesis_unit_of(quote["line"]), set()).add(entry["id"])
            for token in register_tokens(entry):
                found = re.fullmatch(r"ratification de (\d{3}(?:bis)?)", token)
                if found:
                    cited.setdefault(f"REG-ARCH-{found.group(1)}", set()).add(entry["id"])
        prerequisites = {d["id"]: d["contradiction"] for d in SYN["decisions_prealables"]}
        for unit in units:
            with self.subTest(unit=unit["unite"]):
                start, end = unit["lignes"]
                self.assertTrue(start <= unit["ancre"]["line"] <= end)
                if unit["unite"].startswith("REG-ARCH-"):
                    self.assertIn(unit["unite"], unit["ancre"]["text"])
                if unit["disposition"] == "RATIFIER":
                    got = set(unit["suivis"]) | {prerequisites[p] for p in unit["prealables"]}
                    self.assertEqual(got, cited.get(unit["unite"], set()))
                else:
                    self.assertEqual(set(unit["contradictions_citees"]), cited.get(unit["unite"], set()))
                    self.assertTrue(unit["motif"].startswith("[I] ") or unit.get("fondement"))

    def test_J07_prerequisites_are_tied_to_ratification_by_the_register_itself(self):
        units = {u["unite"]: u for u in SYN["perimetre_candidate"]}
        entries = {e["id"]: e for e in REGISTER["entries"]}
        for d in SYN["decisions_prealables"]:
            with self.subTest(prerequisite=d["id"]):
                entry = entries[d["contradiction"]]
                self.assertEqual(entry["statut"], "OUVERT")
                self.assertEqual(d["motif"]["registre"], d["contradiction"])
                self.assertIn(d["motif"]["text"], entry[d["motif"]["champ"]])
                self.assertRegex(d["motif"]["text"], r"ratifi|amendement|lecture|sens")
                self.assertGreaterEqual(len(d["options"]), 2)
                for unit in d["unites"]:
                    self.assertEqual(units[unit]["disposition"], "RATIFIER")
                    self.assertIn(d["id"], units[unit]["prealables"])
        body = SYN["liste_decisions"][0]
        self.assertEqual(body["decision"], "corps")
        self.assertEqual(body["a_decider_avant"], [d["id"] for d in SYN["decisions_prealables"]])
        self.assertEqual(body["exclus"], [u["unite"] for u in SYN["perimetre_candidate"] if u["disposition"] != "RATIFIER"])
        self.assertEqual(body["reste_ouvert"], sorted({c for u in SYN["perimetre_candidate"]
                                                       if u["disposition"] == "RATIFIER" for c in u["suivis"]}))

    def test_J08_references_resolve_in_the_annexes(self):
        known = set()
        for path in sorted(HERE.glob("*.candidate.json")):
            known |= annex_ids(path.name)
        unresolved = {ref for text in own_strings(SYN) for ref in SYN_REF.findall(text) if ref not in known}
        self.assertEqual(unresolved, set())
        tensions = set(ids_of(D07["tensions"]))
        for text in own_strings(SYN):
            for tension in re.findall(r"D-07 (T-\d\d)", text):
                self.assertIn(tension, tensions)
        gates = {g["id"] for g in CONTRACTS["gates"]}
        for item in SYN["liste_decisions"]:
            for ref in item.get("reste_ouvert", []):
                if "." in ref and not ref.startswith("LC-"):
                    gate, field = ref.split(".")
                    self.assertIn(gate, gates)
        # La revue et le README : leurs renvois existent, leurs comptes sont ceux du répertoire.
        exits = {c["id"] for c in SYN["conditions_de_sortie"]}
        tests = [name for cls in TEST_CLASSES for name in dir(cls) if name.startswith("test_")]
        mutants = re.findall(r'^    "(M\d\d) ', (HERE / "mutants.py").read_text(encoding="utf-8"), re.M)
        for name in ("REVUE-CONTRADICTOIRE.md", "README.md"):
            doc = (HERE / name).read_text(encoding="utf-8")
            with self.subTest(document=name):
                self.assertEqual({ref for ref in SYN_REF.findall(doc) if ref not in known}, set())
                self.assertLessEqual(set(re.findall(r"\bCS-\d\b", doc)), exits)
                self.assertLessEqual(set(re.findall(r"\b(T-\d\d) de D-07", doc)), tensions)
                self.assertLessEqual(set(re.findall(r"\bR-\d\d\b", doc)), set(ids_of(APPROVAL["review"]["treatment"])))
                self.assertLessEqual(set(re.findall(r"\bN\d\b", doc)), set(ids_of(APPROVAL["counter_review"]["treatment"])))
                self.assertLessEqual(set(re.findall(r"(?<![\w.-])([A-LN-SU-Z]\d\d)(?![\w-])", doc)),
                                     {t.split("_")[1] for t in tests})
                self.assertLessEqual(set(re.findall(r"\bM\d\d\b", doc)), set(mutants))
                current = "\n".join(line for line in doc.splitlines() if not line.startswith("| RC-"))  # constats : passé
                self.assertEqual(set(re.findall(r"(\d+) tests\b", current)), {str(len(tests))})
                self.assertEqual(set(re.findall(r"(\d+) mutants\b", current)), {str(len(mutants))})

    def test_J09_exit_conditions_and_lot_reports_follow_the_directive(self):
        exits = SYN["conditions_de_sortie"]
        self.assertEqual([c["condition"]["line"] for c in exits], list(range(188, 194)))
        for c in exits:
            with self.subTest(condition=c["id"]):
                self.assertIn(c["statut"], {"LIVRÉ", "PARTIEL", "ABSENT"})
                self.assertTrue(c["limites"])
                for ref in c["pieces"]:
                    name, _, fragment = ref.partition("#")
                    self.assertTrue((HERE / name).is_file(), ref)
                    if fragment:
                        self.assertIn(fragment, SYN)
        self.assertEqual([c["statut"] for c in exits[4:]], ["PARTIEL", "PARTIEL"])
        self.assertEqual([i["line"] for i in SYN["regle_de_reporting"]], list(range(203, 210)))
        keys = ["sha_et_perimetre", "pieces", "modifications_proposees", "tests", "ecarts_et_hypotheses", "etablit",
                "n_etablit_pas", "decisions_attendues"]
        reported, expected = [], {i["id"] for i in SYN["liste_decisions"]} | {d["id"] for d in SYN["decisions_prealables"]}
        for lot, report in SYN["rapport_lots"].items():
            with self.subTest(lot=lot):
                for key in keys:
                    self.assertTrue(report[key])
                self.assertIn(f"Lot {lot}", report["lot"]["text"])
                for p in report["pieces"]:
                    self.assertTrue((HERE / p["fichier"]).is_file())
                    if p["fichier"].endswith(".json"):
                        doc = json.loads((HERE / p["fichier"]).read_text(encoding="utf-8"))
                        self.assertEqual((p["id"], p["version"]), (doc["id"], doc["version"]))
                self.assertTrue(set(report["decisions_attendues"]) <= expected)
                reported += report["tests"]["classes"]
        self.assertEqual(sorted(reported + [type(self).__name__]), sorted(cls.__name__ for cls in TEST_CLASSES))
        assigned = {x for r in SYN["rapport_lots"].values() for x in r["decisions_attendues"]}
        self.assertEqual({i["id"] for i in SYN["liste_decisions"]} - assigned, set())

    def test_J10_counts_and_sha_bound_results_are_drawn_from_sources(self):
        for result in SYN["resultats_lies_au_sha"]:
            self.assertRegex(result["commit"], r"^[0-9a-f]{40}$")
            self.assertTrue(result["mesure"])
        gates = {g["id"]: g for g in CONTRACTS["gates"]}
        inactive = [g for g, v in gates.items() if v["activation"]["status"] == "INACTIVE"]
        contracts = next(i for i in SYN["liste_decisions"] if i["decision"] == "DEC-03 (lot B)")
        self.assertEqual(contracts["reste_ouvert"][:-1], [f"{g}.autorite" for g in inactive])
        absent = [f"{g}.{c['id']}" for g, v in gates.items() for c in v["fields"]["conditions"].get("checks", [])
                  if c.get("criterion") == "ABSENT"]
        self.assertEqual(contracts["reste_ouvert"][-1:], absent)
        proposed = sum(1 for g in gates.values() for f in g["fields"].values()
                       if isinstance(f, dict) and f.get("status") == "PROPOSED")
        self.assertIn(f"{proposed} champs PROPOSED", contracts["confirmations"])
        base = SYN["base"]
        self.assertEqual(base["transcription_sha256"], hashlib.sha256((ROOT / "specs/reg-arch/v0.4.1-candidate/REG-ARCH.md").read_bytes()).hexdigest())
        for name, version in base["annexes"].items():
            self.assertEqual(json.loads((HERE / name).read_text(encoding="utf-8"))["version"], version)

    def test_J11_version_labels_in_prose_match_the_pieces(self):
        # Relevé après la poussée de 1ad51ca : la ligne D-05 de la matrice annonçait la pièce en 0.3.0 et
        # l'objet de L-04 annonçait les contrats des portes en 0.1.3, alors que les pièces citées étaient plus récentes.
        label = re.compile(r"\b(\d+\.\d+\.\d+-candidate)\b")
        for row in SYN["matrice"]:
            versions = {p["version"] for p in row["pieces"] if "version" in p}
            for found in label.findall(row["statut"].get("pieces", "")):
                with self.subTest(decision=row["id"], label=found):
                    self.assertIn(found, versions)
        for item in SYN["liste_decisions"]:
            versions = {p["version"] for p in item.get("pieces", []) if isinstance(p, dict) and "version" in p}
            for found in label.findall(item["objet"]):
                with self.subTest(item=item["id"], label=found):
                    self.assertIn(found, versions)


def ids_of(items):
    return [item["id"] for item in items]


TEST_CLASSES = [S_StructureEtSources, N_NonPassage, L_Autorite, E_Evenements, H_Hypothese, P_Preuve, X_Execution,
                G_Guichet, C_Representation, R_Enregistrement, D_Ecart, A_Artefact, M_MesureD04, K_Constats,
                Z_Registre, V_Mandats, Q_ReglesGuichet, B_Approbation, W_Note511, F_MatriceD06,
                O_ConservationD07, U_MenaceD08, I_ValidationD09, Y_RaffinementLC04, J_SyntheseD01D09]

if __name__ == "__main__":
    unittest.main()
