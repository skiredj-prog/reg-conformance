"""Qualification des tests négatifs par mutants connus (règle R-E du registre REG-ARCH).

Chaque mutant introduit dans l'interpréteur (lc_model.py) ou dans l'évaluateur du contrat
d'approbation (approval_model.py) une faute que les tests doivent détecter.
Un mutant non détecté (« survivant ») signale un test négatif insuffisant : le script
sort alors avec le code 1. Usage : python mutants.py
"""
from __future__ import annotations

import contextlib
import dataclasses
import io
import sys
import unittest
from contextlib import contextmanager

import approval_model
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


ORIGINAL_CHECKS = dict(approval_model.CHECKS)


def declared_counts_as_authenticated(record, use, ctx):
    """Tient pour authentifiée une approbation qui se déclare elle-même vérifiée."""
    if record["authentication"].get("verified") is True:
        return True
    return ORIGINAL_CHECKS["approver_authenticated"](record, use, ctx)


def binding_ignored(record, use, ctx):
    return True


def validity_at_decision(record, use, ctx):
    return record["not_before"] <= record["decided_at"] < record["expires_at"]


ORIGINAL_EVALUATE_APPROVAL = approval_model.evaluate


def nonce_not_consumed(record, use, ctx, steps=None):
    consumed = set(ctx.consumed_nonces)
    result = ORIGINAL_EVALUATE_APPROVAL(record, use, ctx, steps)
    ctx.consumed_nonces.clear()
    ctx.consumed_nonces.update(consumed)
    return result


def always_true(record, use, ctx):
    return True


def lock_removed(ctx):
    return contextlib.nullcontext()


ORIGINAL_RECHECK = approval_model.recheck_at_engagement


def payload_change_ignored_at_engagement(authorization, operation, ctx, at):
    result = ORIGINAL_RECHECK(authorization, operation, ctx, at)
    return None if result and result[0] == "OPERATION_CHANGED_AFTER_AUTHORIZATION" else result


def unavailable_revocation_reads_as_clear(record, use, ctx, steps=None):
    if ctx.revoked_approvals is None:
        ctx.revoked_approvals = frozenset()
    return ORIGINAL_EVALUATE_APPROVAL(record, use, ctx, steps)


def identity_overwritten(self, lc, obj_id, to=None, **kw):
    """Retire le garde d'identité : une création peut réécrire un objet existant."""
    new_id = kw.get("new_id")
    hidden = self.objects.pop(new_id, None) if new_id and new_id != obj_id else None
    decision = ORIGINAL_REQUEST(self, lc, obj_id, to, **kw)
    if hidden is not None and new_id not in self.objects:
        self.objects[new_id] = hidden
    return decision


ORIGINAL_BOUND = approval_model.CHECKS["approval_bound_to_operation"]


def refused_presentation_binds(record, use, ctx):
    ok = ORIGINAL_BOUND(record, use, ctx)
    if ok:
        ctx.attempt_approvals.setdefault(use.attempt_id, record["approval_id"])
    return ok


def mandate_window_frozen_at_g05(authorization, operation, ctx, at):
    """Revérification d'avant la 0.3.0 : la fenêtre du mandat n'est pas relue."""
    mandate = ctx.mandates.get(authorization.mandate_ref)
    if mandate is not None:
        widened = dict(ctx.mandates)
        widened[authorization.mandate_ref] = dict(mandate, not_before=-10**18, expires_at=10**18)
        ctx = approval_model.ApprovalContext(**{**ctx.__dict__, "mandates": widened})
        authorization = _versions_of(authorization, ctx)
    return ORIGINAL_RECHECK(authorization, operation, ctx, at)


def _versions_of(authorization, ctx):
    """Depuis la 0.4.3, un mandat changé fait aussi refuser par sa version : un mutant qui simule une relecture
    manquante (M25, M37) relève donc les versions du contexte qu'il modifie, pour n'éprouver que sa propre lacune."""
    return dataclasses.replace(authorization, mandate_versions=approval_model.mandate_versions(authorization.mandate_ref, ctx) or ())


def suspension_read_at_use_only(record, use, ctx):
    """Ne lit que la suspension en cours à l'usage : une approbation décidée avant une suspension levée revit."""
    person = approval_model._mandate(record, ctx)["represented"]
    return not approval_model._suspended_between(person, use.at, use.at, ctx)


def delegation_without_parent_accepted(record, use, ctx):
    mandate = approval_model._mandate(record, ctx)
    if mandate and mandate.get("origin") == "delegation" and mandate.get("parent") is None:
        return True
    return ORIGINAL_CHECKS["mandate_chain_valid"](record, use, ctx)


