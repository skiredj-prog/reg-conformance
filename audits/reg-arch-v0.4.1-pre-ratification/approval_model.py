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


# Depuis la 0.4.2, l'évaluateur lit aussi la chaîne de délégation du mandat (lien parent, D05-Q17),
# la suspension de la personne représentée (RS-P3, réversible) et le plafond (MR-01) ; il signale
# par un FLAG à condition explicite un plafond, une portée ou une expiration absents (D05-Q15
# borné). Une approbation n'est consommée qu'à l'engagement de l'effet ; avant, une révocation ou
# une suspension la fait tomber, sans retour à la levée de la suspension.
# Depuis la 0.4.3 (réponses du propriétaire du 15 décembre 2026 sur R01 à R03) : l'engagement refuse
# une approbation déjà consommée ou une autorisation non émise pour la tentative ; un mandat est
# versionné et l'engagement exige la version approuvée ; une suspension inscrit aussitôt
# l'invalidation (LC-04.T08), compte dès son instant d'effet, et l'historique est conservé (D-07).
FLAGS = CONTRACT["mandate_flags"]["flags"]
MAX_DEPTH = CONTRACT["mandate_chain"]["max_depth"]


@dataclass
class ApprovalContext:
    """Hypothèses d'un test. Par défaut, D-05 n'est pas adoptée : aucun contrat n'est défini."""
    contract_defined: bool = False
    verifiers: dict = field(default_factory=dict)          # racine de confiance -> vérification calculée par G-05
    mandates: dict = field(default_factory=dict)
    revoked_approvals: frozenset | None = frozenset()       # None : source de révocation indisponible
    suspensions: dict | None = field(default_factory=dict)  # personne -> [(début, fin ou None)] ; None : indisponible
    consumed_nonces: set = field(default_factory=set)
    deployment_model: str | None = None                     # BOUNDED_GRANT, FRESH_ADJUDICATION ou non déclaré
    attempt_approvals: dict = field(default_factory=dict)   # tentative -> première approbation acceptée
    holds: dict = field(default_factory=dict)               # tentative -> {"ref", "entered_at"}, lu dans LC-04
    engaged: dict = field(default_factory=dict)             # approbation -> instant de l'engagement (consommée)
    issued: dict = field(default_factory=dict)              # approbation -> {attempt_id, represented, decided_at}, écrit par G-05
    invalidated: dict = field(default_factory=dict)         # approbation -> instant d'effet de l'invalidation inscrite (T08)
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
    authorized_at: int = 0             # instant de l'usage à G-05 : début de la période où une suspension la fait tomber
    flags: tuple = ()                  # FLAG à condition explicite (D05-Q15 borné), jamais un élargissement
    decided_at: int | None = None      # instant de la décision : début de la période relue à l'engagement (0.4.3)
    mandate_versions: tuple = ()       # ((mandat, version, empreinte), ...) de la chaîne approuvée à G-05 (0.4.3)


@dataclass
class Result:
    accepted: bool
    status: str | None = None          # dernier statut atteint : DECLARED, AUTHENTICATED, VERIFIED_FOR_USE
    step: str | None = None
    refusal: str | None = None
    category: str | None = None
    failed_checks: list = field(default_factory=list)
    authorization: Authorization | None = None
    flags: list = field(default_factory=list)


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


def _int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _ceiling_well_formed(ceiling):
    """Plafond absent (None) ou montant entier positif, devise facultative ; toute autre forme est illisible."""
    if ceiling is None:
        return True
    return (isinstance(ceiling, dict) and set(ceiling) <= {"amount", "currency"} and _int(ceiling.get("amount"))
            and ceiling["amount"] >= 0 and (ceiling.get("currency") is None or _text(ceiling["currency"])))


def _bounds_hold(mandate, decided_at, at, scope):
    """Bornes définies d'un niveau de la chaîne : fenêtre (début requis, fin facultative) et portée si elle existe."""
    start, end = mandate.get("not_before"), mandate.get("expires_at")
    if not _int(start) or not (end is None or _int(end)):
        return False
    end = float("inf") if end is None else end
    if not (start <= decided_at < end and start <= at < end):
        return False
    mandate_scope = mandate.get("scope")
    if mandate_scope is None:
        return True                                         # portée absente : FLAG, pas un refus (D05-Q15 borné)
    return (isinstance(mandate_scope, list) and bool(mandate_scope) and all(_text(s) for s in mandate_scope)
            and set(scope) <= set(mandate_scope))


