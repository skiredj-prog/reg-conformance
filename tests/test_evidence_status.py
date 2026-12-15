"""The two verdicts of one run: the experiment, and what its tests observed.

Part of the instrument check of the workflow `REG Conformance - Run`: a FAIL
observed by a test is a result and leaves a complete bundle; a crash, an
instrument that fails its own check or a report that is not this run's is a
failed experiment and gives no scientific result. The harness exit code alone
cannot tell them apart (an uncaught exception exits with 1, like a FAIL).
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import evidence_status as ES  # noqa: E402
import make_evidence_bundle as B  # noqa: E402
from harness.__main__ import main as harness_main  # noqa: E402
from harness.outcomes import DEPARTS, ROWS  # noqa: E402

ALL = ("vectors", "probes", "checks")


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    """One real run of the reference kernel with probes and checks."""
    out = tmp_path_factory.mktemp("run") / "report.json"
    code = harness_main(["--port", "harness.ports.reference:ReferencePort", "--probes", "--checks",
                         "--output", str(out)])
    return code, json.loads(out.read_text(encoding="utf-8")), out


def _fails(report):
    ids = [r["vector_id"] for r in report["results"] if r["status"] == "FAIL"]
    for block in ("harness_probes", "property_checks"):
        ids += [r["vector_id"] for r in (report.get(block) or {}).get("results", [])
                if r["status"] == "FAIL"]
    return sorted(ids)


def test_a_completed_run_lists_every_fail_as_a_counterexample(run):
    code, report, _ = run
    doc = ES.build_experiment(report, instrument_exit_code=0, harness_exit_code=code, expect_sets=ALL)
    assert doc["experiment"]["status"] == "COMPLETED"
    assert doc["experiment"]["sets_in_report"] == list(ALL)
    sci = doc["scientific_result"]
    assert sorted(x["id"] for x in sci["counterexamples"]) == _fails(report)
    if _fails(report):
        assert sci["status"] == "FAIL_OBSERVED"
    else:
        assert sci["status"] in ("INCONCLUSIVE_OBSERVED", "NO_FAIL_OBSERVED")
    assert sci["conformance_status"] == report["conformance_status"]
    assert doc["certifying"] is False


def test_a_refuted_property_check_does_not_fail_the_experiment(run):
    code, report, _ = run
    checks = [r for r in report["property_checks"]["results"] if r["status"] == "FAIL"]
    if not checks:
        pytest.skip("no property check fails on this kernel at this revision")
    doc = ES.build_experiment(report, instrument_exit_code=0, harness_exit_code=code, expect_sets=ALL)
    x = next(c for c in doc["scientific_result"]["counterexamples"] if c["id"] == checks[0]["vector_id"])
    assert x["set"] == "checks" and x["row"] == report["property_checks"]["exercises"][x["id"]]
    assert x["not_observed"], "a counterexample travels with what it does not establish"
    assert ES.gate(doc, "experiment")[0] is False
    # Whatever this kernel's vectors give: the instrument does not assert the subject's results.
    vector_fail = bool(report["summary"]["FAIL"] or report["summary"]["INCONCLUSIVE"])
    assert ES.gate(doc, "vectors")[0] is vector_fail
    assert ES.gate(doc, "all")[0] is True


def test_a_crash_is_not_a_fail():
    doc = ES.build_experiment(None, "missing", instrument_exit_code=0, harness_exit_code=1,
                              expect_sets=ALL)
    assert doc["experiment"]["status"] == "FAILED"
    assert [f["code"] for f in doc["experiment"]["failures"]] == ["REPORT_MISSING"]
    assert doc["scientific_result"]["status"] == "NO_RESULT"
    assert doc["scientific_result"]["counterexamples"] == []
    assert ES.gate(doc, "experiment")[0] is True
    assert "FAILED" in ES.headline(doc)


def test_an_instrument_that_fails_its_check_stops_the_experiment():
    doc = ES.build_experiment(None, "missing", instrument_exit_code=1, harness_exit_code=None,
                              expect_sets=ALL)
    assert [f["code"] for f in doc["experiment"]["failures"]] == ["INSTRUMENT_FAILED"]
    assert doc["scientific_result"]["status"] == "NO_RESULT"


def test_a_report_that_is_not_this_runs_is_refused(run):
    code, report, _ = run
    doc = ES.build_experiment(report, instrument_exit_code=0, harness_exit_code=0 if code else 1,
                              expect_sets=ALL)
    assert "EXIT_CODE_MISMATCH" in [f["code"] for f in doc["experiment"]["failures"]]
    assert doc["scientific_result"]["status"] == "NO_RESULT"


def test_a_report_that_contradicts_itself_is_refused(run):
    code, report, _ = run
    bad = copy.deepcopy(report)
    # Flip the vector FAIL count, so that the exit code the summary implies is not the
    # report's, whatever this kernel's vectors give.
    bad["summary"]["FAIL"] = 0 if report["summary"]["FAIL"] else 1
    doc = ES.build_experiment(bad, instrument_exit_code=0, harness_exit_code=code, expect_sets=ALL)
    assert "REPORT_INCONSISTENT" in [f["code"] for f in doc["experiment"]["failures"]]


def _codes(doc):
    return [f["code"] for f in doc["experiment"]["failures"]]


def test_an_exit_code_that_does_not_follow_from_the_summary_is_refused(run):
    """The rule of the test above on its own: summary and results agree, the
    report's exit code is not the one they imply."""
    code, report, _ = run
    bad = copy.deepcopy(report)
    bad["exit_code"] = 0 if code else 1
    doc = ES.build_experiment(bad, instrument_exit_code=0, harness_exit_code=bad["exit_code"], expect_sets=ALL)
    assert _codes(doc) == ["REPORT_INCONSISTENT"]
    assert "exit_code" in doc["experiment"]["failures"][0]["text"]


