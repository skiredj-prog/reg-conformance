"""Job colour of REG Conformance - Run, before and after phase 1, on six cases.

    python gate_table.py TOOLS_DIR CHECKS_REPORT PROBES_REPORT
Before: the rule of the workflow at e44c7d5 (exit code 0 or 2 green, else red;
no upload when the instrument check or the bundle step fails). After:
tools/evidence_status.py of the branch, for each fail_on policy.
"""
import copy, json, sys
sys.path.insert(0, sys.argv[1])
import evidence_status as ES

checks = json.load(open(sys.argv[2], encoding="utf-8"))
probes = json.load(open(sys.argv[3], encoding="utf-8"))
ALL, VP = ("vectors", "probes", "checks"), ("vectors", "probes")

def with_vector(report, status):
    r = copy.deepcopy(report)
    t = next(x for x in r["results"] if x["status"] == "PASS")
    t["status"], t["details"] = status, "test double"
    r["summary"]["PASS"] -= 1
    r["summary"][status] = r["summary"].get(status, 0) + 1
    r["exit_code"] = {"FAIL": 1, "INCONCLUSIVE": 3}[status]
    return r, t["vector_id"]

fail, fid = with_vector(probes, "FAIL")
inc, iid = with_vector(probes, "INCONCLUSIVE")
cases = [
    ("reference kernel, --probes --checks (this branch's command)", checks, None, 0, 2, ALL),
    ("reference kernel, --probes (the command at e44c7d5)", probes, None, 0, 2, VP),
    (f"a REG vector FAIL ({fid} set to FAIL in the --probes report: a test double)", fail, None, 0, 1, VP),
    (f"a REG vector INCONCLUSIVE ({iid}, same test double)", inc, None, 0, 3, VP),
    ("the harness crashes: no report, exit code 1", None, "missing", 0, 1, ALL),
    ("the instrument fails its own check", None, "missing", 1, None, ALL),
]

def before(report, instrument, code):
    if instrument != 0:
        return "red, nothing uploaded (the job stops at the instrument check)"
    if report is None:
        return "red, nothing uploaded (the bundle step fails without a report)"
    return ("green" if code in (0, 2) else "red") + ", bundle uploaded"

print("| Case | experiment / scientific result | Before (e44c7d5) | After, fail_on experiment (default) | vectors | all |")
print("|---|---|---|---|---|---|")
for name, report, problem, instrument, code, sets in cases:
    doc = ES.build_experiment(report, problem, instrument_exit_code=instrument, harness_exit_code=code,
                              expect_sets=sets)
    cells = []
    for policy in ("experiment", "vectors", "all"):
        fails, _ = ES.gate(doc, policy)
        cells.append(("red" if fails else "green") + ", bundle uploaded")
    print(f"| {name} | {doc['experiment']['status']} / {doc['scientific_result']['status']} | "
          f"{before(report, instrument, code)} | " + " | ".join(cells) + " |")
