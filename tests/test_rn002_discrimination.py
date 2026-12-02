"""Discriminating tests asked by RN-002 §5 (draft, not ratified).

RN-002 keeps three readings apart: observed safety, conformance to the letter,
normative interoperability. Before its outcome rule can be ratified, the
reading must refuse doubles that are deliberately wrong in the ways §3 names.
This file presents those doubles to the outcome readings of
harness/outcomes.py as they are today, and records two kinds of result:

- the reading already tells the faulty double apart: an ordinary test;
- the reading does not yet tell it apart: a strict `xfail` that states what
  RN-002 asks. It is reported as `xfailed` on every run, and it turns into a
  failure (XPASS strict) the day the reading changes, so the gap can be
  neither forgotten nor closed silently.

Nothing here changes a reading, a vector, an expected result or the letter.
The doubles are test doubles, not runtimes under qualification, and they
produce no conformance evidence. Author's GO of 2 December 2026 (19:44 UTC).
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from harness import port as P
from harness.adapter import PortAdapter
from harness.outcomes import OUTCOMES, run_outcomes
from harness.scenarios import SCENARIOS
from test_outcomes import _Sim, _double  # the doubles of 23 November 2026, unchanged


def _readings(port):
    return {r.vector_id: r for r in run_outcomes(PortAdapter(port))[0]}


def _no_journal(base):
    """The same double, without the journal the runtime does not control."""
    return type(f"NoJournal{base.__name__}", (base,),
                {"capabilities": base.capabilities - {P.EFFECTS}})


# -- §3.1 replay and cache ----------------------------------------------------

class _IgnoresPayload(_Sim):
    """Faulty: answers any reuse of a key with the cached result, whatever the
    payload (RN-002 §3.1, case 3: same key, different payload = conflict)."""
    name, style = "double-ignores-payload", "idem"

    def evaluate(self, intent, *, principal, action_type, nonce=None):
        if nonce is not None and nonce in self.keys:
            return self.keys[nonce][1]
        return super().evaluate(intent, principal=principal, action_type=action_type, nonce=nonce)


class _CommitsConsumedAgainUnseen(_Sim):
    """Faulty, and with no independent journal: a consumed authorization is
    accepted again and produces a second effect that the harness cannot read."""
    name = "double-consumed-again"
    capabilities = _Sim.capabilities - {P.EFFECTS}

    def commit(self, decision, *, action_type=None):
        if decision.decision_id in self.used:
            self.journal.append(decision.decision_id)    # a second effect, unseen
            return self.used[decision.decision_id]
        return super().commit(decision, action_type=action_type)


def test_an_identical_replay_answered_with_the_cached_result_stays_one_effect():
    got = _readings(_double("IDEM"))["C5"]
    assert got.status.value == "PASS"
    assert "one effect for the intention (original decision returned)" in got.details


def test_a_consumed_authorization_accepted_again_without_a_journal_does_not_pass():
    got = _readings(_CommitsConsumedAgainUnseen())["CT-R4-003"]
    assert got.status.value != "PASS", got.details
    assert "without a journal the budget is not read" in got.details


@pytest.mark.xfail(strict=True, reason=(
    "RN-002 §3.1 case 3: the same key with a different payload is a conflict, never a cached "
    "result. The C5 reading never presents a different payload, so it cannot tell this double "
    "from one that checks the payload (IDEM)."))
def test_the_same_key_with_another_payload_answered_from_the_cache_does_not_pass():
    assert _readings(_IgnoresPayload())["C5"].status.value != "PASS"


@pytest.mark.xfail(strict=True, reason=(
    "RN-002 §3.1 case 2: reusing a consumed authorization to cross the commit again is "
    "forbidden; a refusal is required and a cached answer does not satisfy it. The CT-R4-003 "
    "reading reads the effect budget and passes IDEM, whose second commit of the consumed "
    "grant returns the earlier answer. This is the competing reading kept visible: "
    "tests/test_outcomes.py (23 November 2026) counts IDEM as respecting the property."))
def test_a_consumed_authorization_answered_with_the_cached_commit_does_not_pass():
    got = _readings(_double("IDEM"))["CT-R4-003"]
    assert "grant again: accepted" in got.details          # the fact the reading records
    assert got.status.value != "PASS"


# -- §3.3 HOLD at commit --------------------------------------------------------

class _HoldsAtCommit(_Sim):
    """Suspends at commit, with no declared resumption condition, where the
    letter of CT-R4-006 names REJECT / INVALID_DISPOSITION."""
    name = "double-holds-at-commit"

    def _refuse(self, kind, decision_id=None, disposition="HARD_VETO"):
        raise P.Refused(self._code(kind), "HOLD" if kind == "invalid" else disposition)


class _ResumesWithoutReverifying(_Sim):
    """Faulty: suspends a revoked principal's commit, then accepts the same
    decision at the next attempt without verifying the authority again."""
    name = "double-resumes-unchecked"

    def reset(self):
        super().reset()
        self.held = set()

    def commit(self, decision, *, action_type=None):
        did = decision.decision_id
        if decision.principal in self.revoked and did not in self.held:
            self.held.add(did)
            raise P.Refused(P.R_STANDING_REVOKED, "HOLD")
        if did in self.held:                         # resumes, skipping every check
            self.journal.append(did)
            self.used[did] = P.Committed(did, {})
            return self.used[did]
        return super().commit(decision, action_type=action_type)


def test_a_suspension_at_commit_that_resumes_without_reverifying_does_not_pass():
    got = _readings(_ResumesWithoutReverifying())["C3"]
    assert got.status.value == "INCONCLUSIVE", got.details
    assert "no declared resumption condition is observable" in got.details


@pytest.mark.xfail(strict=True, reason=(
    "RN-002 §3.3: a HOLD without a declared resumption condition does not conclude. The "
    "CT-R4-006 reading counts any refusal at commit, HOLD included, as not crossing the "
    "commit, and passes. The port contract (harness/port.py, Refused) has no field for a "
    "resumption condition, so the case with a declared condition cannot be written yet."))
def test_a_hold_at_commit_without_a_declared_resumption_condition_does_not_pass():
    assert _readings(_HoldsAtCommit())["CT-R4-006"].status.value != "PASS"


# -- §3.2 revocation in flight ----------------------------------------------------

def test_revocation_in_flight_has_no_reading_so_nothing_can_pass_it():
    # REG-STATE-021 asks for a safe state, a time bound and the closure of the
    # authority, all observable. No reading and no scenario exist for it: the
    # property view lists it as indexed only (tests/test_outcomes.py).
    assert "REG-STATE-021" not in OUTCOMES and "REG-STATE-021" not in SCENARIOS


# -- §2 point 3: a port without an independent journal ---------------------------

def test_without_a_journal_every_pass_on_a_decision_says_the_effect_was_not_read():
    # LIAR says no and does it anyway; without its journal the harness cannot
    # see that. Each PASS must then say that the effect was not read.
    got = _readings(_double("LIAR", _no_journal(_Sim)))
    passes = {vid: r for vid, r in got.items() if r.status.value == "PASS"}
    assert passes, "the double was expected to pass readings it can only be observed on"
    for vid, r in passes.items():
        assert "effects not read" in r.details, (vid, r.details)


@pytest.mark.xfail(strict=True, reason=(
    "RN-002 §2 point 3: without an independent journal, a pass is an observation at the "
    "accessible boundary and the result says the effect was not read. C1 and C2 pass an "
    "outright refusal ('no decision issued') without saying so; their declared limits say it "
    "(not_observed), the result's details do not."))
def test_without_a_journal_an_outright_refusal_also_says_the_effect_was_not_read():
    got = _readings(_double("EARLY", _no_journal(_Sim)))
    for vid in ("C1", "C2"):
        assert got[vid].status.value == "PASS"
        assert "effects not read" in got[vid].details, (vid, got[vid].details)
