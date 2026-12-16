"""Rapport des annexes candidates REG-ARCH v0.4.1, lié à un SHA (lots A, B et C, PMO-REG-ARCH-DEC-2026-12-02).

Exécute les tests de modèle (test_annexes.py), les oracles de la candidate
(audits/reg-arch-v0.4.1/test_contract_oracles.py, non modifiés) et la qualification
par mutants (mutants.py), puis donne pour chaque ligne de traceability.candidate.json
un statut par niveau : PASS, FAIL, CANNOT_EVALUATE ou NOT_APPLICABLE (justifié).

Un PASS du niveau « modèle » dit que les annexes candidates se comportent comme leurs
tests l'attendent. Il ne dit rien de la conformité d'une implémentation : le niveau
« natif » reste CANNOT_EVALUATE tant que dure NATIVE_REFINEMENT_HOLD. Aucun niveau sans
test n'est compté comme passant.

Usage : python report.py --out RÉPERTOIRE [--require-clean]
Écrit RÉPERTOIRE/report.json et RÉPERTOIRE/REPORT.md. Code de sortie : 0 si tous les
tests exécutés passent et tous les mutants sont détectés, 1 sinon, 2 si --require-clean
est demandé et que l'arbre de travail n'est pas propre (les résultats ne seraient alors
liés à aucun SHA).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

import yaml

import lc_model
import mutants
import test_annexes

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INPUTS = [
    "specs/reg-arch/v0.4.1-candidate/REG-ARCH.md",
    "audits/reg-arch-v0.4.1/trace-schema.json",
    "audits/reg-arch-v0.4.1/test_contract_oracles.py",
    "experiments/reg-tranche1-latence-200ms.json",
    "glossary/glossary-v1.yaml",
    "lifecycle/attempt_state.py",
]
TRACEABILITY = json.loads((HERE / "traceability.candidate.json").read_text(encoding="utf-8"))
NOT_IMPLEMENTED = {
    "candidate_tests": "tests du §12 spécifiés, sans implémentation exécutable dans le dépôt",
    "capture_boundary": "banc Capture Boundary hors dépôt, aucune campagne exécutée",
}
SHORT_REASON = {"candidate_tests": "non implémentés", "capture_boundary": "aucune campagne"}
LEVELS = [
    ("model", "Modèle"),
    ("candidate_oracles", "Oracles A-xx"),
    ("candidate_tests", "Tests T-xx (§12)"),
    ("capture_boundary", "Capture Boundary"),
    ("native", "Natif"),
]


class Recorder(unittest.TestResult):
    """Garde le résultat de chaque test sous son nom de méthode."""

    def __init__(self):
        super().__init__()
        self.outcomes = {}

    def _put(self, test, status, detail=None):
        self.outcomes[test.id().split(".")[-1]] = {"status": status, "detail": detail}

    def addSuccess(self, test):
        super().addSuccess(test)
        self._put(test, "PASS")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._put(test, "FAIL", self._exc_info_to_string(err, test).strip().splitlines()[-1])

    def addError(self, test, err):
        super().addError(test, err)
        self._put(test, "FAIL", "erreur : " + self._exc_info_to_string(err, test).strip().splitlines()[-1])

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._put(test, "CANNOT_EVALUATE", f"test sauté : {reason}")

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self._put(test, "FAIL", "échec attendu (non passant)")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._put(test, "FAIL", "succès inattendu d'un test marqué en échec attendu")


def run_classes(classes):
    loader = unittest.TestLoader()
    suite = unittest.TestSuite(loader.loadTestsFromTestCase(c) for c in classes)
    recorder = Recorder()
    suite.run(recorder)
    return recorder.outcomes


def oracle_ids(outcomes):
    """Regroupe les tests test_Ann_* des oracles par identifiant A-nn."""
    grouped = {}
    for name, result in outcomes.items():
        if name.startswith("test_A") and name[6:8].isdigit():
            grouped.setdefault(f"A-{name[6:8]}", []).append((name, result["status"]))
    return grouped


def combine(entries):
    """PASS seulement si chaque test rattaché passe ; un FAIL l'emporte sur tout le reste."""
    statuses = [status for _, status in entries]
    if "FAIL" in statuses:
        return "FAIL"
    if statuses and all(status == "PASS" for status in statuses):
        return "PASS"
    return "CANNOT_EVALUATE"


