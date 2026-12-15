#!/usr/bin/env python3
"""Replay an evidence-bounded claim mechanically, at the revision it names.

    replay_claim.py CLAIM.yaml [--out DIR] [--python PYTHON] [--by NAME]
                    [--independent] [--keep-worktree]

1. Checks out the claim's harness revision in a detached git worktree outside
   this repository's tree, without converting line endings, and refuses if
   its tree is not the one the claim names.
2. Runs the claim's instrument check there. An instrument that fails its own
   check gives no replay: REFUSED.
3. Runs the claim's command there, exactly, and builds the bundle with the
   bundle tool of that same revision. A bundle tool that records the
   experiment is given what the replay captured: the instrument check's log
   and exit code, the harness exit code and the sets the command asks for.
   An older one, such as EBC-0001's at e44c7d5, takes none of these options
   and is called without them. The instrument, the harness and the bundle
   tool are the ones frozen with the claim; only this tool and its experiment
   classifier are today's, and the record gives their digests.
4. Refuses a run that is not a completed experiment (tools/evidence_status.py),
   whose report is not bound to that revision with a clean worktree, or whose
   bundle judges the experiment otherwise.
5. Compares every result the claim states with the new report.

Writes DIR/replay.json and the new bundle, then prints the result on its
line `replay`: REPRODUCED (exit 0), NOT_REPRODUCED (exit 1) or REFUSED
(exit 2). A crash also exits 1, and a usage error or a non-empty DIR exits
2, without that line.

A replay is mechanical. Whoever runs it may declare it independent with
--independent; the tool records that declaration and never infers it. A
replay started by the claim's author, or from this repository's CI, is not an
independent reproduction.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_status as ES  # noqa: E402
import check_claims as CC  # noqa: E402
from check_claims import replayed_part_sha256, report_results  # noqa: E402

SCHEMA = "reg-evidence-replay/1"

# Every child Python runs in UTF-8 mode, and what it writes is read as UTF-8.
# On Windows before Python 3.15 a pipe otherwise takes the ANSI code page, and
# the harness's first check mark (U+2713) stops it before it writes its report.
CHILD_ENV = {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
UTF8 = {"encoding": "utf-8", "errors": "replace"}


def child(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, env={**os.environ, **CHILD_ENV}, **UTF8, **kw)


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args, cwd=ROOT, check=True):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, check=check, **UTF8)


def sets_of(command: str):
    words = shlex.split(command)
    return ["vectors"] + [s for flag, s in (("--probes", "probes"), ("--checks", "checks")) if flag in words]


# What the replay captured, for a bundle tool that records the experiment
# (tools/make_evidence_bundle.py since Evidence Lab phase 1). Called without
# them, that tool records an experiment UNQUALIFIED, instrument not run, while
# the replay found it COMPLETED (Codex review of pull request #92, 2 December 2026).
CAPTURED = ("--instrument-log", "--instrument-exit-code", "--harness-exit-code", "--expect-sets")


def bundle_options(python: str, tool: Path, cwd: Path) -> list:
    """The options of CAPTURED that the bundle tool at `tool` takes, read from its own --help."""
    text = child([python, str(tool), "--help"], cwd=cwd).stdout
    return [o for o in CAPTURED if re.search(rf"(?<![\w-]){re.escape(o)}(?![\w-])", text)]


def compare(stated, report) -> list:
    """Each result the claim states, against the new report."""
    observed = report_results(report)
    rows = []
    for r in stated:
        got = observed.get(r["id"])
        rows.append({"id": r["id"], "set": r["set"], "stated": r["status"],
                     "observed": None if got is None else got[1],
                     "same": got == (r["set"], r["status"])})
    return rows


def replay(claim_path: Path, out: Path, python: str, by: str, independent: bool, keep: bool) -> dict:
    claim = yaml.safe_load(claim_path.read_text(encoding="utf-8"))
    exp = claim["experiment"]
    rev, tree = exp["harness"]["revision"], exp["harness"]["tree"]
    out = Path(out).resolve()  # the harness runs in the worktree: a relative path would land there
    out.mkdir(parents=True, exist_ok=True)
    record = {"schema": SCHEMA, "certifying": False, "claim": claim["id"],
              "claim_file_sha256": sha256(claim_path),
              "replayed_part_sha256": replayed_part_sha256(claim), "revision": rev, "tree": tree,
              "command": exp["command"], "instrument_check": exp["instrument_check"],
              "by": by, "independent": {"declared_by_replayer": independent,
                                        "note": "Recorded as declared. The tool never infers independence."},
              "environment": {"python": None, "platform": platform.platform(), "child_env": CHILD_ENV},
              "verifier": {"note": "Today's replay tool, its experiment classifier and the claim checker it "
                                   "reads results with; the harness, its instrument check and the "
                                   "bundle tool are the claim's revision's.",
                           "files": {"tools/replay_claim.py": sha256(Path(__file__)),
                                     "tools/evidence_status.py": sha256(Path(ES.__file__)),
                                     "tools/check_claims.py": sha256(Path(CC.__file__))}},
              "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    def done(result, why, **extra):
        record.update(extra, result=result, why=why,
                      finished_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        (out / "replay.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        return record

    if "--output" in shlex.split(exp["command"]):
        return done("REFUSED", "the claim's command names its own --output; the replay writes the "
                               "report to its record directory")
    if git("cat-file", "-e", f"{rev}^{{commit}}", check=False).returncode != 0:
        git("fetch", "--quiet", "origin", rev, check=False)
        if git("cat-file", "-e", f"{rev}^{{commit}}", check=False).returncode != 0:
            return done("REFUSED", f"revision {rev} is not in this clone and could not be fetched")
    work = Path(tempfile.mkdtemp(prefix=f"replay-{claim['id']}-"))
    wt = work / "harness"
    if keep:
        record["worktree"] = str(wt)
    # The claim's revision may predate .gitattributes (e44c7d5 does): check it out as
    # stored, whatever core.autocrlf says, so that the harness reads, and its report
    # binds, the bytes of the tree the claim names.
    added = git("-c", "core.autocrlf=false", "-c", "core.eol=lf", "worktree", "add", "--detach",
                "--quiet", str(wt), rev, check=False)
    if added.returncode != 0:
        shutil.rmtree(work, ignore_errors=True)
        return done("REFUSED", "could not check out the claim's revision: " + added.stderr.strip())
    try:
        record["environment"]["python"] = child(
            [python, "-c", "import platform; print(platform.python_version())"]).stdout.strip()
        got_tree = git("rev-parse", "HEAD^{tree}", cwd=wt).stdout.strip()
        if got_tree != tree:
            return done("REFUSED", f"tree {got_tree} at {rev} is not the tree {tree} the claim names")
        freeze = child([python, "-m", "pip", "freeze"]).stdout
        (out / "pip-freeze.txt").write_text(freeze, encoding="utf-8")
        record["environment"]["pip_freeze_sha256"] = sha256(out / "pip-freeze.txt")

        instrument = shlex.split(exp["instrument_check"])[1:] + ["-p", "no:cacheprovider"]
        p = child([python, *instrument], cwd=wt)
        (out / "instrument.log").write_text(p.stdout + p.stderr, encoding="utf-8")
        record["instrument_exit_code"] = p.returncode
        if p.returncode != 0:
            return done("REFUSED", "the instrument check failed at the claim's revision: no replay")

        command = shlex.split(exp["command"])[1:] + ["--output", str(out / "report.json")]
        p = child([python, *command], cwd=wt)
        (out / "run.log").write_text(p.stdout + p.stderr, encoding="utf-8")
        record["harness_exit_code"] = p.returncode
        dirty = git("status", "--porcelain", cwd=wt).stdout.strip()
        if dirty:
            return done("REFUSED", "the run left the worktree dirty: " + dirty.splitlines()[0])

        report = None
        if (out / "report.json").is_file():
            try:
                report = json.loads((out / "report.json").read_text(encoding="utf-8"))
            except ValueError:
                report = None
        status = ES.build_experiment(report, None if report is not None else "missing",
                                     instrument_exit_code=0, harness_exit_code=p.returncode,
                                     expect_sets=sets_of(exp["command"]),
                                     expected=ES.expected_ids(wt, python))
        record["experiment"] = status["experiment"]
        record["scientific_result"] = {k: status["scientific_result"][k]
                                       for k in ("status", "conformance_status")}
        if status["experiment"]["status"] != "COMPLETED":
            return done("REFUSED", "the replay is not a completed experiment: " +
                        ", ".join(f["code"] for f in status["experiment"]["failures"]))
        harness = (report.get("evidence_binding") or {}).get("harness") or {}
        if harness.get("revision") != rev or harness.get("worktree_clean") is not True:
            return done("REFUSED", "the report is not bound to the claim's revision with a clean worktree")

        bundle_tool = wt / "tools" / "make_evidence_bundle.py"
        captured = {"--instrument-log": str(out / "instrument.log"),
                    "--instrument-exit-code": str(record["instrument_exit_code"]),
                    "--harness-exit-code": str(record["harness_exit_code"]),
                    "--expect-sets": ",".join(sets_of(exp["command"]))}
        given = bundle_options(python, bundle_tool, wt)
        call = [python, str(bundle_tool), "--report", str(out / "report.json"),
                "--log", str(out / "run.log"), "--out", str(out / "bundle")]
        for option in given:
            call += [option, captured[option]]
        b = child(call, cwd=wt)
        record["bundle"] = {"tool": f"tools/make_evidence_bundle.py at {rev}", "options_given": given,
                            "exit_code": b.returncode,
                            "sha256sums": (out / "bundle" / "SHA256SUMS").read_text(encoding="utf-8")
                            if (out / "bundle" / "SHA256SUMS").is_file() else None}
        if b.returncode != 0:
            return done("REFUSED", "the bundle tool of the claim's revision failed")
        # A bundle tool that records the experiment must find what the replay found.
        judged = out / "bundle" / "experiment.json"
        if judged.is_file():
            try:
                theirs = json.loads(judged.read_text(encoding="utf-8"))["experiment"]["status"]
            except (ValueError, KeyError, TypeError):
                theirs = "unreadable"
            record["bundle"]["experiment"] = theirs
            if theirs != status["experiment"]["status"]:
                return done("REFUSED", f"the bundle built at the claim's revision records the experiment "
                                       f"{theirs}, the replay found it {status['experiment']['status']}")

        rows = compare(claim["evidence"]["results"], report)
        same = all(r["same"] for r in rows)
        return done("REPRODUCED" if same else "NOT_REPRODUCED",
                    f"{sum(r['same'] for r in rows)} of {len(rows)} stated results observed again",
                    comparisons=rows)
    finally:
        if not keep:
            git("worktree", "remove", "--force", str(wt), check=False)
            git("worktree", "prune", check=False)
            shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("claim")
    p.add_argument("--out", default="", help="empty or new directory for the record (default: a temporary one)")
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--by", default="unnamed replayer")
    p.add_argument("--independent", action="store_true",
                   help="declare this replay independent of the claim's author (recorded, not verified)")
    p.add_argument("--keep-worktree", action="store_true")
    args = p.parse_args(argv)
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="replay-out-"))
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        print(f"{out} is not an empty directory: a replay writes its record into an empty or new "
              "directory")
        return 2
    rec = replay(Path(args.claim).resolve(), out, args.python, args.by, args.independent, args.keep_worktree)
    print(f"{rec['claim']}: mechanical replay at {rec['revision'][:7]} (tree {rec['tree'][:8]}), "
          f"Python {rec['environment']['python']}")
    if "instrument_exit_code" in rec:
        print(f"  instrument check ...... {'passed' if rec['instrument_exit_code'] == 0 else 'failed'}")
    if "experiment" in rec:
        print(f"  experiment ............ {rec['experiment']['status']} "
              f"(harness exit code {rec.get('harness_exit_code')})")
        print(f"  scientific result ..... {rec['scientific_result']['status']}")
    for r in rec.get("comparisons", []):
        print(f"  {r['id']:<14} stated {r['stated']:<20} observed {str(r['observed']):<20} "
              f"{'same' if r['same'] else 'DIFFERENT'}")
    print(f"  replay ................ {rec['result']}: {rec['why']}")
    print(f"  independence .......... {'declared by the replayer' if args.independent else 'not declared'}; "
          f"never inferred by this tool")
    print(f"  record ................ {out / 'replay.json'}")
    if args.keep_worktree and rec.get("worktree"):
        print(f"  worktree kept ......... {rec['worktree']} (remove it with git worktree remove)")
    return {"REPRODUCED": 0, "NOT_REPRODUCED": 1}.get(rec["result"], 2)


if __name__ == "__main__":
    sys.exit(main())
