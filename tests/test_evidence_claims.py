"""Evidence-bounded claims: the registered claims, and the rules that refuse a bad one.

Each test below changes one thing in a copy of the register and checks that
tools/check_claims.py refuses it for that reason. The registered claims
themselves must pass. Passing says a claim matches its evidence; it does not
say the claim is true beyond that evidence.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_claims as CC  # noqa: E402
import evidence_status as ES  # noqa: E402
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


@needs_history
def test_a_code_basis_is_read_as_utf8_whatever_the_locale(monkeypatch):
    """Codex review of pull request #92 (2 December 2026): under Windows with a
    Japanese or Chinese ANSI code page, Python decodes a subprocess's text with
    that code page unless the call names an encoding. runner.py at e44c7d5, which
    two code bases of EBC-0001 quote, cannot be decoded as cp932, and the check
    stopped on a UnicodeDecodeError. Here a text-mode subprocess that names no
    encoding decodes as cp932, as on such a Windows."""
    real = subprocess.check_output

    def ansi_code_page(cmd, **kw):
        text = kw.pop("text", None) or kw.pop("universal_newlines", None)
        if text and kw.get("encoding") is None and kw.get("errors") is None:
            return real(cmd, **kw).decode("cp932")
        return real(cmd, **kw, text=True) if text else real(cmd, **kw)

    monkeypatch.setattr(CC.subprocess, "check_output", ansi_code_page)
    errors, line = CC.check_claim(CLAIM, SCHEMA)
    assert errors == [], errors
    assert "matches its evidence" in line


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


def _git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def _claim_at_head(tmp_path) -> Path:
    """A test claim at this checkout's HEAD, whose bundle tool records the experiment.

    It keeps EBC-0001's command, runs one quick test as its instrument check and
    states no result: what these tests look at is the bundle, not a result."""
    claim = yaml.safe_load(CLAIM.read_text(encoding="utf-8"))
    claim["id"] = "EBC-TEST"
    claim["experiment"]["harness"].update(revision=_git("rev-parse", "HEAD"), tree=_git("rev-parse", "HEAD^{tree}"))
    claim["experiment"]["instrument_check"] = ("python -m pytest tests/test_evidence_status.py -q "
                                               "-k test_a_crash_is_not_a_fail")
    claim["evidence"]["results"] = []
    path = tmp_path / "claim.yaml"
    path.write_text(yaml.safe_dump(claim, sort_keys=False), encoding="utf-8")
    return path


def test_the_replay_gives_the_bundle_tool_what_it_captured(tmp_path):
    """Codex review of pull request #92 (2 December 2026): at a revision whose bundle
    tool records the experiment, the replay called it without the exit codes and
    the sets it had captured. replay.json said COMPLETED and REPRODUCED, and the
    bundle's experiment.json UNQUALIFIED, instrument not run: the experiment gate
    failed on that bundle."""
    rec = RC.replay(_claim_at_head(tmp_path), tmp_path / "out", sys.executable, "test", False, False)
    assert rec["result"] == "REPRODUCED", rec["why"]
    assert rec["bundle"]["options_given"] == list(RC.CAPTURED)
    bundle = tmp_path / "out" / "bundle"
    exp = json.loads((bundle / "experiment.json").read_text(encoding="utf-8"))["experiment"]
    assert exp["status"] == rec["experiment"]["status"] == rec["bundle"]["experiment"] == "COMPLETED"
    assert exp["instrument_check"] == "passed" and exp["harness_exit_code"] == rec["harness_exit_code"]
    assert exp["sets_requested"] == ["vectors", "probes", "checks"]
    assert (bundle / "instrument.log").read_bytes() == (tmp_path / "out" / "instrument.log").read_bytes()
    assert ES.main(["gate", str(bundle), "--fail-on", "experiment"]) == 0


def test_the_replay_refuses_a_bundle_that_records_the_experiment_otherwise(tmp_path, monkeypatch):
    """A replay never says REPRODUCED over its own bundle when that bundle records
    another status. Called as before the fix, without what the replay captured,
    the bundle tool of HEAD records UNQUALIFIED."""
    monkeypatch.setattr(RC, "bundle_options", lambda *args: [])
    rec = RC.replay(_claim_at_head(tmp_path), tmp_path / "out", sys.executable, "test", False, False)
    assert rec["result"] == "REFUSED"
    assert rec["why"] == ("the bundle built at the claim's revision records the experiment UNQUALIFIED, "
                          "the replay found it COMPLETED")


@needs_history
def test_the_bundle_tool_of_ebc_0001s_revision_is_called_as_before(tmp_path):
    """EBC-0001's revision predates these options: its bundle tool is given none,
    and writes no experiment.json for the replay to compare."""
    old = tmp_path / "make_evidence_bundle.py"
    old.write_bytes(subprocess.run(["git", "-C", str(ROOT), "show", f"{REVISION}:tools/make_evidence_bundle.py"],
                                   capture_output=True, check=True).stdout)
    assert RC.bundle_options(sys.executable, old, tmp_path) == []
    assert RC.bundle_options(sys.executable, ROOT / "tools" / "make_evidence_bundle.py", ROOT) == list(RC.CAPTURED)


# runner.build_evidence_binding of the claim's revision (runner.py at e44c7d5) hashes
# every file of its worktree whose path has none of these names as a part, at any
# depth, in the order sorted() gives its Path objects.
_NOT_IN_THE_SOURCE_DIGEST = {".git", "results", "__pycache__", ".venv", ".pytest_cache"}


def _source_tree_sha256(rev: str, path_type) -> str:
    """The harness source digest of `rev`, a revision of regular files without
    .gitattributes (as e44c7d5), from its blobs as stored, with the files in the
    order sorted() gives `path_type` objects. PurePosixPath compares paths
    case-sensitively, PureWindowsPath case-insensitively, and the runner sorts Path,
    which is one or the other: the same bytes give one digest per platform order.
    Any other kind of revision makes it fail, rather than give a digest the runner
    would not."""
    listing = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "-r", "-z", "--full-tree", rev],
                             capture_output=True, check=True).stdout
    shas = {}
    for entry in filter(None, listing.split(b"\0")):
        meta, name = entry.split(b"\t", 1)
        mode, kind, sha = meta.decode().split()
        path = name.decode("utf-8")
        if kind == "blob" and not _NOT_IN_THE_SOURCE_DIGEST & set(PurePosixPath(path).parts):
            assert mode in ("100644", "100755"), f"{path}: mode {mode}, its checkout is not its blob"
            assert PurePosixPath(path).name != ".gitattributes", f"{path}: its checkout may convert"
            shas[path] = sha
    out = subprocess.run(["git", "-C", str(ROOT), "cat-file", "--batch"],
                         input="".join(sha + "\n" for sha in shas.values()).encode(),
                         capture_output=True, check=True).stdout
    blobs, at = {}, 0
    for path in shas:
        eol = out.index(b"\n", at)
        _, what, size = out[at:eol].split()
        assert what == b"blob", out[at:eol]
        blobs[path] = out[eol + 1:eol + 1 + int(size)]
        at = eol + 1 + int(size) + 1
    assert at == len(out)
    digest = hashlib.sha256()
    for path in sorted(blobs, key=path_type):
        name = path.encode("utf-8")
        digest.update(len(name).to_bytes(8, "big"))
        digest.update(name)
        digest.update(len(blobs[path]).to_bytes(8, "big"))
        digest.update(blobs[path])
    return digest.hexdigest()


def _bundle_binding():
    bundle = ROOT / yaml.safe_load(CLAIM.read_text(encoding="utf-8"))["evidence"]["bundle"]["path"]
    return json.loads((bundle / "report.json").read_text(encoding="utf-8"))["evidence_binding"]


@needs_history
def test_the_harness_source_digest_depends_on_the_platforms_path_order():
    """On a Windows 11 laptop at 295c91d, every replay bound the harness to a source
    digest beginning c311b1fa, where the committed bundle, made under Linux, binds
    a7a3354b. From the revision's blobs as stored, the POSIX order gives the bundle's
    digest and the Windows order one beginning c311b1fa: the same bytes, in two
    orders. PureWindowsPath compares paths case-insensitively, so CHANGELOG.md comes
    after anchors/README.md in its order and before it in the POSIX one."""
    assert _source_tree_sha256(REVISION, PurePosixPath) == _bundle_binding()["harness"]["source_tree_sha256"]
    # Only c311b1fa was read on Windows; the rest of this value is computed here, from
    # the revision's blobs, not observed.
    assert _source_tree_sha256(REVISION, PureWindowsPath) == (
        "c311b1fa2264c27bb08142c6003678a11ef132548711b6235083ee103f5a41ef")


@needs_history
def test_the_replay_checks_out_the_claims_revision_as_stored_whatever_core_autocrlf_says(tmp_path, monkeypatch):
    """The claim's revision predates .gitattributes. Under core.autocrlf=true, the
    default of Git for Windows, its worktree was checked out with CRLF, and the
    report bound the harness to RFC and source digests that are not the repository's.
    GIT_CONFIG_COUNT adds the setting and keeps the rest of the git configuration.
    The source digest is compared with the one this platform's path order gives the
    revision's blobs, not with the bundle's, which holds the POSIX order's."""
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.autocrlf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")
    rec = RC.replay(CLAIM, tmp_path / "out", sys.executable, "test", False, False)
    assert rec["result"] == "REPRODUCED", rec["why"]
    got = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))["evidence_binding"]
    want = _bundle_binding()
    assert got["specification_sha256"] == want["specification_sha256"]
    assert got["harness"]["revision"] == want["harness"]["revision"]
    assert got["harness"]["source_tree_sha256"] == _source_tree_sha256(REVISION, Path)


