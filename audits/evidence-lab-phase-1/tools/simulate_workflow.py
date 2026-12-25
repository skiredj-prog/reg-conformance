"""Run the shell steps of conformance-run.yml locally, as a runner would.

    python simulate_workflow.py WORKFLOW HARNESS_SRC SIM_DIR SCENARIO [FAIL_ON]
SCENARIO: normal | instrument_fails | harness_crashes. The two failure
scenarios replace one step's command by a failing one; every other step runs
as written. Expressions ${{ }} appear only in env: blocks and step names, and
are filled in here from the outputs of earlier steps.
"""
import os, re, subprocess, sys
from pathlib import Path
import yaml

wf, src, sim, scenario = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
fail_on = sys.argv[5] if len(sys.argv) > 5 else "experiment"
doc = yaml.safe_load(open(wf, encoding="utf-8"))
job = doc["jobs"]["run"]
temp = sim / "runner_temp"; temp.mkdir(parents=True, exist_ok=True)
(sim / "harness-src").symlink_to(src.resolve())
summary = sim / "step_summary.md"; summary.write_text("")
outputs, outcome = {}, {}
base = dict(os.environ, RUNNER_TEMP=str(temp), GITHUB_STEP_SUMMARY=str(summary), FAIL_ON=fail_on)

def expr(text, sid=None):
    def sub(m):
        e = m.group(1).strip()
        if e.startswith("steps."):
            _, s, _, k = e.split(".")
            return outputs.get(s, {}).get(k, "")
        if e == "matrix.target":
            return "reference"
        if e.startswith("env."):
            return base.get(e[4:], "")
        if "steps.bundle.outputs.headline" in e:
            return outputs.get("bundle", {}).get("headline") or "no bundle built"
        raise ValueError(e)
    return re.sub(r"\$\{\{(.*?)\}\}", sub, str(text))

for step in job["steps"]:
    if "run" not in step:
        continue
    sid, cond = step.get("id"), step.get("if", "")
    name = expr(step.get("name", sid))
    if name == "Install harness dependencies":
        print(f"-- {name}: not run here (the packages are installed in this interpreter)"); continue
    if cond == "steps.instrument.outputs.code == '0'" and outputs.get("instrument", {}).get("code") != "0":
        print(f"-- {name}: skipped ({cond})"); continue
    if not cond and any(v == "failure" for v in outcome.values()):
        print(f"-- {name}: skipped (an earlier step failed)"); continue
    out_file = sim / f"out-{sid or 'x'}"; out_file.write_text("")
    env = dict(base, GITHUB_OUTPUT=str(out_file))
    for k, v in (step.get("env") or {}).items():
        env[k] = expr(v)
    script = step["run"]
    if scenario == "instrument_fails" and sid == "instrument":
        script = script.replace("tests/test_harness.py tests/test_evidence_status.py",
                                "tests/test_harness.py --deliberately-unknown-option")
    if scenario == "harness_crashes" and sid == "run":
        script = script.replace("harness.ports.reference:ReferencePort", "harness.ports.reference:NoSuchPort")
    cwd = sim / "harness-src" if step.get("working-directory") == "harness-src" else sim
    p = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
                       cwd=cwd, env=env, capture_output=True, text=True)
    outputs[sid] = dict(l.split("=", 1) for l in out_file.read_text().splitlines() if "=" in l)
    outcome[sid or name] = "success" if p.returncode == 0 else "failure"
    tail = (p.stdout + p.stderr).strip().splitlines()[-2:]
    print(f"-- {name}: exit {p.returncode}; outputs {outputs[sid]}")
    for line in tail:
        print(f"     {line[:200]}")
bundle = temp / "evidence"
print("bundle files:", sorted(x.name for x in bundle.iterdir()) if bundle.is_dir() else "none")