def absent_attribute_refused(record, use, ctx):
    """Lecture de la 0.4.1 : portée, fenêtre et plafond du mandat obligatoires, absence = MANDATE_INVALID."""
    mandate = approval_model._mandate(record, ctx)
    if mandate and any(mandate.get(name) is None for name in ("scope", "expires_at", "ceiling")):
        return False
    return ORIGINAL_CHECKS["approver_mandate_valid"](record, use, ctx)


def recheck_ignores_suspension(authorization, operation, ctx, at):
    return ORIGINAL_RECHECK(authorization, operation, approval_model.ApprovalContext(**{**ctx.__dict__, "suspensions": {}}), at)


def recheck_ignores_ancestors(authorization, operation, ctx, at):
    """Revérification limitée au mandat référencé, comme en 0.4.1 : ancêtres non relus."""
    own = ctx.mandates.get(authorization.mandate_ref)
    if own is not None and own.get("origin") == "delegation":
        flat = dict(ctx.mandates)
        flat[authorization.mandate_ref] = {k: v for k, v in own.items() if k != "parent"} | {"origin": "D-01b"}
        ctx = approval_model.ApprovalContext(**{**ctx.__dict__, "mandates": flat})
        authorization = _versions_of(authorization, ctx)
    return ORIGINAL_RECHECK(authorization, operation, ctx, at)


def no_flags(chain):
    return []


def delegate_wider_than_parent(child, parent):
    return True


ORIGINAL_EVALUATE_FOR_VALIDITY = approval_model.evaluate


def valid_until_ignores_ancestors(record, use, ctx, steps=None):
    result = ORIGINAL_EVALUATE_FOR_VALIDITY(record, use, ctx, steps)
    if result.accepted:
        own = ctx.mandates[record["mandate_ref"]].get("expires_at")
        result.authorization.valid_until = min(x for x in (record["expires_at"], own) if x is not None)
    return result


def recheck_ignores_consumption(authorization, operation, ctx, at):
    """Revérification d'avant la 0.4.3 : la consommation inscrite n'est pas relue."""
    saved = dict(ctx.engaged)
    ctx.engaged.clear()
    try:
        return ORIGINAL_RECHECK(authorization, operation, ctx, at)
    finally:
        ctx.engaged.update({k: v for k, v in saved.items()})


def recheck_ignores_attempt(authorization, operation, ctx, at):
    issued = ctx.issued.get(authorization.approval_id)
    if isinstance(issued, dict):
        authorization = dataclasses.replace(authorization, attempt_id=issued["attempt_id"])
    return ORIGINAL_RECHECK(authorization, operation, ctx, at)


def recheck_ignores_versions(authorization, operation, ctx, at):
    return ORIGINAL_RECHECK(_versions_of(authorization, ctx), operation, ctx, at)


ORIGINAL_VERSIONS = approval_model.mandate_versions


def versions_by_number_only(mandate_ref, ctx):
    versions = ORIGINAL_VERSIONS(mandate_ref, ctx)
    return None if versions is None else tuple((ref, number, None) for ref, number, _ in versions)


def suspension_not_inscribed(ctx, person, start, end=None):
    ctx.suspensions.setdefault(person, []).append((start, end))


def recheck_from_g05_use(authorization, operation, ctx, at):
    """Revérification de la 0.4.2 : période relue depuis l'usage à G-05, pas depuis la décision."""
    return ORIGINAL_RECHECK(dataclasses.replace(authorization, decided_at=authorization.authorized_at), operation, ctx, at)


def journal_ignored(self, lc, obj_id, to=None, **kw):
    saved = self.ctx
    self.ctx = lc_model.Context(saved.designations, True, saved.active_manifest)
    try:
        return ORIGINAL_REQUEST(self, lc, obj_id, to, **kw)
    finally:
        self.ctx = saved