def _version_ok(mandate):
    """Version du mandat : entier positif, preuve d'autorité (mandats versionnés, R02, 15 décembre 2026)."""
    return _int(mandate.get("version")) and mandate["version"] >= 1


def _mandate_valid(record, use, ctx):
    """Preuve d'autorité du mandat référencé : refus si elle manque ; plafond, portée ou expiration absents passent."""
    mandate = _mandate(record, ctx)
    if not mandate or mandate.get("revoked"):
        return False
    return (_version_ok(mandate) and _text(mandate.get("principal")) and mandate["principal"] == record["approver_principal"]
            and _text(mandate.get("role")) and mandate["role"] == record["role"] and _text(mandate.get("represented"))
            and use.action in record["scope"] and _bounds_hold(mandate, record["decided_at"], use.at, record["scope"])
            and _ceiling_well_formed(mandate.get("ceiling")))


def chain_of(mandate_ref, ctx):
    """Le mandat référencé puis ses ancêtres, jusqu'au mandat octroyé par le titulaire de D-01b.

    Renvoie None si la chaîne ne peut pas être établie : mandat ou parent introuvable, mandat délégué
    sans parent (D05-Q17), mandat octroyé qui cite un parent, origine inconnue, cycle ou profondeur
    au-delà de mandate_chain.max_depth.
    """
    chain, ref, seen = [], mandate_ref, set()
    while True:
        mandate = ctx.mandates.get(ref) if _text(ref) else None
        if not isinstance(mandate, dict) or ref in seen or len(chain) >= MAX_DEPTH:
            return None
        seen.add(ref)
        chain.append(mandate)
        origin, ref = mandate.get("origin"), mandate.get("parent")
        if origin == "D-01b":
            return chain if ref is None else None
        if origin != "delegation" or not _text(ref):
            return None


def chain_refs(mandate_ref, ctx):
    """Références de la chaîne établie par chain_of, dans le même ordre ; None si elle ne l'est pas."""
    chain = chain_of(mandate_ref, ctx)
    if chain is None:
        return None
    refs, ref = [], mandate_ref
    for mandate in chain:
        refs.append(ref)
        ref = mandate.get("parent")
    return refs


def mandate_versions(mandate_ref, ctx):
    """Version en vigueur de chaque niveau de la chaîne, avec l'empreinte de son contenu.

    Un changement de mandat crée une nouvelle version et révoque l'ancienne (R02). L'empreinte du contenu
    fait aussi tomber une modification faite sans changer de numéro : elle n'est pas admise.
    """
    refs = chain_refs(mandate_ref, ctx)
    if refs is None:
        return None
    return tuple((ref, ctx.mandates[ref].get("version"), fingerprint(ctx.mandates[ref])) for ref in refs)


def _included(child, parent):
    """Un délégué n'est jamais plus large que son parent, sur chaque borne définie des deux côtés."""
    if child.get("scope") is not None and parent.get("scope") is not None and not set(child["scope"]) <= set(parent["scope"]):
        return False
    if child.get("not_before") < parent.get("not_before"):
        return False
    if child.get("expires_at") is not None and parent.get("expires_at") is not None and child["expires_at"] > parent["expires_at"]:
        return False
    low, high = child.get("ceiling"), parent.get("ceiling")
    return low is None or high is None or (low.get("currency") == high.get("currency") and low["amount"] <= high["amount"])


def _chain_holds(chain, decided_at, at, scope):
    """Chaque ancêtre : non révoqué (RS-P2), même personne représentée, bornes tenues, délégué inclus dans son parent."""
    for child, parent in zip(chain, chain[1:]):
        if (parent.get("revoked") or not _version_ok(parent) or parent.get("represented") != child.get("represented")
                or not _bounds_hold(parent, decided_at, at, scope) or not _ceiling_well_formed(parent.get("ceiling"))
                or not _included(child, parent)):
            return False
    return True


def _chain_valid(record, use, ctx):
    chain = chain_of(record["mandate_ref"], ctx)
    return chain is not None and _chain_holds(chain, record["decided_at"], use.at, record["scope"])