def _fail_left_out_of_the_results(report):
    """The summary counts a vector FAIL and the exit code follows; the detailed results omit it."""
    bad, vid = _with_vector_fail(report)
    bad["results"] = [r for r in bad["results"] if r["vector_id"] != vid]
    return bad


def test_a_fail_the_summary_counts_and_the_results_omit_fails_the_experiment(run):
    """Codex review of pull request #92 (2 December 2026): the exit code was
    checked against the summary, never the summary against the detailed results,
    which the scientific result and the gates read. A report with summary.FAIL = 1,
    exit_code = 1 and results = [] was a COMPLETED experiment, and the
    conformance gate (fail_on: vectors) passed on it."""
    _, report, _ = run
    review = copy.deepcopy(report)
    review["summary"]["FAIL"], review["exit_code"], review["results"] = 1, 1, []
    for bad in (review, _fail_left_out_of_the_results(report)):
        doc = ES.build_experiment(bad, instrument_exit_code=0, harness_exit_code=1, expect_sets=ALL)
        assert doc["experiment"]["status"] == "FAILED"
        assert "REPORT_INCONSISTENT" in _codes(doc)
        assert "FAIL: 1 in the summary, 0 in the results" in doc["experiment"]["failures"][0]["text"]
        assert doc["scientific_result"]["status"] == "NO_RESULT"
        for policy in ES.FAIL_ON:
            assert ES.gate(doc, policy)[0] is True, policy


def test_the_conformance_gate_is_red_on_the_bundle_of_such_a_report(run, tmp_path):
    """The same case through the bundle tool and the command the conformance gate runs."""
    _, report, _ = run
    path = tmp_path / "report.json"
    path.write_text(json.dumps(_fail_left_out_of_the_results(report)), encoding="utf-8")
    _bundle(["--report", str(path), "--instrument-exit-code", "0", "--harness-exit-code", "1",
             "--expect-sets", "vectors,probes,checks", "--out", str(tmp_path / "b")])
    assert ES.main(["gate", str(tmp_path / "b"), "--fail-on", "vectors"]) == 1
    assert not (tmp_path / "b" / "verdict.json").exists()


