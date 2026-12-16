#!/usr/bin/env bash
# Merge draft PR #91 (head 18c5679) into main (ccfd817) and into the candidate FINAL, in a
# sandbox clone whose push URL is /dev/null; abort each merge. Nothing is pushed.
#   merge_pr91_sandbox.sh FINAL OUT_FILE
set -uo pipefail
FINAL=$1; OUT=$2
S=/tmp/claude-0/-home-user/7ad1403b-2e87-5a49-b5e7-effea8a1740d/scratchpad
W=$S/sandbox91; rm -rf "$W"
git clone -q --no-checkout /home/user/reg-conformance "$W" && cd "$W" || exit 1
git remote set-url --push origin /dev/null
git fetch -q "$S/merge/repo" "$(git -C "$S/merge/repo" rev-parse "$FINAL")"
PR91=18c5679f96132b5d3e944632d665f1ae3bf36975; MAIN=ccfd8172bd2458618e27ef7ac47fef808b9725b1
git fetch -q origin "$PR91" || { echo "cannot fetch PR #91 head $PR91" > "$OUT"; exit 1; }
CAND=$(git -C "$S/merge/repo" rev-parse "$FINAL")
{
  echo "# Merge of draft PR #91 (head ${PR91:0:7}, base b495e27) into main and into the candidate, in a sandbox clone"
  echo "# $(date -u +'%d %b %Y, %H:%M UTC'). Push URL /dev/null; each merge aborted; nothing was pushed."
  git merge-base --is-ancestor "$MAIN" "$CAND" && echo "# ${MAIN:0:7} is an ancestor of ${CAND:0:7}: merging the candidate into main at ${MAIN:0:7} is a fast-forward."
  for base in "$MAIN" "$CAND"; do
    git checkout -q --detach -f "$base"
    echo; echo "## merge ${PR91:0:7} into ${base:0:7}"
    git -c user.name=sandbox -c user.email=sandbox@localhost merge --no-edit --no-ff "$PR91" 2>&1 | grep -E "^CONFLICT|^Automatic merge failed"
    for f in $(git diff --name-only --diff-filter=U); do echo "  left in conflict: $f, $(grep -c '^<<<<<<< ' "$f") hunk(s)"; done
    git merge --abort
  done
} > "$OUT" 2>&1
