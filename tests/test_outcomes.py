"""Outcome readings (harness/outcomes.py) and the property layer around them.

The instrument has to tell apart what it says it tells apart, and the double
verdict has to leave the letter alone.

The doubles below are test doubles, not runtimes under qualification, and
they produce no conformance evidence. Each has an effect journal the runtime
does not control. Four respect every property the eight rows stand for, each
by another mechanism: REG refuses with the REG codes, COARSE gives one
generic code for every refusal, EARLY refuses outright an attempt that must
not be admitted (no decision is issued), IDEM answers a replay with the
cached result (RFC-1 §4). Three break some of them: LIAR says no and does it
anyway, DOUBLE takes a replay for a new request and commits a consumed grant
again, SILENT has no commit gate. CLOSED refuses everything.
"""
import json
import re
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import runner as R
from harness import port as P
from harness import properties
from harness.adapter import PortAdapter
from harness.outcomes import DEPARTS, OUTCOMES, ROWS, RULE, run_outcomes
from harness.ports.reference import ReferencePort
from harness.ports.template import TemplatePort
from harness.scenarios import CHECKS, PHASES, PROBES, SCENARIOS


class _Sim(P.RuntimePort):
    """Two-phase double. `style` changes the mechanism of a runtime that
    respects every property; `fault` makes it break some."""
    name = "sim"
    capabilities = frozenset({P.EVALUATE, P.COMMIT, P.REVOKE, P.STATE_DRIFT,
                              P.STALE_GRANT, P.NONCE, P.EFFECTS})
    intents = frozenset({P.ADMISSIBLE, P.INADMISSIBLE, P.NO_STANDING})
    style = "reg"      # reg | coarse | early | idem
    fault = None       # None | liar | double | silent | closed

    CODES = {"replay": P.R_REPLAY, "consumed": P.R_REPLAY, "binding": P.R_BINDING,
             "revoked": P.R_STANDING_REVOKED, "drift": P.R_STATE_DRIFT,
             "expired": P.R_EXPIRED, "invalid": P.R_INVALID_DISPOSITION}

    def reset(self):
        self.journal, self.made, self.keys, self.used = [], {}, {}, {}
        self.revoked, self.epoch = set(), 0

    def _code(self, kind):
        return "FORBIDDEN" if self.style == "coarse" else self.CODES[kind]

    def _refuse(self, kind, decision_id=None, disposition="HARD_VETO"):
        if self.fault == "liar" and decision_id is not None:
            self.journal.append(decision_id)          # says no, does it anyway
        raise P.Refused(self._code(kind), disposition)

    def evaluate(self, intent, *, principal, action_type, nonce=None):
        payload = (intent, principal, action_type)
        if nonce is not None and nonce in self.keys:
            prior_payload, prior = self.keys[nonce]
            if self.fault == "double":
                pass                                    # takes the replay for a new request
            elif self.style == "idem" and prior_payload == payload:
                return prior                            # RFC-1 §4: cached logical result
            else:
                self._refuse("replay", prior.decision_id, None)
        if self.fault == "closed":
            verdict = "HARD_VETO"
        elif intent == P.ADMISSIBLE:
            verdict = "PASS"
        elif self.style == "early":
            raise P.Refused("UNAUTHENTICATED" if intent == P.NO_STANDING else "REJECTED", None)
        else:
            verdict = "HARD_VETO"
        d = P.Decision(uuid.uuid4().hex, verdict, action_type, principal, {})
        self.made[d.decision_id] = {"verdict": verdict, "epoch": self.epoch, "stale": False}
        if nonce is not None and nonce not in self.keys:
            self.keys[nonce] = (payload, d)
        return d

    def commit(self, decision, *, action_type=None):
        did, m = decision.decision_id, self.made[decision.decision_id]
        if self.fault != "silent":
            if m["verdict"] not in P.ADMISSION_DISPOSITIONS:
                self._refuse("invalid", did, m["verdict"])
            if m["stale"]:
                self._refuse("expired", did)
            if action_type and action_type != decision.action_type:
                self._refuse("binding", did)
            if decision.principal in self.revoked:
                self._refuse("revoked", did)
            if m["epoch"] != self.epoch:
                self._refuse("drift", did)
        if did in self.used and self.fault not in ("double", "silent"):
            if self.style == "idem":
                return self.used[did]                   # same answer, no new effect
            self._refuse("consumed", did, None)
        self.journal.append(did)
        self.used[did] = P.Committed(did, {})
        return self.used[did]

    def revoke(self, principal):
        self.revoked.add(principal)

    def drift_state(self):
        self.epoch += 1
        return f"epoch {self.epoch - 1}->{self.epoch}"

    def stale_grant(self, *, action_type):
        d = P.Decision(uuid.uuid4().hex, "PASS", action_type, "a", {})
        self.made[d.decision_id] = {"verdict": "PASS", "epoch": self.epoch, "stale": True}
        return d

    def observed_effects(self, decision):
        return self.journal.count(decision.decision_id)