def test_an_empty_result_list_is_not_a_complete_run(run):
    """Consistent and empty: a summary of zeros and no vector result, exit code 0,
    was a COMPLETED experiment with no FAIL observed, and so was a run whose
    property checks, asked for, listed none."""
    code, report, _ = run
    empty = copy.deepcopy(report)
    empty["summary"] = {k: 0 for k in report["summary"]}
    empty["results"], empty["exit_code"], empty["conformance_status"] = [], 0, "CONFORMANT"
    doc = ES.build_experiment(empty, instrument_exit_code=0, harness_exit_code=0, expect_sets=ALL)
    assert doc["experiment"]["status"] == "FAILED"
    assert sorted(set(_codes(doc))) == ["REPORT_INCONSISTENT", "SET_MISSING"]
    assert ES.gate(doc, "vectors")[0] is True
    no_checks = copy.deepcopy(report)
    no_checks["property_checks"]["results"] = []
    doc = ES.build_experiment(no_checks, instrument_exit_code=0, harness_exit_code=code, expect_sets=ALL)
    assert _codes(doc) == ["SET_MISSING"]
    assert "property checks were asked for and the report lists none" in doc["experiment"]["failures"][0]["text"]
    assert ES.gate(doc, "all")[0] is True


def test_a_set_asked_for_and_absent_fails_the_experiment(run):
    code, report, _ = run
    bad = copy.deepcopy(report)
    del bad["property_checks"]
    doc = ES.build_experiment(bad, instrument_exit_code=0, harness_exit_code=code, expect_sets=ALL)
    assert [f["code"] for f in doc["experiment"]["failures"]] == ["SET_MISSING"]


def test_an_exit_code_the_harness_never_returns_fails_the_experiment(run):
    _, report, _ = run
    doc = ES.build_experiment(report, instrument_exit_code=0, harness_exit_code=137, expect_sets=ALL)
    codes = [f["code"] for f in doc["experiment"]["failures"]]
    assert "HARNESS_EXIT_UNEXPECTED" in codes


def _with_vector_fail(report):
    bad = copy.deepcopy(report)
    target = next(r for r in bad["results"] if r["status"] == "PASS")
    target["status"], target["details"] = "FAIL", "test double"
    bad["summary"]["PASS"] -= 1
    bad["summary"]["FAIL"] = bad["summary"].get("FAIL", 0) + 1
    bad["exit_code"] = 1
    return bad, target["vector_id"]


def test_a_vector_fail_is_a_result_and_the_old_rule_is_one_option(run):
    _, report, _ = run
    bad, vid = _with_vector_fail(report)
    doc = ES.build_experiment(bad, instrument_exit_code=0, harness_exit_code=1, expect_sets=ALL)
    assert doc["experiment"]["status"] == "COMPLETED"
    assert doc["scientific_result"]["status"] == "FAIL_OBSERVED"
    assert vid in doc["scientific_result"]["sets"]["vectors"]["FAIL"]
    assert ES.gate(doc, "experiment")[0] is False
    assert ES.gate(doc, "vectors")[0] is True
    assert ES.gate(doc, "all")[0] is True


def test_inconclusive_only(run):
    code, report, _ = run
    bad = copy.deepcopy(report)
    # Whatever this kernel's probes and checks give: no FAIL is left in either set.
    for block in ("harness_probes", "property_checks"):
        for r in bad[block]["results"]:
            if r["status"] == "FAIL":
                r["status"] = "INCONCLUSIVE"
    if not any(r["status"] == "INCONCLUSIVE" for r in bad["property_checks"]["results"]):
        bad["property_checks"]["results"][0]["status"] = "INCONCLUSIVE"
    if any(r["status"] in ("FAIL", "INCONCLUSIVE") for r in bad["results"]):
        pytest.skip("this kernel has a vector FAIL or INCONCLUSIVE at this revision")
    doc = ES.build_experiment(bad, instrument_exit_code=0, harness_exit_code=code, expect_sets=ALL)
    assert doc["scientific_result"]["status"] == "INCONCLUSIVE_OBSERVED"
    assert ES.gate(doc, "vectors")[0] is False
    assert ES.gate(doc, "all")[0] is True