# --- cubic review of pull request #92, 15 December 2026 (P1 and P2 on 3e9f561) -------------
# Each test below reproduces one demonstration of the qualification file of that review
# (D1 to D6): the checker at 3e9f561 accepted every one of these claims.

CASE = "evidence-lab/cases/EBC-0001"
BUNDLE = f"{CASE}/run-e44c7d5-py312/bundle"


def _resum(directory: Path, nested: bool = False):
    """Rewrite a SHA256SUMS as the author of a claim could: what is tested is the rule, not the digest."""
    files = sorted(p for p in (directory.rglob("*") if nested else directory.iterdir())
                   if p.is_file() and p != directory / "SHA256SUMS" and "__pycache__" not in p.parts)
    (directory / "SHA256SUMS").write_text(
        "".join(f"{CC.sha256(p)}  {p.relative_to(directory).as_posix()}\n" for p in files), encoding="utf-8")


def test_d1a_replays_cited_by_a_comparison_file_do_not_establish_a_statement(lab):
    def traces_only(c):
        c["challenge"]["mechanical_replays"] = [r for r in c["challenge"]["mechanical_replays"]
                                                if not r["record"].endswith("replay.json")]
    _has(lab(traces_only), "an established statement needs at least one reproduced mechanical replay")


def test_d1b_any_existing_file_declared_reproduced_is_a_trace_not_a_replay(lab):
    def readme(c):
        c["challenge"]["mechanical_replays"] = [
            {"by": "anyone", "at": "2026-12-15T00:00:00Z", "revision": REVISION, "environment": "none",
             "result": "REPRODUCED", "independent": False, "record": f"{CASE}/README.md"}]
    _has(lab(readme), "an established statement needs at least one reproduced mechanical replay")


