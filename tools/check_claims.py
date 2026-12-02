#!/usr/bin/env python3
"""Check evidence-bounded claims against the evidence they cite.

    check_claims.py [CLAIM.yaml ...]      default: every evidence-lab/claims/EBC-*.yaml

A claim passes only if all of the following hold. Each rule is mechanical: it
reads files and git objects, and never takes the claim's word for anything.

 1. It validates against evidence-lab/schema/evidence-bounded-claim-v1.schema.json.
 2. Its bundle is intact: SHA256SUMS verifies, and lists every file of the bundle.
    So does the SHA256SUMS of its case directory, evidence-lab/cases/<id>/, over
    every file under it, raw runs and replays included.
 3. The bundle is bound to what the claim names: harness revision with a clean
    worktree, subject revision, evidence level, port.
 4. Every result the claim states is the one the bundle's report gives.
 5. Negative results are complete: every FAIL in the report is one of the
    claim's counterexamples, and every INCONCLUSIVE is listed.
 6. Every file it cites has the digest it states, and every code basis quotes
    the line it names, at the revision it names.
 7. A prediction said to be written before the run was frozen before the
    report's own timestamp, and has the digest stated.
 8. A statement other than `not_established` has a basis; an `established`
    statement needs at least one reproduced mechanical replay of the claim. A
    replay recorded by tools/replay_claim.py (replay.json) must be of this
    claim's experiment and stated results as they stand, give the result the
    claim records, and not have been declared independent.
 9. Independence is never inferred: ESTABLISHED needs an accepted report from a
    third party, and nothing the claim's author ran counts as one.
10. No title or statement uses a wording CLAIMS.md forbids, and a statement
    that an upheld challenge names cannot stay `established` or `supported`.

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
from pathlib import Path

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "evidence-lab" / "schema" / "evidence-bounded-claim-v1.schema.json"
CLAIMS = ROOT / "evidence-lab" / "claims"
FORBIDDEN = re.compile(r"(?i)\bREG[- ](conformant|certified|compliant)\b|\bcertified\b|\bcertifies\b")
CODE = re.compile(r"^code:(?P<path>[^@]+)@(?P<rev>[0-9a-f]{7,40})#L(?P<line>\d+)=(?P<text>.+)$")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def replayed_part_sha256(claim: dict) -> str:
    """Digest of what a replay depends on: the claim's id, experiment and stated results.

    The challenge block grows as replays are recorded and statements may be
    requalified; neither changes what is replayed, so neither is in the digest.
    """
    part = {"id": claim["id"], "experiment": claim["experiment"], "results": claim["evidence"]["results"]}
    return hashlib.sha256(json.dumps(part, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def check_replay_record(entry: dict, claim: dict, path: Path, errors: list) -> bool:
    """A replay.json written by tools/replay_claim.py, against the entry that cites it."""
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
    return len(errors) == before


def report_results(report: dict) -> dict:
    """id -> (set, status) for every result of a harness report."""
    out = {r["vector_id"]: ("vectors", r["status"]) for r in report.get("results", [])}
    for name, block in (("probes", "harness_probes"), ("checks", "property_checks")):
        for r in (report.get(block) or {}).get("results", []):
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
    present = {p.name for p in bundle.iterdir() if p.is_file() and p.name != "SHA256SUMS"}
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
    return json.loads((bundle / "report.json").read_text(encoding="utf-8"))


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
    present = {p.relative_to(case).as_posix() for p in case.rglob("*")
               if p.is_file() and p != sums and "__pycache__" not in p.parts}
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

    exp, ev, cl, ch = claim["experiment"], claim["evidence"], claim["claim"], claim["challenge"]
    case = root / "evidence-lab" / "cases" / claim["id"]
    if case.is_dir():
        check_case(case, errors)
    bundle = root / ev["bundle"]["path"]
    report = check_bundle(bundle, errors) if bundle.is_dir() else None
    if not bundle.is_dir():
        errors.append(f"bundle {ev['bundle']['path']} does not exist")
    observed = {}
    if report is not None:
        binding = report.get("evidence_binding") or {}
        harness = binding.get("harness") or {}
        subject = binding.get("subject") or {}
        if harness.get("revision") != exp["harness"]["revision"]:
            errors.append(f"the bundle was produced by harness {harness.get('revision')}, "
                          f"not {exp['harness']['revision']}")
        if harness.get("worktree_clean") is not True:
            errors.append("the bundle's harness worktree was not clean")
        if subject.get("revision") != exp["subject"]["revision"]:
            errors.append(f"the bundle's subject revision is {subject.get('revision')}, "
                          f"not {exp['subject']['revision']}")
        if report.get("evidence_level") != exp["subject"]["evidence_level"]:
            errors.append(f"the bundle's evidence level is {report.get('evidence_level')}")
        if (report.get("port") or {}).get("spec") != exp["port"]:
            errors.append(f"the bundle's port is {(report.get('port') or {}).get('spec')}")
        observed = report_results(report)
        for r in ev["results"]:
            got = observed.get(r["id"])
            if got is None:
                errors.append(f"result {r['id']} is not in the bundle's report")
            elif got != (r["set"], r["status"]):
                errors.append(f"result {r['id']}: the claim says {r['set']} {r['status']}, "
                              f"the report says {got[0]} {got[1]}")
            if r.get("row") and ((report.get("property_checks") or {}).get("exercises") or {}).get(r["id"]) != r["row"]:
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
                pfile = root / pred["file"]
                if not pfile.is_file() or sha256(pfile) != pred["sha256"]:
                    errors.append("the prediction file is missing or does not match its digest")
                if not pred["frozen_at"] < (report.get("ran_at") or ""):
                    errors.append(f"the prediction was frozen at {pred['frozen_at']}, not before the "
                                  f"run ({report.get('ran_at')})")

    files = {f["path"] for f in ev.get("files", [])}
    for f in ev.get("files", []):
        p = root / f["path"]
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
    recorded = 0
    for r in replays:
        rec = root / r["record"]
        if not rec.is_file():
            errors.append(f"replay record {r['record']} does not exist")
        elif rec.name == "replay.json":
            recorded += check_replay_record(r, claim, rec, errors)
    if counts.get("established") and not any(r["result"] == "REPRODUCED" for r in replays):
        errors.append("an established statement needs at least one reproduced mechanical replay")
    ind = ch["independent_reproduction"]
    third = [r for r in ind["reports"] if r["relation"] == "third_party"]
    for r in ind["reports"]:
        if r["relation"] in ("author", "author_assistant"):
            errors.append(f"a report by {r['by']} ({r['relation']}) is not independent: "
                          "it belongs in mechanical_replays")
    if ind["status"] == "ESTABLISHED" and not any(r["result"] == "REPRODUCED" and r["accepted_by"]
                                                  for r in third):
        errors.append("independent reproduction ESTABLISHED without an accepted third-party report")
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
            f"bundle{' and case files' if case.is_dir() else ''} intact; "
            f"{len(ev['results'])} results as the report gives them; "
            f"{len(fails)} FAIL in the bundle, every one a listed counterexample; "
            f"{len(replays)} mechanical replays by the author's side (not independent), "
            f"{recorded} of them with a replay record that matches the claim; "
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