def _suspended_between(person, low, high, ctx):
    """Une suspension [début, fin) de la personne recoupe-t-elle [low, high] ? Fin None : suspension en cours."""
    return any(start <= high and (end is None or end > low) for start, end in ctx.suspensions.get(person, ()))


def _not_suspended(record, use, ctx):
    # Une approbation émise avant ou pendant une suspension tombe et n'est pas rétablie à sa levée.
    return not _suspended_between(_mandate(record, ctx)["represented"], record["decided_at"], use.at, ctx)


def _ceilings_hold(chain, operation):
    """Chaque plafond défini dans la chaîne borne le montant de l'opération ; montant ou devise illisibles : refus."""
    ceilings = [m["ceiling"] for m in chain if m.get("ceiling") is not None]
    if not ceilings:
        return True                                         # plafond absent partout : FLAG, pas un refus
    parameters = operation.get("parameters")
    amount = parameters.get("amount") if isinstance(parameters, dict) else None
    if not _int(amount) or amount < 0:
        return False
    return all((c.get("currency") is None or parameters.get("currency") == c["currency"]) and amount <= c["amount"]
               for c in ceilings)


def _within_ceiling(record, use, ctx):
    return _ceilings_hold(chain_of(record["mandate_ref"], ctx), use.operation)


def mandate_flags(chain):
    """FLAG à condition explicite pour chaque attribut absent à tous les niveaux de la chaîne (D05-Q15 borné)."""
    return [{"code": f["code"], "condition": f["condition"]} for f in FLAGS
            if all(m.get(f["attribute"]) is None for m in chain)]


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
    "mandate_chain_valid": _chain_valid,
    "operation_within_ceiling": _within_ceiling,
    "trust_root_admitted_by_mandate": lambda record, use, ctx: record["authentication"]["trust_root"]
    in _mandate(record, ctx).get("trust_roots", ()),
    "channel_admitted": lambda record, use, ctx: record["channel"] in _mandate(record, ctx).get("channels", ()),
    "approval_bound_to_operation": _bound,
    "fresh_adjudication_permitted": _fresh_permitted,
    "release_postdates_hold": _release_postdates_hold,
    "approval_decided_before_use": lambda record, use, ctx: record["decided_at"] <= use.at,
    "approval_within_validity": lambda record, use, ctx: record["not_before"] <= use.at < record["expires_at"],
    "revocation_status_available": lambda record, use, ctx: ctx.revoked_approvals is not None
    and ctx.suspensions is not None,
    "approval_not_revoked": lambda record, use, ctx: record["approval_id"] not in ctx.revoked_approvals,
    "mandate_not_suspended": _not_suspended,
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
        chain = chain_of(record["mandate_ref"], ctx)
        flags = mandate_flags(chain)
        valid_until = min([record["expires_at"]] + [m["expires_at"] for m in chain if m.get("expires_at") is not None])
        ctx.issued[record["approval_id"]] = {"attempt_id": use.attempt_id, "represented": chain[0]["represented"],
                                             "decided_at": record["decided_at"]}
        authorization = Authorization(record["approval_id"], record["nonce"], use.attempt_id, record["operation_fingerprint"],
                                      record["mandate_ref"], valid_until, use.at, tuple(f["code"] for f in flags),
                                      record["decided_at"], mandate_versions(record["mandate_ref"], ctx))
        return Result(True, status, authorization=authorization, flags=flags)


RECHECK = {c["id"]: c for c in CONTRACT["engagement_recheck"]["checks"]}


def _still_valid(authorization, operation, ctx, at):
    """Tout est relu à l'engagement : révocations, invalidation inscrite, version des mandats, chaîne et fenêtres
    courantes, suspension depuis la décision (instant d'effet), plafonds."""
    if ctx.revoked_approvals is None or ctx.suspensions is None or authorization.approval_id in ctx.revoked_approvals:
        return False
    decided_at, inscribed = authorization.decided_at, ctx.invalidated.get(authorization.approval_id)
    if not _int(decided_at) or (inscribed is not None and inscribed <= at):
        return False
    if not authorization.mandate_versions or mandate_versions(authorization.mandate_ref, ctx) != authorization.mandate_versions:
        return False                                        # version approuvée plus en vigueur, ou modifiée en place
    chain = chain_of(authorization.mandate_ref, ctx)
    if chain is None or chain[0].get("revoked") or at >= authorization.valid_until:
        return False
    person = chain[0].get("represented")
    for mandate in chain:
        start, end = mandate.get("not_before"), mandate.get("expires_at")
        if not (_int(start) and start <= at and (end is None or (_int(end) and at < end))):   # fenêtre courante, relue
            return False
    return (_text(person) and _chain_holds(chain, at, at, []) and _ceilings_hold(chain, operation)
            and not _suspended_between(person, decided_at, at, ctx))


