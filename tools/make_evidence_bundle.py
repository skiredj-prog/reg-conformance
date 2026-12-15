#!/usr/bin/env python3
"""Assemble the evidence bundle of one harness run.

    make_evidence_bundle.py --report report.json --log run.log --out DIR [--zip FILE]
        [--instrument-log FILE --instrument-exit-code N] [--harness-exit-code N]
        [--expect-sets vectors,probes,checks] [--fail-on experiment|vectors|all]

Writes into DIR: the report and the logs unchanged, environment.json,
experiment.json, verdict.json and SHA256SUMS, then optionally a zip of DIR.
DIR must be empty or new, so that no file of another run enters the bundle,
its digests or its zip: a non-empty DIR exits 2 and is left as it was.

experiment.json keeps two verdicts apart (tools/evidence_status.py): whether
the experiment took place and left complete evidence, and what its tests
observed. A FAIL is a result: the bundle is built and published with it. A
missing or unreadable report is not fatal either: the bundle then keeps what
the run left (logs, environment, experiment.json saying FAILED), and has no
verdict.json, because a failed experiment gives no scientific result.

verdict.json is a summary for machines. It is derived from the report only and
is never a certification: `certifying` is always false.
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_status as ES  # noqa: E402

LEVELS = {1: "SEMANTIC_MAPPING", 2: "ADAPTER_TESTED", 3: "NATIVE_CONFORMANT"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_verdict(report: dict) -> dict:
    binding = report.get("evidence_binding") or {}
    probes = (report.get("harness_probes") or {}).get("results", [])
    checks = report.get("property_checks") or {}
    level = int(report["evidence_level"])
    if level >= 3:
        raise SystemExit("refusing to bundle: a port run cannot carry evidence level 3")
    passed = [r["vector_id"] for r in report["results"] if r["status"] == "PASS"]
    view = report.get("property_view") or {}
    admission = report.get("admission") or {}
    observation = report.get("observation") or {}
    outcomes = report.get("outcome_readings") or {}
    seen = {r["vector_id"] for r in report["results"] + probes + checks.get("results", [])
            if r["status"] in ("PASS", "FAIL", "INCONCLUSIVE")}
    return {
        # /2 adds property_checks, property_view, admission and observation.
        # /3 adds outcome_readings. Every /1 and /2 field is unchanged.
        "schema": "reg-evidence-verdict/3",
        "certifying": False,
        "statement": ("Diagnostic result of one harness run. Not a certification, not a "
                      "conformance claim, and not evidence about any build other than the "
                      "subject revision below."),
        "harness": binding.get("harness"),
        "subject": binding.get("subject"),
        "port": report.get("port"),
        "evidence_level": level,
        "evidence_label": LEVELS[level],
        "binding_status": binding.get("certification_status"),
        "missing_bindings": binding.get("missing_bindings", []),
        "reg_vectors": {
            "total": report["vector_sets"]["total"],
            "status": report["conformance_status"],
            "summary": report["summary"],
            "passed": passed,
        },
        "effect_probes": {
            "note": "Harness probes. Not REG vectors; excluded from reg_vectors above.",
            "results": {r["vector_id"]: r["status"] for r in probes},
        },
        "property_checks": {
            "note": ("Property checks. Not REG vectors; excluded from reg_vectors above. "
                     "Each exercises one row of VECTORS.md that has no executable vector."),
            "exercises": checks.get("exercises", {}),
            "rows": checks.get("rows", {}),
            "results": {r["vector_id"]: r["status"] for r in checks.get("results", [])},
        },
        # A second reading of the same results, by candidate property family.
        # Absent from reports written before the property view existed.
        "property_view": {
            "note": view.get("note"),
            "status": view.get("status"),
            "summary": view.get("summary"),
            "index": view.get("index"),
            "families": {k: {f: fam.get(f) for f in ("PASS", "FAIL", "INCONCLUSIVE", "not_run",
                                                     "unregistered", "no_check", "state")}
                         for k, fam in (view.get("families") or {}).items()},
        } if view else None,
        "admission": {
            "rule": admission.get("rule"),
            "checks_admitted_on_flag": admission.get("checks_admitted_on_flag", []),
            "flag_condition_observed": admission.get("flag_condition_observed", {}),
            "flag_conditions_provenance": admission.get("flag_conditions_provenance"),
            "what_an_acknowledgement_establishes": admission.get("what_an_acknowledgement_establishes"),
            "implementation_gaps": admission.get("implementation_gaps", []),
        } if admission else None,
        # For each result that gave an observation: where it observed and what
        # it does not establish. A quoted result travels with these.
        "observation": {
            "note": observation.get("note"),
            "conditions": observation.get("conditions"),
            "checks": {vid: entry for vid, entry in (observation.get("checks") or {}).items()
                       if vid in seen},
        } if observation else None,
        # A second verdict on eight vectors, beside the letter. The letter keeps
        # the row's status in reg_vectors above; the property view counts the
        # outcome. Absent from reports written before outcome readings existed.
        "outcome_readings": {
            "note": outcomes.get("note"),
            "rule": outcomes.get("rule"),
            "rows": outcomes.get("rows", {}),
            "departures": outcomes.get("departures", {}),
            "observation": {vid: entry for vid, entry in (outcomes.get("observation") or {}).items()
                            if (outcomes.get("rows") or {}).get(vid, {}).get("outcome")
                            in ("PASS", "FAIL", "INCONCLUSIVE")},
        } if outcomes else None,
        "ran_at": report.get("ran_at"),
    }


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--report", required=True,
                   help="report written by the harness; if it is missing or unreadable, "
                        "experiment.json records it and the bundle is still built")
    p.add_argument("--log", default="")
    p.add_argument("--instrument-log", default="",
                   help="output of the instrument check run before the harness")
    p.add_argument("--instrument-exit-code", default="",
                   help="exit code of that check; empty if it was not run")
    p.add_argument("--harness-exit-code", default="",
                   help="exit code of `python -m harness`; empty if it was not run")
    p.add_argument("--expect-sets", default="vectors",
                   help="comma-separated sets the command asked for: vectors, probes, checks")
    p.add_argument("--fail-on", default="experiment", choices=sorted(ES.FAIL_ON),
                   help="the research gate's rule, recorded in experiment.json")
    p.add_argument("--out", required=True, help="empty or new directory for the bundle")
    p.add_argument("--zip", default="")
    args = p.parse_args(argv)

    out = Path(args.out)
    # A reused directory would keep the files of an earlier run (its report,
    # its verdict.json) beside this run's experiment.json, and SHA256SUMS and
    # the zip would list them (Codex review of pull request #92, 2 December 2026).
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        print(f"{out} is not an empty directory: a bundle is written into an empty or new "
              "directory, so that no file of another run enters it", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    report, problem = None, None
    if Path(args.report).is_file():
        report_path = out / "report.json"
        try:
            shutil.copyfile(args.report, report_path)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if not isinstance(report, dict):
                raise ValueError("not a JSON object")
        except (OSError, ValueError) as e:
            # A report the tool cannot read (cubic review of pull request #92, 15 December
            # 2026) is a failed experiment, and its bundle is still finished.
            report, problem = None, f"unreadable: {e}"
    else:
        problem = "missing"
    for source, name in ((args.log, "run.log"), (args.instrument_log, "instrument.log")):
        if source and Path(source).is_file():
            shutil.copyfile(source, out / name)

    try:
        freeze = subprocess.check_output([sys.executable, "-m", "pip", "freeze"],
                                         text=True, stderr=subprocess.DEVNULL).splitlines()
    except Exception:
        freeze = None
    env = {"python": platform.python_version(), "platform": platform.platform(),
           "pip_freeze": freeze,
           "ci": {k: os.environ.get(k) for k in (
               "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_REF", "GITHUB_RUN_ID",
               "GITHUB_RUN_ATTEMPT", "GITHUB_WORKFLOW", "GITHUB_EVENT_NAME", "RUNNER_OS",
               "ImageOS", "ImageVersion")}}
    (out / "environment.json").write_text(json.dumps(env, indent=2), encoding="utf-8")
    sets = [x.strip() for x in args.expect_sets.split(",") if x.strip()]
    experiment = ES.build_experiment(report, problem,
                                     instrument_exit_code=args.instrument_exit_code,
                                     harness_exit_code=args.harness_exit_code,
                                     expect_sets=sets, fail_on=args.fail_on)
    verdict = None
    if experiment["experiment"]["status"] != "FAILED":
        verdict = build_verdict(report)
        (out / "verdict.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")
    (out / "experiment.json").write_text(json.dumps(experiment, indent=2), encoding="utf-8")

    names = sorted(f.name for f in out.iterdir() if f.is_file() and f.name != "SHA256SUMS")
    (out / "SHA256SUMS").write_text(
        "".join(f"{sha256(out / n)}  {n}\n" for n in names), encoding="utf-8")
    if args.zip:
        with zipfile.ZipFile(args.zip, "w", zipfile.ZIP_DEFLATED) as z:
            for n in names + ["SHA256SUMS"]:
                z.write(out / n, n)
    two = (f"experiment {experiment['experiment']['status']} | "
           f"scientific result {experiment['scientific_result']['status']}")
    if verdict is None:
        codes = ", ".join(f["code"] for f in experiment["experiment"]["failures"])
        print(f"bundle: {out} | {two} ({codes}) | no verdict.json: a failed experiment gives "
              f"no scientific result | certifying: false")
        return 0
    v = verdict["reg_vectors"]
    # Read with defaults: this line is printed after the bundle is complete,
    # and a report the harness did not write may give these in another form.
    s = (verdict.get("property_view") or {}).get("summary")
    by_property = (f"properties (candidate families) {s.get('has_pass')}/{s.get('families')} with a "
                   f"passing check and no failing one, {s.get('has_fail')} with a failing check | "
                   ) if s and isinstance(s, dict) else ""
    c = list(verdict["property_checks"]["results"].values())
    ran = [x for x in c if x in ("PASS", "FAIL", "INCONCLUSIVE")]
    by_check = (f"property checks {ran.count('PASS')} PASS, {ran.count('FAIL')} FAIL, "
                f"{ran.count('INCONCLUSIVE')} inconclusive, {len(c) - len(ran)} not run"
                if c else "property checks not run")
    print(f"bundle: {out} | level {verdict['evidence_level']} {verdict['evidence_label']} | "
          f"REG {v['status']} {v['summary'].get('PASS', 0)}/{v['total']} PASS | "
          f"probes {verdict['effect_probes']['results'] or 'not run'} | {by_check} | "
          f"{by_property}{two} | certifying: false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
