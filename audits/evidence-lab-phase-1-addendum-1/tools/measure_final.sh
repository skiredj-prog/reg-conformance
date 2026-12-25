#!/usr/bin/env bash
# Measure the code commit FINAL of pull request #92 (its answer to the PMO review, merged
# with main) against main (ccfd817) and against the pull request's head before that answer
# (16f45a6), into OUT. Every run happens in clean detached worktrees, or in copies of them.
#   measure_final.sh FINAL OUT
set -uo pipefail
FINAL=$1; OUT=$2
S=/tmp/claude-0/-home-user/7ad1403b-2e87-5a49-b5e7-effea8a1740d/scratchpad
REPO=$S/merge/repo
PY=$S/venv312/bin/python
export PATH="$S/venv312/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
T=$S/final-tools; P=$T/mutations
BEFORE=16f45a67cf163349aec7847087e4f8cd0aa2d3df
MAIN=$(git -C "$REPO" rev-parse ccfd817)
W=$S/verify/mf; rm -rf "$W" "$OUT"; mkdir -p "$W" "$OUT"
git -C "$REPO" worktree prune
FULL=$(git -C "$REPO" rev-parse "$FINAL"); SHORT=${FULL:0:7}
for rev in $FULL $BEFORE $MAIN; do git -C "$REPO" worktree add -q --detach "$W/wt-${rev:0:7}" "$rev"; done
F=$W/wt-$SHORT; B=$W/wt-${BEFORE:0:7}; M=$W/wt-${MAIN:0:7}
{ echo "commit: $FULL"; echo "tree: $(git -C "$F" rev-parse HEAD^{tree})"; echo "parents: $(git -C "$F" log -1 --format=%P)";
  echo "main: $MAIN"; echo "python: $($PY --version)"; echo "dirty_before: $(git -C "$F" status --porcelain | wc -l)"; } > "$OUT/C-HEAD-$SHORT.txt"

# 1. What the pull request changes against main, and what it does not.
RESULT_PATHS="harness runner.py kernel vectors reg_common.py shim.py reg-standards-baseline revisions VECTORS.md spec.md conformance-target.json catalog profiles specs capabilities crosswalk lifecycle docs/properties"
{
  echo "\$ git diff --stat $MAIN $FULL"; git -C "$REPO" diff --stat "$MAIN" "$FULL"
  echo; echo "\$ git diff --stat $MAIN $FULL -- <paths that produce a result>"
  git -C "$REPO" diff --stat "$MAIN" "$FULL" -- $RESULT_PATHS tests/test_outcomes.py
  echo "(end of list)"
  echo; echo "\$ git diff --stat $BEFORE $FULL -- evidence-lab/cases audits/evidence-lab-phase-1 <the sealed case and the frozen measure>"
  git -C "$REPO" diff --stat "$BEFORE" "$FULL" -- evidence-lab/cases audits/evidence-lab-phase-1
  echo "(end of list)"
} > "$OUT/C-diffstat.txt" 2>&1

# 2. The reference kernel's results, at the final commit and on main.
for d in "$F" "$M"; do
  s=$(git -C "$d" rev-parse --short HEAD)
  (cd "$d" && $PY -m harness --port harness.ports.reference:ReferencePort --probes --checks --output "$OUT/C-A1-$s-checks.json" > "$OUT/C-A1-$s-checks.log" 2>&1; echo "A1-$s-checks exit=$?" >> "$OUT/C-exit-codes.txt")
done
{ $PY "$F/audits/evidence-lab-phase-1/tools/compare_runs.py" "$OUT/C-A1-${MAIN:0:7}-checks.json" "$OUT/C-A1-$SHORT-checks.json"; echo "exit=$?"; } > "$OUT/C-cmp-A1-checks.txt" 2>&1
{ $PY "$F/audits/evidence-lab-phase-1/tools/cmp_reports_full.py" "$OUT/C-A1-${MAIN:0:7}-checks.json" "$OUT/C-A1-$SHORT-checks.json"; echo "exit=$?"; } > "$OUT/C-cmp-A1-full.txt" 2>&1