def test_no_status_says_that_a_property_holds(run):
    code, report, _ = run
    doc = ES.build_experiment(report, instrument_exit_code=0, harness_exit_code=code, expect_sets=ALL)
    assert "does not mean" in doc["statement"]
    assert "Not a certification" in ES.summary(doc)


def test_unknown_policy_or_set_is_refused(run):
    code, report, _ = run
    with pytest.raises(ValueError):
        ES.build_experiment(report, harness_exit_code=code, fail_on="never")
    with pytest.raises(ValueError):
        ES.build_experiment(report, harness_exit_code=code, expect_sets=("vectors", "proofs"))


def _bundle(argv):
    assert B.main(argv) == 0


def test_bundle_old_call_keeps_verdict_json_unchanged_and_says_unqualified(run, tmp_path):
    _, report, path = run
    _bundle(["--report", str(path), "--out", str(tmp_path / "b")])
    names = sorted(p.name for p in (tmp_path / "b").iterdir())
    assert names == ["SHA256SUMS", "environment.json", "experiment.json", "report.json", "verdict.json"]
    verdict = json.loads((tmp_path / "b" / "verdict.json").read_text(encoding="utf-8"))
    assert verdict == json.loads(json.dumps(B.build_verdict(report)))
    exp = json.loads((tmp_path / "b" / "experiment.json").read_text(encoding="utf-8"))
    assert exp["experiment"]["status"] == "UNQUALIFIED" and len(exp["experiment"]["reserves"]) == 2


def test_bundle_without_a_report_keeps_what_the_run_left(tmp_path):
    (tmp_path / "run.log").write_text("Traceback (most recent call last):\n", encoding="utf-8")
    (tmp_path / "instrument.log").write_text("87 passed\n", encoding="utf-8")
    _bundle(["--report", str(tmp_path / "absent.json"), "--log", str(tmp_path / "run.log"),
             "--instrument-log", str(tmp_path / "instrument.log"), "--instrument-exit-code", "0",
             "--harness-exit-code", "1", "--expect-sets", "vectors,probes,checks",
             "--out", str(tmp_path / "b"), "--zip", str(tmp_path / "b.zip")])
    b = tmp_path / "b"
    names = sorted(p.name for p in b.iterdir())
    assert names == ["SHA256SUMS", "environment.json", "experiment.json", "instrument.log", "run.log"]
    sums = dict(line.split("  ")[::-1] for line in (b / "SHA256SUMS").read_text().splitlines())
    assert set(sums) == set(names) - {"SHA256SUMS"}
    for name, digest in sums.items():
        assert B.sha256(b / name) == digest
    exp = json.loads((b / "experiment.json").read_text(encoding="utf-8"))
    assert exp["experiment"]["status"] == "FAILED"
    assert exp["ci"]["job_fails"] is True


