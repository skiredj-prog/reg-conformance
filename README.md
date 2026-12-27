# reg-conformance

> **Qualification boundary (30 October 2026):** `runner.py --mode native` currently
> exercises the **bundled reference** `kernel/policy_engine.py`, not the
> `tenir_governance` runtime. Its results are structural/reference observations,
> never certification of JW-17. The T6–T8 probes independently exercise
> `tenir-conformance-s1-g1`, but their successes are reported as
> `LAB_PROBE_PASS_ONLY / IMPLEMENTATION_GAP` by the native runner until a
> real runtime adapter and external outcome evidence exist.
> See [lifecycle integration](LIFECYCLE_INTEGRATION.md).

Every document of this repository is classified in the [documentation index](docs/README.md): current, reference, historical or superseded.

## What is in this repository

Four things live here. They answer different questions and are versioned separately.

| Layer | Question it answers | Where | Version |
|---|---|---|---|
| **REG** | What must a runtime do before, at and after it commits an action? | `reg-standards-baseline/rfc/` (RFC-0 to RFC-7) | frozen baseline |
| **Conformance suite** | Does a given runtime do it? | `runner.py`, `harness/` ([how to hook a runtime](harness/README.md)), `vectors/`, [`VECTORS.md`](VECTORS.md), [`spec.md`](spec.md), `lifecycle/` ([status](LIFECYCLE_INTEGRATION.md)) | suite v0.4.0 |
| **REG+** | In which deployment does a guarantee still hold, and what evidence shows it? | `catalog/`, `specs/`, `profiles/`, `capabilities/`, `tools/` | catalogue v1.2.0 |
| **Crosswalk** | Which clause of another framework, or of another layer, does a mechanism relate to? | `crosswalk/` ([mapping policy](crosswalk/MAPPING_POLICY.md)) | — |

`manuscript/` holds the research paper behind the membrane model (v7.2). REG-ARCH, the architecture model, is a v0.4.1 candidate: it is not ratified. Its registry (approval authority, versions, citation rule) and a Markdown transcription are in [`specs/reg-arch/`](specs/reg-arch/README.md); the frozen candidate package is in `audits/reg-arch-v0.4.1/`.

**Passing vectors and holding a REG+ capability are different claims.** A vector exercises one runtime through one interface. A REG+ profile states the deployment in which a property is claimed and the evidence required. Neither implies the other. The rows that relate them are in the crosswalk, each with its stated limit.

**Coverage today.** [`VECTORS.md`](VECTORS.md) indexes 64 properties in force, 62 specified by the frozen RFCs (three of them as read by RN-001) and two, CT-R4-004a and CT-R4-004b, by the RFC-4 v0.3 revision of 19 November 2026, ratified and kept outside the frozen baseline ([`revisions/`](revisions/rfc-4-v0.3-2026-11-19.md)): 15 are exercised by the runner, 21 are registered and not yet tested, 28 are not yet registered. A further 25 registered ids are proposals that no ratified text specifies; three of them, the lifecycle vectors, rest on the manuscript and are validated in the laboratory only. REG+ enumerates 144 configurations, of which 42 are admissible; none is marked demonstrated yet.

**Target.** [`conformance-target.json`](conformance-target.json) names the one implementation revision that CI exercises: `tenir-governance` 5.7.0. Evidence produced on an earlier revision says so and has not been replayed on the target.

**Check that this page is still true.** `python tools/check_coherence.py` compares the registries, the documents and the published files, and lists what disagrees. Points that are known and open are in [`coherence-baseline.json`](coherence-baseline.json).

**Run it against a runtime.** `harness/` runs the same scenarios against any runtime through a small port that declares what the runtime really does. Nothing passes by default: a scenario whose capability the port does not declare is reported `ADAPTER_REQUIRED`.

```
python -m harness --port harness.ports.reference:ReferencePort --probes
```

**From a clean clone.** `pip install -r requirements.txt` installs what the runner, the shim, the harness and the tools of this repository import, and pytest. Some commands need more than that:

- `python tools/check_coherence.py` and `pytest tests/test_coherence.py`: check COH-P12 reads the source of the target. Set `REG_TARGET_SOURCE` to a checkout of the commit that [`conformance-target.json`](conformance-target.json) names, outside this repository's tree, as the `coherence` workflow does. Without it, COH-P12 is `CANNOT_EVALUATE`, so `check_coherence.py` exits 1 and three of those tests fail.
- `python runner.py --mode http` against the reference shim: unless `REG_CREDENTIAL_TOKEN` is set, the shim answers every evaluation with `HARD_VETO` (`STANDING_FAILURE`), and unless `REG_ADMIN_TOKEN` is set, it refuses its test helpers (revocation, policy reload, expiry). Start it with both (`uvicorn shim:app --host 127.0.0.1 --port 8099`) and give the runner the same values with `--principal-credential` and `--admin-token`. Without them, the vectors that need a granted evaluation report `FAIL`.
- The Raft step of [Reproduction](#reproduction) runs tests from a checkout of `tenir_governance` at that same commit, in `tenir-governance/`, as the `pinned-tenir-gov-conformance` workflow does. Run `pytest tests/test_glossary.py`, or a bare `pytest`, without that checkout in the tree: the glossary guards read every Markdown, YAML, Python and JSON file under the repository root, tracked or not, and the guard `GL-INV-I8` then fails on files of `tenir_governance`.
- `pytest tests/test_lifecycle_probes.py` imports the laboratory `tenir-conformance-s1-g1` and TENIR-Gov. The `lifecycle` workflow installs both from git, at the commits it pins.

**What a result means.** A run observes behaviour on chosen cases, for one revision of one subject. It is not a proof and not a certification. [`CLAIMS.md`](CLAIMS.md) states what may be said from a result; [`RESULTS.md`](RESULTS.md) lists the runs published so far.

**Claims bounded by their evidence.** [`evidence-lab/`](evidence-lab/README.md) (phase 1) registers claims that say what a run shows and no more: each statement with its basis, scope, refuter and limit, every FAIL as a counterexample. `python tools/check_claims.py` checks each one against its evidence, and `python tools/replay_claim.py evidence-lab/claims/EBC-0001.yaml --by "your name" --out ../replay-1` replays EBC-0001 at the revision it names (setup and how to read the result: [Replay a claim](evidence-lab/README.md#replay-a-claim)). Anyone can report a replay or contest a claim. The first claim, EBC-0001, is a negative result on the bundled reference kernel, a teaching implementation. Conditional on an auxiliary hypothesis that RFC-3 does not state, it shows that a pass of vector C1 is not, on its own, sufficient evidence for the property of C1's family: an insufficiency of evidence, not a demonstrated violation at the moment of an effect.

**Explore.** [Vector lab](https://skiredj-prog.github.io/reg-conformance/lab/) · [Crosswalk](https://skiredj-prog.github.io/reg-conformance/crosswalk/)

## REG+

Standard de preuve runtime pour REG+. Séparation stricte : spécification (`specs/`),
données déclaratives (`catalog/`), outils (`tools/`), profils (`profiles/`), tests (`tests/`).

Le standard est **implementation-neutral** : il définit les propriétés (safety, liveness, fault tolerance, BUD), pas le mécanisme. Tout backend qui implémente l'interface `ConsensusBackend` et satisfait les propriétés est conforme.

## Structure

```
reg-conformance/
├── catalog/
│   ├── hypotheses-v1.yaml            # 4 axes fermés (3×4×4×3 = 144 combinaisons)
│   ├── compatibility-rules-v1.yaml   # Règles déclaratives R1/R2/R3 (clause_id unique)
│   ├── capabilities-v1.yaml          # Capacités + preuves requises + invariants normatifs (v1.1.0)
│   └── valid-configurations-v1.json  # Généré : 42 admissibles / 102 rejetées
├── specs/
│   ├── evidence-contract-v1.json     # EvidenceRecord (JSON Schema 2020-12)
│   ├── assure-contract-v1.md         # Modèle théorique Assure (P1/P4/P5)
│   ├── consensus-contract-v1.md      # Contrat consensus : SAF safety, LIV liveness, FT fault tolerance, BUD
│   ├── consensus-interface-v1.json   # Interface ConsensusBackend (reserve/commit/release/reconcile/get_state)
│   └── evidence-type-specs-v1.md     # Spécification des 16 evidence types (schéma, protocole, critères)
├── tools/
│   ├── enumerate_configs.py          # Générateur (auto-valide le catalogue)
│   ├── validate_profiles.py          # Build wiring : profils → config admissible
│   └── verify_effective_guarantees.py# Build wiring : capacités réclamées → attestées (hash + chemin + coverage)
├── profiles/
│   ├── example-aggregate-budget.yaml             # Profil multi-host exemple (non attesté)
│   ├── example-aggregate-budget-single-host.yaml # Profil mono-host (3 preuves réelles, 1 manquante)
│   └── consensus-replicated.yaml                  # Profil consensus répliqué (modèle, non attesté)
├── evidence/
│   ├── cross-process-run.log          # Preuve réelle : test.lock.cross-process + test.idempotency.local
│   └── unknown-outcome-run.log        # Preuve réelle : test.unknown-outcome.blocks
└── tests/
    ├── _ref_impl.py                  # Référence : JCS/hash/Ed25519/injection-validator/commit
    ├── test_catalog_enumeration.py   # Indépendant du générateur (144/42/102)
    ├── test_evidence_integrity.py    # Adversarial : hash-chain, signature, continuité
    ├── test_assurance_signals.py     # Adversarial : anti-injection, anti-rejeu, fraîcheur
    ├── test_commit_semantics.py      # Adversarial : PASS+FAILED_RACE≠EXECUTED
    ├── test_profile_admissibility.py # Build wiring : profils admissibles / rejetés
    └── test_effective_guarantees.py  # Structurel ≠ effectif : 13 scénarios dont mutation tests
```

## Invariants normatifs (v1.1.0)

Le catalogue définit désormais des invariants normatifs que tout backend conforme doit maintenir :

| ID | Nom | Propriété | Périmètre |
|---|---|---|---|
| **BUD** | budget-ceiling-aggregate | `reserved + committed ≤ capacity` | par resource_id |
| **LIN** | linearizability | ordre linéarisable respectant la précédence | toutes opérations |
| **AGR** | agreement | au plus un commit par réservation | tous commits |

Voir `consensus-contract-v1.md` pour les définitions formelles.

`BUD` s'appelait `I8` jusqu'au catalogue v1.1.0. Le manuscrit emploie `I8` pour un autre invariant ; `tenir_governance` et les journaux de preuve antérieurs disent toujours `I8`. Les propriétés du contrat de consensus s'appelaient `C1`, `C2`, `C3` ; elles s'appellent `SAF`, `LIV`, `FT`, parce que `C1` à `C5` désignent des vecteurs de la suite.

## Modèle de faute paramétrique (v1.1.0)

Le profil déclare le modèle de faute supporté :

```yaml
fault_model:
  crash: f          # nœuds qui peuvent crasher (crash-stop)
  byzantine: m      # nœuds byzantins (réponses arbitraires)
  omission: o       # nœuds en omission (perte de messages)
quorum: q           # nœuds nécessaires pour décider
total_nodes: n      # nombre total de nœuds
```

Bornes de résilience vérifiées par le validateur pour le profil Raft crash-stop (les fautes byzantines et d'omission ne sont pas attestées) :
- Crash-stop / Raft : `quorum = floor(n / 2) + 1`; disponibilité sous `f` crashs si `n - f >= quorum`
- Byzantin : `n ≥ 3m + 1`, `quorum = 2m + 1` (PBFT, Tendermint) ; non pris en charge par le profil Raft actuel

## Interface de conformance (v1.0.0)

L'interface `ConsensusBackend` (`consensus-interface-v1.json`) définit les opérations que tout backend doit implémenter :

```
reserve(key, amount, resource_id) → ReservationResult
commit(reservation_id) → CommitResult
release(reservation_id) → ReleaseResult
reconcile(key) → ReconciliationResult
get_state(resource_id) → ConsensusState
```

Le standard ne prescrit ni Raft, ni Paxos, ni etcd, ni PostgreSQL. Il prescrit ce que le backend doit garantir.

## Chiffres de référence (vérifiés par test indépendant)

- Total théorique : **144**
- Admissibles (structurel) : **42** — mono-process 9, mono-host 18, multi-host 15
- Rejetées : **102**

## Test perimeter and pinned implementation

The `conformance-target.json` manifest pins the TENIR-Gov source commit and package version, plus `catalog_version` and `rules_version`. The `pinned-tenir-gov-conformance` workflow checks out that exact source commit, verifies package/catalog/rules metadata, validates profile assumptions, and runs the pinned Raft integration suite.

### Reproduction

```bash
python tools/validate_profiles.py
python tests/test_profile_admissibility.py
pytest -q tests/test_conformance_target.py
# The Raft suite runs from TENIR-Gov at the commit pinned in conformance-target.json:
git clone https://github.com/skiredj-prog/tenir_governance.git tenir-governance
git -C tenir-governance checkout "$(python -c 'import json; print(json.load(open("conformance-target.json"))["implementation"]["source_commit"])')"
pip install -e "./tenir-governance[raft]"
pytest -q tenir-governance/tests/test_raft_backend.py
```

### Included
- Structural profile validation and crash-stop/quorum consistency checks.
- Exact implementation, catalog, and rules version checks.
- Local Raft integration, BUD regression, idempotent replay, amount validation, logical-clock replication, and resource re-registration tests.

### Excluded / not established
- Physical multi-host network or partition testing (the current Raft suite uses `localhost` and separate ports).
- Byzantine fault tolerance, hardened transport/authentication, third-party attestation, or exactly-once external effects.
- Formal proof of linearizability or production certification.

The CI run is the authoritative source for exact collected, passed, failed, and skipped counts. Do not combine counts from different suites without reporting each suite and its denominator. `admissible_structural` means structural coherence only; it must never be used to infer `effective_guarantee_demonstrated`.

Recorded pinned run: [GitHub Actions #39206045440](https://github.com/skiredj-prog/reg-conformance/actions/runs/39206045440) checked out TENIR-Gov commit `82037052556c5bfd731bd59fe958cf4df61d21b6`. Results: 5 target-metadata tests passed, including a guard against marking effective guarantees in the structural catalog; the profile validator accepted all 4 repository profiles and its adversarial profile script passed; the pinned Raft suite collected 46 tests and passed all 46 (0 failed, 0 skipped) in 142.12 s. These are empirical localhost-lab results, not physical multi-host or production certification.
## Build

1. `python3 tools/enumerate_configs.py` — régénère `valid-configurations-v1.json`
2. `python3 tools/validate_profiles.py` — rejette tout profil référençant une config non admissible
3. `python3 tests/test_catalog_enumeration.py` — vérification indépendante du catalogue
4. Tests adversariaux : `test_evidence_integrity.py`, `test_assurance_signals.py`, `test_commit_semantics.py`
5. `python3 tools/verify_effective_guarantees.py` — rejette tout profil réclamant une capacité sans preuve **réelle** : fichier présent, SHA-256 égal à `evidence_sha256`, chemin relatif sans `..` (fail-closed). Test : `test_effective_guarantees.py` (13 scénarios dont altération et traversée).
   **Attendu** : les profils exemple et consensus-replicated échouent (exit 1) car les preuves manquent. C'est le comportement voulu, pas une erreur de build.

## Preuves réelles (état au 2026-11-16, d'après `tools/verify_effective_guarantees.py`)

| Profil | Config | Preuves obtenues | Manquant |
|---|---|---|---|
| `consensus-reference-single-host.yaml` | mono-host / local-registry / file-lock / fail-closed | `test.idempotency.local` (`evidence/test-idempotency-local.log`), `test.unknown-outcome.blocks` (`evidence/unknown-outcome-run.log`). **Non comptées** : `test.consensus.safety`, `test.consensus.liveness`, `test.fault-tolerance`, attestées pour `cap.concurrency.consensus-reference`, que la configuration `file-lock` ne réclame pas | **`test.lock.cross-process`** (exigée par `cap.concurrency.file-lock`), **`deployment.manifest`** (dépendance bloquante pour l'audit externe) |
| `example-aggregate-budget-single-host.yaml` | mono-host / local-registry / file-lock / fail-closed | `test.lock.cross-process`, `test.idempotency.local` (`evidence/cross-process-run.log`), `test.unknown-outcome.blocks` (`evidence/unknown-outcome-run.log`) | **`deployment.manifest`** (dépendance bloquante pour l'audit externe) |
| `example-aggregate-budget.yaml` | multi-host / distributed-consensus | aucune | toutes : **aucune implémentation de consensus multi-hôte n'existe** |
| `consensus-replicated.yaml` | multi-host / distributed-consensus-registry / distributed-consensus / fail-closed | `test.consensus.safety`, `test.consensus.liveness`, `test.fault-tolerance`, `test.idempotency.distributed`, `test.cross-host.communication` (`evidence/test-raft-*.log`), `test.unknown-outcome.blocks` : 3 nœuds Raft, `tenir_governance` 5.6.0, bac à sable de l'auteur (non indépendant) | **`deployment.manifest`** |

**`deployment.manifest` est une dépendance bloquante**, pas un détail. Sans ce manifeste, l'auditeur externe ne peut pas lier l'évidence à l'hypothèse de déploiement (`HOST_SCOPE = mono-host`). C'est le chaînon manquant pour tout audit indépendant. Seul l'opérateur peut le fournir (voir `evidence-type-specs-v1.md` §1 pour le schéma).

Les logs de preuve sont conformes au format défini dans `evidence-type-specs-v1.md` (en-têtes structurées + sortie pytest brute). Les journaux mono-hôte (`SingleHostLockBackend`) sont liés au commit `342bc04` de `skiredj-prog/tenir_governance` (5.5.0) ; les journaux Raft (`evidence/test-raft-*.log`) au commit `334109f` (5.6.0). Les SHA-256 sont dans les attestations. Ils sont produits par l'auteur (sandbox), **non par un vérificateur indépendant**.

## Types de preuve (v1.0.0)

16 evidence types sont définis dans `evidence-type-specs-v1.md` avec schéma, protocole de test, et critères d'acceptation. Voir le tableau récapitulatif dans ce fichier.

## Correctifs clés

### v1.1.0 — Consensus, BUD, fault model

- **Consensus contract** : `consensus-contract-v1.md` définit formellement safety (SAF), liveness (LIV), fault tolerance (FT), et BUD (conservation du budget agrégé). Implementation-neutral.
- **Interface ConsensusBackend** : `consensus-interface-v1.json` définit l'API que tout backend doit implémenter. Le standard ne nomme aucune technologie.
- **BUD normatif** : BUD est désormais un invariant du standard (`normative_invariants` dans `capabilities-v1.yaml`), pas seulement un détail d'implémentation de `tenir_governance`.
- **Fault model paramétrique** : `fault_model_schema` et `resilience_bounds` dans le catalogue. Le vérificateur de profil rejette les configurations violant les bornes (Raft, PBFT).
- **Asymétrie corrigée** : `test.fault-tolerance` désormais requis pour `cap.dedup.consensus-registry` (symmetry avec `cap.concurrency.consensus`).
- **Evidence type specs** : `evidence-type-specs-v1.md` définit les 16 types de preuve avec schéma, protocole, et critères d'acceptation.
- **Profil consensus-replicated** : modèle pour déploiement futur avec adapter requis.

### v1.0 — EvidenceRecord, Assure, garantie effective

- **EvidenceRecord** : `previous_hash` dans `chain` (hors `integrity`), couvert par `current_hash` et signature. Distinction `evaluation_verdict` (pur) vs `effective_outcome` (opérationnel).
- **Assure** : rejeu et validation avant `Evaluate`. Signaux critiques expirés : défaut fail-closed (HOLD).
- **Garantie effective** : le vérificateur exige fichier de preuve + hash + chemin. Limite : `verified`/`verifier` restent déclaratifs.