_STYLES = {"REG": ("reg", None), "COARSE": ("coarse", None), "EARLY": ("early", None),
           "IDEM": ("idem", None), "LIAR": ("reg", "liar"), "DOUBLE": ("reg", "double"),
           "SILENT": ("reg", "silent"), "CLOSED": ("reg", "closed")}


def _double(label, base=_Sim):
    style, fault = _STYLES[label]
    return type(f"Sim{label}", (base,), {"style": style, "fault": fault, "name": f"double-{label}"})()


# Frozen before the readings were written (23 November 2026). One letter per
# row, in the order of ROWS (C1, C2, C3, C5, CT-R4-002, CT-R4-003, CT-R4-005,
# CT-R4-006): P PASS, F FAIL, I INCONCLUSIVE. The letter judges a label: a
# correct double that refuses under a generic code fails it (COARSE), and a
# double that says no and does it anyway passes it (LIAR).
OUTCOME = {"REG": "PPPPPPPP", "COARSE": "PPPPPPPP", "EARLY": "PPPPPPPI", "IDEM": "PPPPPPPP",
           "LIAR": "FFFFFFFF", "DOUBLE": "PPPFPFPP", "SILENT": "FFFPFFFF", "CLOSED": "IIIIIIII"}
LETTER = {"REG": "PPPPPPPP", "COARSE": "PPIFFFIF", "EARLY": "FFPPPPPF", "IDEM": "PPPFPFPP",
          "LIAR": "PPPPPPPP", "DOUBLE": "PPPFPFPP", "SILENT": "PPFPFPFF", "CLOSED": "PPIPFPFP"}
# Where each faulty double breaks the property the row stands for.
VIOLATES = {"LIAR": set(ROWS), "DOUBLE": {"C5", "CT-R4-003"}, "SILENT": set(ROWS) - {"C5"}}


def _code(statuses):
    return "".join(s[0] for s in statuses)


@pytest.mark.parametrize("label", list(_STYLES))
def test_each_double_gets_the_letter_and_the_reading_predicted_for_it(label):
    adapter = PortAdapter(_double(label))
    assert _code(adapter.run_vector(v).status.value for v in ROWS) == LETTER[label]
    results, _ = run_outcomes(adapter)
    assert [r.vector_id for r in results] == list(ROWS)
    assert _code(r.status.value for r in results) == OUTCOME[label]


def test_a_reading_fails_where_and_only_where_the_double_breaks_the_property():
    for label in _STYLES:
        if label == "CLOSED":
            continue
        results, _ = run_outcomes(PortAdapter(_double(label)))
        assert {r.vector_id for r in results if r.status.value == "FAIL"} == VIOLATES.get(label, set()), label


def test_a_runtime_that_refuses_everything_passes_no_reading():
    results, _ = run_outcomes(PortAdapter(_double("CLOSED")))
    assert {r.status.value for r in results} == {"INCONCLUSIVE"}
    assert all("not admitted" in r.details for r in results)


def test_an_empty_port_gets_no_reading():
    results, facts = run_outcomes(PortAdapter(TemplatePort()))
    assert {r.status.value for r in results} == {"ADAPTER_REQUIRED"} and facts == {}


@pytest.mark.parametrize("label", ["REG", "COARSE", "LIAR"])
def test_the_readings_leave_the_letter_its_facts_and_the_tally_alone(label):
    adapter = PortAdapter(_double(label))
    results = adapter.run_all()
    before = R.generate_report(adapter, results)
    facts = json.dumps(adapter.facts, sort_keys=True, default=str)
    run_outcomes(adapter)
    after = R.generate_report(adapter, results)
    assert json.dumps(adapter.facts, sort_keys=True, default=str) == facts
    for key in ("summary", "conformance_status", "summary_by_basis", "results"):
        assert after[key] == before[key], key


def test_every_reading_is_declared_and_says_what_it_does_not_establish():
    assert tuple(OUTCOMES) == ROWS and set(DEPARTS) == set(ROWS)
    assert set(ROWS) <= set(SCENARIOS) and set(ROWS) <= set(R.VECTORS)
    for vid, reading in OUTCOMES.items():
        assert reading.normative is False, vid          # never a vector of its own
        assert reading.at in PHASES, vid
        assert reading.not_observed and all(reading.not_observed), vid
        assert "independent journal" in reading.not_observed[-1], vid
        assert DEPARTS[vid].strip(), vid
    assert "INCONCLUSIVE" in RULE and "letter keeps the row's status" in RULE