def test_a_bundle_is_never_built_into_a_directory_that_holds_other_files(run, tmp_path):
    """Codex review of pull request #92 (2 December 2026): a run whose report was
    missing, bundled into the directory of an earlier completed run, kept that
    run's report.json and verdict.json beside its own experiment.json (FAILED),
    and SHA256SUMS and the zip listed them. A non-empty directory, or a file in
    its place, is now refused and left as it was."""
    code, _, path = run
    b = tmp_path / "b"
    _bundle(["--report", str(path), "--instrument-exit-code", "0", "--harness-exit-code", str(code),
             "--expect-sets", "vectors,probes,checks", "--out", str(b)])
    before = {p.name: B.sha256(p) for p in b.iterdir()}

    def failed_run(out):
        return ["--report", str(tmp_path / "absent.json"), "--instrument-exit-code", "0",
                "--harness-exit-code", "1", "--expect-sets", "vectors,probes,checks",
                "--out", str(out), "--zip", str(tmp_path / "failed.zip")]

    assert B.main(failed_run(b)) == 2
    assert {p.name: B.sha256(p) for p in b.iterdir()} == before
    assert not (tmp_path / "failed.zip").exists()
    stray = tmp_path / "stray"
    stray.mkdir()
    (stray / "notes.txt").write_text("not a file of this run\n", encoding="utf-8")
    assert B.main(failed_run(stray)) == 2
    assert [p.name for p in stray.iterdir()] == ["notes.txt"]
    a_file = tmp_path / "a-file"
    a_file.write_text("x\n", encoding="utf-8")
    assert B.main(failed_run(a_file)) == 2
    assert a_file.read_text(encoding="utf-8") == "x\n"
    assert not (tmp_path / "failed.zip").exists()


def test_a_report_without_a_field_the_verdict_reads_is_a_failed_experiment_in_a_finished_bundle(
        run, tmp_path):
    """Codex review of pull request #92 (2 December 2026, on c29cbae): a report
    without evidence_level was a COMPLETED experiment, and the bundle tool then
    stopped on a KeyError while writing verdict.json, leaving no experiment.json
    and no SHA256SUMS. The experiment now fails, and the bundle is finished."""
    code, report, _ = run
    bad = copy.deepcopy(report)
    del bad["evidence_level"]
    path = tmp_path / "report.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    b = tmp_path / "b"
    _bundle(["--report", str(path), "--instrument-exit-code", "0", "--harness-exit-code", str(code),
             "--expect-sets", "vectors,probes,checks", "--out", str(b), "--zip", str(tmp_path / "b.zip")])
    names = sorted(p.name for p in b.iterdir())
    assert names == ["SHA256SUMS", "environment.json", "experiment.json", "report.json"]
    sums = dict(line.split("  ")[::-1] for line in (b / "SHA256SUMS").read_text().splitlines())
    assert set(sums) == set(names) - {"SHA256SUMS"}
    assert (tmp_path / "b.zip").is_file()
    exp = ES.load(b)
    assert exp["experiment"]["failures"] == [{"code": "REPORT_INCOMPLETE",
                                              "text": "the report lacks evidence_level"}]
    assert ES.main(["gate", str(b), "--fail-on", "experiment"]) == 1


CHANGES = ("deleted", None, "", 0, 1, [], {}, "x")


def _places(node, path=()):
    """Every key of every mapping, and the first, the first FAIL and the last item of every list."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield path + (k,)
            yield from _places(v, path + (k,))
    elif isinstance(node, list) and node:
        fails = [i for i, r in enumerate(node) if isinstance(r, dict) and r.get("status") == "FAIL"]
        for i in sorted({0, len(node) - 1, *fails[:1]}):
            yield path + (i,)
            yield from _places(node[i], path + (i,))


def test_no_change_in_one_place_of_a_report_stops_the_bundle_half_built(run):
    """The same defect, place by place: each place of the real report is changed in
    one way. Either the experiment fails, and the bundle writes no verdict.json, or
    the classification and verdict.json both read the report as it is; and the CI
    summary of the bundle reads its experiment.json either way. Before this
    rule, a block of another form (harness_probes as a list, a family as null, a
    result without vector_id, ...) stopped one or the other with an exception."""
    code, report, _ = run
    doc = copy.deepcopy(report)
    stopped = []
    for path in list(_places(doc)):
        parent = doc
        for step in path[:-1]:
            parent = parent[step]
        key = path[-1]
        old = parent[key]
        kept = list(parent.items()) if isinstance(parent, dict) else None
        for change in CHANGES:
            if change == "deleted":
                del parent[key]
            else:
                parent[key] = copy.deepcopy(change)
            for sets in (("vectors",), ALL):
                try:
                    exp = ES.build_experiment(doc, instrument_exit_code=0, harness_exit_code=code,
                                              expect_sets=sets)
                    ES.summary(exp), ES.headline(exp)
                    if exp["experiment"]["status"] != "FAILED":
                        B.build_verdict(doc)
                except Exception as e:  # noqa: BLE001 - any exception is the defect
                    stopped.append(f"{path} {change!r} {sets}: {type(e).__name__} {e}")
            if kept is None:
                if change == "deleted":
                    parent.insert(key, old)
                else:
                    parent[key] = old
            else:
                parent.clear()
                parent.update(kept)
    assert doc == report
    assert not stopped, f"{len(stopped)} changes stop it, first: {stopped[:3]}"


def test_the_bundle_line_reads_a_property_view_of_another_form(run, tmp_path):
    """The line the bundle tool prints, once the bundle is complete, read the
    property view's summary by key and stopped the tool on any other form."""
    code, report, _ = run
    odd = copy.deepcopy(report)
    odd["property_view"]["summary"] = "x"
    path = tmp_path / "report.json"
    path.write_text(json.dumps(odd), encoding="utf-8")
    _bundle(["--report", str(path), "--instrument-exit-code", "0", "--harness-exit-code", str(code),
             "--expect-sets", "vectors,probes,checks", "--out", str(tmp_path / "b")])
    assert ES.load(tmp_path / "b")["experiment"]["status"] == "COMPLETED"
    assert (tmp_path / "b" / "verdict.json").is_file()


