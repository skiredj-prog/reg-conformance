"""Compare two harness reports, result by result.

    python compare_runs.py A/report.json B/report.json

Prints, for the REG vectors, the effect probes and the property checks, every
id whose status or details differ, then the vector summaries and exit codes.
Exit 0 when statuses, details, summaries and exit codes are all equal.
"""
import json
import sys


def results(report):
    out = {}
    for name, block in (("vector", {"results": report.get("results", [])}),
                        ("probe", report.get("harness_probes") or {}),
                        ("check", report.get("property_checks") or {})):
        for r in block.get("results", []):
            out[r["vector_id"]] = (name, r["status"], r.get("details", ""))
    return out


def binding(report):
    b = report.get("evidence_binding") or {}
    return {"harness": (b.get("harness") or {}).get("revision"),
            "tree_sha256": (b.get("harness") or {}).get("source_tree_sha256"),
            "python": (b.get("environment") or {}).get("python"), "ran_at": report.get("ran_at")}


a, b = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
ra, rb = results(a), results(b)
print(f"A: {sys.argv[1]}\n   {binding(a)}\nB: {sys.argv[2]}\n   {binding(b)}")
only = sorted(set(ra) ^ set(rb))
status = sorted(k for k in set(ra) & set(rb) if ra[k][1] != rb[k][1])
details = sorted(k for k in set(ra) & set(rb) if ra[k][1] == rb[k][1] and ra[k][2] != rb[k][2])
print(f"ids: A {len(ra)}, B {len(rb)}; present in one only: {only or 'none'}")
print(f"status differences: {[(k, ra[k][1], rb[k][1]) for k in status] or 'none'}")
print(f"details differences (same status): {details or 'none'}")
same_summary = a.get("summary") == b.get("summary")
print(f"vector summary equal: {same_summary}; exit codes: A {a.get('exit_code')}, B {b.get('exit_code')}")
for key in ("C1", "PX-CT-R3-001"):
    print(f"{key}: A {ra.get(key, ('', 'absent'))[1]}, B {rb.get(key, ('', 'absent'))[1]}")
sys.exit(0 if not (only or status or details) and same_summary and a.get("exit_code") == b.get("exit_code") else 1)
