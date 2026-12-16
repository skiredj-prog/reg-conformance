"""Run both jobs of conformance-run.yml locally, as a runner would, and report each gate.

    python sim_gates.py REPO SIM_DIR [--fail-on POLICY] [--checkout-fails-in-run]

REPO is a checkout of reg-conformance (a throwaway copy when it carries a mutation).
A workflow without the job conformance-gate (on main before this pull request, or
at 16f45a6 before the answer to the review of pull request #92) is run for its job
run alone.
Each `run:` step runs under bash as GitHub runs it (`-eo pipefail` with `shell: bash`,
`-e` without), in its job's own RUNNER_TEMP, with the step's env and the outputs of
earlier steps. `uses:` steps are modelled: checkout links the copy, setup-python does
nothing (this interpreter is the job's), upload-artifact stores RUNNER_TEMP/evidence
and fails when it is empty (if-no-files-found: error), download-artifact copies it
into the gate job's RUNNER_TEMP and fails when nothing was stored. pip install steps
are not run: the packages are installed in this interpreter. `if:` is evaluated for
the forms the workflow uses: always(), !cancelled(), success() (the default) and
steps.instrument.outputs.code == '0'.
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path
import yaml

ap = argparse.ArgumentParser()
ap.add_argument("repo"); ap.add_argument("sim")
ap.add_argument("--fail-on", default="experiment")
ap.add_argument("--checkout-fails-in-run", action="store_true")
a = ap.parse_args()
repo, sim = Path(a.repo).resolve(), Path(a.sim).resolve()
shutil.rmtree(sim, ignore_errors=True); sim.mkdir(parents=True)
wf = yaml.safe_load((repo / ".github/workflows/conformance-run.yml").read_text(encoding="utf-8"))
artifacts = {}
PATH = f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"


def run_job(name, job):
    ws = sim / name; temp = ws / "runner_temp"; temp.mkdir(parents=True)
    summary = ws / "step_summary.md"; summary.write_text("")
    env0 = dict(os.environ, PATH=PATH, RUNNER_TEMP=str(temp), GITHUB_STEP_SUMMARY=str(summary),
                PYTHONDONTWRITEBYTECODE="1")
    env0.update({k: str(v) for k, v in (wf.get("env") or {}).items()})
    outputs, outcome, failed = {}, {}, False

    def expr(text):
        def sub(m):
            e = m.group(1).strip()
            if e == "inputs.fail_on || 'experiment'":
                return a.fail_on
            if e == "matrix.target":
                return "reference"
            if e == "runner.temp":
                return str(temp)
            if e.startswith("env."):
                return env0.get(e[4:], "")
            if e == "steps.bundle.outputs.headline || 'no bundle built'":
                return outputs.get("bundle", {}).get("headline") or "no bundle built"
            m2 = re.fullmatch(r"steps\.(\w+)\.outputs\.(\w+)", e)
            if m2:
                return outputs.get(m2.group(1), {}).get(m2.group(2), "")
            m2 = re.fullmatch(r"steps\.(\w+)\.outcome", e)
            if m2:
                return outcome.get(m2.group(1), "")
            raise ValueError(f"unmodelled expression: {e}")
        return re.sub(r"\$\{\{(.*?)\}\}", sub, str(text))

    for k, v in (job.get("env") or {}).items():
        env0[k] = expr(v)
    log = []
    for i, step in enumerate(job["steps"]):
        sid = step.get("id") or f"s{i}"
        label = expr(step.get("name") or step.get("uses") or sid)
        cond = str(step.get("if", "")).replace("${{", "").replace("}}", "").strip()
        if cond in ("always()", "!cancelled()"):
            go = True
        elif cond in ("", "success()"):
            go = not failed
        elif cond == "steps.instrument.outputs.code == '0'":
            go = not failed and outputs.get("instrument", {}).get("code") == "0"
        else:
            raise ValueError(f"unmodelled condition: {cond}")
        if not go:
            outcome[sid] = "skipped"; log.append((label, "skipped", "")); continue
        uses = str(step.get("uses", ""))
        detail, ok = "", True
        if uses.startswith("actions/checkout@"):
            if name == "run" and a.checkout_fails_in_run:
                ok, detail = False, "checkout failed (scenario)"
            else:
                (ws / step["with"]["path"]).symlink_to(repo)
        elif uses.startswith("actions/setup-python@"):
            detail = f"this interpreter: {sys.version.split()[0]}"
        elif uses.startswith("actions/upload-artifact@"):
            src = Path(expr(step["with"]["path"]))
            if src.is_dir() and any(src.iterdir()):
                artifacts[expr(step["with"]["name"])] = src; detail = f"stored {expr(step['with']['name'])}"
            else:
                ok, detail = False, "no files found: error"
        elif uses.startswith("actions/download-artifact@"):
            n = expr(step["with"]["name"])
            if n in artifacts:
                shutil.copytree(artifacts[n], expr(step["with"]["path"])); detail = f"fetched {n}"
            else:
                ok, detail = False, f"artifact {n} not found"
        elif "pip install" in step.get("run", ""):
            detail = "not run here: the packages are installed in this interpreter"
        elif "run" in step:
            out_file = ws / f"out-{sid}"; out_file.write_text("")
            env = dict(env0, GITHUB_OUTPUT=str(out_file))
            for k, v in (step.get("env") or {}).items():
                env[k] = expr(v)
            cwd = ws / step["working-directory"] if step.get("working-directory") else ws
            flags = ["-eo", "pipefail"] if step.get("shell") == "bash" else ["-e"]
            if not cwd.exists():
                ok, detail = False, f"no such directory: {cwd.name}"
            else:
                # GitHub substitutes the expressions of a run script before the shell sees it.
                p = subprocess.run(["bash", "--noprofile", "--norc", *flags, "-c", expr(step["run"])],
                                   cwd=cwd, env=env, capture_output=True, text=True)
                (ws / f"log-{sid}.txt").write_text(p.stdout + p.stderr)
                ok = p.returncode == 0
                outputs[sid] = dict(l.split("=", 1) for l in out_file.read_text().splitlines() if "=" in l)
                tail = [l for l in (p.stdout + p.stderr).splitlines() if l.strip()]
                detail = f"exit {p.returncode}" + (f": {tail[-1][:150]}" if tail else "")
        if not ok and step.get("continue-on-error"):
            outcome[sid] = "failure"; log.append((label, "failure (continue-on-error)", detail)); continue
        outcome[sid] = "success" if ok else "failure"
        failed = failed or not ok
        log.append((label, outcome[sid], detail))
    return ("failure" if failed else "success"), log, outputs


result = {}
for name in ("run", "conformance-gate"):
    if name not in wf["jobs"]:
        result[name] = None
        print(f"== job {name}: not in this workflow")
        continue
    concl, log, outputs = run_job(name, wf["jobs"][name])
    result[name] = {"conclusion": concl, "steps": log, "outputs": outputs}
    print(f"== job {name}: {concl}")
    for label, oc, detail in log:
        print(f"   {oc:9s} {label}" + (f"  [{detail}]" if detail else ""))
(sim / "result.json").write_text(json.dumps(result, indent=1, default=str))