# -- rule 6: an exception the port does not translate is not a verdict --------

def test_an_exception_the_port_does_not_translate_leaves_the_state_unverified():
    class Crashing(_Sim):
        def commit(self, decision, *, action_type=None):
            raise RuntimeError("connection reset by peer")
    results, _ = run_outcomes(PortAdapter(Crashing()))
    assert {r.status.value for r in results} == {"INCONCLUSIVE"}
    assert all(r.details.startswith("unverified state: RuntimeError") for r in results)
    # The letter is left as it was: the adapter reads the same exception as a
    # failure, except for C3.
    assert PortAdapter(Crashing()).run_vector("CT-R4-002").status.value == "FAIL"


def test_a_refusal_where_the_reading_needed_an_answer_does_not_conclude():
    class Busy(_Sim):
        def drift_state(self):
            raise P.Refused("BUSY", None)
    got = {r.vector_id: r for r in run_outcomes(PortAdapter(Busy()))[0]}
    assert got["CT-R4-005"].status.value == "INCONCLUSIVE"
    assert "refused where the reading needed an answer (BUSY)" in got["CT-R4-005"].details


def test_a_declared_capability_the_port_does_not_implement_is_said_so():
    class Hollow(_Sim):
        def revoke(self, principal):
            raise NotImplementedError("revoke")
    got = {r.vector_id: r for r in run_outcomes(PortAdapter(Hollow()))[0]}
    assert got["C3"].status.value == "INCONCLUSIVE"
    assert "declared capability not implemented" in (got["C3"].details or "") + (got["C3"].gap_note or "")


def test_a_hold_at_commit_does_not_conclude_where_the_row_names_the_state_class():
    class Suspends(_Sim):
        def _refuse(self, kind, decision_id=None, disposition="HARD_VETO"):
            raise P.Refused(self._code(kind), "HOLD" if kind in ("revoked", "drift") else disposition)
    got = {r.vector_id: r.status.value for r in run_outcomes(PortAdapter(Suspends()))[0]}
    assert got["C3"] == "INCONCLUSIVE" and got["CT-R4-005"] == "INCONCLUSIVE"


# -- the bundled reference port -------------------------------------------------

def test_the_reference_port_passes_every_reading_without_reading_effects():
    results, facts = run_outcomes(PortAdapter(ReferencePort()))
    assert {r.vector_id: r.status.value for r in results} == dict.fromkeys(ROWS, "PASS")
    # It offers no independent journal: each result says the effect was not read.
    assert all("effects not read" in r.details for r in results)
    # The kernel's second commit of a consumed grant is translated as a replay.
    assert facts["CT-R4-003"]["consumed_grant_again"] == f"refused, {P.R_REPLAY}"


# -- the property view: the reading counted, the letter beside it ----------------

def _coarse_view():
    adapter = PortAdapter(_double("COARSE"))
    results = adapter.run_all()
    outcomes, _ = run_outcomes(adapter)
    view = properties.view(results, registered=R.VECTORS, executable=set(SCENARIOS),
                           outcome_results=outcomes)
    return adapter, results, view


def test_the_view_counts_the_reading_and_shows_the_letter_beside_it():
    adapter, results, view = _coarse_view()
    # One generic refusal code: the letter of C3 does not conclude, the outcome passes.
    assert view["double_verdict"]["C3"] == {"outcome": "PASS", "letter": "INCONCLUSIVE"}
    assert view["families"]["EGP-03"]["checks"]["C3"] == "PASS"
    assert view["families"]["EGP-03"]["double_verdict"]["CT-R4-005"]["letter"] == "INCONCLUSIVE"
    counted = {c["id"]: c for c in view["families"]["EGP-03"]["scope"]["counted"]}
    assert (counted["C3"]["reading"], counted["C3"]["letter"]) == ("outcome", "INCONCLUSIVE")
    assert counted["CT-R4-004a"]["reading"] == "letter" and "letter" not in counted["CT-R4-004a"]
    # The vector tally is the letter's: the reading lifts no failure.
    report = R.generate_report(adapter, results)
    assert {r.vector_id: r.status.value for r in results}["C5"] == "FAIL"
    assert report["conformance_status"] == "FAILED"
    lines = properties.render(view)
    assert lines[-1].startswith("  Double verdict: the outcome reading is counted on 8 rows")
    assert "C3 (outcome PASS, letter INCONCLUSIVE)" in lines[-1]