def test_bundle_of_a_completed_run_records_both_verdicts(run, tmp_path):
    code, report, path = run
    (tmp_path / "instrument.log").write_text("ok\n", encoding="utf-8")
    _bundle(["--report", str(path), "--instrument-log", str(tmp_path / "instrument.log"),
             "--instrument-exit-code", "0", "--harness-exit-code", str(code),
             "--expect-sets", "vectors,probes,checks", "--fail-on", "experiment",
             "--out", str(tmp_path / "b")])
    exp = ES.load(tmp_path / "b")
    assert exp["experiment"]["status"] == "COMPLETED"
    assert exp["ci"] == {"fail_on": "experiment", "rule": ES.FAIL_ON["experiment"],
                         "job_fails": False, "why": exp["ci"]["why"]}
    assert (tmp_path / "b" / "verdict.json").is_file()


def test_the_outcome_readings_reach_verdict_json_whatever_they_give(run):
    """The record of the outcome readings, from the report to verdict.json /3, on
    the real run. Which reading passes is the reference kernel's result: the
    conformance gate checks it (tests/test_outcomes.py, in $BASELINE), not the
    instrument."""
    _, report, _ = run
    readings = report["outcome_readings"]
    rows = readings["rows"]
    assert list(rows) == list(ROWS)
    letter = {r["vector_id"]: r["status"] for r in report["results"]}
    assert {vid: row["letter"] for vid, row in rows.items()} == {vid: letter[vid] for vid in ROWS}
    assert readings["departures"] == DEPARTS
    assert report["property_view"]["double_verdict"] == rows
    verdict = B.build_verdict(report)
    assert verdict["schema"] == "reg-evidence-verdict/3" and verdict["certifying"] is False
    assert verdict["outcome_readings"]["rows"] == rows
    assert verdict["outcome_readings"]["departures"] == DEPARTS
    concluded = {vid for vid, row in rows.items() if row["outcome"] in ("PASS", "FAIL", "INCONCLUSIVE")}
    assert set(verdict["outcome_readings"]["observation"]) == concluded
    assert verdict["reg_vectors"]["summary"] == report["summary"]


# --- cubic review of pull request #92, 15 December 2026 (P1 and P2 on 3e9f561) -------------
# A set the report gives in part, a status the harness never writes or an id given twice was
# a COMPLETED experiment at 3e9f561: a FAIL could leave the report and the gate turn green.

def _without(report, block, keep):
    bad = copy.deepcopy(report)
    bad[block]["results"] = [r for r in bad[block]["results"] if keep(r)]
    return bad