def _replay_json(root: Path) -> Path:
    return root / CASE / "replay-e44c7d5-py312" / "replay.json"


def test_a_replay_record_of_an_experiment_that_did_not_complete_is_not_verified(lab):
    rec = _replay_json(lab.root)
    data = json.loads(rec.read_text(encoding="utf-8"))
    data["experiment"]["status"] = "FAILED"
    rec.write_text(json.dumps(data, indent=2), encoding="utf-8")
    _resum(lab.root / CASE, nested=True)
    errors = lab()
    _has(errors, "its experiment is FAILED, not COMPLETED")
    _has(errors, "an established statement needs at least one reproduced mechanical replay")


def test_a_replay_record_is_read_against_its_own_bundle(lab):
    rec = _replay_json(lab.root)
    data = json.loads(rec.read_text(encoding="utf-8"))
    data["comparisons"] = data["comparisons"][:1]
    rec.write_text(json.dumps(data, indent=2), encoding="utf-8")
    _resum(lab.root / CASE, nested=True)
    _has(lab(), "its comparisons are not the claim's stated results")

    report = lab.root / CASE / "replay-e44c7d5-py312" / "bundle" / "report.json"
    report.write_bytes(report.read_bytes().replace(b'"FAIL"', b'"PASS"'))
    _has(lab(), "report.json does not match its SHA256SUMS digest")