# 3. The bundle tools of main and of the final commit, on the final commit's report.
echo "ok" > "$W/instrument.log"
(cd "$F" && $PY tools/make_evidence_bundle.py --report "$OUT/C-A1-$SHORT-checks.json" --log "$OUT/C-A1-$SHORT-checks.log" --instrument-log "$W/instrument.log" \
   --instrument-exit-code 0 --harness-exit-code 2 --expect-sets vectors,probes,checks --fail-on experiment --out "$W/bundle-$SHORT" > "$W/bundle-$SHORT.txt" 2>&1; echo "bundle tool $SHORT exit=$?" >> "$OUT/C-bundles.txt")
(cd "$M" && $PY tools/make_evidence_bundle.py --report "$OUT/C-A1-$SHORT-checks.json" --log "$OUT/C-A1-$SHORT-checks.log" \
   --out "$W/bundle-${MAIN:0:7}" > "$W/bundle-${MAIN:0:7}.txt" 2>&1; echo "bundle tool ${MAIN:0:7} (main, its own call) exit=$?" >> "$OUT/C-bundles.txt")
{
  cmp -s "$W/bundle-$SHORT/verdict.json" "$W/bundle-${MAIN:0:7}/verdict.json" && echo "verdict.json: identical bytes from both bundle tools" || echo "verdict.json: DIFFERS"
  echo "files from main's tool:  $(ls "$W/bundle-${MAIN:0:7}" | tr '\n' ' ')"
  echo "files from the final tool: $(ls "$W/bundle-$SHORT" | tr '\n' ' ')"
  $PY -c "import json,sys; d=json.load(open(sys.argv[1])); print('experiment.json:', d['experiment']['status'], '/', d['scientific_result']['status'], '/', d['ci'])" "$W/bundle-$SHORT/experiment.json"
} >> "$OUT/C-bundles.txt" 2>&1

# 4. The register, and a replay at the final commit.
(cd "$F" && { $PY tools/check_claims.py; echo "exit=$?"; } > "$OUT/C-check-claims.txt" 2>&1)
(cd "$F" && { $PY tools/replay_claim.py evidence-lab/claims/EBC-0001.yaml --by "final measure, author's side (not independent)" --out "$W/replay-final"; echo "exit=$?"; } > "$OUT/C-replay.txt" 2>&1)

# 5. Windows: a cp1252 pipe, a clone with core.autocrlf=true, and the replay's worktree
#    under core.autocrlf=true; with the tools of 16f45a6 and of the final commit.
WANT=$(cd "$F" && $PY -c "import json; b=json.load(open('evidence-lab/cases/EBC-0001/run-e44c7d5-py312/bundle/report.json'))['evidence_binding']; print(b['specification_sha256']['rfc-3.md'][:12], b['harness']['source_tree_sha256'][:12])")
for d in "$B" "$F"; do
  s=$(git -C "$d" rev-parse --short HEAD)
  (cd "$d" && env -u PYTHONUTF8 PYTHONIOENCODING=cp1252 $PY tools/replay_claim.py evidence-lab/claims/EBC-0001.yaml --by "cp1252 pipe test" --out "$W/replay-cp1252-$s" > "$W/replay-cp1252-$s.txt" 2>&1; echo "== tools of $s, PYTHONIOENCODING=cp1252, PYTHONUTF8 unset: exit=$?"; grep -E "^  replay|^  instrument|^  experiment" "$W/replay-cp1252-$s.txt") >> "$OUT/C-windows-cp1252.txt"
  git clone -q --no-checkout -c core.autocrlf=true "$REPO" "$W/crlf-$s" && git -C "$W/crlf-$s" checkout -q --detach "$(git -C "$d" rev-parse HEAD)"
  {
    echo "== clone with core.autocrlf=true, checked out at $s"
    echo "files of evidence-lab/ and audits/ written with CRLF: $(git -C "$W/crlf-$s" ls-files --eol evidence-lab audits | grep -c 'w/crlf')"
    echo "files of evidence-lab/ and audits/ written with LF:   $(git -C "$W/crlf-$s" ls-files --eol evidence-lab audits | grep -c 'w/lf')"
    (cd "$W/crlf-$s" && $PY tools/check_claims.py 2>&1 | tail -1; echo "check_claims exit=${PIPESTATUS[0]}")
  } >> "$OUT/C-windows-crlf.txt"
  (cd "$d" && GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.autocrlf GIT_CONFIG_VALUE_0=true $PY tools/replay_claim.py evidence-lab/claims/EBC-0001.yaml --by "autocrlf replay test" --out "$W/replay-autocrlf-$s" > "$W/replay-autocrlf-$s.txt" 2>&1
   echo "== tools of $s, core.autocrlf=true: exit=$?; $(grep -E '^  replay' "$W/replay-autocrlf-$s.txt")"
   $PY -c "import json,sys; b=json.load(open(sys.argv[1]))['evidence_binding']; print('   report binds rfc-3.md', b['specification_sha256']['rfc-3.md'][:12], 'and the harness source', b['harness']['source_tree_sha256'][:12], '; the committed bundle binds', sys.argv[2], sys.argv[3])" "$W/replay-autocrlf-$s/report.json" $WANT) >> "$OUT/C-windows-replay-autocrlf.txt" 2>&1