def _exp(report, code, **kw):
    return ES.build_experiment(report, instrument_exit_code=0, harness_exit_code=code, expect_sets=ALL,
                               fail_on="all", **kw)


def test_d4_a_check_left_out_of_the_report_fails_the_experiment(run):
    code, report, _ = run
    fails = [r["vector_id"] for r in report["property_checks"]["results"] if r["status"] == "FAIL"]
    victim = fails[0] if fails else report["property_checks"]["results"][0]["vector_id"]
    doc = _exp(_without(report, "property_checks", lambda r: r["vector_id"] != victim), code)
    assert doc["experiment"]["status"] == "FAILED"
    assert _codes(doc) == ["SET_INCOMPLETE"]
    assert doc["scientific_result"]["status"] == "NO_RESULT" and doc["ci"]["job_fails"] is True


def test_d4_checks_cut_to_one_and_a_probe_left_out_fail_the_experiment(run):
    code, report, _ = run
    first = report["property_checks"]["results"][0]["vector_id"]
    assert _codes(_exp(_without(report, "property_checks", lambda r: r["vector_id"] == first), code)) == \
        ["SET_INCOMPLETE"]
    probe = report["harness_probes"]["results"][0]["vector_id"]
    assert _codes(_exp(_without(report, "harness_probes", lambda r: r["vector_id"] != probe), code)) == \
        ["SET_INCOMPLETE"]


def test_a_result_the_harness_does_not_run_fails_the_experiment(run):
    code, report, _ = run
    bad = copy.deepcopy(report)
    bad["harness_probes"]["results"].append({"vector_id": "HX-INVENTED", "status": "PASS"})
    assert _codes(_exp(bad, code)) == ["SET_INCOMPLETE"]


def test_d5_a_status_the_harness_never_writes_fails_the_experiment(run):
    code, report, _ = run
    bad = copy.deepcopy(report)
    bad["property_checks"]["results"][0]["status"] = "WHATEVER"
    doc = _exp(bad, code)
    assert _codes(doc) == ["STATUS_UNKNOWN"] and doc["ci"]["job_fails"] is True


def test_d6_an_id_given_twice_fails_the_experiment(run):
    code, report, _ = run
    bad = copy.deepcopy(report)
    bad["property_checks"]["results"].append(dict(bad["property_checks"]["results"][0], status="PASS"))
    assert _codes(_exp(bad, code)) == ["DUPLICATE_ID"]


def test_the_statuses_are_the_harness_s_own():
    import runner
    assert set(ES.STATUSES) == {s.value for s in runner.ReportingState}


def test_completeness_is_read_from_the_harness_not_from_the_report(run):
    code, report, _ = run
    ids = ES.expected_ids()
    assert ids is not None
    assert ids["vectors"] == {r["vector_id"] for r in report["results"]}
    assert ids["probes"] == {r["vector_id"] for r in report["harness_probes"]["results"]}
    assert ids["checks"] == {r["vector_id"] for r in report["property_checks"]["results"]}
    doc = _exp(report, code, expected=None)
    assert doc["experiment"]["status"] == "UNQUALIFIED"
    assert any("could not be read" in r for r in doc["experiment"]["reserves"])


def test_a_report_the_tool_cannot_copy_still_gives_a_finished_bundle(run, tmp_path, monkeypatch):
    _, _, path = run

    def refuse(*a, **k):
        raise PermissionError("permission denied")
    monkeypatch.setattr(B.shutil, "copyfile", refuse)
    _bundle(["--report", str(path), "--instrument-exit-code", "0", "--harness-exit-code", "2",
             "--expect-sets", "vectors,probes,checks", "--out", str(tmp_path / "b")])
    exp = json.loads((tmp_path / "b" / "experiment.json").read_text(encoding="utf-8"))
    assert exp["experiment"]["status"] == "FAILED"
    assert _codes(exp) == ["REPORT_UNREADABLE"]