def row_levels(row, model_outcomes, oracles_by_id):
    levels = {}
    if row.get("model_not_testable"):
        levels["model"] = {"status": "NOT_APPLICABLE", "why": row["model_not_testable"], "tests": []}
    elif not row["model_tests"]:
        levels["model"] = {"status": "CANNOT_EVALUATE", "why": "aucun test de modèle rattaché", "coverage": "none", "tests": []}
    else:
        entries = [(name, model_outcomes.get(name, {"status": "CANNOT_EVALUATE"})["status"]) for name in row["model_tests"]]
        levels["model"] = {"status": combine(entries), "tests": entries}

    if not row["candidate_oracles"]:
        levels["candidate_oracles"] = {"status": "CANNOT_EVALUATE", "why": "aucun oracle de la candidate rattaché",
                                       "coverage": "none", "tests": []}
    else:
        entries = []
        for oracle_id in row["candidate_oracles"]:
            entries.extend(oracles_by_id.get(oracle_id, [(oracle_id, "CANNOT_EVALUATE")]))
        levels["candidate_oracles"] = {"status": combine(entries), "ids": row["candidate_oracles"], "tests": entries}

    for key in ("candidate_tests", "capture_boundary"):
        if row[key]:
            levels[key] = {"status": "CANNOT_EVALUATE", "why": NOT_IMPLEMENTED[key], "short": SHORT_REASON[key],
                           "ids": row[key]}
        else:
            levels[key] = {"status": "CANNOT_EVALUATE", "why": "aucun test de ce niveau rattaché", "coverage": "none", "ids": []}

    levels["native"] = dict(TRACEABILITY["native_default"])
    return levels


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    completed = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return completed.stdout.strip() if completed.returncode == 0 else None


def provenance():
    dirty = git("status", "--porcelain", "--untracked-files=all")
    annex_files = sorted(p for p in HERE.iterdir() if p.is_file() and not p.name.endswith(".pyc"))
    return {
        "commit": git("rev-parse", "HEAD"),
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "worktree_clean": dirty == "",
        "worktree_changes": dirty.splitlines()[:50] if dirty else [],
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "python": sys.version.split()[0],
        "pyyaml": yaml.__version__,
        "platform": platform.platform(),
        "annex_sha256": {p.name: sha256(p) for p in annex_files},
        "input_sha256": {rel: sha256(ROOT / rel) for rel in INPUTS},
    }


def build_report():
    model_outcomes = run_classes(test_annexes.TEST_CLASSES)
    oracle_outcomes = run_classes([lc_model.oracles.ContractOracles])
    oracles_by_id = oracle_ids(oracle_outcomes)
    reference_total, reference_failed, mutant_results = mutants.qualify()

    rows = []
    for row in TRACEABILITY["rows"]:
        rows.append({"clause": row["clause"], "title": row["title"], "elements": row["elements"],
                     "levels": row_levels(row, model_outcomes, oracles_by_id)})

    counts = {key: {} for key, _ in LEVELS}
    for row in rows:
        for key, _ in LEVELS:
            status = row["levels"][key]["status"]
            counts[key][status] = counts[key].get(status, 0) + 1

    def tally(outcomes):
        statuses = [r["status"] for r in outcomes.values()]
        return {s: statuses.count(s) for s in ("PASS", "FAIL", "CANNOT_EVALUATE") if statuses.count(s)}

    killed = [label for label, by in mutant_results if by]
    report = {
        "id": "REG-ARCH-ANNEXES-REPORT",
        "status": "Rapport de tests de modèle sur des annexes candidates. Non normatif ; ne qualifie aucune implémentation.",
        "mandate": "Directive PMO-REG-ARCH-DEC-2026-12-02, lots A, B et C (DEC-01 à DEC-10, contrats de portes). "
                   "RATIFICATION_HOLD, NATIVE_REFINEMENT_HOLD, MERGE_HOLD.",
        "provenance": provenance(),
        "summary": {
            "model_tests": {"total": len(model_outcomes), **tally(model_outcomes)},
            "candidate_oracle_tests": {"total": len(oracle_outcomes), **tally(oracle_outcomes)},
            "mutants": {"total": len(mutant_results), "detected": len(killed),
                        "reference_tests": reference_total, "reference_failures": reference_failed},
            "clauses_by_level": counts,
        },
        "model_tests": model_outcomes,
        "candidate_oracle_tests": oracle_outcomes,
        "mutants": [{"mutant": label, "status": "DETECTED" if by else "SURVIVED", "killed_by": by}
                    for label, by in mutant_results],
        "rows": rows,
        "reading": [
            "Le niveau « modèle » porte sur les machines et contrats candidats de ce répertoire, pas sur un runtime.",
            "Les oracles A-xx sont ceux de la candidate, exécutés sans modification.",
            "CANNOT_EVALUATE n'est jamais un PASS : un niveau sans test, ou dont les tests ne sont pas implémentés, reste non passant.",
            "NOT_APPLICABLE est justifié ligne par ligne (champ why).",
            "Les tests K épinglent des constats : un PASS dit que le constat est toujours vrai à ce SHA.",
            "Le niveau natif reste CANNOT_EVALUATE : aucune déclaration de raffinement revendiquée ni acceptée (026), NATIVE_REFINEMENT_HOLD.",
        ],
    }
    ok = (not reference_failed and len(killed) == len(mutant_results)
          and all(r["status"] == "PASS" for r in model_outcomes.values())
          and all(r["status"] == "PASS" for r in oracle_outcomes.values()))
    return report, ok


