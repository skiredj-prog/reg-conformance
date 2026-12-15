#!/usr/bin/env python3
"""Génère capabilities/v1.0.0/*.json de façon déterministe.
--check : vérifie que les fichiers commités correspondent au générateur."""
import json, sys, argparse
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "capabilities" / "v1.0.0"
IMPL, TEST = "5.6.1", "0.6.0"
TS = "2026-10-20T21:55:30Z"  # horodatage de la vérification v0.6.0 (fail-closed)
PH = "0" * 64  # placeholder : aucune preuve liée ; une capacité démontrée exige un hash réel

# COH-P08, option A (author's decision, 9 December 2026, 12:42 UTC). The
# evidence of these records is bound to IMPL; it has not been replayed on the
# declared target (conformance-target.json) and is read as historical. Nothing
# is promoted: a record demonstrated on IMPL is not demonstrated on the target.
TARGET_APPLICABILITY = {
    "declared_target": "tenir-governance 5.7.0 (47ef67e3efc5f3008896a7d88bebf929fa0a98f0)",
    "evidence_bound_to": IMPL,
    "status": "NOT_ESTABLISHED_ON_TARGET",
    "reading": "historical",
    "note": "COH-P08 stays FAIL, documented. Closing it needs new attestations on the target (option B), decided record by record.",
}

def cap(cid, name, desc, inv, perimeter, demo, scope, cmd, limits, note, *, cmd_note=None):
    ev = {
        "implementation_version": IMPL, "test_version": TEST,
        "test_results_hash": PH, "test_command": cmd,
        # COH-P08, option A (author's decision, 9 December 2026): the evidence
        # is bound to IMPL, not to the declared target; it is read as historical.
        "target_applicability": TARGET_APPLICABILITY,
    }
    if cmd_note:
        ev["test_command_note"] = cmd_note
    return {
        "capability_id": cid,
        "declaration": {
            "name": name, "description": desc,
            "invariants_required": inv, "deployment_perimeter": perimeter,
        },
        "evidence": ev,
        "demonstration_scope": scope,
        "status_note": note,
        "limitations": {"known_limits": limits},
        "validation": {
            "structural_admissibility": True,
            "effective_guarantee_demonstrated": demo,
            "verification_timestamp": TS,
        },
    }

MP = {"HOST_SCOPE": "mono-process", "CONCURRENCY": "thread-lock"}
MH = {"HOST_SCOPE": "mono-host", "CONCURRENCY": "file-lock"}
MX = {"HOST_SCOPE": "multi-host", "CONCURRENCY": "distributed-consensus"}

CAPS = [
    cap("cap-budget-inproc", "Conservation budget mono-process",
        "reserved + committed <= capacity sous concurrence threadée.", ["BUD"], MP,
        None, None,
        "pytest -q tests/test_budget_constructor_lock.py tests/test_hold_budget_regression.py",
        ["single-process only"], "Déclaré (v5.6.1) : 9 chemins BUD + régressions. Non démontré : preuve non liée."),
    cap("cap-budget-crossproc", "Conservation budget cross-process",
        "BUD préservé entre processus via fcntl.flock + état durable.", ["BUD"], MH,
        None, None,
        "pytest -q tests/test_cross_process.py tests/test_durable_budget_cross_process.py",
        ["single-host only (flock ne traverse pas les hôtes)"], "Déclaré (v5.5.0) : 10 tests BUD cross-process. Non démontré : preuve non liée."),
    cap("cap-budget-raft", "Conservation budget Raft",
        "BUD préservé sur cluster Raft répliqué.", ["BUD"], MX,
        None, None,
        "pytest -q tests/test_p0_raft_determinism.py",
        ["FM-20 ouvert : transport PySyncObj non sécurisé",
         "adresses loopback uniquement",
         "déploiement multi-host physique NON supporté"],
        "Déclaré (v5.6.1) : loopback uniquement. Non démontré : preuve non liée."),
    cap("cap-deterministic-replication", "Réplication déterministe",
        "Même log => même état : horloge logique, IDs client-side, Decimal.", ["BUD"], MX,
        None, None,
        "pytest -q tests/test_p0_raft_determinism.py",
        ["périmètre loopback"], "Déclaré : E1 corrigé (horloge logique). Non démontré : preuve non liée."),
    cap("cap-dedup-local-registry", "Déduplication registre local",
        "Clé idempotente réclamée durablement avant évaluation ; replay = état réel.", ["I2"],
        {"HOST_SCOPE": "mono-host", "CONCURRENCY": "file-lock"},
        None, None,
        "pytest -q tests/test_idempotency.py",
        ["single-host"], "Déclaré : E5 corrigé (replay réel). Non démontré : preuve non liée.",
        cmd_note="test_idempotency.py is in the Magertron partner perimeter, not in public tenir_governance"),
    cap("cap-dedup-provider-key", "Déduplication par clé provider",
        "Idempotence déléguée au provider externe.", ["I2"],
        {"HOST_SCOPE": "mono-host", "CONCURRENCY": "file-lock"},
        None, None,
        "n/a (preuve externe requise)",
        ["dépend des sémantiques du provider"], "NON évalué : exactement-once externe non prouvé."),
    cap("cap-dedup-consensus-registry", "Déduplication registre consensus",
        "Registre de déduplication répliqué via Raft.", ["I2"], MX,
        None, None,
        "pytest -q tests/test_quarantine_cross_registry.py",
        ["périmètre loopback", "FM-20"], "Déclaré : test loopback. Non démontré : preuve non liée."),
    cap("cap-budget-disttx", "Conservation budget transaction distribuée",
        "BUD via backend distributed-transaction.", ["BUD"],
        {"HOST_SCOPE": "multi-host", "CONCURRENCY": "distributed-transaction"},
        None, None, "n/a (aucune implémentation en 5.6.1)",
        ["slot structurel seulement"], "NON évalué : aucun backend implémenté."),
    cap("cap-linearizability-verification", "Vérification de linéarisabilité",
        "Preuve SAF par checker formel.", ["BUD"], MX,
        False, None, "pytest -q tests/test_linearizability_checker.py",
        ["checker prototype (F-03)", "comparaison status-only", "specs raccourcies"],
        "RÉFUTÉ en l'état : ne pas citer comme preuve SAF."),
    cap("cap-secure-consensus-transport", "Transport consensus sécurisé",
        "Chiffrement/authentification du transport Raft.", ["BUD"], MX,
        False, None, "n/a",
        ["FM-20 ouvert", "pickle non authentifié"], "RÉFUTÉ : transport non durci."),
    cap("cap-byzantine-tolerance", "Tolérance byzantine",
        "Résistance aux nœuds malveillants.", ["BUD"], MX,
        False, None, "n/a", ["Raft = crash-stop uniquement"], "RÉFUTÉ : hors périmètre."),
    cap("cap-exactly-once-external", "Exactly-once externe",
        "Un seul effet externe par décision.", ["I2"], MX,
        False, None, "n/a", ["états gouvernés seulement (UNKNOWN/HOLD)"],
        "RÉFUTÉ : gouverné, pas prouvé."),
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    ok = True
    for c in CAPS:
        p = OUT / f"{c['capability_id']}.json"
        if args.check:
            if not p.exists() or json.loads(p.read_text()) != c:
                print(f"DRIFT: {p.name}")
                ok = False
        else:
            OUT.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(c, indent=2, ensure_ascii=False) + "\n")
            print(f"wrote {p.name}")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