def recheck_at_engagement(authorization: Authorization, operation, ctx: ApprovalContext, at: int):
    """Revérifie l'autorisation au point d'engagement ; renvoie None ou (refus, catégorie).

    Si elle passe, l'approbation est consommée (effet engagé, 15 décembre 2026) : une révocation ou une
    suspension ultérieure ne la fait plus tomber et ne retire pas l'effet (engagement_recheck.not_covered).
    Une approbation déjà consommée, ou une autorisation que G-05 n'a pas émise pour cette tentative, est
    refusée (R01, défense en profondeur ; LC-04 et G-06 restent la garantie).
    """
    with _guard(ctx):
        if authorization.approval_id in ctx.engaged:
            check = RECHECK["approval_not_consumed"]
            return check["refusal"], check["category"]
        issued = ctx.issued.get(authorization.approval_id)
        if not isinstance(issued, dict) or issued.get("attempt_id") != authorization.attempt_id:
            check = RECHECK["authorization_issued_for_attempt"]
            return check["refusal"], check["category"]
        try:
            still_valid = _still_valid(authorization, operation, ctx, at)
        except (KeyError, TypeError, AttributeError, ValueError):
            still_valid = False
        if not still_valid:
            check = RECHECK["approval_still_valid"]
            return check["refusal"], check["category"]
        algorithm = authorization.fingerprint.split(":", 1)[0]
        if fingerprint(operation, algorithm) != authorization.fingerprint:
            check = RECHECK["operation_unchanged_since_authorization"]
            return check["refusal"], check["category"]
        ctx.engaged.setdefault(authorization.approval_id, at)
        return None


def consumed(approval_id, ctx: ApprovalContext):
    """Consommée = effet engagé. Émise, acceptée par G-05 ou en HOLD : non consommée."""
    return approval_id in ctx.engaged


def record_suspension(ctx: ApprovalContext, person, start, end=None):
    """Inscrit une suspension de la personne et, aussitôt, l'invalidation des approbations non consommées qu'elle
    fait tomber (LC-04.T08), avec leur instant d'effet : la décision si la suspension la précède, sinon son début.

    La revérification recalcule aussi la suspension ; l'inscription survit à une reconstruction du contexte
    (R03, « Les deux », 15 décembre 2026).
    """
    with _guard(ctx):
        ctx.suspensions.setdefault(person, []).append((start, end))
        for approval_id, issued in ctx.issued.items():
            if approval_id in ctx.engaged or issued.get("represented") != person:
                continue
            if end is None or end > issued["decided_at"]:
                effect = max(start, issued["decided_at"])
                ctx.invalidated[approval_id] = min(effect, ctx.invalidated.get(approval_id, effect))


def lift_suspension(ctx: ApprovalContext, person, end):
    """Lève la suspension en cours de la personne. Une invalidation inscrite n'est pas retirée (RS-P3)."""
    with _guard(ctx):
        periods = ctx.suspensions.get(person, [])
        for i, (start, current) in enumerate(periods):
            if current is None:
                periods[i] = (start, end)


from copy import deepcopy  # noqa: E402  (importé ici : les lignes 31 et 44 sont citées par D-08)

RETAINED = ("revoked_approvals", "suspensions", "consumed_nonces", "attempt_approvals", "issued", "invalidated", "engaged")


def retained_history(ctx: ApprovalContext):
    """Ce que D-07 conserve pour qu'une reconstruction du contexte ne ranime rien (R03) : révocations, suspensions
    levées comprises, nonces consommés, liens de tentative, autorisations émises, invalidations inscrites, engagements."""
    with _guard(ctx):
        return {name: deepcopy(getattr(ctx, name)) for name in RETAINED}


def rebuild(history, **hypotheses):
    """Reconstruit un contexte à partir de l'historique conservé et des hypothèses du test (mandats, racines…)."""
    return ApprovalContext(**hypotheses, **deepcopy(history))
