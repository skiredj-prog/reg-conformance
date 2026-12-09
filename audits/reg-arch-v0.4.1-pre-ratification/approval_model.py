"""Évaluateur du contrat d'approbation candidat D-05 (lot A, directive PMO-REG-ARCH-DEC-2026-12-02).

Il applique, dans l'ordre du fichier d05-approbation.candidate.json, les étapes de vérification
à une approbation présentée pour un usage donné, puis revérifie l'autorisation produite au
point d'engagement. C'est un modèle du contrat, pas une implémentation : la « signature » est
un HMAC de test sur les champs signés, calculé par l'évaluateur ; il ne désigne aucun
approbateur. Une racine de confiance, une clé ou un mandat dans un contexte de test est une
hypothèse de test.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import threading
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = json.loads((HERE / "d05-approbation.candidate.json").read_text(encoding="utf-8"))
STEPS = CONTRACT["verification_steps"]
SIGNED = CONTRACT["signed_fields"]
FIELDS = {f["id"]: f for f in CONTRACT["record_fields"]}
ALGORITHMS = set(CONTRACT["fingerprint"]["admitted_algorithms"])
TIMES = ("not_before", "expires_at", "decided_at")
TEXTS = ("approval_id", "motive", "approver_principal", "role", "mandate_ref", "operation_fingerprint",
         "attempt_id", "policy_version", "channel", "nonce")


def canonical(value) -> bytes:
    """Forme canonique de test : clés triées, sans espaces. Ce n'est pas JCS (RFC 8785), voir C-21."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def fingerprint(operation, algorithm="sha256"):
    return f"{algorithm}:" + hashlib.new(algorithm, canonical(operation)).hexdigest()


def signed_payload(record):
    return canonical({name: record.get(name) for name in SIGNED})


def make_test_signer(key: bytes):
    """Signe et vérifie par HMAC-SHA256 sur les champs signés. Hypothèse de test, pas un schéma de signature."""
    def sign(record):
        return hmac.new(key, signed_payload(record), hashlib.sha256).hexdigest()

    def verify(record):
        signature = record.get("authentication", {}).get("signature")
        return isinstance(signature, str) and hmac.compare_digest(signature, sign(record))
    return sign, verify


@dataclass
class ApprovalContext:
    """Hypothèses d'un test. Par défaut, D-05 n'est pas adoptée : aucun contrat n'est défini."""
    contract_defined: bool = False
    verifiers: dict = field(default_factory=dict)          # racine de confiance -> vérification calculée par G-05
    mandates: dict = field(default_factory=dict)
    revoked_approvals: frozenset | None = frozenset()       # None : source de révocation indisponible
    consumed_nonces: set = field(default_factory=set)
    deployment_model: str | None = None                     # BOUNDED_GRANT, FRESH_ADJUDICATION ou non déclaré
    attempt_approvals: dict = field(default_factory=dict)   # tentative -> première approbation acceptée
    holds: dict = field(default_factory=dict)               # tentative -> {"ref", "entered_at"}, lu dans LC-04
    lock: threading.Lock = field(default_factory=threading.Lock)


@dataclass
class Use:
    """Usage présenté à G-05 : l'opération entière, la tentative, la politique et l'instant de l'effet.

    Le contexte d'un HOLD n'en fait pas partie : G-05 le lit dans l'état de la tentative (ctx.holds).
    """
    operation: dict
    attempt_id: str
    policy_version: str
    at: int

    @property
    def action(self):
        return self.operation.get("action")


@dataclass
class Authorization:
    approval_id: str
    nonce: str
    attempt_id: str
    fingerprint: str
    mandate_ref: str
    valid_until: int


@dataclass
class Result:
    accepted: bool
    status: str | None = None          # dernier statut atteint : DECLARED, AUTHENTICATED, VERIFIED_FOR_USE
    step: str | None = None
    refusal: str | None = None
    category: str | None = None
    failed_checks: list = field(default_factory=list)
    authorization: Authorization | None = None


def _text(value):
    return isinstance(value, str) and value != ""


def _record_complete(record, use, ctx):
    if not all(_text(record.get(name)) for name in TEXTS):
        return False
    if not all(isinstance(record.get(name), int) and not isinstance(record.get(name), bool) for name in TIMES):
        return False
    scope = record.get("scope")
    if not (isinstance(scope, list) and scope and all(_text(s) for s in scope) and len(set(scope)) == len(scope)):
        return False
    auth = record.get("authentication")
    if not (isinstance(auth, dict) and _text(auth.get("trust_root")) and _text(auth.get("signature"))):
        return False
    return record.get("decision") in {"APPROVED", "REFUSED"}


def _mandate(record, ctx):
    return ctx.mandates.get(record["mandate_ref"])


def _mandate_valid(record, use, ctx):
    mandate = _mandate(record, ctx)
    if not mandate or mandate.get("revoked"):
        return False
    window = mandate["not_before"], mandate["expires_at"]
    return (mandate["principal"] == record["approver_principal"] and mandate["role"] == record["role"]
            and use.action in record["scope"] and set(record["scope"]) <= set(mandate["scope"])
            and window[0] <= record["decided_at"] < window[1] and window[0] <= use.at < window[1])


