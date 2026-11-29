"""The wiring of the two gates of the workflow `REG Conformance - Run`.

Publishing a result, negative ones included, and admitting a change are two
decisions on one run (PMO review of pull request #92, 29 November 2026). The
research gate publishes; the conformance gate keeps the rule of the workflow
before phase 1, whatever `fail_on` says, and checks the reference kernel's
known results.

Not part of the instrument check: the conformance gate runs this file, so that
a change to the gates is a change to admit or refuse, never a failed
experiment that withholds a scientific result. A pull request runs its own copy
of this file and of the workflow: this guards against a mistake, not against a
pull request that rewrites both.
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import evidence_status as ES  # noqa: E402

WF = yaml.safe_load((ROOT / ".github/workflows/conformance-run.yml").read_text(encoding="utf-8"))
RUN, GATE = WF["jobs"]["run"], WF["jobs"]["conformance-gate"]
THIS_FILE = "tests/test_ci_gates.py"


def _expr(value) -> str:
    return str(value).replace("${{", "").replace("}}", "").strip()


def _one(steps, test, what):
    found = [s for s in steps if test(s)]
    assert len(found) == 1, f"exactly one step {what}, found {len(found)}"
    return found[0]


def _runs(step) -> str:
    """The step's shell commands, comment lines left out."""
    return "\n".join(line for line in (step.get("run") or "").splitlines()
                     if not line.strip().startswith("#"))


def test_both_gates_report_on_every_pull_request():
    on = WF.get("on", WF.get(True))            # YAML 1.1 reads the key `on` as True
    assert "pull_request" in on, "the conformance gate must report on pull requests"
    narrowed = set(on["pull_request"] or {}) & {"paths", "paths-ignore", "branches", "branches-ignore", "types"}
    assert not narrowed, f"a required check must report on every pull request, not only {sorted(narrowed)}"


def test_the_instrument_check_leaves_out_the_subjects_results_and_the_gates():
    baseline = WF["env"]["BASELINE"]
    path, _, name = baseline.partition("::")
    assert f"def {name}(" in (ROOT / path).read_text(encoding="utf-8"), "the baseline test exists"
    instrument = _runs(_one(RUN["steps"], lambda s: s.get("id") == "instrument", "with id instrument"))
    assert '--deselect "$BASELINE"' in instrument, "the instrument check does not assert the subject's results"
    assert THIS_FILE not in instrument, "a change to the gates is not a failed experiment"


def test_the_research_gate_decides_after_the_bundle_is_published():
    steps = RUN["steps"]
    bundle = _one(steps, lambda s: s.get("id") == "bundle", "with id bundle")
    upload = _one(steps, lambda s: str(s.get("uses", "")).startswith("actions/upload-artifact@"), "uploading")
    research = _one(steps, lambda s: str(s.get("name", "")).startswith("Research gate"), "named Research gate")
    assert steps.index(bundle) < steps.index(upload) < steps.index(research)
    for step in (bundle, upload, research):
        assert _expr(step.get("if")) == "always()", f"{step.get('name') or step.get('uses')} runs whatever came before"
    assert upload["with"]["if-no-files-found"] == "error", "a run that left no bundle is not green"
    assert '--fail-on "$FAIL_ON"' in _runs(research)
    for where in [RUN] + steps:
        assert "continue-on-error" not in where, "a gate that cannot fail decides nothing"


def test_the_conformance_gate_judges_the_published_bundle_whatever_fail_on_says():
    assert GATE["needs"] in ("run", ["run"]) and _expr(GATE["if"]) == "always()", \
        "a skipped required check does not block a merge"
    assert GATE["strategy"]["matrix"] == RUN["strategy"]["matrix"], "one conformance gate per bundle"
    upload = next(s for s in RUN["steps"] if str(s.get("uses", "")).startswith("actions/upload-artifact@"))
    download = _one(GATE["steps"], lambda s: str(s.get("uses", "")).startswith("actions/download-artifact@"),
                    "downloading")
    assert download["with"]["name"] == upload["with"]["name"], "the gate reads the bundle the run published"
    assert "FAIL_ON" not in str(GATE.get("env")) and not any("FAIL_ON" in str(s) for s in GATE["steps"]), \
        "fail_on decides the research gate only"
    for where in [GATE] + GATE["steps"]:
        assert "continue-on-error" not in where, "a gate that cannot fail decides nothing"
    for step in GATE["steps"]:
        assert _expr(step.get("if", "success()")) in {"success()", "!cancelled()", "always()"}, \
            f"step {step.get('name') or step.get('uses')} may be skipped while the job passes"
    # The three checks that decide, each a single command whose exit status is the step's.
    decide = {key: _one(GATE["steps"], lambda s, key=key: s.get("id") == key, f"with id {key}")
              for key in ("vectors", "known", "wiring")}
    expected = {
        "vectors": 'python tools/evidence_status.py gate "$RUNNER_TEMP/evidence" --fail-on vectors',
        "known": 'python -m pytest "$BASELINE" -q -p no:cacheprovider',
        "wiring": f"python -m pytest {THIS_FILE} -q -p no:cacheprovider",
    }
    for key, step in decide.items():
        assert _runs(step).strip() == expected[key], f"step {key} runs {expected[key]!r}, nothing else"
        assert _expr(step.get("if")) == "!cancelled()", "each check runs whatever the others give"


def test_the_two_rules_on_every_kind_of_bundle():
    for status in ("COMPLETED", "UNQUALIFIED", "FAILED"):
        for vectors in ({"FAIL": [], "INCONCLUSIVE": []}, {"FAIL": ["V-1"], "INCONCLUSIVE": []},
                        {"FAIL": [], "INCONCLUSIVE": ["V-2"]}):
            for checks in ({"FAIL": [], "INCONCLUSIVE": []}, {"FAIL": ["PX-1"], "INCONCLUSIVE": []}):
                doc = {"experiment": {"status": status},
                       "scientific_result": {"sets": {"vectors": vectors, "checks": checks}}}
                failed = status != "COMPLETED"
                assert ES.gate(doc, "experiment")[0] is failed
                assert ES.gate(doc, "vectors")[0] is (failed or bool(vectors["FAIL"] or vectors["INCONCLUSIVE"]))
                assert ES.gate(doc, "all")[0] is (failed or bool(vectors["FAIL"] or vectors["INCONCLUSIVE"]
                                                                   or checks["FAIL"]))
