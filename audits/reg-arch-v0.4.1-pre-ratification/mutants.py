"""Qualification des tests négatifs par mutants connus (règle R-E du registre REG-ARCH).

Chaque mutant introduit dans l'interpréteur une faute que les tests doivent détecter.
Un mutant non détecté (« survivant ») signale un test négatif insuffisant : le script
sort alors avec le code 1. Usage : python mutants.py
"""
from __future__ import annotations

import io
import sys
import unittest
from contextlib import contextmanager

import lc_model
import test_annexes

ORIGINAL_EVALUATE = lc_model.Model._evaluate
ORIGINAL_REQUEST = lc_model.Model.request
ORIGINAL_ATTEMPT_GAP = lc_model.Model._attempt_gap
ORIGINAL_APPLY = lc_model.Model._apply


def absent_criteria_pass(self, t, obj, inputs):
    reason, category = ORIGINAL_EVALUATE(self, t, obj, inputs)
    return (None, None) if reason == "CRITERIA_ABSENT" else (reason, category)


def authority_ignored(self, t, obj, inputs):
    saved = self.ctx
    self.ctx = lc_model.Context(frozenset({t["decided_by"].get("ref"), t["id"]}) | saved.designations,
                                saved.durable_journal, saved.active_manifest)
    try:
        return ORIGINAL_EVALUATE(self, t, obj, inputs)
    finally:
        self.ctx = saved


def indeterminate_passes(self, t, obj, inputs):
    widened = dict(inputs)
    for check in lc_model.GATE.get(t["decided_by"].get("ref"), {}).get("fields", {}).get("conditions", {}).get("checks", []):
        widened.setdefault(check["id"], True)
    for check in t["decided_by"].get("checks", []):
        widened.setdefault(check["id"], True)
    return ORIGINAL_EVALUATE(self, t, obj, widened)


def refusal_mutates_state(self, lc, obj_id, to=None, **kw):
    decision = ORIGINAL_REQUEST(self, lc, obj_id, to, **kw)
    if decision.status == "REFUSED" and obj_id in self.objects and to:
        self.objects[obj_id].state = to
    return decision


def no_gap_for_structural(self, result, decided, obj, obj_id):
    return None


def gap_for_ordinary(self, lc, obj_id, to=None, **kw):
    decision = ORIGINAL_REQUEST(self, lc, obj_id, to, **kw)
    if decision.status == "REFUSED" and decision.category == "ordinary":
        decided = {"event_id": f"mut-{len(self.events)}"}
        ORIGINAL_ATTEMPT_GAP(self, decision, decided, self.objects.get(obj_id), obj_id)
    return decision


def forbidden_ignored(self, machine, obj, to, outcome):
    return None


def always_apply(self, lc, obj_id, to=None, **kw):
    kw["apply"] = True
    kw.pop("expected_revision", None)
    return ORIGINAL_REQUEST(self, lc, obj_id, to, **kw)


def completion_confirms(self, t, obj, obj_id, lc, outcome, new_id, source, decided):
    ORIGINAL_APPLY(self, t, obj, obj_id, lc, outcome, new_id, source, decided)
    if t["id"] in {"LC-04.T11", "LC-04.T12"} and obj is not None:
        obj.outcome = "CONFIRMED_EXECUTION"


def journal_ignored(self, lc, obj_id, to=None, **kw):
    saved = self.ctx
    self.ctx = lc_model.Context(saved.designations, True, saved.active_manifest)
    try:
        return ORIGINAL_REQUEST(self, lc, obj_id, to, **kw)
    finally:
        self.ctx = saved


MUTANTS = {
    "M01 critère absent accepté": ("_evaluate", absent_criteria_pass),
    "M02 autorité non vérifiée": ("_evaluate", authority_ignored),
    "M03 condition non renseignée tenue pour vraie": ("_evaluate", indeterminate_passes),
    "M04 un refus modifie l'état cible": ("request", refusal_mutates_state),
    "M05 refus structurel sans tentative G-Écart": ("_attempt_gap", no_gap_for_structural),
    "M06 refus ordinaire avec création d'Écart": ("request", gap_for_ordinary),
    "M07 transitions interdites non reconnues": ("_forbidden", forbidden_ignored),
    "M08 décision appliquée sans contrôle de version ni d'application": ("request", always_apply),
    "M09 fin d'exécution vaut exécution confirmée": ("_apply", completion_confirms),
    "M10 journal indisponible ignoré": ("request", journal_ignored),
}


@contextmanager
def patched(name, replacement):
    original = getattr(lc_model.Model, name)
    setattr(lc_model.Model, name, replacement)
    try:
        yield
    finally:
        setattr(lc_model.Model, name, original)


def run_suite():
    loader = unittest.TestLoader()
    suite = unittest.TestSuite(loader.loadTestsFromTestCase(c) for c in test_annexes.TEST_CLASSES)
    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    failed = sorted({t.id().split(".")[-1] for t, _ in result.failures + result.errors})
    return result.testsRun, failed


def qualify():
    """Retourne (tests de la référence, échecs de la référence, [(mutant, tests qui le détectent)]).

    Aucun mutant n'est exécuté si la référence échoue : un échec sous mutation ne
    voudrait alors rien dire.
    """
    total, failed = run_suite()
    if failed:
        return total, failed, []
    results = []
    for label, (method, replacement) in MUTANTS.items():
        with patched(method, replacement):
            _, killed_by = run_suite()
        results.append((label, killed_by))
    return total, failed, results


def main():
    total, failed, results = qualify()
    print(f"référence : {total} tests, {len(failed)} en échec")
    if failed:
        print("la référence doit passer avant toute mutation :", failed)
        return 1
    survivors = [label for label, killed_by in results if not killed_by]
    for label, killed_by in results:
        status = "TUÉ" if killed_by else "SURVIVANT"
        print(f"{label} : {status} ({len(killed_by)} test(s) en échec : {', '.join(killed_by[:6])}{' …' if len(killed_by) > 6 else ''})")
    print(f"{len(results) - len(survivors)}/{len(results)} mutants détectés")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