def _bound(record, use, ctx):
    algorithm = record["operation_fingerprint"].split(":", 1)[0]
    return (algorithm in ALGORITHMS and record["operation_fingerprint"] == fingerprint(use.operation, algorithm)
            and (record["attempt_id"], record["policy_version"]) == (use.attempt_id, use.policy_version))


def _fresh_permitted(record, use, ctx):
    prior = ctx.attempt_approvals.get(use.attempt_id)
    return prior in (None, record["approval_id"]) or ctx.deployment_model == "FRESH_ADJUDICATION"


def _release_postdates_hold(record, use, ctx):
    hold = ctx.holds.get(use.attempt_id)
    if hold is None:
        return True
    return record.get("responds_to_hold") == hold["ref"] and record["decided_at"] > hold["entered_at"]


def _verify(record, use, ctx):
    verifier = ctx.verifiers.get(record["authentication"]["trust_root"])
    return bool(verifier) and verifier(record) is True


CHECKS = {
    "approval_contract_defined": lambda record, use, ctx: ctx.contract_defined,
    "approval_present": lambda record, use, ctx: record is not None,
    "record_complete": _record_complete,
    "approver_authenticated": _verify,
    "approval_decision_approved": lambda record, use, ctx: record["decision"] == "APPROVED",
    "approver_mandate_valid": _mandate_valid,
    "trust_root_admitted_by_mandate": lambda record, use, ctx: record["authentication"]["trust_root"]
    in _mandate(record, ctx).get("trust_roots", ()),
    "channel_admitted": lambda record, use, ctx: record["channel"] in _mandate(record, ctx).get("channels", ()),
    "approval_bound_to_operation": _bound,
    "fresh_adjudication_permitted": _fresh_permitted,
    "release_postdates_hold": _release_postdates_hold,
    "approval_decided_before_use": lambda record, use, ctx: record["decided_at"] <= use.at,
    "approval_within_validity": lambda record, use, ctx: record["not_before"] <= use.at < record["expires_at"],
    "revocation_status_available": lambda record, use, ctx: ctx.revoked_approvals is not None,
    "approval_not_revoked": lambda record, use, ctx: record["approval_id"] not in ctx.revoked_approvals,
    "approval_not_consumed": lambda record, use, ctx: record["nonce"] not in ctx.consumed_nonces,
}


def _guard(ctx):
    """Le contrôle du nonce et sa consommation forment une seule opération (AV-08)."""
    return ctx.lock


def evaluate(record, use: Use, ctx: ApprovalContext, steps=None) -> Result:
    """Applique les étapes dans l'ordre ; la première qui échoue donne le refus, la trace garde toutes les autres."""
    with _guard(ctx):
        status, first, failed = None, None, []
        for step in steps if steps is not None else STEPS:
            try:
                ok = CHECKS[step["check"]](record, use, ctx)
            except (KeyError, TypeError, AttributeError, ValueError):
                ok = None                                   # non évaluable après un échec antérieur
            if ok and first is None:
                status = step.get("reaches") or status
                continue
            if ok:
                continue
            first = first or step
            failed.append({"step": step["id"], "refusal": step["refusal"], "evaluated": ok is not None})
        if first is not None:
            return Result(False, status, first["id"], first["refusal"], first["category"], failed)
        ctx.consumed_nonces.add(record["nonce"])
        ctx.attempt_approvals.setdefault(use.attempt_id, record["approval_id"])   # seule une acceptation lie la tentative
        mandate = _mandate(record, ctx)
        authorization = Authorization(record["approval_id"], record["nonce"], use.attempt_id, record["operation_fingerprint"],
                                      record["mandate_ref"], min(record["expires_at"], mandate["expires_at"]))
        return Result(True, status, authorization=authorization)


RECHECK = {c["id"]: c for c in CONTRACT["engagement_recheck"]["checks"]}


def recheck_at_engagement(authorization: Authorization, operation, ctx: ApprovalContext, at: int):
    """Revérifie l'autorisation au point d'engagement ; renvoie None ou (refus, catégorie)."""
    with _guard(ctx):
        mandate = ctx.mandates.get(authorization.mandate_ref)
        still_valid = (ctx.revoked_approvals is not None and authorization.approval_id not in ctx.revoked_approvals
                       and bool(mandate) and not mandate.get("revoked") and at < authorization.valid_until
                       and mandate["not_before"] <= at < mandate["expires_at"])   # fenêtre courante, relue
        if not still_valid:
            check = RECHECK["approval_still_valid"]
            return check["refusal"], check["category"]
        algorithm = authorization.fingerprint.split(":", 1)[0]
        if fingerprint(operation, algorithm) != authorization.fingerprint:
            check = RECHECK["operation_unchanged_since_authorization"]
            return check["refusal"], check["category"]
        return None
