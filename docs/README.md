# Documentation index

This index classifies every document of this repository. No document is moved:
each one stays at its path, and this page says what it is.

Four classes:

- **Current** documents describe the conformance suite as it stands on `main`.
- **Reference** documents are normative texts or versioned specifications. They are not rewritten: a revision is a new file.
- **Historical** documents are records bound to a date or a commit. Read them as the state of that date.
- **Superseded** documents have a newer version, named in the table.

## Current

| Document | What it covers |
| --- | --- |
| [README](../README.md) | What the suite is, its declared target, how to run it |
| [What a result lets you say](../CLAIMS.md) | How to quote a conformance result, and what it does not say |
| [Published runs](../RESULTS.md) | One line per run: subject, suite commit, evidence |
| [Vector index](../VECTORS.md) | The REG vectors and what each one exercises |
| [Changelog](../CHANGELOG.md) | Every release of the suite, newest first |
| [Runtime-neutral harness](../harness/README.md) | How the harness runs a subject through a port |
| [Property sheets](properties/README.md) | The EGP-01 to EGP-14 properties, one sheet each |
| [Glossary](../glossary/README.md) | The terms of the suite and their rules of use |
| [Lifecycle integration](../LIFECYCLE_INTEGRATION.md) | Scoped status of T6 to T8 |
| [Results folder](../results/README.md) | Layout of stored results |
| [Evidence ledger anchors](../anchors/README.md) | How anchors are recorded |
| [Composition simulator](../composition/README.md) | RFC-3 §6 multi-TAU composition |
| [Crosswalk](../crosswalk/README.md) and its [mapping policy](../crosswalk/MAPPING_POLICY.md) | Terminology and mapping to other frameworks |
| [Contributing vectors](../vectors/CONTRIBUTING.md) | How to propose a vector |

## Reference

| Document | Status |
| --- | --- |
| [Conformance spec v0.4.0](../spec.md) | Specification of the suite |
| [RFC-0](../reg-standards-baseline/rfc/rfc-0.md) to [RFC-7](../reg-standards-baseline/rfc/rfc-7.md) | Frozen baseline of the REG standard |
| [RFC-4 v0.3, revision of 19 November 2026](../revisions/rfc-4-v0.3-2026-11-19.md) | Dated revision outside the frozen baseline |
| [RN-001: FLAG admission and time drift](../reg-standards-baseline/notes/RN-001-flag-time-drift.md) | Standards note |
| [REG-ARCH register](../specs/reg-arch/README.md) | Index of the architecture specification and its versions |
| [REG-ARCH v0.4.1 candidate](../specs/reg-arch/v0.4.1-candidate/REG-ARCH.md) (FR) | Candidate, not ratified |
| [REG Lifecycle: repository and artifact governance v0.1](../specs/reg-arch/REG-LIFECYCLE-REPOSITORY-AND-ARTIFACT-GOVERNANCE-v0.1.md) | Draft |
| [Assure contract v1](../specs/assure-contract-v1.md) | Contract |
| [Consensus contract v1](../specs/consensus-contract-v1.md) | Contract |
| [Evidence type specifications v1](../specs/evidence-type-specs-v1.md) | Specification of evidence logs |
| [Exteriority registry v0.2](exteriority-registry-v0.2.md) (FR) | Current version of the registry |

## Historical

| Document | Date | Record of |
| --- | --- | --- |
| [REG-ARCH v0.4 adversarial audit](../audits/reg-arch-v0.4/README.md) and its [report](../audits/reg-arch-v0.4/audit-report.md) (FR) | 2026-11-17 | Audit of REG-ARCH v0.4 |
| [REG-ARCH v0.4.1 independent reviews](../audits/reg-arch-v0.4.1/independent-review.md), [change traceability](../audits/reg-arch-v0.4.1/change-traceability.md), [PREPARE/PREVENT protocol](../audits/reg-arch-v0.4.1/prepare-prevent-evidence-protocol.md) (FR) | 2026-11-17 | Review of the v0.4.1 candidate |
| [Manuscript v7.2](../manuscript/v7.2.md) | 2026-11-15 | Published manuscript, DOI 10.5281/zenodo.24249646; never edited |
| [Manuscript releases](../manuscript/RELEASES.md), [v7.2 release notes](../manuscript/RELEASE-NOTES-v7.2.md), [v7.2 publication audit](../manuscript/PUBLICATION-AUDIT-v7.2.md) | 2026-11-15 | Publication record of v7.2 |
| [Reading notes for v7.2](../manuscript/ERRATA-v7.2.md) | 2026-11-24 | Vocabulary changes since v7.2 |
| [E1/E2 replay of 15 November 2026](../manuscript/evidence/v7.2/replay-2026-11-15/README.md) | 2026-11-15 | Replay of the manuscript evidence |
| [Related work](../crosswalk/data/related-work.md) (FR) | 2026-10-12 | Survey list |
| [RFC mapping (draft)](../crosswalk/data/rfc-mapping.md) | 2026-10-12 | A short draft, not completed |

## Superseded

| Document | Superseded by |
| --- | --- |
| [Manuscript v7.1](../manuscript/v7.1.md) and its [v7.0 correction table](../manuscript/CORRECTIONS-v7.0.md) | Manuscript v7.2 |
| [Exteriority registry v0.1](REG_REGISTRE_EXTERIORITE_v0.1.md) (FR) | Exteriority registry v0.2 |
| [REG-ARCH v0.1 working transcription](../specs/reg-arch/v0.1/REG-ARCH-transcription.md) and its [note 5.1.1 amendment](../specs/reg-arch/v0.1/amendments/note-5.1.1-two-kernel.md) (FR) | REG-ARCH v0.4.1 candidate |
