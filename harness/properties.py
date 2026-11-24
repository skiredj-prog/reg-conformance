"""Property view: a second reading of one run, by candidate family.

The families in properties.yaml are candidates. They are not part of the
frozen RFCs and they are not ratified. This module groups the results a run
already produced: it changes no result, no status and no tally, and it draws
no conclusion. It counts.

A family line answers one question: among the checks that exercise this
property, how many were observed to pass or fail on this subject, and how
many could not be run. Its scope block says which results it counted, which
rows it did not count and why, and which rows are flagged RESERVED or
superseded.

Eight registered vectors also have an outcome reading (outcomes.py). For
those rows the view counts the outcome reading and shows the letter beside
it. The letter keeps the row's status in the vector summary.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

FILE = Path(__file__).with_name("properties.yaml")
INDEX = Path(__file__).resolve().parents[1] / "VECTORS.md"
COMPILED = Path(__file__).resolve().parents[1] / "vectors" / "dist" / "vectors.json"
OBSERVED = ("PASS", "FAIL", "INCONCLUSIVE")
NOTE = ("Candidate families, a reading aid. Not part of the frozen RFCs, not a "
        "conformance statement. Effect probes and property checks are counted "
        "here under their own ids; the REG vector summary is unchanged. For a row "
        "with an outcome reading, the view counts that reading and shows the "
        "letter (the vector's scenario as written) beside it; the letter keeps "
        "the row's status in the vector summary.")


def load(path: Path = FILE) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    known = set(data["families"]) | set(data["groups"])
    stray = sorted(set(data["checks"].values()) - known)
    if stray:
        raise ValueError(f"checks attached to unknown families: {stray}")
    return data


def index_rows(path: Path = INDEX) -> dict:
    """The rows of VECTORS.md: id -> its RFC anchor, property and status.
    IMPLEMENTED and DECLARED rows are specified by the frozen RFCs (RN-001
    reading included) or by the ratified RFC-4 v0.3 revision; a RESERVED row
    is a proposal no ratified text specifies. Empty if the index is absent."""
    rows = {}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for line in lines:
        if line.startswith("|") and not line.startswith(("|---", "| vector_id")):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 5:
                rows[cells[0]] = {"rfc": cells[2], "property": cells[3], "status": cells[4]}
                if len(cells) >= 7:
                    rows[cells[0]]["property_family"] = cells[6]
    return rows


def superseded(path: Path = COMPILED) -> dict:
    """id -> the vectors that supersede it (`superseded_by` in vectors/*.yaml,
    read from the compiled set). Empty if the file is absent."""
    try:
        compiled = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {v["id"]: list(v["superseded_by"]) for v in compiled.get("vectors", [])
            if v.get("superseded_by")}


def _status(result) -> str:
    return getattr(result.status, "value", result.status)


def _state(counts: dict) -> str:
    if counts["FAIL"]:
        return "has_fail"
    if counts["PASS"]:
        return "has_pass"
    if counts["INCONCLUSIVE"]:
        return "inconclusive"
    return "not_exercised"


def _worst(found) -> str | None:
    """One state for several observed results: a failure outweighs a pass."""
    for state in ("FAIL", "PASS", "INCONCLUSIVE"):
        if state in found:
            return state
    return None


def view(results, probe_results=(), check_results=(), *, registered=(), executable=(),
         exercises=None, data=None, outcome_results=(), index=None, superseded_by=None) -> dict:
    """Group one run's results by family.

    results, probe_results, check_results: objects with `vector_id` and
    `status`. registered: ids of the registered REG vectors. executable: ids
    that have a scenario in this harness (vectors, probes, property checks).
    exercises: property check id -> the VECTORS.md row it exercises. A
    property check is counted under the family of that row. outcome_results:
    the outcome readings of registered vectors, one per row at most; the view
    counts each in place of the letter result of its row, and shows the
    letter beside it. index and superseded_by default to VECTORS.md and the
    compiled vector set; they only flag rows.
    """
    data = data or load()
    registered, executable = set(registered), set(executable)
    exercises = dict(exercises or {})
    stray = sorted(set(exercises.values()) - set(data["checks"]))
    if stray:
        raise ValueError(f"property checks exercise rows the index does not have: {stray}")
    index = index_rows() if index is None else index
    superseded_by = superseded() if superseded_by is None else superseded_by
    statuses = {r.vector_id: _status(r) for r in results}
    statuses.update({r.vector_id: _status(r) for r in probe_results})
    statuses.update({r.vector_id: _status(r) for r in check_results})
    # Double verdict: the outcome reading is counted, the letter is shown beside it.
    letter = {}
    for r in outcome_results:
        if r.vector_id not in registered or r.vector_id in letter:
            raise ValueError(f"{r.vector_id}: an outcome reading is one per registered vector")
        letter[r.vector_id] = statuses.get(r.vector_id)
        statuses[r.vector_id] = _status(r)

    members, extra = {}, {}
    for row, family in data["checks"].items():
        members.setdefault(family, []).append(row)
    for check, row in exercises.items():
        extra.setdefault(row, []).append(check)

    def own(row):           # every check that exercises this row, the row itself first
        return [row] + extra.get(row, [])

    def has_check(row):     # something in this harness can execute it
        return any(c in executable for c in own(row))

    def runnable(row):
        return row in registered or row.startswith("HX-") or bool(extra.get(row))

    def observed(row):
        return {statuses[c] for c in own(row) if statuses.get(c) in OBSERVED}

    def kind(c):
        return "property check" if c in exercises else "probe" if c.startswith("HX-") else "vector"

    def shown(c):           # an id with its status, the letter beside an outcome reading
        return f"{c} {statuses[c]}" + (f" (letter {letter[c]})" if c in letter else "")

    def why_not(row):
        present = ", ".join(shown(c) for c in own(row) if c in statuses)
        if has_check(row):
            why = "not run on this subject"
        elif row in registered:
            why = "registered vector with no scenario in this harness"
        else:
            return "indexed only: no registered vector and no check"
        return why + (f": {present}" if present else "")

    def scope(rows):
        counted, not_counted, flags = [], [], {}
        for row in rows:
            for c in own(row):
                if statuses.get(c) in OBSERVED:
                    entry = {"id": c, "row": row, "kind": kind(c), "status": statuses[c]}
                    if kind(c) == "vector":
                        entry["reading"] = "outcome" if c in letter else "letter"
                        if c in letter:
                            entry["letter"] = letter[c]
                    counted.append(entry)
            if not observed(row):
                not_counted.append({"row": row, "why": why_not(row)})
            marks = []
            if index.get(row, {}).get("status") == "RESERVED":
                marks.append("RESERVED: a proposal no ratified text specifies")
            if row in superseded_by:
                marks.append("superseded by " + " and ".join(superseded_by[row]))
            if marks:
                flags[row] = marks
        return {"counted": counted, "not_counted": not_counted, "flags": flags}

    out = {}
    for key, meta in list(data["families"].items()) + list(data["groups"].items()):
        rows = members.get(key, [])
        checks = {c: statuses[c] for row in rows for c in own(row) if c in statuses}
        counts = {s: sum(v == s for v in checks.values()) for s in OBSERVED}
        indexed = [r for r in rows if not r.startswith("HX-")]
        out[key] = {
            "title": meta["title"],
            "dimension": meta.get("dimension"),
            "core": key in data["families"],
            "indexed": len(indexed),
            "registered": sum(r in registered for r in rows),
            "executable": sum(has_check(r) for r in rows),
            # Indexed in VECTORS.md, with no registered vector.
            "unregistered": sum(r not in registered for r in indexed),
            # Indexed in VECTORS.md, with neither a registered vector nor a property check.
            "no_check": sum(not runnable(r) for r in indexed),
            **counts,
            # Rows and probes that have a check and gave no observation on this subject.
            "not_run": sum(runnable(r) and not observed(r) for r in rows),
            "state": _state(counts),
            "checks": checks,
            "double_verdict": {r: {"outcome": statuses.get(r), "letter": letter[r]}
                               for r in rows if r in letter},
            "scope": scope(rows),
        }

    core = [f for f in out.values() if f["core"]]
    summary = {"families": len(core),
               **{s: sum(f["state"] == s for f in core)
                  for s in ("has_pass", "has_fail", "inconclusive", "not_exercised")}}
    # The same run read row by row: how much of the index this harness can
    # execute, and how much of it gave an observation on this subject.
    rows = [r for r in data["checks"] if not r.startswith("HX-")]
    states = [_worst(observed(r)) for r in rows]
    index_view = {"indexed": len(rows),
                  "with_check": sum(has_check(r) for r in rows),
                  "observed": sum(s is not None for s in states),
                  **{s: states.count(s) for s in OBSERVED}}
    return {"note": NOTE, "source": "harness/properties.yaml", "status": data.get("status"),
            "summary": summary, "index": index_view, "families": out,
            "double_verdict": {r: {"outcome": statuses[r], "letter": letter[r]} for r in letter},
            "unattached": sorted(set(statuses) - set(data["checks"]) - set(exercises))}


_PLURAL = {"vector": "vectors", "property check": "property checks", "probe": "probes",
           "registered vector": "registered vectors"}


def _many(n, label):
    """'2 vectors (outcome reading)', '1 property check', '3 registered vectors with ...'."""
    if n > 1:
        for one, more in sorted(_PLURAL.items(), key=lambda kv: -len(kv[0])):
            if label.startswith(one):
                label = more + label[len(one):]
                break
    return f"{n} {label}"


def render(v: dict) -> list:
    """Console lines for a property view."""
    lines = ["  By property (candidate families: a reading aid, not a conformance statement)"]

    def line(key, f, width):
        cells = [f"PASS {f['PASS']}", f"FAIL {f['FAIL']}"]
        if f["INCONCLUSIVE"]:
            cells.append(f"inconclusive {f['INCONCLUSIVE']}")
        cells.append(f"not run {f['not_run']}")
        if f["no_check"]:
            cells.append(f"no check {f['no_check']}")
        return f"  {key:<{width}} {f['title'][:54]:<54}  " + "  ".join(cells)

    def scope(f, width):
        """One line: what the family line counted, what it did not, and the flags."""
        sc = f.get("scope")
        if not sc:
            return []
        kinds = {}
        for c in sc["counted"]:
            label = c["kind"] + (" (outcome reading)" if c.get("reading") == "outcome" else "")
            kinds[label] = kinds.get(label, 0) + 1
        why = {}
        for c in sc["not_counted"]:
            reason = c["why"].split(":")[0]
            why[reason] = why.get(reason, 0) + 1
        parts = ["counted: " + (", ".join(_many(n, k) for k, n in kinds.items()) or "none")]
        if why:
            parts.append("not counted: " + ", ".join(_many(n, k) for k, n in why.items()))
        reserved = [r for r, marks in sc["flags"].items() if any(m.startswith("RESERVED") for m in marks)]
        replaced = [r for r, marks in sc["flags"].items() if any(m.startswith("superseded") for m in marks)]
        if reserved:
            parts.append("RESERVED: " + " ".join(reserved))
        if replaced:
            parts.append("superseded: " + " ".join(replaced))
        return [f"  {'':<{width}}   " + "; ".join(parts)]

    core = [(k, f) for k, f in v["families"].items() if f["core"]]
    width = max(len(k) for k, _ in core)
    for k, f in core:
        lines.append(line(k, f, width))
        lines += scope(f, width)
    seen = [(k, f) for k, f in v["families"].items()
            if not f["core"] and (f["PASS"] or f["FAIL"] or f["INCONCLUSIVE"])]
    if seen:
        lines.append("  Outside the candidate core")
        width = max(len(k) for k, _ in seen)
        for k, f in seen:
            lines.append(line(k, f, width))
            lines += scope(f, width)
    s = v["summary"]
    tail = (f"  {s['families']} candidate families: {s['has_pass']} with a passing check and "
            f"no failing one, {s['has_fail']} with a failing check")
    if s["inconclusive"]:
        tail += f", {s['inconclusive']} inconclusive only"
    lines.append(tail + f", {s['not_exercised']} not exercised")
    i = v["index"]
    seen = ", ".join(f"{k} {i[k]}" for k in OBSERVED if i[k]) or "none"
    lines.append(f"  {i['indexed']} indexed properties: {i['with_check']} have an executable check "
                 f"in this harness; {i['observed']} gave an observation on this subject ({seen})")
    dv = v.get("double_verdict") or {}
    if dv:
        differ = [f"{r} (outcome {d['outcome']}, letter {d['letter']})"
                  for r, d in dv.items() if d["outcome"] != d["letter"]]
        lines.append(f"  Double verdict: the outcome reading is counted on {len(dv)} rows, the letter "
                     "keeps their status; they differ on " + (", ".join(differ) if differ else "none"))
    return lines
