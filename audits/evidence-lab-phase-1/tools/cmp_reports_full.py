"""Two harness reports, field by field, except the fields that name the run itself.

    python cmp_reports_full.py A.json B.json
Exit 0 when every other field is equal.
"""
import json, sys
SKIP = {"evidence_binding", "ran_at", "source_revision"}
a, b = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
keys = sorted(set(a) | set(b))
diff = [k for k in keys if k not in SKIP and a.get(k) != b.get(k)]
print(f"fields: A {len(a)}, B {len(b)}; compared {len([k for k in keys if k not in SKIP])}, "
      f"skipped {sorted(SKIP & set(keys))}")
print(f"differing fields: {diff or 'none'}")
for k in sorted(SKIP & set(keys)):
    if a.get(k) != b.get(k):
        print(f"  {k} differs, as it names the run: A {json.dumps(a.get(k))[:160]}")
        print(f"  {' ' * len(k)}                          B {json.dumps(b.get(k))[:160]}")
sys.exit(1 if diff else 0)
