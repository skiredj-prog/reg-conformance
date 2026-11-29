"""Evidence-bounded claims: the registered claims, and the rules that refuse a bad one.

Each test below changes one thing in a copy of the register and checks that
tools/check_claims.py refuses it for that reason. The registered claims
themselves must pass. Passing says a claim matches its evidence; it does not
say the claim is true beyond that evidence.
"""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_claims as CC  # noqa: E402
import replay_claim as RC  # noqa: E402

SCHEMA = json.loads(CC.SCHEMA.read_text(encoding="utf-8"))
CLAIM = ROOT / "evidence-lab" / "claims" / "EBC-0001.yaml"
REVISION = yaml.safe_load(CLAIM.read_text(encoding="utf-8"))["experiment"]["harness"]["revision"]


def _in_clone(rev: str) -> bool:
    return subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{rev}^{{commit}}"],
                          capture_output=True).returncode == 0


needs_history = pytest.mark.skipif(not _in_clone(REVISION),
                                   reason=f"{REVISION[:7]} is not in this clone (shallow clone?)")


@pytest.fixture
def lab(tmp_path):
    """A copy of the register, and a function that checks one changed claim in it."""
    shutil.copytree(ROOT / "evidence-lab", tmp_path / "evidence-lab")
    base = yaml.safe_load(CLAIM.read_text(encoding="utf-8"))

    def check(change=None):
        claim = copy.deepcopy(base)
        if change:
            change(claim)
        path = tmp_path / "evidence-lab" / "claims" / "EBC-0001.yaml"
        path.write_text(yaml.safe_dump(claim, sort_keys=False, allow_unicode=True), encoding="utf-8")
        return CC.check_claim(path, SCHEMA, root=tmp_path)[0]

    check.root = tmp_path
    return check


def _has(errors, text):
    assert any(text in e for e in errors), errors


@needs_history
def test_every_registered_claim_matches_its_evidence():
    paths = sorted(CC.CLAIMS.glob("EBC-*.yaml"))
    assert paths
    for path in paths:
        errors, line = CC.check_claim(path, SCHEMA)
        assert errors == [], errors
        assert "matches its evidence" in line


@needs_history
def test_the_copy_used_below_passes_unchanged(lab):
    assert lab() == []


def test_a_tampered_bundle_is_refused(lab):
    report = lab.root / "evidence-lab/cases/EBC-0001/run-e44c7d5-py312/bundle/report.json"
    report.write_bytes(report.read_bytes().replace(b'"PASS"', b'"PASS" ', 1))
    _has(lab(), "report.json does not match its SHA256SUMS digest")


def test_a_file_slipped_into_the_bundle_is_refused(lab):
    (lab.root / "evidence-lab/cases/EBC-0001/run-e44c7d5-py312/bundle/extra.txt").write_text("x")
    _has(lab(), "bundle file extra.txt is not listed in SHA256SUMS")


def test_an_omitted_negative_result_is_refused(lab):
    def drop(c):
        c["claim"]["counterexamples"] = []
    _has(lab(drop), "negative result omitted: PX-CT-R3-001")


def test_a_counterexample_that_is_not_a_fail_is_refused(lab):
    def add(c):
        c["claim"]["counterexamples"].append({"id": "C1", "input": "x", "observed": "x", "expected": "x"})
    _has(lab(add), "counterexample C1 is not a FAIL in the bundle")


def test_a_stated_result_must_be_the_reports(lab):
    def lie(c):
        c["evidence"]["results"][0]["status"] = "FAIL"
    _has(lab(lie), "result C1: the claim says vectors FAIL, the report says vectors PASS")


def test_a_statement_needs_scope_refuter_and_limit(lab):
    for key in ("scope", "refuter", "limit"):
        def drop(c, key=key):
            del c["claim"]["statements"][0][key]
        _has(lab(drop), f"'{key}' is a required property")


def test_a_statement_with_a_status_needs_a_basis(lab):
    def bare(c):
        c["claim"]["statements"][0]["basis"] = []
    _has(lab(bare), "S1: a statement that is established needs a basis")