MODEL = lc_model.Model
CHECKS = approval_model.CHECKS
MUTANTS = {
    "M01 critère absent accepté": (MODEL, "_evaluate", absent_criteria_pass),
    "M02 autorité non vérifiée": (MODEL, "_evaluate", authority_ignored),
    "M03 condition non renseignée tenue pour vraie": (MODEL, "_evaluate", indeterminate_passes),
    "M04 un refus modifie l'état cible": (MODEL, "request", refusal_mutates_state),
    "M05 refus structurel sans tentative G-Écart": (MODEL, "_attempt_gap", no_gap_for_structural),
    "M06 refus ordinaire avec création d'Écart": (MODEL, "request", gap_for_ordinary),
    "M07 transitions interdites non reconnues": (MODEL, "_forbidden", forbidden_ignored),
    "M08 décision appliquée sans contrôle de version ni d'application": (MODEL, "request", always_apply),
    "M09 fin d'exécution vaut exécution confirmée": (MODEL, "_apply", completion_confirms),
    "M10 journal indisponible ignoré": (MODEL, "request", journal_ignored),
    "M11 approbation déclarée tenue pour authentifiée": (CHECKS, "approver_authenticated", declared_counts_as_authenticated),
    "M12 approbation non liée à l'opération exacte": (CHECKS, "approval_bound_to_operation", binding_ignored),
    "M13 validité de l'approbation appréciée à la décision, pas à l'effet": (CHECKS, "approval_within_validity", validity_at_decision),
    "M14 approbation rejouable": (approval_model, "evaluate", nonce_not_consumed),
    "M15 décision de refus tenue pour une approbation": (CHECKS, "approval_decision_approved", always_true),
    "M16 enregistrement incomplet non détecté": (CHECKS, "record_complete", always_true),
    "M17 canal non contrôlé": (CHECKS, "channel_admitted", always_true),
    "M18 contrôle et consommation du nonce non atomiques": (approval_model, "_guard", lock_removed),
    "M19 opération modifiée après autorisation non revérifiée": (approval_model, "recheck_at_engagement",
                                                                 payload_change_ignored_at_engagement),
    "M20 seconde approbation admise sans modèle déclaré": (CHECKS, "fresh_adjudication_permitted", always_true),
    "M21 source de révocation indisponible lue comme « non révoquée »": (approval_model, "evaluate",
                                                                        unavailable_revocation_reads_as_clear),
    "M22 une création réécrit une identité existante": (MODEL, "request", identity_overwritten),
    "M23 racine de confiance non liée au mandat": (CHECKS, "trust_root_admitted_by_mandate", always_true),
    "M24 une présentation refusée lie la tentative": (CHECKS, "approval_bound_to_operation", refused_presentation_binds),
    "M25 fenêtre du mandat figée à G-05": (approval_model, "recheck_at_engagement", mandate_window_frozen_at_g05),
    "M26 libération sans contrôle du HOLD": (CHECKS, "release_postdates_hold", always_true),
    "M27 décision postérieure à l'usage tolérée": (CHECKS, "approval_decided_before_use", always_true),
    "M28 plafond du mandat ignoré": (CHECKS, "operation_within_ceiling", always_true),
    "M29 chaîne de délégation non remontée": (CHECKS, "mandate_chain_valid", always_true),
    "M30 suspension de la personne ignorée": (CHECKS, "mandate_not_suspended", always_true),
    "M31 approbation rétablie à la levée d'une suspension": (CHECKS, "mandate_not_suspended", suspension_read_at_use_only),
    "M32 mandat délégué sans parent accepté": (CHECKS, "mandate_chain_valid", delegation_without_parent_accepted),
    "M33 délégué plus large que son parent accepté": (approval_model, "_included", delegate_wider_than_parent),
    "M34 attribut absent signalé sans FLAG": (approval_model, "mandate_flags", no_flags),
    "M35 attribut absent refusé comme en 0.4.1": (CHECKS, "approver_mandate_valid", absent_attribute_refused),
    "M36 engagement sans relire la suspension": (approval_model, "recheck_at_engagement", recheck_ignores_suspension),
    "M37 engagement sans relire les ancêtres": (approval_model, "recheck_at_engagement", recheck_ignores_ancestors),
    "M38 borne de l'autorisation sans l'expiration des ancêtres": (approval_model, "evaluate", valid_until_ignores_ancestors),
    "M39 approbation consommée réutilisée à l'engagement": (approval_model, "recheck_at_engagement", recheck_ignores_consumption),
    "M40 autorisation présentée pour une autre tentative": (approval_model, "recheck_at_engagement", recheck_ignores_attempt),
    "M41 version approuvée des mandats non exigée": (approval_model, "recheck_at_engagement", recheck_ignores_versions),
    "M42 version comparée par son numéro seul": (approval_model, "mandate_versions", versions_by_number_only),
    "M43 suspension sans invalidation inscrite": (approval_model, "record_suspension", suspension_not_inscribed),
    "M44 suspension relue depuis l'usage à G-05": (approval_model, "recheck_at_engagement", recheck_from_g05_use),
    "M45 consommation non conservée": (approval_model, "RETAINED", tuple(n for n in approval_model.RETAINED if n != "engaged")),
}


@contextmanager
def patched(target, name, replacement):
    """Remplace un attribut d'une classe ou d'un module, ou une entrée d'un dictionnaire."""
    if isinstance(target, dict):
        original = target[name]
        target[name] = replacement
        try:
            yield
        finally:
            target[name] = original
        return
    original = getattr(target, name)
    setattr(target, name, replacement)
    try:
        yield
    finally:
        setattr(target, name, original)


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
    for label, (target, name, replacement) in MUTANTS.items():
        with patched(target, name, replacement):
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
