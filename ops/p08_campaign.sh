#!/usr/bin/env bash
# P08 — campagne de comparaison normalisée e1ee3a5 <-> 80c2963, environnements isolés.
# Candidat 5.7.7 épinglé à 38c198b (seule révision autorisée). Ne pas commiter dans #91.
set -euo pipefail
HARNESS_SHAS="${HARNESS_SHAS:-e1ee3a5 80c2963f777edf80da7f892a135238811c89f94b}"
CANDIDATE="${CANDIDATE:-38c198b}"
WORK="$(pwd)/p08"; mkdir -p "$WORK/out"
git clone -q https://github.com/skiredj-prog/reg-conformance.git "$WORK/reg"
git clone -q https://github.com/skiredj-prog/tenir_governance.git "$WORK/tg"
git -C "$WORK/tg" checkout -q "$CANDIDATE"
CAND_FULL="$(git -C "$WORK/tg" rev-parse HEAD)"
case "$CAND_FULL" in "$CANDIDATE"*) : ;; *) echo "CANDIDATE MISMATCH: $CAND_FULL" >&2; exit 1;; esac
echo "candidate pinned: $CAND_FULL"

run_subject () {
  local tag="$1" port="$2" inst="$3" subjrev="$4"
  python -m venv "$WORK/.venv-$tag"
  "$WORK/.venv-$tag/bin/pip" install -q -r "$WORK/reg/requirements.txt"
  eval "$inst"
  "$WORK/.venv-$tag/bin/pip" freeze > "$WORK/out/env-$tag.txt"
  for S in $HARNESS_SHAS; do
    git -C "$WORK/reg" checkout -q "$S"
    local HS; HS="$(git -C "$WORK/reg" rev-parse HEAD)"
    local outf="$WORK/out/r-$tag-$S.json"
    set +e
    ( cd "$WORK/reg" && "$WORK/.venv-$tag/bin/python" -m harness --port "$port" \
        --probes --checks --output "$outf" ) > "$WORK/out/log-$tag-$S.txt" 2>&1
    local rc=$?
    set -e
    echo "$rc" > "$WORK/out/rc-$tag-$S.txt"
    { [ "$rc" -eq 0 ] || [ "$rc" -eq 2 ]; } || { echo "EXEC FAIL $tag $S rc=$rc" >&2; exit 1; }
    test -s "$outf" || { echo "REPORT MISSING $tag $S" >&2; exit 1; }
    "$WORK/.venv-$tag/bin/python" - "$outf" <<'PY' || { echo "REPORT INVALID $tag $S" >&2; exit 1; }
import json,sys
r=json.load(open(sys.argv[1]))
assert isinstance(r,dict)
for k in ("results","conformance_status","exit_code_rule","summary"): assert k in r, k
assert isinstance(r["results"],list) and r["results"]
PY
    echo "$tag $S harness=$HS subject=$subjrev rc=$rc" >> "$WORK/out/manifest.txt"
  done
}
run_subject reference "harness.ports.reference:ReferencePort" "true" "bundled-kernel"
run_subject 570 "harness.ports.tenir_gov:TenirGovPort" \
  "'$WORK/.venv-570/bin/pip' install -q tenir-governance==5.7.0" "5.7.0"
run_subject 576 "harness.ports.tenir_gov_576:TenirGov576Port" \
  "'$WORK/.venv-576/bin/pip' install -q --require-hashes -r '$WORK/reg/pins/tenir-governance-5.7.6.txt'" "5.7.6-pinned"
run_subject 577 "harness.ports.tenir_gov_576:TenirGov576Port" \
  "'$WORK/.venv-577/bin/pip' install -q '$WORK/tg'" "$CAND_FULL"

python - "$WORK" <<'PY'
import json,hashlib,sys,os
W=sys.argv[1]; EXCL={"source_revision","ran_at"}
def load(p):return json.load(open(p))
def norm(o):
    if isinstance(o,dict):return{k:norm(v)for k,v in o.items()if k not in EXCL}
    if isinstance(o,list):return[norm(v)for v in o]
    return o
def h(p):return hashlib.sha256(json.dumps(norm(load(p)),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def diffpaths(a,b,path=""):
    if isinstance(a,dict) and isinstance(b,dict):
        for k in sorted(set(a)|set(b)):
            if k in EXCL:continue
            if k not in a:yield path+"/"+k+" [absent A]";continue
            if k not in b:yield path+"/"+k+" [absent B]";continue
            yield from diffpaths(a[k],b[k],path+"/"+k)
    elif isinstance(a,list) and isinstance(b,list):
        if len(a)!=len(b):yield path+f" [len A={len(a)} B={len(b)}]"
        for i in range(min(len(a),len(b))):yield from diffpaths(a[i],b[i],path+f"[{i}]")
    elif type(a)!=type(b):yield path+" [type]"
    elif a!=b:yield path
shas=os.environ.get("HARNESS_SHAS","e1ee3a5 80c2963f777edf80da7f892a135238811c89f94b").split()
lines=[]
for tag in ("reference","570","576","577"):
    a=f"{W}/out/r-{tag}-{shas[0]}.json"; b=f"{W}/out/r-{tag}-{shas[1]}.json"
    ha,hb=h(a),h(b)
    verdict="MATCH" if ha==hb else "DIFF"
    lines.append(f"{tag} {verdict} {ha[:16]} {hb[:16]}")
    if ha!=hb:
        lines.append("  residual: "+", ".join(list(diffpaths(load(a),load(b)))[:30]))
open(f"{W}/out/P08-summary.txt","w").write("\n".join(lines)+"\n")
print("\n".join(lines))
PY
echo "P08 artifacts in $WORK/out (reports, rc, env, manifest, summary)"