def test_the_claim_cannot_call_itself_certifying_or_normative(lab):
    for key in ("certifying", "normative"):
        def flip(c, key=key):
            c[key] = True
        _has(lab(flip), "False was expected")


def test_forbidden_wording_is_refused(lab):
    def boast(c):
        c["claim"]["statements"][0]["text"] += " The kernel is REG-conformant."
    _has(lab(boast), "S1: wording forbidden by CLAIMS.md")


def test_a_cited_file_must_have_its_digest(lab):
    (lab.root / "evidence-lab/cases/EBC-0001/COMPARISON-py312-py313.txt").write_text("edited\n")
    _has(lab(), "cited file evidence-lab/cases/EBC-0001/COMPARISON-py312-py313.txt does not match its digest")


@needs_history
def test_a_code_basis_must_quote_the_line_it_names(lab):
    def misquote(c):
        s4 = next(s for s in c["claim"]["statements"] if s["id"] == "S4")
        s4["basis"][0] = s4["basis"][0].replace('"invalid"', '"revoked"')
    _has(lab(misquote), "does not contain the quoted text")


def test_a_prediction_frozen_after_the_run_is_refused(lab):
    def late(c):
        c["hypothesis"]["prediction"]["frozen_at"] = "2026-11-29T23:59:59Z"
    _has(lab(late), "not before the run")


def test_an_edited_prediction_is_refused(lab):
    pred = lab.root / "evidence-lab/cases/EBC-0001/PREDICTIONS-GELEES-C1.md"
    pred.write_text(pred.read_text(encoding="utf-8") + "\nP11 (added after the run).\n", encoding="utf-8")
    _has(lab(), "the prediction file is missing or does not match its digest")


def test_established_needs_a_reproduced_replay(lab):
    def none(c):
        c["challenge"]["mechanical_replays"] = []
    _has(lab(none), "an established statement needs at least one reproduced mechanical replay")


def test_independence_is_never_inferred(lab):
    def claim_it(c):
        c["challenge"]["independent_reproduction"]["status"] = "ESTABLISHED"
    _has(lab(claim_it), "ESTABLISHED without an accepted third-party report")

    def by_the_author(c):
        c["challenge"]["independent_reproduction"]["reports"].append(
            {"by": "the author's assistant", "relation": "author_assistant", "at": "2026-11-29T21:00:00Z",
             "result": "REPRODUCED", "bundle_sha256": "0" * 64, "link": "x", "accepted_by": "the author"})
        c["challenge"]["independent_reproduction"]["status"] = "ESTABLISHED"
    errors = lab(by_the_author)
    _has(errors, "is not independent: it belongs in mechanical_replays")
    _has(errors, "ESTABLISHED without an accepted third-party report")


def test_a_mechanical_replay_cannot_be_declared_independent(lab):
    def declare(c):
        c["challenge"]["mechanical_replays"][0]["independent"] = True
    _has(lab(declare), "False was expected")


def test_an_upheld_challenge_requalifies_the_statement(lab):
    def uphold(c):
        c["challenge"]["challenges"].append(
            {"id": "CH-1", "kind": "method", "opened_at": "2026-11-29T21:00:00Z", "statements": ["S1"],
             "state": "UPHELD", "decided_by": "the project owner", "decision": "x"})
    _has(lab(uphold), "S1: an upheld challenge names it; it cannot stay established")


def test_a_decided_challenge_names_who_decided(lab):
    def undecided(c):
        c["challenge"]["challenges"].append(
            {"id": "CH-1", "kind": "scope", "opened_at": "2026-11-29T21:00:00Z", "statements": ["S3"],
             "state": "REJECTED"})
    _has(lab(undecided), "challenge CH-1 is REJECTED without decided_by")


def _json_replays(claim):
    return [r for r in claim["challenge"]["mechanical_replays"] if r["record"].endswith("replay.json")]


def test_a_replay_record_is_tied_to_the_claim_as_it_stands(lab):
    base = yaml.safe_load(CLAIM.read_text(encoding="utf-8"))
    if not _json_replays(base):
        pytest.skip("no replay record written by tools/replay_claim.py is registered yet")

    def other_command(c):
        c["experiment"]["command"] += " --strict"
    _has(lab(other_command), "the claim's experiment or stated results changed since this replay")

    def other_result(c):
        _json_replays(c)[0]["result"] = "NOT_REPRODUCED"
    _has(lab(other_result), "gives REPRODUCED, the entry says NOT_REPRODUCED")