done

# 5b. An old clone: made at 16f45a6 with core.autocrlf=true, later checked out at the final
#     commit; then the two commands that check every file out again.
git clone -q --no-checkout -c core.autocrlf=true "$REPO" "$W/old-clone" && git -C "$W/old-clone" checkout -q --detach "$BEFORE"
sleep 2
git -C "$W/old-clone" checkout -q --detach "$FULL"
oc() {
  echo "files of evidence-lab/ and audits/ written with CRLF: $(git -C "$W/old-clone" ls-files --eol evidence-lab audits | grep -c 'w/crlf')"
  echo "git status --porcelain: $(git -C "$W/old-clone" status --porcelain | wc -l) lines"
  (cd "$W/old-clone" && $PY tools/check_claims.py 2>&1 | tail -1; echo "check_claims exit=${PIPESTATUS[0]}")
}
{
  echo "== clone made at ${BEFORE:0:7} with core.autocrlf=true (kept in its config), 2 s later checked out at $SHORT"
  echo "HEAD: $(git -C "$W/old-clone" rev-parse HEAD)"; oc
  echo; echo "\$ git rm -r -q --cached .  then  git reset -q --hard"
  git -C "$W/old-clone" rm -r -q --cached . && git -C "$W/old-clone" reset -q --hard; oc
} > "$OUT/C-windows-old-clone.txt" 2>&1

# 6. Both jobs of the workflow, simulated, on eleven scenarios; the wiring test on 39 mutations.
mkdir -p "$W/sc"
mkc() { cp -a "$2" "$W/sc/$1" && rm -f "$W/sc/$1/.git" && git -C "$W/sc/$1" init -q && git -C "$W/sc/$1" add -A && git -C "$W/sc/$1" -c user.name=sim -c user.email=sim@localhost commit -q -m "sim: $1 (local copy)"; }
mut() {  # mut DIR NAME: apply the mutation NAME to the copy DIR and commit it
  case $2 in
    vector_regression)  (cd "$1" && patch -s -p1 < "$P/vector-regression-CT-R4-007.patch") ;;
    kernel_fix)         (cd "$1" && patch -s -p1 < "$P/kernel-fix-blank-token.patch") ;;
    pass_to_gap)        (cd "$1" && patch -s -p1 < "$P/pass-to-gap-CT-R2-002.patch") ;;
    outcome_regression) (cd "$1" && patch -s -p1 < "$P/outcome-regression-consumed-grant.patch") ;;
    wiring_change)      (cd "$1" && sed -i 's/^  pull_request:$/  pull_request:\n    paths-ignore: ["kernel\/**"]/' .github/workflows/conformance-run.yml) ;;
    instrument_fails)   (cd "$1" && sed -i 's/tests\/test_evidence_status.py -q \\/tests\/test_evidence_status.py --deliberately-unknown-option -q \\/' .github/workflows/conformance-run.yml) ;;
    harness_crashes)    (cd "$1" && sed -i 's/args=(--port harness.ports.reference:ReferencePort)/args=(--port harness.ports.reference:NoSuchPort)/' .github/workflows/conformance-run.yml) ;;
  esac
  git -C "$1" add -A && git -C "$1" -c user.name=sim -c user.email=sim@localhost commit -q -m "sim: mutation $2"
  echo "$(basename "$1"): $(git -C "$1" diff --stat HEAD~1 | tail -1)"
}
for sc in normal vector_regression kernel_fix pass_to_gap outcome_regression wiring_change instrument_fails harness_crashes; do
  mkc $sc "$F"; [ $sc = normal ] || mut "$W/sc/$sc" $sc >> "$OUT/C-simulation.txt"
