"""The table of both gates, from the result.json files that sim_gates.py wrote.

    python gate_table_both.py DIR [PREFIX [KEYS]]   (reads DIR/<PREFIX><scenario>.json; PREFIX result-)
"""
import json, sys
from pathlib import Path

ROWS = [("normal", "The candidate as committed", "experiment"),
        ("normal-vectors", "The candidate as committed", "vectors"),
        ("normal-all", "The candidate as committed", "all"),
        ("vector_regression", "A REG vector regression: receipts no longer verify (CT-R4-007 FAIL)", "experiment"),
        ("kernel_fix", "A kernel fix: a blank token is refused (PX-CT-R3-001 PASS)", "experiment"),
        ("pass_to_gap", "A vector that passed becomes a gap (CT-R2-002)", "experiment"),
        ("outcome_regression", "An outcome-reading regression: a consumed grant is committed again (CT-R4-003)", "experiment"),
        ("wiring_change", "A change to the gates' wiring (paths-ignore on pull_request)", "experiment"),
        ("instrument_fails", "The instrument fails its own check", "experiment"),
        ("harness_crashes", "The harness crashes (unknown port)", "experiment"),
        ("no_bundle", "The run job's checkout fails: no bundle", "experiment")]


def step(job, *prefixes):
    return next((oc for label, oc, _ in job["steps"] if label.startswith(prefixes)), "-")


d = Path(sys.argv[1])
prefix = sys.argv[2] if len(sys.argv) > 2 else "result-"
keys = sys.argv[3].split(",") if len(sys.argv) > 3 else None
print("| Scenario | `fail_on` | Instrument exit | Experiment / scientific result | Research gate | Job `run` "
      "| Vectors rule | Known results | Wiring | Job `conformance-gate` |")
print("|---|---|---|---|---|---|---|---|---|---|")
for key, text, fail_on in ROWS:
    if keys is not None and key not in keys:
        continue
    r = json.loads((d / f"{prefix}{key}.json").read_text(encoding="utf-8"))
    run, gate = r["run"], r["conformance-gate"] or {"steps": [], "conclusion": "no such job"}
    o = run["outputs"]
    exp = o.get("bundle", {}).get("experiment"); sci = o.get("bundle", {}).get("scientific")
    # A workflow whose instrument step records no exit code (main before this pull request):
    # the step's own outcome.
    instrument = o.get('instrument', {}).get('code') or f"step {step(run, 'Check the instrument')}"
    built = step(run, 'Build the evidence bundle') == "success"
    bundle = (exp + ' / ' + sci) if exp else ("bundle, no experiment.json" if built else "no bundle")
    print(f"| {text} | {fail_on} | {instrument} | "
          f"{bundle} | {step(run, 'Research gate', 'Job status', 'Fail on FAIL only')} | {run['conclusion']} | "
          f"{step(gate, 'Conformance gate: no REG')} | {step(gate, 'Conformance gate: the reference')} | "
          f"{step(gate, 'Conformance gate: the two')} | {gate['conclusion']} |")