def test_the_replay_comparator_reports_each_stated_result():
    report = {"results": [{"vector_id": "C1", "status": "PASS"}],
              "property_checks": {"results": [{"vector_id": "PX-CT-R3-001", "status": "PASS"}]}}
    rows = RC.compare([{"id": "C1", "set": "vectors", "status": "PASS"},
                       {"id": "PX-CT-R3-001", "set": "checks", "status": "FAIL"},
                       {"id": "HX-1", "set": "probes", "status": "PASS"}], report)
    assert [(r["id"], r["observed"], r["same"]) for r in rows] == [
        ("C1", "PASS", True), ("PX-CT-R3-001", "PASS", False), ("HX-1", None, False)]


def test_the_replay_tool_refuses_a_command_that_names_its_own_output(tmp_path):
    claim = yaml.safe_load(CLAIM.read_text(encoding="utf-8"))
    claim["experiment"]["command"] += " --output elsewhere.json"
    path = tmp_path / "claim.yaml"
    path.write_text(yaml.safe_dump(claim, sort_keys=False), encoding="utf-8")
    rec = RC.replay(path, tmp_path / "out", sys.executable, "test", False, False)
    assert rec["result"] == "REFUSED" and "--output" in rec["why"]
    assert rec["independent"]["declared_by_replayer"] is False
    assert json.loads((tmp_path / "out" / "replay.json").read_text(encoding="utf-8"))["result"] == "REFUSED"


@needs_history
def test_the_replay_tool_writes_a_relative_record_directory_outside_the_worktree(tmp_path, monkeypatch):
    """A relative --out once made the harness write its report inside the worktree."""
    monkeypatch.chdir(tmp_path)
    rec = RC.replay(CLAIM, Path("rel-out"), sys.executable, "test", False, False)
    assert rec["result"] == "REPRODUCED", rec["why"]
    assert (tmp_path / "rel-out" / "report.json").is_file()
    assert (tmp_path / "rel-out" / "bundle" / "SHA256SUMS").is_file()


@needs_history
def test_the_replay_runs_its_children_in_utf8_whatever_the_pipe_encoding(tmp_path, monkeypatch):
    """On Windows before Python 3.15 a pipe takes the ANSI code page: the harness
    stopped at its first check mark and the replay was REFUSED (REPORT_MISSING).
    PYTHONIOENCODING=cp1252 gives the children that pipe encoding on any platform."""
    monkeypatch.setenv("PYTHONIOENCODING", "cp1252")
    monkeypatch.delenv("PYTHONUTF8", raising=False)
    rec = RC.replay(CLAIM, tmp_path / "out", sys.executable, "test", False, False)
    assert rec["result"] == "REPRODUCED", rec["why"]
    assert rec["environment"]["child_env"] == {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


@needs_history
def test_the_replay_checks_out_the_claims_revision_as_stored_whatever_core_autocrlf_says(tmp_path, monkeypatch):
    """The claim's revision predates .gitattributes. Under core.autocrlf=true, the
    default of Git for Windows, its worktree was checked out with CRLF, and the
    report bound the harness to RFC and source digests that are not the repository's.
    GIT_CONFIG_COUNT adds the setting and keeps the rest of the git configuration."""
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.autocrlf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")
    rec = RC.replay(CLAIM, tmp_path / "out", sys.executable, "test", False, False)
    assert rec["result"] == "REPRODUCED", rec["why"]
    bundle = ROOT / yaml.safe_load(CLAIM.read_text(encoding="utf-8"))["evidence"]["bundle"]["path"]
    got, want = (json.loads((d / "report.json").read_text(encoding="utf-8"))["evidence_binding"]
                 for d in (tmp_path / "out", bundle))
    assert got["specification_sha256"] == want["specification_sha256"]
    assert got["harness"]["source_tree_sha256"] == want["harness"]["source_tree_sha256"]
