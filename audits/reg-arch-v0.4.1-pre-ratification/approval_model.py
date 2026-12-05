"""Évaluateur du contrat d'approbation candidat D-05 (lot A, directive PMO-REG-ARCH-DEC-2026-12-02).

Il applique, dans l'ordre du fichier d05-approbation.candidate.json, les étapes AV-01 à
AV-08 à une approbation présentée pour un usage donné. C'est un modèle du contrat, pas une
implémentation : il ne vérifie aucune signature réelle et ne désigne aucun approbateur.
Une racine de confiance ou un mandat dans un contexte de test est une hypothèse de test.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = json.loads((HERE / "d05-approbation.candidate.json").read_text(encoding="utf-8"))
STEPS = CONTRACT["verification_steps"]


@dataclass
class ApprovalContext:
    """Hypothèses d'un test. Par défaut, D-05 n'est pas adoptée : aucun contrat n'est défini."""
    contract_defined: bool = False
    trust_roots: frozenset = frozenset()
    mandates: dict = field(default_factory=dict)
    revoked_approvals: frozenset = frozenset()
    consumed_nonces: set = field(default_factory=set)


@dataclass
class Use:
    """Usage présenté à G-05 : l'opération exacte, la tentative, la politique et l'instant de l'effet."""
    operation_fingerprint: str
    attempt_id: str
    policy_version: str
    at: int


@dataclass
class Result:
    accepted: bool
    status: str | None = None          # dernier statut atteint : DECLARED, AUTHENTICATED, VERIFIED_FOR_USE
    step: str | None = None
    refusal: str | None = None
    category: str | None = None


def _mandate_valid(record, use, ctx):
    mandate = ctx.mandates.get(record.get("mandate_ref"))
    return bool(mandate) and not mandate.get("revoked") and mandate["principal"] == record.get("approver_principal") \
        and mandate["role"] == record.get("role") and record.get("scope") in mandate["scope"] \
        and mandate["not_before"] <= use.at < mandate["expires_at"]


CHECKS = {
    "approval_contract_defined": lambda record, use, ctx: ctx.contract_defined,
    "approval_present": lambda record, use, ctx: record is not None,
    "approver_authenticated": lambda record, use, ctx: record.get("authentication", {}).get("verified") is True
    and record["authentication"].get("trust_root") in ctx.trust_roots,
    "approver_mandate_valid": _mandate_valid,
    "approval_bound_to_operation": lambda record, use, ctx: (record.get("operation_fingerprint"), record.get("attempt_id"),
                                                             record.get("policy_version"))
    == (use.operation_fingerprint, use.attempt_id, use.policy_version),
    "approval_within_validity": lambda record, use, ctx: record["not_before"] <= use.at < record["expires_at"],
    "approval_not_revoked": lambda record, use, ctx: record["approval_id"] not in ctx.revoked_approvals,
    "approval_not_consumed": lambda record, use, ctx: record["nonce"] not in ctx.consumed_nonces,
}


def evaluate(record, use: Use, ctx: ApprovalContext, steps=None) -> Result:
    """Applique les étapes dans l'ordre ; la première qui échoue donne le refus."""
    status = None
    for step in steps if steps is not None else STEPS:
        if not CHECKS[step["check"]](record, use, ctx):
            return Result(False, status, step["id"], step["refusal"], step["category"])
        status = step.get("reaches") or status
    ctx.consumed_nonces.add(record["nonce"])
    return Result(True, status)
