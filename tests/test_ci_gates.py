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
pull request that rewrites both. It also refuses some forms that mean the same
(for example `types:` or `branches:` under `pull_request` even when they name
the defaults, `continue-on-error: false`, `if: success() || failure()` on a
step that decides, `--fail-on=vectors`, reordered options, a renamed
research-gate step): a refusal is safe; write the form it expects.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import evidence_status as ES  # noqa: E402

WF = yaml.safe_load((ROOT / ".github/workflows/conformance-run.yml").read_text(encoding="utf-8"))
RUN, GATE = WF["jobs"]["run"], WF["jobs"]["conformance-gate"]
THIS_FILE = "tests/test_ci_gates.py"
# The reference kernel's known results: run by the conformance gate, left out of
# the instrument check.
BASELINE = (
    "tests/test_harness.py::test_reference_kernel_on_the_property_checks",
    "tests/test_outcomes.py::test_the_reference_port_passes_every_reading_without_reading_effects",
    "tests/test_outcomes.py::test_the_bundle_verdict_carries_the_outcome_readings",
)
INSTRUMENT_FILES = ("tests/test_harness.py", "tests/test_outcomes.py", "tests/test_evidence_status.py")
INSTRUMENT = """set +e
set -uo pipefail
mkdir -p "$RUNNER_TEMP/run"
read -ra known <<< "$BASELINE"
python -m pytest tests/test_harness.py tests/test_outcomes.py tests/test_evidence_status.py -q \\
  "${known[@]/#/--deselect=}" 2>&1 | tee "$RUNNER_TEMP/run/instrument.log"
code=${PIPESTATUS[0]}
echo "code=$code" >> "$GITHUB_OUTPUT"
exit 0"""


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


def _words(commands: str) -> list:
    """The words of shell commands, a line continued with a backslash read as one line."""
    return commands.replace("\\\n", " ").split()


def test_both_gates_report_on_every_pull_request():
    on = WF.get("on", WF.get(True))            # YAML 1.1 reads the key `on` as True
    assert "pull_request" in on, "the conformance gate must report on pull requests"
    narrowed = set(on["pull_request"] or {}) & {"paths", "paths-ignore", "branches", "branches-ignore", "types"}
    assert not narrowed, f"a required check must report on every pull request, not only {sorted(narrowed)}"


def test_the_other_triggers_stay_as_described():
    """The CHANGELOG says this file protects the triggers: until the cubic review of pull request #92
    (15 December 2026) only `pull_request` was read."""
    on = WF.get("on", WF.get(True))
    assert set(on) == {"pull_request", "push", "workflow_dispatch", "workflow_call"}, sorted(on)
    assert on["push"] == {"branches": ["feat/neutral-harness"]}, "push runs only on the branch it names"
    assert set(on["workflow_dispatch"]["inputs"]) == {"target", "fail_on"}
    assert set(on["workflow_call"]["inputs"]) == {"target", "harness_ref", "fail_on"}
    assert on["workflow_call"]["inputs"]["harness_ref"].get("required") is True, \
        "a caller names the commit it runs"
    for event in ("workflow_dispatch", "workflow_call"):
        assert on[event]["inputs"]["fail_on"].get("default", "experiment") == "experiment"


def test_the_instrument_check_leaves_out_the_subjects_results_and_the_gates():
    assert WF["env"] == {"BASELINE": " ".join(BASELINE)}, \
        "the baseline is the reference kernel's known results, nothing else"
    for test in BASELINE:
        path, _, name = test.partition("::")
        assert re.fullmatch(r"tests/\w+\.py", path) and re.fullmatch(r"\w+", name), test
        assert path in INSTRUMENT_FILES, f"{test} is left out of a file the instrument check runs"
        assert re.search(rf"^def {name}\(", (ROOT / path).read_text(encoding="utf-8"), re.M), \
            f"{test} exists"
    step = _one(RUN["steps"], lambda s: s.get("id") == "instrument", "with id instrument")
    assert "env" not in step and step.get("shell") == "bash", "the instrument check runs as written"
    assert _words(_runs(step)) == _words(INSTRUMENT), \
        "the instrument check, each test of $BASELINE left out, its log and its exit code"
    assert THIS_FILE not in INSTRUMENT, "a change to the gates is not a failed experiment"


def test_the_research_gate_decides_after_the_bundle_is_published():
    steps = RUN["steps"]
    bundle = _one(steps, lambda s: s.get("id") == "bundle", "with id bundle")
    upload = _one(steps, lambda s: str(s.get("uses", "")).startswith("actions/upload-artifact@"), "uploading")
    research = _one(steps, lambda s: str(s.get("name", "")).startswith("Research gate"), "named Research gate")
    assert steps.index(bundle) < steps.index(upload) < steps.index(research)
    for step in (bundle, upload, research):
        assert _expr(step.get("if")) == "always()", f"{step.get('name') or step.get('uses')} runs whatever came before"
    assert upload["with"]["if-no-files-found"] == "error", "a run that left no bundle is not green"
    assert _runs(research).strip() == \
        'python tools/evidence_status.py gate "$RUNNER_TEMP/evidence" --fail-on "$FAIL_ON"'
    assert RUN["env"] == {"FAIL_ON": "${{ inputs.fail_on || 'experiment' }}"}, "fail_on decides the research gate"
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
    # The three checks that decide, each ending in the one command whose exit
    # status is the step's (bash -eo pipefail stops a step at a failing line).
    decide = {key: _one(GATE["steps"], lambda s, key=key: s.get("id") == key, f"with id {key}")
              for key in ("vectors", "known", "wiring")}
    expected = {
        "vectors": 'python tools/evidence_status.py gate "$RUNNER_TEMP/evidence" --fail-on vectors',
        "known": 'read -ra known <<< "$BASELINE"\npython -m pytest "${known[@]}" -q -p no:cacheprovider',
        "wiring": f"python -m pytest {THIS_FILE} -q -p no:cacheprovider",
    }
    for key, step in decide.items():
        assert _runs(step).strip() == expected[key], f"step {key} runs {expected[key]!r}, nothing else"
        assert _expr(step.get("if")) == "!cancelled()", "each check runs whatever the others give"
        assert "env" not in step and step.get("shell") == "bash", f"step {key} runs as written"
    assert "env" not in GATE


def test_the_two_rules_on_every_kind_of_bundle():
    """Every set the gate reads, each with no result, a FAIL or an INCONCLUSIVE (the probes and
    the inconclusive checks were missing until the cubic review of pull request #92, 15 December 2026)."""
    kinds = ({"FAIL": [], "INCONCLUSIVE": []}, {"FAIL": ["X-1"], "INCONCLUSIVE": []},
             {"FAIL": [], "INCONCLUSIVE": ["X-2"]})
    for status in ("COMPLETED", "UNQUALIFIED", "FAILED"):
        for vectors in kinds:
            for probes in kinds:
                for checks in kinds:
                    doc = {"experiment": {"status": status},
                           "scientific_result": {"sets": {"vectors": vectors, "probes": probes,
                                                          "checks": checks}}}
                    failed = status != "COMPLETED"
                    hit = {name: bool(s["FAIL"] or s["INCONCLUSIVE"])
                           for name, s in (("vectors", vectors), ("probes", probes), ("checks", checks))}
                    assert ES.gate(doc, "experiment")[0] is failed
                    assert ES.gate(doc, "vectors")[0] is (failed or hit["vectors"])
                    assert ES.gate(doc, "all")[0] is (failed or any(hit.values()))
