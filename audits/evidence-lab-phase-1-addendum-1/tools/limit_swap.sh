#!/usr/bin/env bash
# A stated limit of the conformance gate, measured: two vectors outside the eight rows with an
# outcome reading swap a PASS and a gap (CT-R2-002 PASS -> IMPLEMENTATION_GAP, CT-R0-001
# IMPLEMENTATION_GAP -> PASS, in every adapter). Both jobs simulated on a copy of FINAL with
# that change; then tools/check_coherence.py on the copy, without and with the change.
#   limit_swap.sh FINAL OUT_DIR
set -uo pipefail
FINAL=$1; OUT=$2
S=/tmp/claude-0/-home-user/7ad1403b-2e87-5a49-b5e7-effea8a1740d/scratchpad
REPO=$S/merge/repo; PY=$S/venv312/bin/python; T=$S/final-tools
export PATH="$S/venv312/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
W=$S/verify/swap; rm -rf "$W"; mkdir -p "$W"
git -C "$REPO" worktree prune
git -C "$REPO" worktree add -q --detach "$W/wt" "$FINAL"
mkc() { cp -a "$W/wt" "$W/$1" && rm -f "$W/$1/.git" && git -C "$W/$1" init -q && git -C "$W/$1" add -A && git -C "$W/$1" -c user.name=sim -c user.email=sim@localhost commit -q -m "sim: $1 (local copy)"; }
mkc normal; mkc swap
(cd "$W/swap" && patch -s -p1 < "$T/mutations/swap-pass-and-gap-CT-R2-002-CT-R0-001.patch" && git add -A && git -c user.name=sim -c user.email=sim@localhost commit -q -m "sim: mutation swap")
{
  echo "# Limit of the conformance gate: a swap of a PASS and a gap between two vectors outside the eight outcome rows"
  echo "# FINAL $(git -C "$W/wt" rev-parse HEAD); $(date -u +'%d %b %Y, %H:%M UTC'); $($PY --version)"
  echo "swap copy: $(git -C "$W/swap" diff --stat HEAD~1 | tail -1)"
  echo; echo "##### scenario swap (fail_on: experiment)"
  $PY "$T/sim_gates.py" "$W/swap" "$W/out-swap"
  for c in normal swap; do
    echo; echo "##### tools/check_coherence.py on the $c copy (last line)"
    (cd "$W/$c" && $PY tools/check_coherence.py 2>&1 | tail -1)
  done
} > "$OUT/C-limit-swap.txt" 2>&1
cp "$W/out-swap/result.json" "$W/result-swap.json"
# The two vectors in the swap copy's report, as the run job left it in its bundle.
R=$(find "$W/out-swap/run/runner_temp/evidence" -name report.json | head -1)
$PY - "$R" >> "$OUT/C-limit-swap.txt" 2>&1 <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
rows = {x.get("vector_id") or x.get("id"): x for x in r.get("results", [])}
print("\n##### in the swap copy's bundle (report.json)")
for v in ("CT-R2-002", "CT-R0-001"):
    x = rows.get(v, {})
    print(f"  {v}: {x.get('status')}  {x.get('details') or x.get('gap_note') or ''}")
s = r.get("summary") or r.get("vector_summary")
print("  vector summary:", json.dumps(s, sort_keys=True))
PY
git -C "$REPO" worktree remove --force "$W/wt"