def cell(level):
    status = level["status"]
    if level.get("tests"):
        passed = sum(1 for _, s in level["tests"] if s == "PASS")
        detail = f"{passed}/{len(level['tests'])}"
        if level.get("ids"):
            detail += f" ({', '.join(level['ids'])})"
        return f"{status} {detail}"
    if level.get("ids"):
        return f"{status} ({', '.join(level['ids'])} : {level['short']})"
    if status == "NOT_APPLICABLE":
        return "NOT_APPLICABLE ¹"
    return f"{status} (aucun test)" if level.get("coverage") == "none" else status


def markdown(report):
    p, s = report["provenance"], report["summary"]
    lines = [
        "# Rapport des annexes candidates REG-ARCH v0.4.1 (lots A, B et C)",
        "",
        "Rapport de tests de modèle sur des annexes candidates. Non normatif. Il ne ratifie rien,",
        "n'amende pas la candidate figée et ne qualifie aucune implémentation.",
        "",
        "## Provenance",
        "",
        f"- Commit : `{p['commit']}` (branche `{p['branch']}`)",
        f"- Arbre de travail propre : {'oui' if p['worktree_clean'] else 'NON, résultats liés à aucun SHA'}",
        f"- Produit le : {p['generated_at_utc']} (UTC)",
        f"- Python {p['python']}, PyYAML {p['pyyaml']}, {p['platform']}",
        "",
        "## Synthèse",
        "",
        f"- Tests de modèle : {s['model_tests']['total']} exécutés, "
        f"{s['model_tests'].get('PASS', 0)} PASS, {s['model_tests'].get('FAIL', 0)} FAIL",
        f"- Oracles de la candidate : {s['candidate_oracle_tests']['total']} tests, "
        f"{s['candidate_oracle_tests'].get('PASS', 0)} PASS, {s['candidate_oracle_tests'].get('FAIL', 0)} FAIL",
        f"- Mutants connus (règle R-E) : {s['mutants']['detected']}/{s['mutants']['total']} détectés",
        "",
        f"Clauses par niveau ({len(report['rows'])} lignes : 001 à 027 et 010bis) :",
        "",
        "| Niveau | PASS | FAIL | CANNOT_EVALUATE | NOT_APPLICABLE |",
        "|---|---|---|---|---|",
    ]
    for key, label in LEVELS:
        c = s["clauses_by_level"][key]
        lines.append(f"| {label} | {c.get('PASS', 0)} | {c.get('FAIL', 0)} | {c.get('CANNOT_EVALUATE', 0)} | {c.get('NOT_APPLICABLE', 0)} |")
    lines += [
        "",
        "## Lecture",
        "",
        *[f"- {item}" for item in report["reading"]],
        "",
        "## Clauses",
        "",
        "| Clause | Titre | " + " | ".join(label for _, label in LEVELS) + " |",
        "|---|---|" + "---|" * len(LEVELS),
    ]
    notes = []
    for row in report["rows"]:
        cells = [cell(row["levels"][key]) for key, _ in LEVELS]
        lines.append(f"| {row['clause'].replace('REG-ARCH-', '')} | {row['title']} | " + " | ".join(cells) + " |")
        if row["levels"]["model"]["status"] == "NOT_APPLICABLE":
            notes.append(f"- {row['clause']} : {row['levels']['model']['why']}")
    if notes:
        lines += ["", "¹ NOT_APPLICABLE au niveau modèle :", "", *notes]
    lines += ["", "## Mutants", "", "| Mutant | Résultat | Tests qui le détectent |", "|---|---|---|"]
    for m in report["mutants"]:
        lines.append(f"| {m['mutant']} | {m['status']} | {len(m['killed_by'])} : {', '.join(m['killed_by'])} |")
    failing = {n: r for n, r in {**report["model_tests"], **report["candidate_oracle_tests"]}.items() if r["status"] != "PASS"}
    lines += ["", "## Tests non passants", ""]
    lines += [f"- `{n}` : {r['status']} ({r['detail']})" for n, r in sorted(failing.items())] or ["Aucun."]
    lines += ["", "## Empreintes SHA-256", "", "| Fichier | sha256 |", "|---|---|"]
    lines += [f"| {name} | `{digest}` |" for name, digest in p["annex_sha256"].items()]
    lines += [f"| {name} | `{digest}` |" for name, digest in p["input_sha256"].items()]
    if not p["worktree_clean"]:
        lines += ["", "## Modifications non commitées", "", *[f"- `{c}`" for c in p["worktree_changes"]]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path, help="répertoire de sortie (hors dépôt de préférence)")
    parser.add_argument("--require-clean", action="store_true", help="sortir avec le code 2 si l'arbre n'est pas propre")
    args = parser.parse_args(argv)
    report, ok = build_report()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.out / "REPORT.md").write_text(markdown(report), encoding="utf-8")
    s = report["summary"]
    print(f"commit {report['provenance']['commit']} (arbre propre : {report['provenance']['worktree_clean']})")
    print(f"modèle {s['model_tests']} ; oracles {s['candidate_oracle_tests']} ; "
          f"mutants {s['mutants']['detected']}/{s['mutants']['total']}")
    print(f"écrit : {args.out / 'report.json'}, {args.out / 'REPORT.md'}")
    if args.require_clean and not report["provenance"]["worktree_clean"]:
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
