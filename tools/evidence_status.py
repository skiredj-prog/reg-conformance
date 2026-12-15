#!/usr/bin/env python3
"""Two verdicts for one harness run, kept apart.

    evidence_status.py summary BUNDLE_DIR [--target NAME]   Markdown for a CI summary
    evidence_status.py outputs BUNDLE_DIR                   key=value lines for $GITHUB_OUTPUT
    evidence_status.py gate    BUNDLE_DIR --fail-on {experiment,vectors,all}

The experiment: did the run take place with a checked instrument, and is its
evidence complete? The scientific result: what the REG vectors, the effect
probes and the property checks observed on the cases they submitted.

A FAIL is a result of the experiment, not a failure of it. A run that reveals
a failure has succeeded as an experiment: its evidence is kept and published,
and its result says FAIL. A run that crashed, ran on an instrument that failed
its own check, or wrote an incomplete report has failed as an experiment: it
gives no scientific result at all. The harness exit code cannot tell the two
apart on its own (an uncaught exception also exits with 1), so the experiment
is judged on the report, and the exit code is only checked against it.

build_experiment() gives what make_evidence_bundle.py writes as
experiment.json. Like verdict.json, it is never a certification.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCHEMA = "reg-evidence-experiment/1"
OBSERVED = ("PASS", "FAIL", "INCONCLUSIVE")
HARNESS_CODES = (0, 1, 2, 3)      # harness/__main__.py: 0 none, 1 FAIL, 2 gaps, 3 INCONCLUSIVE
SETS = ("vectors", "probes", "checks")
# Every status the harness can write (runner.ReportingState; a test keeps the
# two lists equal). Any other status is a report this module cannot classify.
STATUSES = ("PASS", "FAIL", "INCONCLUSIVE", "NOT_APPLICABLE", "ADAPTER_REQUIRED",
            "IMPLEMENTATION_GAP", "NOT_IN_PERIMETER", "NOT_SPECIFIED", "EXERCISED_BY_CHECK")
SET_NAMES = {"vectors": "REG vectors", "probes": "effect probes", "checks": "property checks"}
FAIL_ON = {
    "experiment": "the research gate fails only when the experiment is not COMPLETED",
    "vectors": ("the research gate also fails on a REG vector FAIL or INCONCLUSIVE "
                "(the rule of this workflow before Evidence Lab phase 1)"),
    "all": ("the research gate also fails on any FAIL or INCONCLUSIVE, in the REG vectors, "
            "the effect probes or the property checks"),
}
STATEMENT = ("Two verdicts, kept apart. `experiment` says whether the run took place with a "
             "checked instrument and left complete evidence. `scientific_result` says what the "
             "tests observed, on the cases they submitted. FAIL_OBSERVED: at least one test "
             "observed the opposite of the expected behaviour. NO_FAIL_OBSERVED does not mean "
             "that a property holds, and no status here is a certification.")


def _int(value):
    if value is None or str(value).strip() == "":
        return None
    return int(str(value).strip())


def _set_results(report: dict, name: str):
    """The result list of one set, or None when the report does not carry it."""
    if name == "vectors":
        return report.get("results")
    block = report.get("harness_probes" if name == "probes" else "property_checks")
    return None if block is None else block.get("results")


_EXPECTED = {}
_LIST_IDS = ("import json, runner; from harness import scenarios as s; "
             "print(json.dumps({'vectors': sorted(runner.VECTORS), 'probes': sorted(s.PROBES), "
             "'checks': sorted(s.CHECKS)}))")


def expected_ids(root: Path = ROOT, python: str = sys.executable):
    """set name -> the ids the harness of the checkout at `root` runs, or None.

    The harness runs every registered vector (runner.VECTORS), every effect
    probe (harness.scenarios.PROBES) and every property check
    (harness.scenarios.CHECKS), whatever the port. These lists are read from
    the harness's code, not from the report, so that a report that leaves a
    result out cannot also lower the count it is compared with (cubic review of
    pull request #92, 15 December 2026). They are read in a child process run
    in `root`, so that a replay reads the harness of the claim's revision and
    not the one this module was imported with. None when they cannot be read.
    """
    key = (str(Path(root).resolve()), python)
    if key not in _EXPECTED:
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            p = subprocess.run([python, "-c", _LIST_IDS], cwd=key[0], env=env, capture_output=True,
                               text=True, encoding="utf-8", timeout=120)
            ids = json.loads(p.stdout) if p.returncode == 0 else None
            _EXPECTED[key] = {k: set(ids[k]) for k in SETS} if ids else None
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
            _EXPECTED[key] = None
    value = _EXPECTED[key]
    return None if value is None else {k: set(v) for k, v in value.items()}


def _set_problems(report: dict, present, expected) -> list:
    """(code, text) for every way a set of the report is not the harness's own.

    A status the harness never writes, an id given twice, an id missing or one
    the harness does not run. A missing or empty set is reported as SET_MISSING
    by the caller, not here.
    """
    def listed(name):
        value = _set_results(report, name)
        return value if isinstance(value, list) else []

    out, seen = [], {}
    for name in SETS:
        for r in listed(name):
            if r["status"] not in STATUSES:
                out.append(("STATUS_UNKNOWN", f"{SET_NAMES[name]}: {r['vector_id']} has the status "
                                              f"{r['status']!r}, which the harness never writes"))
            if r["vector_id"] in seen:
                out.append(("DUPLICATE_ID", f"{r['vector_id']} is given twice, in the "
                                            f"{SET_NAMES[seen[r['vector_id']]]} and the {SET_NAMES[name]}"))
            seen.setdefault(r["vector_id"], name)
    for name in present:
        ids = {r["vector_id"] for r in listed(name)}
        if not ids or expected is None:
            continue
        missing, extra = sorted(expected[name] - ids), sorted(ids - expected[name])
        if missing:
            out.append(("SET_INCOMPLETE", f"{SET_NAMES[name]}: {len(missing)} of {len(expected[name])} "
                                          f"that the harness runs are absent ({_ids(missing)})"))
        if extra:
            out.append(("SET_INCOMPLETE", f"{SET_NAMES[name]}: {_ids(extra)} not run by this harness"))
    return out


def _expected_exit_code(summary: dict) -> int:
    """The harness's own rule (harness/__main__.py), applied to the vector summary."""
    if summary.get("FAIL"):
        return 1
    if summary.get("INCONCLUSIVE"):
        return 3
    return 2 if summary.get("IMPLEMENTATION_GAP") or summary.get("ADAPTER_REQUIRED") else 0


# The fields of a report that this module and the bundle's verdict.json
# (make_evidence_bundle.build_verdict) read in every report. The harness
# writes all of them (runner.generate_report).
REQUIRED = ("summary", "results", "exit_code", "conformance_status", "evidence_level", "vector_sets")
# Blocks a report may leave out; the same tools read each one as a mapping.
BLOCKS = ("evidence_binding", "harness_probes", "property_checks", "property_view", "admission",
          "observation", "outcome_readings")


def _mapping(value) -> dict:
    return value if isinstance(value, dict) else {}


def _unusable(report: dict) -> list:
    """Where the report gives a field in another form than the one it is read in.

    The classification accepted a report that the bundle could not read to
    write verdict.json: without evidence_level, the bundle tool stopped with
    a KeyError and left no experiment.json and no SHA256SUMS (Codex review of
    pull request #92, 2 December 2026, on c29cbae). Each rule below is one
    form in which this module or make_evidence_bundle.build_verdict reads a
    field, or the CI summary of the bundle shows it, so that a report they
    cannot read is a failed experiment and its bundle is still built.
    Evidence level 3 is read, and the bundle tool refuses it on purpose: a
    port run cannot carry it. The vector summary and the vector result list
    as wholes are checked by _results_against_summary. The harness writes no
    report that breaks a rule here.
    """
    out = []

    def mapping(value, name, none=True):
        if not (isinstance(value, dict) or (none and value is None)):
            out.append(f"{name} is not a mapping")
        return _mapping(value)

    def results(value, name):
        if not isinstance(value, list):
            out.append(f"{name} is not a list")
            return
        bad = [i for i, r in enumerate(value)
               if not (isinstance(r, dict) and isinstance(r.get("vector_id"), str)
                       and isinstance(r.get("status"), str))]
        if bad:
            out.append(f"{name}[{bad[0]}] is not a result with a vector_id and a status")

    level = report["evidence_level"]
    if type(level) is not int or level not in (1, 2, 3):
        out.append(f"evidence_level is {level!r}, not 1, 2 or 3")
    if not (isinstance(report["vector_sets"], dict) and "total" in report["vector_sets"]):
        out.append("vector_sets is not a mapping with a total")
    if isinstance(report["results"], list):
        results(report["results"], "results")
    block = {k: mapping(report.get(k), k) for k in BLOCKS}
    for k in ("harness_probes", "property_checks"):
        if "results" in block[k]:
            results(block[k]["results"], f"{k}.results")
    mapping(block["evidence_binding"].get("harness"), "evidence_binding.harness")
    mapping(block["property_checks"].get("exercises"), "property_checks.exercises")
    mapping(block["outcome_readings"].get("observation"), "outcome_readings.observation")
    for fid, family in mapping(block["property_view"].get("families"), "property_view.families").items():
        family = mapping(family, f"property_view.families.{fid}", none=False)
        mapping(family.get("checks"), f"property_view.families.{fid}.checks")
    for vid, row in mapping(block["outcome_readings"].get("rows"), "outcome_readings.rows").items():
        mapping(row, f"outcome_readings.rows.{vid}", none=False)
    for vid, seen in mapping(block["observation"].get("checks"), "observation.checks").items():
        not_observed = mapping(seen, f"observation.checks.{vid}").get("not_observed")
        if not (not_observed is None or (isinstance(not_observed, list)
                                         and all(isinstance(x, str) for x in not_observed))):
            out.append(f"observation.checks.{vid}.not_observed is not a list of strings")
    return out


def _results_against_summary(report: dict) -> list:
    """Where the detailed vector results differ from the report's own summary.

    The exit code follows from the summary, while the scientific result and the
    gates read the detailed results. A summary that counts a FAIL the results
    do not list would otherwise turn a reported failure into a green gate
    (Codex review of pull request #92, 2 December 2026). The harness counts
    the summary on the very results it writes (runner.generate_report), so the
    two differ only in a report that something else wrote or changed. The
    vector set's size, when the report gives it, must be the number of
    results, so that an empty list with an empty summary is not a complete run
    either.
    """
    summary, results = report["summary"], report["results"]
    if not isinstance(summary, dict) or not isinstance(results, list):
        return ["the vector summary is not a mapping or the vector results are not a list"]
    counted = {}
    for r in results:
        status = r.get("status") if isinstance(r, dict) else None
        counted[status] = counted.get(status, 0) + 1
    out = [f"{status}: {summary.get(status, 0)} in the summary, {counted.get(status, 0)} in the results"
           for status in sorted(set(summary) | set(counted), key=str)
           if summary.get(status, 0) != counted.get(status, 0)]
    total = (report.get("vector_sets") or {}).get("total")
    if total is not None and total != len(results):
        out.append(f"{len(results)} results for a vector set of {total}")
    return out


def _family_of(report: dict) -> dict:
    """check or vector id -> candidate family, from the run's property view."""
    out = {}
    for family, data in ((report.get("property_view") or {}).get("families") or {}).items():
        for cid in (data.get("checks") or {}):
            out.setdefault(cid, family)
    return out


def _scientific(report: dict, present) -> dict:
    sets, counterexamples = {}, []
    family = _family_of(report)
    rows = (report.get("property_checks") or {}).get("exercises") or {}
    observation = (report.get("observation") or {}).get("checks") or {}
    for name in present:
        results = _set_results(report, name) or []
        counts = {}
        for r in results:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        fails = sorted(r["vector_id"] for r in results if r["status"] == "FAIL")
        sets[name] = {"total": len(results), "counts": counts, "FAIL": fails,
                      "INCONCLUSIVE": sorted(r["vector_id"] for r in results
                                             if r["status"] == "INCONCLUSIVE")}
        for r in results:
            if r["status"] != "FAIL":
                continue
            seen = observation.get(r["vector_id"]) or {}
            counterexamples.append({
                "id": r["vector_id"], "set": name, "row": rows.get(r["vector_id"]),
                "family": family.get(r["vector_id"]), "details": r.get("details", ""),
                "gap_note": r.get("gap_note", ""), "at": seen.get("at"),
                "not_observed": list(seen.get("not_observed") or [])})
    if any(s["FAIL"] for s in sets.values()):
        status = "FAIL_OBSERVED"
    elif any(s["INCONCLUSIVE"] for s in sets.values()):
        status = "INCONCLUSIVE_OBSERVED"
    else:
        status = "NO_FAIL_OBSERVED"
    return {"status": status, "conformance_status": report.get("conformance_status"),
            "sets": sets, "counterexamples": counterexamples}


def build_experiment(report, report_problem=None, *, instrument_exit_code=None,
                     harness_exit_code=None, expect_sets=("vectors",), fail_on="experiment",
                     expected="auto") -> dict:
    """The two verdicts of one run.

    report: the parsed report.json, or None. report_problem: why it is None
    ("missing" or "unreadable: ..."). instrument_exit_code: exit code of the
    instrument check run before the harness in the same job, None if it was
    not run. harness_exit_code: exit code of `python -m harness`, None if the
    harness was not run. expect_sets: the sets the command asked for.
    expected: set name -> ids the harness runs; "auto" reads them from the
    harness of this checkout (expected_ids()); None, or a harness that cannot
    be read, leaves completeness unchecked, which is a reserve.
    """
    if fail_on not in FAIL_ON:
        raise ValueError(f"fail_on must be one of {sorted(FAIL_ON)}")
    unknown = sorted(set(expect_sets) - set(SETS))
    if unknown:
        raise ValueError(f"unknown sets: {unknown}")
    instrument_exit_code, harness_exit_code = _int(instrument_exit_code), _int(harness_exit_code)
    instrument = ("not_run" if instrument_exit_code is None else
                  "passed" if instrument_exit_code == 0 else "failed")
    failures, reserves, present = [], [], []

    def fail(code, text):
        failures.append({"code": code, "text": text})

    if instrument == "failed":
        fail("INSTRUMENT_FAILED", f"the instrument check failed (exit code {instrument_exit_code}): "
                                  "the harness is not run on an instrument that fails its own check")
    elif instrument == "not_run":
        reserves.append("the instrument was not checked in this run")
    if harness_exit_code is None:
        if report is not None:
            reserves.append("no harness exit code was given: the report is not checked against "
                            "the process that wrote it")
    elif harness_exit_code not in HARNESS_CODES:
        fail("HARNESS_EXIT_UNEXPECTED", f"the harness exited with {harness_exit_code}, which it never "
                                        "returns on its own (killed, timed out or crashed)")
    if report is None:
        if instrument != "failed":
            fail("REPORT_" + ("MISSING" if (report_problem or "missing") == "missing" else "UNREADABLE"),
                 f"no usable report: {report_problem or 'missing'}")
    else:
        absent = [k for k in REQUIRED if k not in report]
        unusable = [] if absent else _unusable(report)
        if absent:
            fail("REPORT_INCOMPLETE", f"the report lacks {', '.join(absent)}")
        elif unusable:
            fail("REPORT_INCOMPLETE", "the report gives fields in a form the tools that read it "
                                      "cannot use: " + "; ".join(unusable))
        else:
            differ = _results_against_summary(report)
            if differ:
                fail("REPORT_INCONSISTENT", "the report's detailed vector results do not match its own "
                                            "vector summary: " + "; ".join(differ))
            if isinstance(report["summary"], dict) and \
                    report["exit_code"] != _expected_exit_code(report["summary"]):
                fail("REPORT_INCONSISTENT", f"the report's exit_code {report['exit_code']} does not "
                                            "follow from its own vector summary")
            if harness_exit_code is not None and harness_exit_code != report["exit_code"]:
                fail("EXIT_CODE_MISMATCH", f"the harness exited with {harness_exit_code} and its report "
                                           f"says {report['exit_code']}: the report is not this run's")
            present = [s for s in SETS if _set_results(report, s) is not None]
            for s in expect_sets:
                if s not in present:
                    fail("SET_MISSING", f"{SET_NAMES[s]} were asked for and are absent from the report")
                elif not _set_results(report, s):
                    fail("SET_MISSING", f"{SET_NAMES[s]} were asked for and the report lists none")
            if expected == "auto":
                expected = expected_ids()
            if expected is None:
                reserves.append("the ids the harness runs could not be read: no set was checked "
                                "for completeness")
            for code, text in _set_problems(report, present, expected):
                fail(code, text)

    if failures:
        status = "FAILED"
    elif reserves:
        status = "UNQUALIFIED"
    else:
        status = "COMPLETED"
    binding = _mapping(_mapping(report).get("evidence_binding"))
    experiment = {
        "status": status,
        "failures": failures,
        "reserves": reserves,
        "instrument_check": instrument,
        "instrument_exit_code": instrument_exit_code,
        "harness_exit_code": harness_exit_code,
        "report": "present" if report is not None else (report_problem or "missing"),
        "sets_requested": list(expect_sets),
        "sets_in_report": present,
        "harness_revision": _mapping(binding.get("harness")).get("revision"),
        "subject": binding.get("subject"),
    }
    if status == "FAILED":
        scientific = {"status": "NO_RESULT", "conformance_status": None, "sets": {},
                      "counterexamples": [],
                      "note": "The experiment failed: nothing it produced is a scientific result."}
    else:
        scientific = _scientific(report, present)
        if status == "UNQUALIFIED":
            scientific["note"] = ("Computed from the report, with the reserves of the experiment: "
                                  + "; ".join(reserves) + ".")
    doc = {"schema": SCHEMA, "certifying": False, "statement": STATEMENT,
           "experiment": experiment, "scientific_result": scientific}
    fails, why = gate(doc, fail_on)
    doc["ci"] = {"fail_on": fail_on, "rule": FAIL_ON[fail_on], "job_fails": fails, "why": why}
    return doc


def gate(doc: dict, fail_on: str):
    """(gate fails, why) under one policy. The scientific result is never
    hidden by a gate: a gate only decides the colour of the CI step that runs it."""
    exp, sci = doc["experiment"], doc["scientific_result"]
    if exp["status"] != "COMPLETED":
        return True, f"experiment {exp['status']}"
    sets = sci.get("sets") or {}
    scope = {"experiment": (), "vectors": ("vectors",), "all": SETS}[fail_on]
    hit = [f"{SET_NAMES[s]}: {', '.join(sets[s]['FAIL'] + sets[s]['INCONCLUSIVE'])}"
           for s in scope if s in sets and (sets[s]["FAIL"] or sets[s]["INCONCLUSIVE"])]
    if hit:
        return True, f"fail_on={fail_on}: " + "; ".join(hit)
    return False, f"experiment COMPLETED; fail_on={fail_on} does not apply to this result"


def _ids(ids, n=4):
    return ", ".join(ids[:n]) + (f" and {len(ids) - n} more" if len(ids) > n else "")


def headline(doc: dict) -> str:
    """One line, safe for a step name."""
    exp, sci = doc["experiment"], doc["scientific_result"]
    if exp["status"] == "FAILED":
        codes = ", ".join(f["code"] for f in exp["failures"])
        return f"experiment FAILED ({codes}); no scientific result"
    parts = []
    for s, data in (sci.get("sets") or {}).items():
        if data["FAIL"]:
            parts.append(f"{SET_NAMES[s]} FAIL: {_ids(data['FAIL'])}")
    for s, data in (sci.get("sets") or {}).items():
        if data["INCONCLUSIVE"]:
            parts.append(f"{SET_NAMES[s]} INCONCLUSIVE: {_ids(data['INCONCLUSIVE'])}")
    tail = f" ({'; '.join(parts)})" if parts else ""
    return f"experiment {exp['status']}; scientific result {sci['status']}{tail}"


def summary(doc: dict, target: str = "") -> str:
    exp, sci = doc["experiment"], doc["scientific_result"]
    lines = [f"### REG Conformance run{': ' + target if target else ''}", ""]
    if exp["status"] == "FAILED":
        lines += [f"**Experiment: FAILED.** The run gives no scientific result. Whatever it "
                  f"left is kept in the bundle for diagnosis.", ""]
        lines += [f"- `{f['code']}`: {f['text']}" for f in exp["failures"]]
    else:
        asked = ", ".join(SET_NAMES[s] for s in exp["sets_requested"])
        code = ("not given" if exp["harness_exit_code"] is None else
                f"{exp['harness_exit_code']}, consistent with its report")
        lines += [f"**Experiment: {exp['status']}.** Instrument check: {exp['instrument_check']}. "
                  f"Harness exit code: {code}. Sets asked for and present: {asked}."]
        lines += [f"- reserve: {r}" for r in exp.get("reserves") or []]
        lines += [""]
        meaning = {
            "FAIL_OBSERVED": ("At least one test observed the opposite of the expected behaviour "
                              "on the case it submitted. This is a result of the experiment, not "
                              "a failure of it: the evidence bundle is published with it."),
            "INCONCLUSIVE_OBSERVED": "No FAIL; at least one test could not reach a determinate result.",
            "NO_FAIL_OBSERVED": ("No test observed a failure. This does not mean that a property "
                                 "holds: each test observed one case."),
        }[sci["status"]]
        lines += [f"**Scientific result: {sci['status']}.** {meaning}", "",
                  "| Set | Total | PASS | FAIL | INCONCLUSIVE | No observation |", "|---|---|---|---|---|---|"]
        for s, data in sci["sets"].items():
            c = data["counts"]
            other = data["total"] - sum(c.get(k, 0) for k in OBSERVED)
            lines.append(f"| {SET_NAMES[s][0].upper() + SET_NAMES[s][1:]} | {data['total']} | {c.get('PASS', 0)} | {c.get('FAIL', 0)} "
                         f"| {c.get('INCONCLUSIVE', 0)} | {other} |")
        if sci["counterexamples"]:
            lines += ["", "Counterexamples observed (negative results are published, never dropped):"]
            for x in sci["counterexamples"]:
                where = ", ".join(v for v in (SET_NAMES[x["set"]], x["row"] and f"row {x['row']}",
                                              x["family"] and f"candidate family {x['family']}") if v)
                lines.append(f"- `{x['id']}` ({where}): {x['details']}")
                if x["not_observed"]:
                    lines.append(f"  - not observed: {'; '.join(x['not_observed'])}")
        if sci.get("note"):
            lines += ["", sci["note"]]
    ci = doc["ci"]
    lines += ["", f"Research gate, `fail_on: {ci['fail_on']}`: {ci['rule']}. "
                  f"It {'fails' if ci['job_fails'] else 'passes'}: {ci['why']}.",
              "", "Not a certification. One subject revision, one run."]
    return "\n".join(lines) + "\n"


def load(bundle: Path) -> dict:
    return json.loads((Path(bundle) / "experiment.json").read_text(encoding="utf-8"))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("summary"); s.add_argument("bundle"); s.add_argument("--target", default="")
    o = sub.add_parser("outputs"); o.add_argument("bundle")
    g = sub.add_parser("gate"); g.add_argument("bundle"); g.add_argument("--fail-on", choices=sorted(FAIL_ON),
                                                                         default="experiment")
    args = p.parse_args(argv)
    doc = load(args.bundle)
    if args.cmd == "summary":
        sys.stdout.write(summary(doc, args.target))
        return 0
    if args.cmd == "outputs":
        print(f"experiment={doc['experiment']['status']}")
        print(f"scientific={doc['scientific_result']['status']}")
        print(f"headline={headline(doc)}")
        return 0
    fails, why = gate(doc, args.fail_on)
    print(f"{'FAIL' if fails else 'ok'}: {why}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