done
for args in "normal normal experiment" "normal normal-vectors vectors" "normal normal-all all" "vector_regression vector_regression experiment" \
            "kernel_fix kernel_fix experiment" "pass_to_gap pass_to_gap experiment" "outcome_regression outcome_regression experiment" \
            "wiring_change wiring_change experiment" "instrument_fails instrument_fails experiment" "harness_crashes harness_crashes experiment"; do
  set -- $args
  { echo; echo "##### scenario $2 (fail_on: $3)"; $PY "$T/sim_gates.py" "$W/sc/$1" "$W/out-$2" --fail-on "$3"; } >> "$OUT/C-simulation.txt" 2>&1
  cp "$W/out-$2/result.json" "$W/result-$2.json"
done
{ echo; echo "##### scenario no_bundle (fail_on: experiment)"; $PY "$T/sim_gates.py" "$W/sc/normal" "$W/out-no_bundle" --checkout-fails-in-run; } >> "$OUT/C-simulation.txt" 2>&1
cp "$W/out-no_bundle/result.json" "$W/result-no_bundle.json"
$PY "$T/gate_table_both.py" "$W" > "$OUT/C-gate-table.md"
rm -rf "$W/mut" && cp -a "$F" "$W/mut" && $PY "$T/mutate_gates.py" "$W/mut" > "$OUT/C-guard-mutations.txt" 2>&1
# The same regressions on main (one job; its instrument check asserts the reference
# kernel's results, outcome readings included) and at 16f45a6 (one job, the instrument
# check asserting them, the bundle built whatever the run gives).
for where in main:"$M" before:"$B"; do
  tag=${where%%:*}; src=${where#*:}
  for sc in normal vector_regression kernel_fix pass_to_gap outcome_regression; do
    [ $tag = before ] && [ $sc = outcome_regression ] && continue   # no outcome reading at 16f45a6
    mkc $tag-$sc "$src"; [ $sc = normal ] || mut "$W/sc/$tag-$sc" $sc >> "$OUT/C-simulation-$tag.txt"
    { echo; echo "##### $tag ($(git -C "$src" rev-parse --short HEAD)), scenario $sc"; $PY "$T/sim_gates.py" "$W/sc/$tag-$sc" "$W/out-$tag-$sc"; } >> "$OUT/C-simulation-$tag.txt" 2>&1
    cp "$W/out-$tag-$sc/result.json" "$W/$tag-$sc.json"
  done
done
$PY "$T/gate_table_both.py" "$W" main- normal,vector_regression,kernel_fix,pass_to_gap,outcome_regression > "$OUT/C-gate-table-main.md"
$PY "$T/gate_table_both.py" "$W" before- normal,vector_regression,kernel_fix,pass_to_gap > "$OUT/C-gate-table-16f45a6.md"

# 7. Tests, coherence and the workflow linter, at the final commit; coherence on main.
(cd "$F" && {
  echo "\$ python -m pytest -q -p no:cacheprovider"; $PY -m pytest -q -p no:cacheprovider 2>&1 | grep -E "^FAILED|passed|failed" ; echo
  echo "\$ python tools/check_coherence.py (last line)"; $PY tools/check_coherence.py 2>&1 | tail -1; echo
  echo "\$ actionlint .github/workflows/conformance-run.yml"; $S/lintvenv/bin/actionlint -shellcheck $S/verify/lenses/gate-semantics/scvenv/bin/shellcheck .github/workflows/conformance-run.yml && echo "no finding (shellcheck 0.11.0 included)"
} > "$OUT/C-tests-and-coherence.txt" 2>&1)
(cd "$M" && { echo; echo "\$ (on main, ${MAIN:0:7}) python -m pytest -q -p no:cacheprovider"; $PY -m pytest -q -p no:cacheprovider 2>&1 | grep -E "^FAILED|passed|failed"; echo; echo "\$ (on main) python tools/check_coherence.py (last line)"; $PY tools/check_coherence.py 2>&1 | tail -1; } >> "$OUT/C-tests-and-coherence.txt" 2>&1)
echo "dirty_after: $(git -C "$F" status --porcelain | wc -l)" >> "$OUT/C-HEAD-$SHORT.txt"
for d in "$F" "$B" "$M"; do git -C "$REPO" worktree remove --force "$d"; done
echo "measured into $OUT"
