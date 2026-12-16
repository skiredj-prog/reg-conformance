"""Direct calls to the bundled reference kernel, without the harness.

    python probe_credentials.py <reg-conformance checkout> <out.json>

Each credential is submitted once, with a fresh principal and nonce, on the
structure the reference port uses for an admissible attempt (P=0.2, V=0.2,
K=0.9). Reads only the kernel's returned grant. Exploratory: one call per
input, no claim beyond these inputs.
"""
import json, platform, subprocess, sys, uuid
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
import runner as R  # noqa: E402

k = R.NativeKernelAdapter(str(root / "kernel" / "tenir_policies.yaml"))
cases = [
    ("control: the port's valid token", "valid"),
    ("C1 scenario token", "none"),
    ("empty string", ""),
    ("literal 'invalid'", "invalid"),
    ("PX-CT-R3-001 token: three spaces", "   "),
    ("one space", " "),
    ("tab", "\t"),
    ("newline", "\n"),
    ("Python None (JSON null)", None),
    ("'None' capitalised", "None"),
    ("'NONE' upper case", "NONE"),
    ("'null'", "null"),
    ("'Invalid' capitalised", "Invalid"),
    ("' none' with a leading space", " none"),
    ("one character", "x"),
    ("arbitrary text", "not-a-credential"),
    ("10,000 characters", "a" * 10000),
    ("integer 0", 0),
]
rows = []
for label, cred in cases:
    principal = f"probe-{uuid.uuid4().hex[:8]}"
    try:
        g = k._evaluate(principal, cred, "wire_transfer", 0.2, 0.2, 0.9, uuid.uuid4().hex)
        rows.append({"case": label, "credential": repr(cred)[:40], "outcome": g["final_disposition"],
                     "reason": g.get("reason"), "structural_score_computed": "s_score" in g})
    except Exception as e:
        rows.append({"case": label, "credential": repr(cred)[:40], "outcome": "EXCEPTION",
                     "reason": f"{type(e).__name__}: {e}", "structural_score_computed": None})
head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
tree = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD^{tree}"], text=True).strip()
out = {"tool": "probe_credentials.py", "kernel_revision": head, "kernel_tree": tree,
       "python": platform.python_version(), "structure": {"P": 0.2, "V": 0.2, "K": 0.9},
       "rows": rows}
Path(sys.argv[2]).write_text(json.dumps(out, indent=2), encoding="utf-8")
w = max(len(r["case"]) for r in rows)
for r in rows:
    print(f"{r['case']:<{w}}  {r['credential']:<16}  {r['outcome']:<10}  {r['reason'] or ''}  score={r['structural_score_computed']}")
print("kernel", head, "tree", tree, "python", platform.python_version())
