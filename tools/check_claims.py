#!/usr/bin/env python3
"""Check evidence-bounded claims against the evidence they cite.

    check_claims.py [CLAIM.yaml ...]      default: every evidence-lab/claims/EBC-*.yaml

A claim passes only if all of the following hold. Each rule is mechanical: it
reads files and git objects, and never takes the claim's word for anything.

 1. It validates against evidence-lab/schema/evidence-bounded-claim-v1.schema.json,
    and every time it gives is a real UTC time.
 2. Every path it names is relative and stays inside the repository: no absolute
    path, no `..`, no link that leads out. Its case directory,
    evidence-lab/cases/<id>/, exists. Its bundle is intact: SHA256SUMS verifies,
    and lists every file of the bundle. So does the SHA256SUMS of the case
    directory, over every file under it, raw runs and replays included. Neither
    holds a link.
 3. The bundle is bound to what the claim names: harness revision with a clean
    worktree, subject revision, evidence level, port. Its experiment.json says
    the experiment is COMPLETED. A bundle older than experiment.json is accepted
    only with a verified replay record (rule 8) of a completed experiment.
 4. Every result the claim states is the one the bundle's report gives, and the
    report gives no result id twice.
 5. Negative results are complete: every FAIL in the report is one of the
    claim's counterexamples, and every INCONCLUSIVE is listed.
 6. Every file it cites has the digest it states, and every code basis quotes
    the line it names, at the revision it names.
 7. A prediction said to be written before the run was frozen before the
    report's own timestamp, and has the digest stated.
 8. A statement other than `not_established` has a basis; an `established`
    statement needs at least one verified replay record of the claim that
    reproduced it. A replay record is a replay.json written by
    tools/replay_claim.py; it is verified when it is of this claim's experiment
    and stated results as they stand, gives the result the claim records, was
    not declared independent, ran a completed experiment, compares every stated
    result with what its own bundle's report gives, and that bundle is intact.
    A replay cited by another file (a comparison, a note) is kept as a trace and
    counts for nothing: its result is only what the claim says.
 9. Independence is never inferred: ESTABLISHED needs an accepted report from a
    third party whose bundle is a file of the case directory with the digest
    the report states, and nothing the claim's author ran counts as one.
10. No title or statement uses a wording of CLAIMS.md that a pattern can catch
    (certification, a score, a subject that satisfies or violates), and a
    statement that an upheld challenge names cannot stay `established` or
    `supported`. The other wordings CLAIMS.md forbids are a reader's to catch.

Exit 0 when every claim passes, 1 otherwise. Passing says the claim matches its
evidence. It does not say the claim is true beyond that evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "evidence-lab" / "schema" / "evidence-bounded-claim-v1.schema.json"
CLAIMS = ROOT / "evidence-lab" / "claims"
FORBIDDEN = re.compile(r"(?i)\bREG[- ](conformant|certified|compliant)\b|\bcertified\b|\bcertifies\b"
                       r"|\bscores?\b|\bsatisf(?:y|ies|ied|ying)\b|\bviolat(?:e|es|ed|ing)\b")
UTC = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
CODE = re.compile(r"^code:(?P<path>[^@]+)@(?P<rev>[0-9a-f]{7,40})#L(?P<line>\d+)=(?P<text>.+)$")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inside(root: Path, ref: str, what: str, errors: list):
    """root/ref when `ref` is a relative path that stays under `root`, links resolved; else None.

    A claim names its evidence by paths. An absolute path, a `..` or a link that
    leads out would let a file outside the repository stand as its evidence
    (cubic review of pull request #92, 15 December 2026).
    """
    if not isinstance(ref, str) or not ref or "\\" in ref or PurePosixPath(ref).is_absolute() \
            or PureWindowsPath(ref).drive or ".." in PurePosixPath(ref).parts:
        errors.append(f"{what} {ref!r} is not a relative path inside the repository")
        return None
    path = root / ref
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        errors.append(f"{what} {ref} leads out of the repository through a link")
        return None
    return path


def bad_times(node, where="") -> list:
    """Every string in the shape of a UTC time that is not a real one."""
    if isinstance(node, dict):
        return [x for k, v in node.items() for x in bad_times(v, f"{where}/{k}")]
    if isinstance(node, list):
        return [x for i, v in enumerate(node) for x in bad_times(v, f"{where}/{i}")]
    if isinstance(node, str) and UTC.match(node):
        try:
            datetime.strptime(node, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            return [f"{where or '(top)'}: {node} is not a real time"]
    return []


def replayed_part_sha256(claim: dict) -> str:
    """Digest of what a replay depends on: the claim's id, experiment and stated results.

    The challenge block grows as replays are recorded and statements may be
    requalified; neither changes what is replayed, so neither is in the digest.
    """
    part = {"id": claim["id"], "experiment": claim["experiment"], "results": claim["evidence"]["results"]}
    return hashlib.sha256(json.dumps(part, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def binding_errors(report: dict, exp: dict) -> list:
    """Where a bundle's report is not bound to the claim's experiment (rule 3)."""
    def mapping(value):
        # A report is data: a field of another form is a mismatch, never a crash (cubic
        # review of pull request #92 on be8f346, 16 December 2026).
        return value if isinstance(value, dict) else {}

    out = []
    binding = mapping(report.get("evidence_binding"))
    harness = mapping(binding.get("harness"))
    subject = mapping(binding.get("subject"))
    if harness.get("revision") != exp["harness"]["revision"]:
        out.append(f"the bundle was produced by harness {harness.get('revision')}, "
                   f"not {exp['harness']['revision']}")
    if harness.get("worktree_clean") is not True:
        out.append("the bundle's harness worktree was not clean")
    if subject.get("revision") != exp["subject"]["revision"]:
        out.append(f"the bundle's subject revision is {subject.get('revision')}, "
                   f"not {exp['subject']['revision']}")
    if report.get("evidence_level") != exp["subject"]["evidence_level"]:
        out.append(f"the bundle's evidence level is {report.get('evidence_level')}")
    if mapping(report.get("port")).get("spec") != exp["port"]:
        out.append(f"the bundle's port is {mapping(report.get('port')).get('spec')}")
    return out


def check_replay_record(entry: dict, claim: dict, path: Path, errors: list) -> bool:
    """A replay.json written by tools/replay_claim.py, against the entry that cites it.

    True when the record is verified: it is of this claim as it stands, its
    result is the entry's, and, for a reproduction, it ran a completed
    experiment whose own bundle, intact and bound to the claim's experiment like
    the claim's bundle (rule 3), gives every stated result. The result
    is recomputed from that bundle, never taken from the record.
    """
    name = entry["record"]
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        errors.append(f"replay record {name} is not JSON")
        return False
    before = len(errors)
    if rec.get("schema") != "reg-evidence-replay/1":
        errors.append(f"replay record {name} is not a reg-evidence-replay/1 record")
        return False
    if rec.get("claim") != claim["id"]:
        errors.append(f"replay record {name} replays {rec.get('claim')}, not {claim['id']}")
    if rec.get("revision") != entry["revision"]:
        errors.append(f"replay record {name} is at {rec.get('revision')}, the entry says {entry['revision']}")
    if rec.get("result") != entry["result"]:
        errors.append(f"replay record {name} gives {rec.get('result')}, the entry says {entry['result']}")
    if rec.get("replayed_part_sha256") != replayed_part_sha256(claim):
        errors.append(f"replay record {name}: the claim's experiment or stated results changed since "
                      "this replay")
    if (rec.get("independent") or {}).get("declared_by_replayer") is not False:
        errors.append(f"replay record {name} is declared independent: an independent reproduction "
                      "goes in independent_reproduction, with its report")
    if len(errors) != before or rec.get("result") != "REPRODUCED":
        return len(errors) == before
    if (rec.get("experiment") or {}).get("status") != "COMPLETED":
        errors.append(f"replay record {name}: its experiment is "
                      f"{(rec.get('experiment') or {}).get('status')}, not COMPLETED")
        return False
    bundle = path.parent / "bundle"
    sub = []
    report = check_bundle(bundle, sub) if bundle.is_dir() else None
    if not bundle.is_dir():
        sub.append("it has no bundle beside it")
    elif (bundle / "SHA256SUMS").is_file() and \
            (bundle / "SHA256SUMS").read_text(encoding="utf-8") != (rec.get("bundle") or {}).get("sha256sums"):
        sub.append("its bundle is not the one it recorded")
    if report is not None:
        # The replay's own bundle is bound to the claim's experiment like the claim's bundle
        # (Codex review of pull request #92 on e0de5fa, 16 December 2026).
        sub += binding_errors(report, claim["experiment"])
        if (bundle / "experiment.json").is_file():
            try:
                theirs = json.loads((bundle / "experiment.json").read_text(encoding="utf-8"))["experiment"]["status"]
            except (ValueError, KeyError, TypeError):
                theirs = "unreadable"
            if theirs != "COMPLETED":
                sub.append(f"its bundle records the experiment {theirs}")
        observed = report_results(report, sub)
        stated = [(r["id"], r["set"], r["status"]) for r in claim["evidence"]["results"]]
        rows = rec.get("comparisons")
        if not isinstance(rows, list) or [(c.get("id"), c.get("set"), c.get("stated")) for c in rows
                                          if isinstance(c, dict)] != stated:
            sub.append("its comparisons are not the claim's stated results")
        for i, s, status in stated:
            if observed.get(i) != (s, status):
                sub.append(f"its bundle's report gives {i} as {observed.get(i)}, not {s} {status}")
    for e in sub:
        errors.append(f"replay record {name}: {e}")
    return not sub


def report_results(report: dict, errors: list = None) -> dict:
    """id -> (set, status) for every result of a harness report.

    An id given twice would let the second result hide the first, a FAIL
    included (cubic review of pull request #92, 15 December 2026): it is an
    error, and the first result is the one kept.
    """
    out = {}

    def malformed(text):
        if errors is not None:
            errors.append(text)
        return []

    # A result list of another form is an error, never an empty set: read as empty,
    # it would hide the FAILs it holds from rule 5 (cubic review of pull request #92
    # on 4530449, 16 December 2026). A block the run did not ask for may be absent.
    def listed(value, where):
        return value if isinstance(value, list) else malformed(f"the report's {where} is not a list of results")

    def block(key):
        value = report.get(key)
        if value is None:
            return []
        if not isinstance(value, dict):
            return malformed(f"the report's {key} is not a mapping")
        return listed(value.get("results"), f"{key}.results")

    blocks = [("vectors", listed(report.get("results"), "results"))] + [
        (name, block(key)) for name, key in (("probes", "harness_probes"), ("checks", "property_checks"))]
    for name, results in blocks:
        for r in results:
            if not (isinstance(r, dict) and isinstance(r.get("vector_id"), str)
                    and isinstance(r.get("status"), str)):
                if errors is not None:
                    errors.append(f"the report gives, among its {name}, a result without an id and a status")
                continue
            if r["vector_id"] in out:
                if errors is not None:
                    errors.append(f"the report gives result {r['vector_id']} twice")
                continue
            out[r["vector_id"]] = (name, r["status"])
    return out


def git_line(path: str, rev: str, line: int, root: Path = ROOT):
    """Line `line` of `path` at `rev`, from the git objects of the clone at `root`.

    Read as UTF-8 whatever the locale: under Windows, text mode would otherwise
    decode with the ANSI code page, and runner.py at e44c7d5, which EBC-0001
    cites, cannot be decoded as cp932 or GBK (Codex review of pull request #92,
    2 December 2026). The replay tool reads its git output the same way.
    """
    try:
        text = subprocess.check_output(["git", "-C", str(root), "show", f"{rev}:{path}"],
                                       encoding="utf-8", errors="replace", stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return None
    lines = text.splitlines()
    return lines[line - 1] if 0 < line <= len(lines) else ""


def check_bundle(bundle: Path, errors: list):
    sums = bundle / "SHA256SUMS"
    if not sums.is_file():
        errors.append(f"bundle {bundle.name} has no SHA256SUMS")
        return None
    listed = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        listed[name] = digest
    for p in sorted(bundle.iterdir()):
        if p.is_symlink():
            errors.append(f"bundle file {p.name} is a link")
    present = {p.name for p in bundle.iterdir() if p.is_file() and not p.is_symlink() and p.name != "SHA256SUMS"}
    for name in sorted(present - set(listed)):
        errors.append(f"bundle file {name} is not listed in SHA256SUMS")
    for name, digest in sorted(listed.items()):
        if name not in present:
            errors.append(f"bundle file {name} is listed in SHA256SUMS and missing")
        elif sha256(bundle / name) != digest:
            errors.append(f"bundle file {name} does not match its SHA256SUMS digest")
    if "report.json" not in present:
        errors.append("the bundle has no report.json")
        return None
    try:
        report = json.loads((bundle / "report.json").read_text(encoding="utf-8"))
    except ValueError:
        report = None
    if not isinstance(report, dict):
        errors.append(f"bundle {bundle.name}: report.json is not a JSON object")
        return None
    return report


def check_case(case: Path, errors: list):
    """The case directory's SHA256SUMS lists every file under it, with its digest."""
    sums = case / "SHA256SUMS"
    if not sums.is_file():
        errors.append(f"case directory {case.name} has no SHA256SUMS")
        return
    listed = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        listed[name] = digest
    for p in sorted(case.rglob("*")):
        if p.is_symlink():
            errors.append(f"case file {p.relative_to(case).as_posix()} is a link")
    present = {p.relative_to(case).as_posix() for p in case.rglob("*")
               if p.is_file() and not p.is_symlink() and p != sums and "__pycache__" not in p.parts}
    for name in sorted(present - set(listed)):
        errors.append(f"case file {name} is not listed in the case SHA256SUMS")
    for name, digest in sorted(listed.items()):
        if name not in present:
            errors.append(f"case file {name} is listed in the case SHA256SUMS and missing")
        elif sha256(case / name) != digest:
            errors.append(f"case file {name} does not match the case SHA256SUMS")


def check_claim(path: Path, schema: dict, root: Path = ROOT, git_root: Path = ROOT) -> tuple[list, str]:
    """Errors of one claim (empty when it passes) and its one-line summary.

    Files are read under `root`; git objects (code bases) from the clone at `git_root`.
    """
    errors = []
    claim = yaml.safe_load(path.read_text(encoding="utf-8"))
    for e in sorted(jsonschema.Draft202012Validator(schema).iter_errors(claim), key=lambda e: list(e.path)):
        errors.append(f"schema: {'/'.join(str(p) for p in e.path) or '(top)'}: {e.message}")
    if errors:
        return errors, ""
    errors += bad_times(claim)

    exp, ev, cl, ch = claim["experiment"], claim["evidence"], claim["claim"], claim["challenge"]
    case = root / "evidence-lab" / "cases" / claim["id"]
    if case.is_dir():
        check_case(case, errors)
    else:
        errors.append(f"case directory evidence-lab/cases/{claim['id']} does not exist")
    bundle = inside(root, ev["bundle"]["path"], "bundle path", errors)
    report = check_bundle(bundle, errors) if bundle is not None and bundle.is_dir() else None
    if bundle is not None and not bundle.is_dir():
        errors.append(f"bundle {ev['bundle']['path']} does not exist")
    observed = {}
    legacy = False
    if report is not None:
        if (bundle / "experiment.json").is_file():
            try:
                status = json.loads((bundle / "experiment.json").read_text(encoding="utf-8"))["experiment"]["status"]
            except (ValueError, KeyError, TypeError):
                status = "unreadable"
            if status != "COMPLETED":
                errors.append(f"the bundle records the experiment {status}: a claim rests only on a "
                              "completed experiment")
        else:
            legacy = True
        errors += binding_errors(report, exp)
        observed = report_results(report, errors)
        for r in ev["results"]:
            got = observed.get(r["id"])
            if got is None:
                errors.append(f"result {r['id']} is not in the bundle's report")
            elif got != (r["set"], r["status"]):
                errors.append(f"result {r['id']}: the claim says {r['set']} {r['status']}, "
                              f"the report says {got[0]} {got[1]}")
            checks = report.get("property_checks") if isinstance(report.get("property_checks"), dict) else {}
            exercises = checks.get("exercises") if isinstance(checks.get("exercises"), dict) else {}
            if r.get("row") and exercises.get(r["id"]) != r["row"]:
                errors.append(f"result {r['id']} does not exercise row {r['row']} in the report")
        fails = sorted(i for i, (_, s) in observed.items() if s == "FAIL")
        listed = {c["id"] for c in cl["counterexamples"]}
        for i in fails:
            if i not in listed:
                errors.append(f"negative result omitted: {i} FAILs in the bundle and is not a counterexample")
        for i in sorted(listed - set(fails)):
            errors.append(f"counterexample {i} is not a FAIL in the bundle")
        for i in sorted(i for i, (_, s) in observed.items() if s == "INCONCLUSIVE"):
            if i not in cl.get("inconclusive", []):
                errors.append(f"inconclusive result omitted: {i}")
        pred = claim["hypothesis"]["prediction"]
        if pred["written_before_run"]:
            missing = [k for k in ("file", "sha256", "frozen_at") if not pred.get(k)]
            if missing:
                errors.append(f"a prediction written before the run needs {', '.join(missing)}")
            else:
                pfile = inside(root, pred["file"], "prediction file", errors)
                if pfile is None:
                    pass
                elif not pfile.is_file() or sha256(pfile) != pred["sha256"]:
                    errors.append("the prediction file is missing or does not match its digest")
                ran_at = report.get("ran_at") if isinstance(report.get("ran_at"), str) else ""
                if not pred["frozen_at"] < ran_at:
                    errors.append(f"the prediction was frozen at {pred['frozen_at']}, not before the "
                                  f"run ({report.get('ran_at')})")

    files = {f["path"] for f in ev.get("files", [])}
    for f in ev.get("files", []):
        p = inside(root, f["path"], "cited file", errors)
        if p is None:
            continue
        if not p.is_file():
            errors.append(f"cited file {f['path']} does not exist")
        elif sha256(p) != f["sha256"]:
            errors.append(f"cited file {f['path']} does not match its digest")

    results = {r["id"] for r in ev["results"]}
    statements = {s["id"] for s in cl["statements"]}
    upheld = {sid for c in ch["challenges"] if c["state"] == "UPHELD" for sid in c["statements"]}
    counts = {}
    for s in cl["statements"]:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
        if FORBIDDEN.search(s["text"]):
            errors.append(f"{s['id']}: wording forbidden by CLAIMS.md")
        if s["status"] != "not_established" and not s["basis"]:
            errors.append(f"{s['id']}: a statement that is {s['status']} needs a basis")
        if s["id"] in upheld and s["status"] in ("established", "supported"):
            errors.append(f"{s['id']}: an upheld challenge names it; it cannot stay {s['status']}")
        for b in s["basis"]:
            kind, _, ref = b.partition(":")
            if kind == "result" and ref not in results:
                errors.append(f"{s['id']}: basis {b} is not a result of the claim")
            elif kind == "file" and inside(root, ref, f"{s['id']}: basis file", errors) is None:
                pass
            elif kind == "file" and ref not in files and not (root / ref).is_file():
                errors.append(f"{s['id']}: basis {b} is not a cited file")
            elif kind == "file" and ref not in files:
                errors.append(f"{s['id']}: basis {b} has no digest in evidence.files")
            elif kind == "statement" and (ref not in statements or ref == s["id"]):
                errors.append(f"{s['id']}: basis {b} is not another statement of the claim")
            elif kind == "code":
                m = CODE.match(b)
                if not m:
                    errors.append(f"{s['id']}: basis {b} is not path@revision#Lline=quoted text")
                else:
                    line = git_line(m["path"], m["rev"], int(m["line"]), git_root)
                    if line is None:
                        errors.append(f"{s['id']}: {m['path']} at {m['rev']} is not in this clone's history")
                    elif m["text"] not in line:
                        errors.append(f"{s['id']}: line {m['line']} of {m['path']} at {m['rev']} does not "
                                      f"contain the quoted text")
    if FORBIDDEN.search(claim["title"]):
        errors.append("title: wording forbidden by CLAIMS.md")

    replays = ch["mechanical_replays"]
    recorded = reproduced = completed = 0
    for r in replays:
        rec = inside(root, r["record"], "replay record", errors)
        if rec is None:
            continue
        if not rec.is_file():
            errors.append(f"replay record {r['record']} does not exist")
        elif rec.name == "replay.json" and check_replay_record(r, claim, rec, errors):
            recorded += 1
            reproduced += r["result"] == "REPRODUCED"
            completed += r["result"] == "REPRODUCED"
    if counts.get("established") and not reproduced:
        errors.append("an established statement needs at least one reproduced mechanical replay, "
                      "with a replay record (replay.json) that the checker verifies; a replay "
                      "cited by another file is a trace, its result is only declared")
    if legacy and not completed:
        errors.append("the bundle has no experiment.json and no verified replay record shows the "
                      "experiment completed: nothing says the run was a completed experiment")
    ind = ch["independent_reproduction"]
    third = [r for r in ind["reports"] if r["relation"] == "third_party"]
    for r in ind["reports"]:
        if r["relation"] in ("author", "author_assistant"):
            errors.append(f"a report by {r['by']} ({r['relation']}) is not independent: "
                          "it belongs in mechanical_replays")
    held = {sha256(p) for p in case.rglob("*") if p.is_file() and not p.is_symlink()} if case.is_dir() else set()
    if ind["status"] == "ESTABLISHED" and not any(r["result"] == "REPRODUCED" and r["accepted_by"]
                                                  for r in third):
        errors.append("independent reproduction ESTABLISHED without an accepted third-party report")
    elif ind["status"] == "ESTABLISHED" and not any(r["result"] == "REPRODUCED" and r["accepted_by"]
                                                    and r["bundle_sha256"] in held for r in third):
        errors.append("independent reproduction ESTABLISHED, but no accepted third-party report has its "
                      "bundle in the case directory with the digest it states")
    if ind["status"] == "CONTESTED" and not (any(r["result"] == "NOT_REPRODUCED" for r in ind["reports"])
                                            or any(c["state"] in ("OPEN", "UPHELD") for c in ch["challenges"])):
        errors.append("independent reproduction CONTESTED without a non-reproduction or an open challenge")
    for c in ch["challenges"]:
        if c["state"] != "OPEN" and not c.get("decided_by"):
            errors.append(f"challenge {c['id']} is {c['state']} without decided_by")
        for sid in c["statements"]:
            if sid not in statements:
                errors.append(f"challenge {c['id']} names unknown statement {sid}")

    if errors:
        return errors, ""
    fails = sorted(i for i, (_, s) in observed.items() if s == "FAIL")
    tally = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    line = (f"{claim['id']}: matches its evidence. {len(cl['statements'])} statements ({tally}); "
            f"bundle and case files intact"
            f"{' (bundle older than experiment.json: the experiment is known completed from a verified replay record)' if legacy else ''}; "
            f"{len(ev['results'])} results as the report gives them; "
            f"{len(fails)} FAIL in the bundle, every one a listed counterexample; "
            f"{len(replays)} mechanical replays by the author's side (not independent), "
            f"{recorded} of them with a replay record that the checker verifies "
            f"({reproduced} reproduced), the others traces whose result is only declared; "
            f"independent reproduction {ind['status']}; open challenges "
            f"{sum(c['state'] == 'OPEN' for c in ch['challenges'])}.")
    return [], line


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("claims", nargs="*", help="claim files (default: every evidence-lab/claims/EBC-*.yaml)")
    args = p.parse_args(argv)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    paths = [Path(c) for c in args.claims] or sorted(CLAIMS.glob("EBC-*.yaml"))
    if not paths:
        print("no claim to check")
        return 1
    bad = 0
    for path in paths:
        errors, line = check_claim(path.resolve(), schema)
        if errors:
            bad += 1
            print(f"{path}: does not match its evidence")
            for e in errors:
                print(f"  - {e}")
        else:
            print(line)
    print(f"{len(paths) - bad} of {len(paths)} claims match their evidence."
          " Matching is not truth beyond that evidence.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
