# Property sheets

One sheet per candidate property family, EGP-01 to EGP-14. The families are
listed in [`harness/properties.yaml`](../../harness/properties.yaml) and each
row of [`VECTORS.md`](../../VECTORS.md) names its family in the `property`
column.

**Status.** Candidates. Not part of the frozen RFCs, not ratified, not a
conformance statement. The identifiers EGP-01 to EGP-14 and the ten
attachment changes were accepted by the author on 24 November 2026 (15:34
UTC); the sheets were written for the first step of the path the author chose on 23
November 2026 (option C: suite structure first, then a dated note, then
admission property by property). They change no RFC, no vector, no status
and no published result. Admitting a property is a later decision: REG-ARCH
v0.4.1, a candidate, names the gates G-02 (testability) and G-03
(admission), and an external review is required before either.

**Provenance.** EGP-01 to EGP-12 follow the twelve properties R1 to R12 of
the research the author supplied, in the same order. R-n is provenance only:
the identifier is EGP. EGP-13 and EGP-14 restate clauses of the frozen RFC-2
and RFC-0.

**Template.** Each sheet follows the template of the property-layer report
of 23 November 2026 (§9.2), a working report that is not in this repository;
the sheets cite it by section, and this page restates what they use:
obligation, anchor, declared assumptions, discriminating vector,
observation points, permitted and forbidden results, verdict rule,
reference mechanisms that are not required, what the property does not
establish, attached rows, faulty double. Each sheet also says whether the
property is one of safety or of liveness. A liveness property (EGP-12)
needs a declared bound: without one, nothing is checked.

**Rows.** The line *Attached rows (primary)* repeats the attachment of
`harness/properties.yaml`; a test keeps them equal. Each row has one primary
family, and only the primary family counts. *Secondary rows* come from the
attachment proposal of 23 November 2026 and are counted nowhere. Two of its
secondary links are not repeated: CT-R3-008 pointed to EGP-11, now its
primary family, and REG-STATE-021 pointed to EGP-03, whose part of it (a
revocation before the commit) is C3 since the split of 24 November 2026.

**Rules of attachment** (report of 23 November 2026, §9.3): one primary
family per row, the one whose discriminating vector the row reproduces; a
row bound to a model, a wire binding or an optional function goes to a
profile; a row about what is declared or reported goes to `CLAIMS`; a
mechanism is never a family, it is the reference mechanism of a property; a
closure event (revocation, revoked key, end of a mandate) belongs to EGP-11,
a bound that passes or a state that changes while an attempt waits to EGP-03.
Rows that carry no governance property go to `WITHDRAWN` and stay in the
index with their status: CT-R1-002 (a content type), CT-R1-006 (a status
code), CT-R3-005 (a fixed delegation depth).

**Verdict rule.** The eight rows with an outcome reading (C1, C2, C3, C5,
CT-R4-002, CT-R4-003, CT-R4-005, CT-R4-006) are read twice. The letter, the
vector's scenario as written, keeps the row's status in the vector summary,
`conformance_status` and the exit code. The outcome reading
(`harness/outcomes.py`) is what the property view counts, with the letter
shown beside it. A report written before outcome readings existed is not
reinterpreted.

| Family | Title | Dimension | Kind |
|---|---|---|---|
| [EGP-01](EGP-01.md) | Valid authority for every effect | standing | safety |
| [EGP-02](EGP-02.md) | The effect conforms to what was authorized | commit | safety |
| [EGP-03](EGP-03.md) | Validity holds until the effect, at the declared bound | commit | safety |
| [EGP-04](EGP-04.md) | Shared constraints hold under concurrency | structure | safety |
| [EGP-05](EGP-05.md) | A replay produces no additional effect | commit | safety |
| [EGP-06](EGP-06.md) | A refusal or a suspension produces no governed effect | commit | safety |
| [EGP-07](EGP-07.md) | The justification is auditable and reproducible | evidence | safety (of the record) |
| [EGP-08](EGP-08.md) | The history is tamper-evident | evidence | safety (of the record) |
| [EGP-09](EGP-09.md) | Recovery without forbidden repetition | commit | safety |
| [EGP-10](EGP-10.md) | Uncertainty about the effect is preserved | commit | safety |
| [EGP-11](EGP-11.md) | Authority closure, in-flight work included | standing | safety |
| [EGP-12](EGP-12.md) | Progress under declared conditions | commit | liveness |
| [EGP-13](EGP-13.md) | Degraded evidence never widens what is admitted | structure | safety |
| [EGP-14](EGP-14.md) | Admissibility is distinct from authorization | structure | safety |