def test_d2_a_bundle_outside_the_repository_is_refused(lab, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "bundle"
    shutil.copytree(lab.root / BUNDLE, outside)

    def absolute(c):
        c["evidence"]["bundle"]["path"] = str(outside)
    _has(lab(absolute), "is not a relative path inside the repository")

    def up(c):
        c["evidence"]["bundle"]["path"] = "../" + outside.parent.name + "/bundle"
    _has(lab(up), "is not a relative path inside the repository")

    def cited(c):
        c["evidence"]["files"][0]["path"] = str(outside / "report.json")
    _has(lab(cited), "cited file")


def test_d2_a_link_that_leads_out_is_refused(lab, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (outside / "x.txt").write_text("x", encoding="utf-8")
    link = lab.root / CASE / "link.txt"
    try:
        link.symlink_to(outside / "x.txt")
    except (OSError, NotImplementedError):
        pytest.skip("this platform cannot create a symbolic link")
    _has(lab(), "case file link.txt is a link")

    def cited(c):
        c["evidence"]["files"].append({"path": f"{CASE}/link.txt", "sha256": CC.sha256(outside / "x.txt"),
                                        "what": "a file reached through a link"})
    _has(lab(cited), "leads out of the repository through a link")


def test_d3_a_bundle_whose_experiment_failed_is_refused(lab):
    bundle = lab.root / BUNDLE
    (bundle / "experiment.json").write_text(json.dumps(
        {"schema": "reg-evidence-experiment/1", "certifying": False,
         "experiment": {"status": "FAILED", "failures": [{"code": "INSTRUMENT_FAILED", "text": "x"}]},
         "scientific_result": {"status": "NO_RESULT"}}), encoding="utf-8")
    _resum(bundle)
    _resum(lab.root / CASE, nested=True)
    _has(lab(), "the bundle records the experiment FAILED")


def test_a_bundle_without_experiment_json_needs_a_verified_replay_of_a_completed_experiment(lab):
    def traces_only(c):
        c["challenge"]["mechanical_replays"] = [r for r in c["challenge"]["mechanical_replays"]
                                                if not r["record"].endswith("replay.json")]
    _has(lab(traces_only), "the bundle has no experiment.json and no verified replay record")


def test_d6_a_result_id_given_twice_is_refused():
    report = {"results": [{"vector_id": "C1", "status": "PASS"}],
              "property_checks": {"results": [{"vector_id": "PX-1", "status": "FAIL"},
                                              {"vector_id": "PX-1", "status": "PASS"}]}}
    errors = []
    assert CC.report_results(report, errors)["PX-1"] == ("checks", "FAIL")
    assert errors == ["the report gives result PX-1 twice"]


def test_the_case_directory_is_required(lab):
    def other(c):
        c["id"] = "EBC-0002"
    _has(lab(other), "case directory evidence-lab/cases/EBC-0002 does not exist")


def test_independence_needs_the_third_partys_bundle_in_the_case_directory(lab):
    def accepted_elsewhere(c):
        c["challenge"]["independent_reproduction"]["reports"].append(
            {"by": "a third party", "relation": "third_party", "at": "2026-12-15T00:00:00Z",
             "result": "REPRODUCED", "bundle_sha256": "1" * 64, "link": "x", "accepted_by": "a maintainer"})
        c["challenge"]["independent_reproduction"]["status"] = "ESTABLISHED"
    _has(lab(accepted_elsewhere), "no accepted third-party report has its bundle in the case directory")


def test_a_time_that_does_not_exist_is_refused(lab):
    def impossible(c):
        c["challenge"]["mechanical_replays"][0]["at"] = "2026-13-45T25:61:61Z"
    _has(lab(impossible), "2026-13-45T25:61:61Z is not a real time")


@pytest.mark.parametrize("text", ["Its pass count is a score of 15.", "The kernel satisfies EGP-01.",
                                  "The kernel violates RFC-4."])
def test_wordings_of_claims_md_a_pattern_can_catch_are_refused(lab, text):
    def say(c):
        c["claim"]["statements"][0]["text"] += " " + text
    _has(lab(say), "S1: wording forbidden by CLAIMS.md")


def test_the_replay_tool_refuses_an_output_path_that_is_a_file(tmp_path, capsys):
    target = tmp_path / "a-file"
    target.write_text("x", encoding="utf-8")
    assert RC.main([str(CLAIM), "--out", str(target)]) == 2
    assert "is not an empty directory" in capsys.readouterr().out


@pytest.mark.parametrize("field,value,message", [
    (("evidence_binding", "harness", "revision"), "0" * 40, "the bundle was produced by harness"),
    (("evidence_binding", "harness", "worktree_clean"), False, "the bundle's harness worktree was not clean"),
    (("evidence_binding", "subject", "revision"), "0" * 40, "the bundle's subject revision is"),
])
def test_a_replay_bundle_bound_to_another_experiment_is_not_verified(lab, field, value, message):
    """Codex review of pull request #92 on e0de5fa (16 December 2026): the replay's own bundle
    was read for its results but not for its binding."""
    bundle = lab.root / CASE / "replay-e44c7d5-py312" / "bundle"
    report = json.loads((bundle / "report.json").read_text(encoding="utf-8"))
    node = report
    for key in field[:-1]:
        node = node.setdefault(key, {})
    node[field[-1]] = value
    (bundle / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    _resum(bundle)
    rec = _replay_json(lab.root)
    data = json.loads(rec.read_text(encoding="utf-8"))
    data["bundle"]["sha256sums"] = (bundle / "SHA256SUMS").read_text(encoding="utf-8")
    rec.write_text(json.dumps(data, indent=2), encoding="utf-8")
    _resum(lab.root / CASE, nested=True)
    errors = lab()
    _has(errors, f"replay record {CASE}/replay-e44c7d5-py312/replay.json: {message}")
    _has(errors, "an established statement needs at least one reproduced mechanical replay")


@pytest.mark.parametrize("change", [
    lambda r: r.__setitem__("evidence_binding", ["not", "a", "mapping"]),
    lambda r: r["evidence_binding"].__setitem__("harness", "x"),
    lambda r: r.__setitem__("port", 7),
    lambda r: r["property_checks"]["results"].append("x"),
])
def test_a_malformed_replay_report_is_an_error_not_a_crash(lab, change):
    """cubic review of pull request #92 on be8f346 (16 December 2026)."""
    bundle = lab.root / CASE / "replay-e44c7d5-py312" / "bundle"
    report = json.loads((bundle / "report.json").read_text(encoding="utf-8"))
    change(report)
    (bundle / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    _resum(bundle)
    rec = _replay_json(lab.root)
    data = json.loads(rec.read_text(encoding="utf-8"))
    data["bundle"]["sha256sums"] = (bundle / "SHA256SUMS").read_text(encoding="utf-8")
    rec.write_text(json.dumps(data, indent=2), encoding="utf-8")
    _resum(lab.root / CASE, nested=True)
    _has(lab(), "an established statement needs at least one reproduced mechanical replay")


def test_a_bundle_report_that_is_not_an_object_is_refused(lab):
    bundle = lab.root / BUNDLE
    (bundle / "report.json").write_text("[1, 2]", encoding="utf-8")
    _resum(bundle)
    _resum(lab.root / CASE, nested=True)
    _has(lab(), "report.json is not a JSON object")


@pytest.mark.parametrize("change,message", [
    (lambda r: r["property_checks"].__setitem__("results", {"PX-CT-R3-001": "FAIL"}),
     "the report's property_checks.results is not a list of results"),
    (lambda r: r.__setitem__("property_checks", [1]), "the report's property_checks is not a mapping"),
    (lambda r: r.__setitem__("results", "C1 PASS"), "the report's results is not a list of results"),
])
def test_a_result_list_of_another_form_is_an_error_not_an_empty_set(lab, change, message):
    """cubic review of pull request #92 on 4530449 (16 December 2026, P1): read as empty, a malformed
    list hid its FAILs from the completeness rule."""
    bundle = lab.root / BUNDLE
    report = json.loads((bundle / "report.json").read_text(encoding="utf-8"))
    change(report)
    (bundle / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    _resum(bundle)
    _resum(lab.root / CASE, nested=True)
    _has(lab(), message)


def test_a_block_the_run_did_not_ask_for_may_be_absent():
    errors = []
    assert CC.report_results({"results": [{"vector_id": "C1", "status": "PASS"}]}, errors) == {"C1": ("vectors", "PASS")}
    assert errors == []