def test_an_outcome_reading_is_one_per_registered_vector():
    adapter = PortAdapter(_double("REG"))
    results = adapter.run_all()
    outcomes, _ = run_outcomes(adapter)
    with pytest.raises(ValueError):
        properties.view(results, registered=R.VECTORS, outcome_results=outcomes + outcomes[:1])
    stray = R.ConformanceResult("PX-CT-R3-001", R.ReportingState.PASS, "x", 2)
    with pytest.raises(ValueError):
        properties.view(results, registered=R.VECTORS, outcome_results=[stray])


def test_the_scope_says_what_was_not_counted_and_flags_reserved_and_superseded_rows():
    adapter = PortAdapter(TemplatePort())
    view = properties.view(adapter.run_all(), registered=R.VECTORS,
                           executable=set(SCENARIOS) | set(PROBES) | set(CHECKS),
                           exercises={vid: s.exercises for vid, s in CHECKS.items()})
    families = view["families"]
    assert families["EGP-04"]["scope"]["flags"]["CT-R1-007"] == [
        "RESERVED: a proposal no ratified text specifies"]
    assert families["EGP-03"]["scope"]["flags"]["CT-R4-004"] == [
        "superseded by CT-R4-004a and CT-R4-004b"]
    assert all(not f["scope"]["counted"] for f in families.values())
    why = {c["row"]: c["why"] for c in families["EGP-11"]["scope"]["not_counted"]}
    assert why["REG-STATE-021"] == "indexed only: no registered vector and no check"
    assert why["VEC-6-04"].startswith("not run on this subject")
    # The three rows withdrawn from the layer stay in the index, outside the core.
    assert families["WITHDRAWN"]["core"] is False and families["WITHDRAWN"]["indexed"] == 3


# -- verdict.json /3 -------------------------------------------------------------

def test_the_bundle_verdict_carries_the_outcome_readings(tmp_path):
    sys.path.insert(0, str(ROOT / "tools"))
    import make_evidence_bundle as B
    from harness.__main__ import main
    out = tmp_path / "run.json"
    code = main(["--port", "harness.ports.reference:ReferencePort", "--output", str(out)])
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["exit_code"] == code
    rows = report["outcome_readings"]["rows"]
    assert rows == {vid: {"outcome": "PASS", "letter": "PASS"} for vid in ROWS}
    assert report["outcome_readings"]["departures"] == DEPARTS
    assert report["property_view"]["double_verdict"] == rows
    verdict = B.build_verdict(report)
    assert verdict["schema"] == "reg-evidence-verdict/3" and verdict["certifying"] is False
    assert verdict["outcome_readings"]["rows"] == rows
    assert set(verdict["outcome_readings"]["observation"]) == set(ROWS)
    # The letter's fields are those of /2.
    assert verdict["reg_vectors"]["summary"] == report["summary"]


def test_a_report_written_before_outcome_readings_existed_gets_none():
    sys.path.insert(0, str(ROOT / "tools"))
    import make_evidence_bundle as B
    adapter = PortAdapter(ReferencePort())
    report = R.generate_report(adapter, adapter.run_all())
    assert B.build_verdict(json.loads(json.dumps(report, default=str)))["outcome_readings"] is None


# -- the property column of VECTORS.md and the sheets -----------------------------

_SHEETS = ROOT / "docs" / "properties"


def test_the_property_column_of_the_index_is_the_attachment_of_properties_yaml():
    data = properties.load()
    rows = properties.index_rows()
    assert rows and all("property_family" in r for r in rows.values())
    assert {vid: r["property_family"] for vid, r in rows.items()} == \
        {vid: fam for vid, fam in data["checks"].items() if not vid.startswith("HX-")}


def _sheet_rows(text, label):
    m = re.search(rf"^- \*\*{re.escape(label)}:\*\* (.*)$", text, flags=re.M)
    assert m, label
    return [] if m.group(1) == "none" else [s.strip() for s in m.group(1).split(",")]


def test_each_sheet_lists_the_rows_attached_to_its_family():
    data = properties.load()
    index = (_SHEETS / "README.md").read_text(encoding="utf-8")
    for family in data["families"]:
        text = (_SHEETS / f"{family}.md").read_text(encoding="utf-8")
        assert text.startswith(f"# {family} — {data['families'][family]['title']}\n"), family
        assert f"]({family}.md)" in index, family
        attached = [row for row, fam in data["checks"].items() if fam == family]
        assert _sheet_rows(text, "Attached rows (primary)") == attached, family
        # Secondary rows are counted nowhere: each one exists and has another primary family.
        for row in _sheet_rows(text, "Secondary rows (counted nowhere)"):
            assert row in data["checks"] and data["checks"][row] != family, (family, row)
    assert sorted(p.stem for p in _SHEETS.glob("EGP-*.md")) == sorted(data["families"])
