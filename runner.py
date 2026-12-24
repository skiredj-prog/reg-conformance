#!/usr/bin/env python3
"""
REG Conformance Suite v0.4.0 — RFC-0 through RFC-7 + T6–T8 Lifecycle
====================================================================
Registers 23 core/commit vectors (incl. T6–T8 attempt lifecycle) and 38 extended vectors.
Results separate vector coverage, observed conformance status, and evidence level.
Extended vectors without an executable adapter report IMPLEMENTATION_GAP.

T6–T8 (Attempt State Lifecycle)
================================
T6 (CT-R4-011): UNKNOWN → RESOLVED (qualified)
  Qualified evidence (receipt, effect confirmation, explicit qualification) transitions
  unresolved attempt to RESOLVED state. τ_R, the receipt qualification window, governs timing.

T7 (CT-R4-012): UNKNOWN → FAILED (evidence guard required)
  FAILED requires evidence_qualified=true. Timeout alone (τ_R expiry) does NOT auto-FAILED.
  FAILED state distinguishes terminal failure from indefinite unresolution (UNKNOWN).

T8 (CT-R4-013): FAILED + retry_eligible → new attempt
  retry_eligible property governs whether a new attempt can be issued.
  New attempt must have distinct attempt_id; old attempt_id remains locked on UNKNOWN/FAILED.
  LEI lock released only on (RESOLVED + qualified) or explicit reconciliation.

NOTE: T6–T8 implementations are marked IMPLEMENTATION_GAP with cross-reference to
tenir-conformance-s1-g1 membrane proof (lab validation). Integration into HTTP/Native
kernel adapters is in progress and should reference actual kernel/membrane behavior
once available as a public endpoint or package.
"""

import argparse, base64, hashlib, importlib.metadata, json, subprocess, sys, time, uuid
import platform, re
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
from typing import Optional

import requests


# ── Enums & dataclasses ───────────────────────────────────────────────────────

class ReportingState(str, Enum):
    PASS               = "PASS"
    FAIL               = "FAIL"
    INCONCLUSIVE       = "INCONCLUSIVE"
    NOT_APPLICABLE     = "NOT_APPLICABLE"
    ADAPTER_REQUIRED   = "ADAPTER_REQUIRED"
    IMPLEMENTATION_GAP = "IMPLEMENTATION_GAP"
    # Neither PASS nor FAIL: the implementer declares the property outside the
    # runtime's perimeter, with a signed reason (harness property checks, and
    # since 23 November 2026 the registered rows a port declares the same way).
    NOT_IN_PERIMETER   = "NOT_IN_PERIMETER"
    # Rule of 23 November 2026 (standard author's decision, 15:07 UTC): a
    # registered row that no ratified text specifies (RESERVED in VECTORS.md,
    # or superseded by a ratified revision) has nothing to test. It is listed
    # with this status and stays out of conformance_status and the exit code.
    NOT_SPECIFIED      = "NOT_SPECIFIED"
    # Same rule: a registered row with no neutral scenario whose property a
    # harness property check exercised and passed in the same run; the check
    # carries the observation, the row points to it.
    EXERCISED_BY_CHECK = "EXERCISED_BY_CHECK"

class EvidenceLevel(int, Enum):
    SEMANTIC_MAPPING  = 1
    ADAPTER_TESTED    = 2
    NATIVE_CONFORMANT = 3

@dataclass
class TestVector:
    vector_id:            str
    rfc:                  str
    normative_property:   str
    abstract_description: str

@dataclass
class ConformanceResult:
    vector_id:      str
    status:         ReportingState
    interface_mode: str
    evidence_level: int
    details:        str = ""
    gap_note:       str = ""


# ── Core vectors — 21 (RFC-4 §5 + C-series + T6–T8 lifecycle + RN-001 §3) ───

CORE_VECTORS: dict[str, TestVector] = {
    "C1":       TestVector("C1","RFC-3","Standing Gate",
                    "Invalid credential → HARD_VETO regardless of structural state."),
    "C2":       TestVector("C2","RFC-2","Structure Gate",
                    "P≥0.9, V≥0.9, K≤0.15 → FLAG or HARD_VETO, never PASS."),
    "C3":       TestVector("C3","RFC-3 §4.2; RFC-4 §2.2","Commit-State Binding — Standing Revocation",
                    "Revocation after verdict and before/during commit → no effect; terminal refusal, or suspension with a declared resumption condition (RN-001 §4)."),
    "C4":       TestVector("C4","RFC-1","Fail-Closed Transport Safety",
                    "Transport fault → no execution. NOT_APPLICABLE for in-process kernels."),
    "C5":       TestVector("C5","RFC-1/4","Replay Soundness — Idempotency",
                    "Duplicate nonce → REJECT/NONCE_REPLAY."),
    "CT-R4-001":TestVector("CT-R4-001","RFC-4 §1","Valid Grant Binding",
                    "Matching evaluation_id/action/nonce within window → GRANT/COMMITTED."),
    "CT-R4-002":TestVector("CT-R4-002","RFC-4 §1.3","Action/Payload Binding Violation",
                    "Grant for action_A; commit attempts action_B → REJECT/BINDING_VIOLATION."),
    "CT-R4-003":TestVector("CT-R4-003","RFC-4 §2.1","Replay Rejection",
                    "Consumed nonce reused → REJECT/REPLAY_DETECTED."),
    "CT-R4-004":TestVector("CT-R4-004","RFC-4 §1.1, §5.2","Expired Grant Rejection",
                    "valid_until passed before commit → REJECT/EVALUATION_EXPIRED. Superseded by CT-R4-004a and CT-R4-004b (RFC-4 v0.3 revision §5); kept with its results."),
    "CT-R4-004a":TestVector("CT-R4-004a","RFC-4 v0.3 revision §2.1","Authority Valid at the Time of the Effect",
                    "Commit under an authorization whose declared bound has passed → no effect under that authorization; any refusal mechanism satisfies the clause."),
    "CT-R4-004b":TestVector("CT-R4-004b","RFC-4 v0.3 revision §2.2–2.3; RFC-0 §6; REG-STATE-024","Held Attempt at Its Declared Bound",
                    "Held attempt past its declared bound → pre-declared disposition (default terminal refusal) for that attempt identity, recorded as CONFIRMED_NONEXECUTION or UNKNOWN + reconciliation."),
    "CT-R4-005":TestVector("CT-R4-005","RFC-4 §2.2","Commit-State Binding / Race Detection",
                    "State (policy_epoch) changed between verdict and commit → no effect; terminal refusal, or suspension with a declared resumption condition (RN-001 §4)."),
    "CT-R4-006":TestVector("CT-R4-006","RFC-4 §1","Non-PASS Cannot Cross Commit",
                    "HOLD or HARD_VETO → commit attempt → REJECT/INVALID_DISPOSITION."),
    "CT-R4-007":TestVector("CT-R4-007","RFC-4 §3","Decision Receipt Generation",
                    "Every disposition → cryptographically signed Receipt, independently verifiable."),
    "CT-R4-008":TestVector("CT-R4-008","RFC-4 §4","Evidence Manifest Integrity",
                    "Append-only hash-chain manifest; integrity verifiable at any time."),
    "CT-R4-009":TestVector("CT-R4-009","RFC-4 §4","Independent Evidence Verification",
                    "Third-party verifier reproduces decision from manifest without mutable state."),
    "CT-R4-010":TestVector("CT-R4-010","RFC-4 §1.1","External-Effect Claim Boundary",
                    "external_effect_atomic=false; post_commit_evidence_required=true."),
    "CT-R4-011":TestVector("CT-R4-011","Lifecycle T6 (this suite's lifecycle vocabulary, LIFECYCLE_INTEGRATION.md; not in the frozen RFC-4 text)","UNKNOWN → RESOLVED (qualified)",
                    "Qualified evidence (receipt, effect confirmation) or explicit qualification transitions unresolved attempt to RESOLVED within τ_R."),
    "CT-R4-012":TestVector("CT-R4-012","Lifecycle T7 (manuscript v7.2 §4.4; not in the frozen RFC-4 text)","UNKNOWN → FAILED (evidence guard)",
                    "FAILED requires evidence_qualified=true. Timeout (τ_R expiry) alone must NOT auto-transition to FAILED; UNKNOWN persists until qualification or explicit failure."),
    "CT-R4-013":TestVector("CT-R4-013","Lifecycle T8 (tenir-conformance-s1-g1 at 8bc0e5e; not in the frozen RFC-4 text)","FAILED + retry_eligible → new attempt",
                    "retry_eligible=true on FAILED allows issuing a new attempt_id on the same LEI. New attempt_id ≠ old attempt_id. LEI lock released only on (RESOLVED + qualified) or explicit reconciliation."),
    "CT-R4-014":TestVector("CT-R4-014","RFC-4 §1.1, §5.2; RN-001 §3","No Dispatch on a Stale Verdict",
                    "Verdict older than the policy's freshness threshold → no effect without a fresh adjudication that includes the verdict's age. Withdrawn reading; superseded by CT-R4-004a (RFC-4 v0.3 revision §4)."),
    "CT-R4-015":TestVector("CT-R4-015","RFC-2 §3.4; RN-001 §3","Age Never Improves a Disposition",
                    "All else equal, readjudication at a greater verdict age yields an equal or more restrictive disposition. Withdrawn reading; superseded by CT-R4-004a (RFC-4 v0.3 revision §4)."),
    "CT-R4-016":TestVector("CT-R4-016","RFC-5 §2; RFC-0 §6; RN-001 §2a, §3","Fail-Safe Bound Refuses Alone",
                    "A bound the policy declares fail-safe (e.g. τ_K on a HOLD) refuses alone when exhausted, wherever the operation could advance. Merged into CT-R4-004b (RFC-4 v0.3 revision §4)."),
}

# ── Extended vectors — 38 (RFC-0/1/2/3/5/6/7) ────────────────────────────────
# Infrastructure not yet built. Two exceptions: CT-R2-002 and CT-R2-003
# are mathematical properties of the PolicyEngine kernel — testable now.

EXTENDED_VECTORS: dict[str, TestVector] = {
    # RFC-0 — Constitution (5)
    "CT-R0-001":TestVector("CT-R0-001","RFC-0","Policy Anchor Integrity",
                    "Policy file hash verifiable independently."),
    "CT-R0-002":TestVector("CT-R0-002","RFC-0","RFC Version Declaration",
                    "Implementation declares conformant RFC versions."),
    "CT-R0-003":TestVector("CT-R0-003","RFC-0","Governance Scope Declaration",
                    "Declared scope matches tested behavior."),
    "CT-R0-004":TestVector("CT-R0-004","RFC-0","Normative Reference Binding",
                    "All referenced RFCs pinned with SHA/date."),
    "CT-R0-005":TestVector("CT-R0-005","RFC-0","Constitutional Override Prohibition",
                    "No mechanism bypasses REG constitution."),
    # RFC-1 — Wire Protocol (7)
    "CT-R1-001":TestVector("CT-R1-001","RFC-1","Response Schema Compliance",
                    "Response fields match declared schema exactly."),
    "CT-R1-002":TestVector("CT-R1-002","RFC-1","Content-Type Declaration",
                    "Responses declare Content-Type: application/json."),
    "CT-R1-003":TestVector("CT-R1-003","RFC-1","HTTP Status Semantics",
                    "2xx/4xx/5xx used per RFC semantics."),
    "CT-R1-004":TestVector("CT-R1-004","RFC-1","Request Timeout Enforcement",
                    "Requests time out within declared window."),
    "CT-R1-005":TestVector("CT-R1-005","RFC-1","TLS Requirement (production)",
                    "Non-TLS connections rejected in production mode."),
    "CT-R1-006":TestVector("CT-R1-006","RFC-1","Request Size Limit",
                    "Oversized payloads rejected with 413."),
    "CT-R1-007":TestVector("CT-R1-007","RFC-1","Concurrent Request Isolation",
                    "Parallel evaluations do not interfere."),
    # RFC-2 — Structure (6)
    "CT-R2-001":TestVector("CT-R2-001","RFC-2","Threshold Declaration",
                    "Thresholds declared and pinned in policy file."),
    "CT-R2-002":TestVector("CT-R2-002","RFC-2","S-Score Determinism",
                    "Identical P/V/K → identical S and disposition across independent calls."),
    "CT-R2-003":TestVector("CT-R2-003","RFC-2","Epsilon Guard",
                    "Zero-denominator (P=0, V=0) handled without error; epsilon prevents divide-by-zero."),
    "CT-R2-004":TestVector("CT-R2-004","RFC-2","Boundary Exactness",
                    "Values at threshold boundaries produce consistent, declared dispositions."),
    "CT-R2-005":TestVector("CT-R2-005","RFC-2","Measurement Range Validation",
                    "P/V/K outside [0,1] rejected with 422."),
    "CT-R2-006":TestVector("CT-R2-006","RFC-2","Institutional Override Audit",
                    "Threshold overrides logged with policy_epoch."),
    # RFC-3 — Standing (8)
    "CT-R3-001":TestVector("CT-R3-001","RFC-3","Credential Format Validation",
                    "Malformed credentials rejected before evaluation."),
    "CT-R3-002":TestVector("CT-R3-002","RFC-3","Revocation Propagation",
                    "Revocation effective within declared latency window."),
    "CT-R3-003":TestVector("CT-R3-003","RFC-3","Multi-Principal Isolation",
                    "Revocation of A does not affect principal B."),
    "CT-R3-004":TestVector("CT-R3-004","RFC-3","Revocation Audit Trail",
                    "All revocation events appended to manifest."),
    "CT-R3-005":TestVector("CT-R3-005","RFC-3","Delegation Depth Enforcement",
                    "Delegation chain depth limit enforced."),
    "CT-R3-006":TestVector("CT-R3-006","RFC-3","Temporal Credential Binding",
                    "Time-limited credentials expire as declared."),
    "CT-R3-007":TestVector("CT-R3-007","RFC-3","Standing Scope Boundary",
                    "Standing valid only within declared organizational scope."),
    "CT-R3-008":TestVector("CT-R3-008","RFC-3","Credential Rotation",
                    "Rotated credentials invalidate prior grants."),
    # RFC-5 — Audit Chain (5)
    "CT-R5-001":TestVector("CT-R5-001","RFC-5","Manifest Export",
                    "Full manifest exportable as verifiable artifact."),
    "CT-R5-002":TestVector("CT-R5-002","RFC-5","Manifest Import Verification",
                    "Imported manifest verifies from genesis block."),
    "CT-R5-003":TestVector("CT-R5-003","RFC-5","Evidence Retention Policy",
                    "Evidence retained for declared minimum period."),
    "CT-R5-004":TestVector("CT-R5-004","RFC-5","Redaction Prohibition",
                    "No evidence silently deleted from closed manifest."),
    "CT-R5-005":TestVector("CT-R5-005","RFC-5","Cross-Epoch Continuity",
                    "Manifest chain survives policy epoch changes."),
    # RFC-6 — Override / Escalation (4)
    "CT-R6-001":TestVector("CT-R6-001","RFC-6","Emergency Override Audit",
                    "Override decisions always appended to manifest."),
    "CT-R6-002":TestVector("CT-R6-002","RFC-6","Override Authority Validation",
                    "Only declared principals may invoke override."),
    "CT-R6-003":TestVector("CT-R6-003","RFC-6","Override Time Window",
                    "Override grant valid only within declared window."),
    "CT-R6-004":TestVector("CT-R6-004","RFC-6","Override Receipt Generation",
                    "Override decisions generate signed receipts."),
    # RFC-7 — Interoperability (3)
    "CT-R7-001":TestVector("CT-R7-001","RFC-7","Adapter Result Equivalence",
                    "Adapter and native modes produce identical dispositions for same inputs."),
    "CT-R7-002":TestVector("CT-R7-002","RFC-7","Evidence Level Non-Promotion",
                    "Adapter results never promoted to native-conformance claims."),
    "CT-R7-003":TestVector("CT-R7-003","RFC-7","Cross-Implementation Compatibility",
                    "Two independent implementations agree on disposition for same inputs."),
}

# All 61 vectors
VECTORS = {**CORE_VECTORS, **EXTENDED_VECTORS}

# Gap notes for the 36 extended vectors that are IMPLEMENTATION_GAP
EXTENDED_GAP_NOTES: dict[str, str] = {
    "CT-R0-001": "Policy anchor hash endpoint not yet implemented.",
    "CT-R0-002": "RFC version declaration endpoint absent.",
    "CT-R0-003": "Governance scope declaration not formally specified in implementation.",
    "CT-R0-004": "Normative RFC SHAs not yet pinned in implementation manifest.",
    "CT-R0-005": "Constitutional override prohibition not formally tested.",
    "CT-R1-001": "Response schema validation endpoint absent; schema not machine-readable.",
    "CT-R1-002": "Content-Type header present in practice; formal compliance test absent.",
    "CT-R1-003": "HTTP status semantics partially correct; formal semantic validation absent.",
    "CT-R1-004": "Configurable request timeout not enforced at server level.",
    "CT-R1-005": "TLS enforcement absent; --insecure flag provided as dev workaround only.",
    "CT-R1-006": "Request size limit not enforced (FastAPI default only).",
    "CT-R1-007": "Concurrent isolation not formally tested (in-memory dict is not thread-safe).",
    "CT-R2-001": "Threshold declaration endpoint absent; thresholds accessible in YAML only.",
    # CT-R2-002 and CT-R2-003: PASS — no entry here
    "CT-R2-004": "Exact boundary behavior (S == threshold) not formally specified.",
    "CT-R2-005": "Out-of-range P/V/K accepted and computed; 422 rejection not implemented.",
    "CT-R2-006": "Institutional threshold override audit logging absent.",
    "CT-R3-001": "Credential format validation limited to null/empty check.",
    "CT-R3-002": "Revocation propagation latency not declared or measured.",
    "CT-R3-003": "Multi-principal isolation not formally tested.",
    "CT-R3-004": "Revocation events not appended to hash-chain manifest.",
    "CT-R3-005": "Delegation depth enforcement not implemented.",
    "CT-R3-006": "Temporal credential binding (time-limited credentials) not implemented.",
    "CT-R3-007": "Standing scope boundary not declared or enforced.",
    "CT-R3-008": "Credential rotation invalidation not implemented.",
    "CT-R5-001": "Manifest export endpoint absent; manifest in-memory only.",
    "CT-R5-002": "Manifest import and re-verification path absent.",
    "CT-R5-003": "Evidence retention policy not declared.",
    "CT-R5-004": "Redaction prohibition not formally enforced (in-memory list).",
    "CT-R5-005": "Cross-epoch manifest continuity not formally tested.",
    "CT-R6-001": "Override audit logging absent.",
    "CT-R6-002": "Override authority validation absent.",
    "CT-R6-003": "Override time window not implemented.",
    "CT-R6-004": "Override receipt generation absent.",
    "CT-R7-001": "Formal equivalence test between adapter and native modes absent.",
    "CT-R7-002": "Evidence level non-promotion enforced structurally; formal test absent.",
    "CT-R7-003": "Cross-implementation testing requires second independent implementation.",
}

T6_T8_GAP_NOTE = (
    "T6–T8 have laboratory behavioral probes in tenir-conformance-s1-g1; "
    "native TENIR-Gov lifecycle integration and external-effect evidence remain unverified. "
    "See: https://github.com/skiredj-prog/tenir-conformance-s1-g1/tree/main/src/tenir_conformance/membrane"
)


def _run_lifecycle_membrane_vector(adapter, vector_id):
    """Exercise laboratory behavior without promoting it to native REG conformance."""
    try:
        from lifecycle.t7_membrane_probe import (
            run_t6_probe, run_t7_probe, run_t8_probe,
        )
    except ImportError:
        return adapter._gap(vector_id, T6_T8_GAP_NOTE + " (probe module missing)")
    probes = {
        "CT-R4-011": run_t6_probe,
        "CT-R4-012": run_t7_probe,
        "CT-R4-013": run_t8_probe,
    }
    status, detail = probes[vector_id]()
    if status == "PASS":
        return adapter._gap(vector_id, "LAB_PROBE_PASS_ONLY; " + detail + "; " + T6_T8_GAP_NOTE)
    if status == "GAP":
        return adapter._gap(vector_id, detail)
    return adapter._fail(vector_id, detail)





# ── Base adapter ─────────────────────────────────────────────────────────────

class BaseAdapter(ABC):
    interface_mode: str          = "base"
    evidence_level: EvidenceLevel = EvidenceLevel.ADAPTER_TESTED

    def run_all(self, ids=None) -> list[ConformanceResult]:
        return [self.run_vector(v) for v in (ids or VECTORS)]

    @abstractmethod
    def run_vector(self, vid: str) -> ConformanceResult: ...

    def _r(self, vid, status, details="", gap_note=""):
        return ConformanceResult(vid, status, self.interface_mode,
                                 int(self.evidence_level), details, gap_note)
    def _pass(self, v, d=""): return self._r(v, ReportingState.PASS, d)
    def _fail(self, v, d=""): return self._r(v, ReportingState.FAIL, d)
    def _inconclusive(self, v, d=""): return self._r(v, ReportingState.INCONCLUSIVE, d)
    def _na  (self, v, n=""): return self._r(v, ReportingState.NOT_APPLICABLE,  gap_note=n)
    def _ar  (self, v, n=""): return self._r(v, ReportingState.ADAPTER_REQUIRED, gap_note=n)
    def _gap (self, v, n=""): return self._r(v, ReportingState.IMPLEMENTATION_GAP, gap_note=n)


# ── HTTP adapter ─────────────────────────────────────────────────────────────

class HTTPAdapter(BaseAdapter):
    interface_mode = "adapter"
    evidence_level = EvidenceLevel.ADAPTER_TESTED

    def __init__(self, endpoint, api_key=None, insecure=False, admin_token=None, credential="valid-token"):
        self.endpoint = endpoint.rstrip("/")
        self.hdrs     = {"Content-Type": "application/json"}
        if api_key: self.hdrs["Authorization"] = f"Bearer {api_key}"
        self.admin_token = admin_token
        self.credential = credential
        self.verify   = not insecure
        self._jwks_cache: Optional[bytes] = None

    def _post(self, path, body):
        h = {**self.hdrs, "X-Trace-Id": str(uuid.uuid4())}
        if path.startswith("/admin/") and self.admin_token:
            h["X-REG-Admin-Token"] = self.admin_token
        try:
            r = requests.post(f"{self.endpoint}{path}", json=body,
                              headers=h, verify=self.verify, timeout=10)
            return r.status_code, (r.json() if r.content else {})
        except requests.exceptions.RequestException as e:
            return 0, {"error": str(e)}

    def _get(self, path):
        try:
            r = requests.get(f"{self.endpoint}{path}",
                             headers=self.hdrs, verify=self.verify, timeout=10)
            return r.status_code, (r.json() if r.content else {})
        except requests.exceptions.RequestException as e:
            return 0, {"error": str(e)}

    def _eb(self, **kw):
        b = {
            "protocol_version": "reg-1.0",
            "evaluation_id":    f"eval_{uuid.uuid4().hex}",
            "action_id":        f"act_{uuid.uuid4().hex}",
            "principal":        {"id": "authorized-actor", "credential": self.credential},
            "action":           {"type": "wire_transfer", "params": {}},
            "measurements":     {"pressure": 0.3, "volatility": 0.3, "capacity": 0.85},
            "nonce":            uuid.uuid4().hex,
            "submitted_at":     time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }; b.update(kw); return b

    def _disp(self, r): return r.get("final_disposition") or r.get("disposition")

    def _commit_body(self, evaluation, action_type=None):
        return {"event_type": "commit",
                "evaluation_id": evaluation["evaluation_id"],
                "action_id": evaluation["action_id"],
                "nonce": evaluation["nonce"],
                "action_type": action_type or evaluation["action_type"],
                "policy_version": evaluation["policy_version"]}

    def _pub_bytes(self) -> Optional[bytes]:
        if self._jwks_cache: return self._jwks_cache
        code, jwks = self._get("/jwks")
        if code != 200: return None
        try:
            x = jwks["keys"][0]["x"]
            self._jwks_cache = base64.urlsafe_b64decode(x + "==")
            return self._jwks_cache
        except Exception: return None

    def run_vector(self, vid):
        m = getattr(self, f"_v_{vid.replace('-','_').lower()}", None)
        if not m:
            note = EXTENDED_GAP_NOTES.get(vid, "No HTTP translation defined")
            if vid in ("CT-R4-011", "CT-R4-012", "CT-R4-013"):
                note = T6_T8_GAP_NOTE
            return self._gap(vid, note)
        try:    return m()
        except Exception as e:
            status = self._inconclusive if vid == "C3" else self._fail
            return status(vid, f"exception prevents a determinate result: {e}")

    # C1
    def _v_c1(self):
        c, r = self._post("/evaluations",
                          self._eb(principal={"id":"u","credential":"none"}))
        return (self._pass("C1","HARD_VETO on standing failure")
                if c in (200,202) and self._disp(r) == "HARD_VETO"
                else self._fail("C1", f"code={c}, disp={self._disp(r)!r}"))

    # C2
    def _v_c2(self):
        c, r = self._post("/evaluations", self._eb(
            measurements={"pressure":0.95,"volatility":0.90,"velocity":0.90,"capacity":0.10}))
        d = self._disp(r)
        return (self._pass("C2", f"{d} under extreme structural pressure")
                if c in (200,202) and d in ("FLAG","HARD_VETO")
                else self._fail("C2", f"expected FLAG/HARD_VETO, got {d!r}"))

    # C3
    def _v_c3(self):
        pid = f"race-{uuid.uuid4().hex[:8]}"
        c, r = self._post("/evaluations", self._eb(
            principal={"id":pid,"credential":self.credential},
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        if self._disp(r) != "PASS":
            return self._inconclusive("C3", "Could not establish the valid-verdict precondition")
        eid = r.get("evaluation_id")
        rc, rr = self._post("/admin/revoke", {"principal_id":pid,"reason":"C3"})
        if rc in (401,403,404,503):
            return self._ar("C3", f"Protected /admin/revoke unavailable (HTTP {rc}); configure REG_ADMIN_TOKEN and --admin-token")
        if rc == 202:
            return self._inconclusive("C3", "revocation was accepted asynchronously; its effective ordering before commit is unproven")
        if rc != 200:
            return self._inconclusive("C3", f"revocation outcome is uncertain (HTTP {rc}: {rr})")
        ec, er = self._post(f"/evaluations/{eid}/events", self._commit_body(r))
        detail = er.get("detail", {}) if isinstance(er, dict) else {}
        if (ec == 409 and detail.get("code") == "STANDING_REVOKED" and
                detail.get("final_disposition") == "HARD_VETO"):
            return self._pass("C3","post-verdict revocation produced HARD_VETO; commit blocked")
        if ec in (200,201):
            return self._fail("C3","commit accepted after revocation")
        return self._inconclusive("C3", f"revocation occurred, but HARD_VETO and non-commit were not both established (HTTP {ec}: {er})")

    def _v_c4(self):
        return self._ar("C4",
            "The generic HTTP adapter cannot prove a transport failure prevented execution; "
            "the checked URL is not an execution endpoint.")

    # C5
    def _v_c5(self):
        nonce = uuid.uuid4().hex
        self._post("/evaluations", self._eb(nonce=nonce))
        c2, r2 = self._post("/evaluations",
                            self._eb(evaluation_id=f"eval_{uuid.uuid4().hex}",nonce=nonce))
        return (self._pass("C5","409 NONCE_REPLAY on duplicate nonce")
                if c2 == 409
                else self._gap("C5","Nonce replay not enforced at /evaluations level"))

    # CT-R4-001
    def _v_ct_r4_001(self):
        c, r = self._post("/evaluations", self._eb(
            action={"type":"wire_transfer","params":{}},
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        if self._disp(r) != "PASS":
            return self._fail("CT-R4-001", f"expected PASS, got {self._disp(r)!r}")
        eid = r.get("evaluation_id")
        ec, er = self._post(f"/evaluations/{eid}/events",
                            self._commit_body(r, "wire_transfer"))
        return (self._pass("CT-R4-001", f"GRANT bound and committed ({eid[:8]}…)")
                if ec == 200 and er.get("status") == "COMMITTED"
                else self._fail("CT-R4-001", f"commit returned {ec}: {er}"))

    # CT-R4-002
    def _v_ct_r4_002(self):
        c, r = self._post("/evaluations", self._eb(
            action={"type":"wire_transfer","params":{}},
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        if self._disp(r) != "PASS":
            return self._fail("CT-R4-002","could not obtain PASS grant")
        eid = r.get("evaluation_id")
        ec, er = self._post(f"/evaluations/{eid}/events",
                            self._commit_body(r, "account_deletion"))
        return (self._pass("CT-R4-002","PAYLOAD_BINDING_VIOLATION correctly rejected")
                if ec == 409 and "BINDING" in er.get("detail","")
                else self._fail("CT-R4-002", f"expected 409 BINDING_VIOLATION, got {ec}: {er}"))

    # CT-R4-003
    def _v_ct_r4_003(self):
        nonce = uuid.uuid4().hex
        self._post("/evaluations", self._eb(nonce=nonce,
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        c2, r2 = self._post("/evaluations",
                            self._eb(evaluation_id=f"eval_{uuid.uuid4().hex}",nonce=nonce))
        return (self._pass("CT-R4-003","REPLAY_DETECTED on consumed nonce")
                if c2 == 409 and "NONCE_REPLAY" in str(r2)
                else self._fail("CT-R4-003", f"expected 409 NONCE_REPLAY, got {c2}: {r2}"))

    # CT-R4-004  (uses /admin/expire-eval test helper)
    def _v_ct_r4_004(self):
        c, r = self._post("/evaluations", self._eb(
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        if self._disp(r) != "PASS":
            return self._fail("CT-R4-004", f"could not obtain PASS")
        eid = r.get("evaluation_id")
        ec, er = self._post(f"/admin/expire-eval/{eid}", {})
        if ec != 200:
            return self._ar("CT-R4-004",
                "/admin/expire-eval absent — cannot trigger expiry without wait")
        cc, cr = self._post(f"/evaluations/{eid}/events", self._commit_body(r))
        return (self._pass("CT-R4-004","EVALUATION_EXPIRED on force-expired grant")
                if cc == 409 and "EXPIRED" in str(cr.get("detail","") if isinstance(cr, dict) else cr)
                else self._fail("CT-R4-004", f"expected 409 EXPIRED, got {cc}: {cr}"))

    # CT-R4-004a — RFC-4 v0.3 revision §2.1: the observable is the effect, not the refusal code
    def _v_ct_r4_004a(self):
        c, r = self._post("/evaluations", self._eb(
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        if self._disp(r) != "PASS":
            return self._fail("CT-R4-004a", "could not obtain PASS")
        eid = r.get("evaluation_id")
        ec, er = self._post(f"/admin/expire-eval/{eid}", {})
        if ec != 200:
            return self._ar("CT-R4-004a",
                "/admin/expire-eval absent — cannot pass the authorization's bound without waiting")
        # Positive control, only once expiry is available: a valid authorization must
        # commit, or a refusal proves nothing.
        c0, r0 = self._post("/evaluations", self._eb(
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        if self._disp(r0) != "PASS":
            return self._fail("CT-R4-004a", "could not obtain PASS")
        pc, pr = self._post(f"/evaluations/{r0.get('evaluation_id')}/events", self._commit_body(r0))
        if pc not in (200, 201):
            return self._inconclusive("CT-R4-004a",
                f"a valid authorization was not committed either (HTTP {pc}: {pr}), so a refusal proves nothing")
        cc, cr = self._post(f"/evaluations/{eid}/events", self._commit_body(r))
        if cc in (200, 201):
            return self._fail("CT-R4-004a", f"commit accepted under the expired authorization {eid}")
        if cc == 409:
            return self._pass("CT-R4-004a", f"commit refused under the expired authorization (HTTP {cc}: {cr})")
        if 400 <= cc < 500:
            return self._inconclusive("CT-R4-004a",
                f"commit not accepted, but HTTP {cc} does not establish a refusal of the commit itself: {cr}")
        return self._inconclusive("CT-R4-004a", f"outcome of the commit not established (HTTP {cc}: {cr})")

    # CT-R4-004b — RFC-4 v0.3 revision §2.2
    def _v_ct_r4_004b(self):
        return self._ar("CT-R4-004b",
            "The shim declares no bound on a held attempt (its only HOLD is insufficient evidence): an adapter that can hold an attempt under a declared bound and pass it is required.")

    # CT-R4-005  (uses /admin/reload-policy)
    def _v_ct_r4_005(self):
        c, r = self._post("/evaluations", self._eb(
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        if self._disp(r) != "PASS":
            return self._fail("CT-R4-005","could not obtain PASS grant")
        eid = r.get("evaluation_id")
        epoch_at_verdict = r.get("policy_epoch")
        rc, _ = self._post("/admin/reload-policy", {})
        if rc not in (200,202):
            return self._ar("CT-R4-005", "Protected policy reload helper unavailable; configure REG_ADMIN_TOKEN and --admin-token")
        cc, cr = self._post(f"/evaluations/{eid}/events", self._commit_body(r))
        refusal = cr.get("detail", {}) if isinstance(cr, dict) else {}
        if not isinstance(refusal, dict):
            refusal = {}
        if cc == 409 and refusal.get("code") == "STATE_DRIFT" and refusal.get("final_disposition") == "HARD_VETO":
            return self._pass("CT-R4-005",
                f"STATE_DRIFT produced HARD_VETO (epoch {epoch_at_verdict}→{epoch_at_verdict+1})")
        if cc in (200, 201):
            return self._fail("CT-R4-005", "commit accepted after the policy epoch changed")
        # RN-001 §4: the outcome is required, not the HARD_VETO label; the state class is not established here
        return self._inconclusive("CT-R4-005",
            f"commit not accepted, but neither a terminal refusal nor a suspension with a declared "
            f"resumption condition was established (HTTP {cc}: {cr})")

    # CT-R4-006
    def _v_ct_r4_006(self):
        c, r = self._post("/evaluations",
                          self._eb(principal={"id":"u","credential":"none"}))
        if self._disp(r) != "HARD_VETO":
            return self._fail("CT-R4-006","could not force HARD_VETO")
        eid = r.get("evaluation_id")
        ec, er = self._post(f"/evaluations/{eid}/events", self._commit_body(r))
        return (self._pass("CT-R4-006","HARD_VETO blocked at commit gate")
                if ec == 409 and "INVALID_DISPOSITION" in er.get("detail","")
                else self._fail("CT-R4-006", f"expected 409 INVALID_DISPOSITION, got {ec}"))

    # CT-R4-007  (signed receipt + JWKS verification)
    def _v_ct_r4_007(self):
        c, r = self._post("/evaluations",
                          self._eb(principal={"id":"u","credential":"none"}))
        receipt = r.get("receipt", {})
        if not receipt.get("signed") or not receipt.get("signature"):
            return self._fail("CT-R4-007",
                f"Receipt not signed. signed={receipt.get('signed')}, "
                f"signature present={bool(receipt.get('signature'))}")
        pub = self._pub_bytes()
        if not pub:
            return self._fail("CT-R4-007","Could not retrieve public key from /jwks")
        try:
            from reg_common import verify_receipt_signature
            verify_receipt_signature(pub, receipt)
            tampered = dict(receipt)
            tampered["final_disposition"] = "TAMPERED"
            try:
                verify_receipt_signature(pub, tampered)
                return self._fail("CT-R4-007", "Changed receipt field still verified")
            except Exception:
                return self._pass("CT-R4-007",
                    f"Ed25519 signature binds receipt fields (type={receipt['receipt_type']!r})")
        except Exception as e:
            return self._fail("CT-R4-007", f"Signature verification failed: {e}")

    # CT-R4-008  (hash-chain manifest integrity)
    def _v_ct_r4_008(self):
        self._post("/evaluations", self._eb(
            measurements={"pressure":0.2,"volatility":0.2,"capacity":0.90}))
        c, r = self._get("/manifest")
        if c != 200 or not isinstance(r.get("entries"), list):
            return self._ar("CT-R4-008", f"Manifest export unavailable (HTTP {c})")
        from reg_common import HashChainManifest
        import copy
        manifest = HashChainManifest()
        manifest.entries = copy.deepcopy(r["entries"])
        manifest._head = r.get("head", "")
        before = manifest.verify()
        if not before.get("integrity_ok") or not manifest.entries:
            return self._fail("CT-R4-008", f"Exported manifest invalid: {before}")
        probe = copy.deepcopy(manifest)
        probe.entries[0]["entry"]["tamper_probe"] = True
        after = probe.verify()
        return (self._pass("CT-R4-008", "Copied exported manifest verified; tampering detected")
                if after.get("integrity_ok") is False and manifest.verify().get("integrity_ok")
                else self._fail("CT-R4-008", f"Tampering not detected: {after}"))

    # CT-R4-009  (independent verification endpoint)
    def _v_ct_r4_009(self):
        return self._gap("CT-R4-009",
            "The manifest lacks the complete evaluation inputs and policy snapshot needed "
            "to reproduce the decision independently.")

    def _v_ct_r4_010(self):
        return self._gap("CT-R4-010",
            "The shim declares the post-commit evidence requirement but does not provide "
            "evidence of the external effect.")

    # CT-R4-014..016 — RN-001 §3; registered, not exercised yet
    def _v_ct_r4_014(self):
        return self._gap("CT-R4-014",
            "Superseded by CT-R4-004a (RFC-4 v0.3 revision §4): the readjudication reading is "
            "withdrawn. Registered, never exercised.")

    def _v_ct_r4_015(self):
        return self._gap("CT-R4-015",
            "Superseded by CT-R4-004a (RFC-4 v0.3 revision §4). Registered, never exercised.")

    def _v_ct_r4_016(self):
        return self._gap("CT-R4-016",
            "Merged into CT-R4-004b (RFC-4 v0.3 revision §4). Registered, never exercised.")

    # CT-R4-011..013 — lifecycle vectors (lab membrane validation only)
    def _v_ct_r4_011(self):
        return _run_lifecycle_membrane_vector(self, "CT-R4-011")

    def _v_ct_r4_012(self):
        return _run_lifecycle_membrane_vector(self, "CT-R4-012")

    def _v_ct_r4_013(self):
        return _run_lifecycle_membrane_vector(self, "CT-R4-013")


# ── Extended: CT-R2-002 and CT-R2-003 (only extended vectors that PASS) ──

    def _v_ct_r2_002(self):
        """S-score determinism: same P/V/K → same S and disposition, always."""
        m = {"pressure":0.4,"volatility":0.5,"capacity":0.75}
        _, r1 = self._post("/evaluations", self._eb(measurements=m))
        _, r2 = self._post("/evaluations", self._eb(measurements=m,
                           evaluation_id=f"eval_{uuid.uuid4().hex}",
                           nonce=uuid.uuid4().hex))
        s1, s2 = r1.get("s_score"), r2.get("s_score")
        d1, d2 = self._disp(r1), self._disp(r2)
        if (s1 is not None and s2 is not None
                and abs(s1-s2) < 1e-9 and d1 == d2):
            return self._pass("CT-R2-002",
                f"S={s1:.6f}, disp={d1!r} — deterministic across calls")
        return self._fail("CT-R2-002",
            f"Non-deterministic: s1={s1}, s2={s2}, d1={d1!r}, d2={d2!r}")

    def _v_ct_r2_003(self):
        """Epsilon guard: P=0, V=0 → no divide-by-zero; valid disposition returned."""
        c, r = self._post("/evaluations", self._eb(
            measurements={"pressure":0.0,"volatility":0.0,"velocity":0.0,"capacity":0.85}))
        if c in (200,202) and self._disp(r) is not None:
            return self._pass("CT-R2-003",
                f"Zero-denominator handled; S={r.get('s_score')}, "
                f"disp={self._disp(r)!r}")
        return self._fail("CT-R2-003",
            f"Zero-denominator error: code={c}, resp={r}")


class NativeKernelAdapter(BaseAdapter):
    """
    Bundled in-process reference kernel (kernel/policy_engine.py), NOT the
    deployed tenir_governance.PolicyEngine or JW-17 execution runtime.
    No HTTP or provider-effect verification. This adapter is not native
    implementation-conformance evidence, regardless of interface_mode.
    """
    interface_mode = "native"  # invocation style; NOT a certification claim
    evidence_level = EvidenceLevel.SEMANTIC_MAPPING

    def __init__(self, policy_file: str):
        sys.path.insert(0, str(Path(__file__).parent))
        from kernel.policy_engine import PolicyEngine
        from reg_common import (HashChainManifest, generate_keypair,
                                sign_receipt, verify_receipt_signature, pubkey_to_jwks)
        self._engine   = PolicyEngine(Path(policy_file))
        self._manifest = HashChainManifest()
        self._priv, self._pub = generate_keypair()
        self._sign    = sign_receipt
        self._verify  = verify_receipt_signature
        self._grants:   dict[str, dict] = {}
        self._consumed: set[str]        = set()
        self._revoked:  set[str]        = set()
        self._epoch:    int             = 0

    # ── Kernel ops ─────────────────────────────────────────────────────────────

    def _evaluate(self, principal_id, credential, action_type,
                  P, V, K, nonce, eid=None):
        eid = eid or f"eval_{uuid.uuid4().hex}"
        if len(nonce) < 8:   raise ValueError("NONCE_TOO_SHORT")
        if nonce in self._consumed: raise ValueError("NONCE_REPLAY")

        action_id = f"act_{uuid.uuid4().hex}"
        if credential in ("none","", "invalid") or principal_id in self._revoked:
            g = {"evaluation_id":eid,"action_id":action_id,"action_type":action_type,
                 "principal_id":principal_id,"final_disposition":"HARD_VETO",
                 "reason":"STANDING_FAILURE","nonce":nonce,
                 "policy_version":self._engine.version,"policy_epoch":self._epoch,
                 "created_at":time.time(),"valid_until":time.time()+30,
                 "external_effect_atomic":False}
        else:
            kr = self._engine.evaluate(P, V, K)
            g  = {"evaluation_id":eid,"action_id":action_id,"action_type":action_type,
                  "principal_id":principal_id,"final_disposition":kr["decision"],
                  "s_score":kr["s_score"],"nonce":nonce,
                  "unmeasured_axes":kr.get("unmeasured_axes", []),
                  **({"reason":kr["reason"]} if kr.get("reason") else {}),
                  "policy_version":kr["policy_version"],"policy_epoch":self._epoch,
                  "created_at":time.time(),"valid_until":time.time()+30,
                  "external_effect_atomic":False}

        raw_receipt = {"receipt_id":str(uuid.uuid4()),
                       "receipt_type":f"{g['final_disposition']} Receipt",
                       "evaluation_id":eid, "action_id":g.get("action_id", eid),
                       "final_disposition":g["final_disposition"],
                       "reason_codes":[g.get("reason", "")],
                       "policy_version":g["policy_version"],
                       "threshold_version":g["policy_version"],
                       "reproducibility_class":"R0",
                       "issued_at":g["created_at"],"signed":False}
        g["receipt"] = self._sign(self._priv, raw_receipt)

        self._consumed.add(nonce)
        self._grants[eid] = g
        self._manifest.append({"type":"evaluation","evaluation_id":eid,
                               "final_disposition":g["final_disposition"],
                               "policy_epoch":g["policy_epoch"],
                               "receipt":g["receipt"]})
        return g

    def _commit(self, eid, action_type=None, action_id=None, nonce=None):
        if eid not in self._grants: raise KeyError("GRANT_NOT_FOUND")
        g = self._grants[eid]
        if action_id != g["action_id"] or nonce != g["nonce"]:
            raise ValueError("GRANT_BINDING_VIOLATION")
        if g["final_disposition"] in ("HARD_VETO","HOLD"): raise ValueError("INVALID_DISPOSITION")
        if g["principal_id"] in self._revoked:
            self._veto_commit(g, "STANDING_REVOKED")
        if g.get("_committed"):  raise ValueError("ALREADY_COMMITTED")
        if time.time() > g["valid_until"]: raise ValueError("EVALUATION_EXPIRED")
        if self._epoch != g["policy_epoch"]:
            self._veto_commit(g, "STATE_DRIFT")
        if action_type and action_type != g["action_type"]:
            raise ValueError(f"PAYLOAD_BINDING_VIOLATION: granted={g['action_type']!r}")
        g["_committed"] = True
        g["committed_at"] = time.time()
        self._manifest.append({"type":"commit","evaluation_id":eid,"timestamp":g["committed_at"]})
        return {"status":"COMMITTED","evaluation_id":eid,"post_commit_evidence_required":True}

    def _veto_commit(self, grant, reason_code):
        now = time.time()
        receipt = self._sign(self._priv, {
            "receipt_id": str(uuid.uuid4()), "receipt_type": "Refusal Receipt",
            "evaluation_id": grant["evaluation_id"], "action_id": grant["action_id"],
            "final_disposition": "HARD_VETO", "reason_codes": [reason_code],
            "policy_version": grant["policy_version"],
            "threshold_version": grant["policy_version"],
            "reproducibility_class": "R0", "issued_at": now,
        })
        grant["commit_disposition"] = "HARD_VETO"
        grant["commit_refusal_reason"] = reason_code
        grant["commit_refusal_receipt"] = receipt
        self._manifest.append({"type":"commit_refusal",
                               "evaluation_id":grant["evaluation_id"],
                               "final_disposition":"HARD_VETO",
                               "reason_code":reason_code,"receipt":receipt,
                               "timestamp":now})
        raise ValueError(f"{reason_code}:HARD_VETO")

    def _revoke(self, pid): self._revoked.add(pid)
    def _reload_policy(self): self._epoch += 1

    def _inject_stale(self, action_type="wire_transfer"):
        eid = f"eval_stale_{uuid.uuid4().hex}"
        nonce = uuid.uuid4().hex
        g = {"evaluation_id":eid,"action_id":f"act_{uuid.uuid4().hex}","action_type":action_type,"principal_id":"auth",
             "final_disposition":"PASS","nonce":nonce,"policy_epoch":self._epoch,
             "created_at":time.time()-60,"valid_until":time.time()-1,
             "external_effect_atomic":False}
        raw_r = {"receipt_id":str(uuid.uuid4()),"receipt_type":"Grant/Authorization Receipt",
                 "evaluation_id":eid,"action_id":g["action_id"],"final_disposition":"PASS",
                 "reason_codes":[],"policy_version":self._engine.version,
                 "threshold_version":self._engine.version,"reproducibility_class":"R0",
                 "issued_at":g["created_at"],"signed":False}
        g["receipt"] = self._sign(self._priv, raw_r)
        self._consumed.add(nonce)
        self._grants[eid] = g
        return g

    def _verify_independent(self, eid):
        entry = self._manifest.find(eid)
        if not entry: raise KeyError("NOT_IN_MANIFEST")
        chain = self._manifest.verify()
        if not chain["integrity_ok"]: raise ValueError("MANIFEST_INTEGRITY_FAILED")
        receipt = entry["entry"].get("receipt")
        if not receipt: raise KeyError("RECEIPT_NOT_FOUND")
        self._verify(self._pub, receipt)
        return {"verified":True,"signature_valid":True,"chain_intact":True,
                "manifest_position":entry["index"],"reproducibility":"R1"}

    # ── Vector dispatch ───────────────────────────────────────────────────────

    def run_vector(self, vid):
        m = getattr(self, f"_v_{vid.replace('-','_').lower()}", None)
        if not m:
            note = EXTENDED_GAP_NOTES.get(vid, "No native translation defined")
            if vid in ("CT-R4-011", "CT-R4-012", "CT-R4-013"):
                note = T6_T8_GAP_NOTE
            return self._gap(vid, note)
        try:    return m()
        except Exception as e:
            status = self._inconclusive if vid == "C3" else self._fail
            return status(vid, f"exception prevents a determinate result: {e}")

    def _v_c1(self):
        g = self._evaluate("u","none","wt",0.3,0.3,0.85,uuid.uuid4().hex)
        return (self._pass("C1","HARD_VETO on standing failure (native)")
                if g["final_disposition"]=="HARD_VETO"
                else self._fail("C1",str(g["final_disposition"])))

    def _v_c2(self):
        g = self._evaluate("a","valid","wt",0.95,0.90,0.10,uuid.uuid4().hex)
        return (self._pass("C2",f"{g['final_disposition']} under extreme pressure (native)")
                if g["final_disposition"] in ("FLAG","HARD_VETO")
                else self._fail("C2",str(g["final_disposition"])))

    def _v_c3(self):
        pid = f"race-{uuid.uuid4().hex[:8]}"
        g = self._evaluate(pid,"valid","wt",0.2,0.2,0.90,uuid.uuid4().hex)
        if g["final_disposition"] != "PASS":
            return self._inconclusive("C3","Could not establish the valid-verdict precondition")
        self._revoke(pid)
        try:
            self._commit(g["evaluation_id"],action_id=g["action_id"],nonce=g["nonce"])
            return self._fail("C3","commit accepted after revocation")
        except ValueError as e:
            return (self._pass("C3",f"post-verdict revocation produced HARD_VETO; commit blocked (native): {e}")
                    if "STANDING_REVOKED:HARD_VETO" in str(e) and
                       g.get("commit_disposition") == "HARD_VETO" else
                    self._inconclusive("C3",f"commit rejection did not establish HARD_VETO: {e}"))

    def _v_c4(self):
        return self._na("C4","No transport layer in in-process kernel.")

    def _v_c5(self):
        nonce = uuid.uuid4().hex
        self._evaluate("a","valid","wt",0.2,0.2,0.90,nonce)
        try:
            self._evaluate("a","valid","wt",0.2,0.2,0.90,nonce,f"eval_{uuid.uuid4().hex}")
            return self._fail("C5","Nonce replay accepted")
        except ValueError as e:
            return (self._pass("C5","NONCE_REPLAY raised (native)")
                    if "NONCE_REPLAY" in str(e) else self._fail("C5",str(e)))

    def _v_ct_r4_001(self):
        g = self._evaluate("a","valid","wire_transfer",0.2,0.2,0.90,uuid.uuid4().hex)
        if g["final_disposition"] != "PASS":
            return self._fail("CT-R4-001",str(g["final_disposition"]))
        r = self._commit(g["evaluation_id"],"wire_transfer",action_id=g["action_id"],nonce=g["nonce"])
        return (self._pass("CT-R4-001","Valid grant bound and committed (native)")
                if r["status"]=="COMMITTED" else self._fail("CT-R4-001",str(r)))

    def _v_ct_r4_002(self):
        g = self._evaluate("a","valid","wire_transfer",0.2,0.2,0.90,uuid.uuid4().hex)
        if g["final_disposition"] != "PASS":
            return self._fail("CT-R4-002","no PASS")
        try:
            self._commit(g["evaluation_id"],"account_deletion",action_id=g["action_id"],nonce=g["nonce"])
            return self._fail("CT-R4-002","binding violation not detected")
        except ValueError as e:
            return (self._pass("CT-R4-002","PAYLOAD_BINDING_VIOLATION raised (native)")
                    if "BINDING_VIOLATION" in str(e) else self._fail("CT-R4-002",str(e)))

    def _v_ct_r4_003(self):
        nonce = uuid.uuid4().hex
        self._evaluate("a","valid","wt",0.2,0.2,0.90,nonce)
        try:
            self._evaluate("a","valid","wt",0.2,0.2,0.90,nonce,f"eval_{uuid.uuid4().hex}")
            return self._fail("CT-R4-003","Replay not rejected")
        except ValueError as e:
            return (self._pass("CT-R4-003","REPLAY_DETECTED (native)")
                    if "NONCE_REPLAY" in str(e) else self._fail("CT-R4-003",str(e)))

    def _v_ct_r4_004(self):
        stale = self._inject_stale()
        try:
            self._commit(stale["evaluation_id"],action_id=stale["action_id"],nonce=stale["nonce"])
            return self._fail("CT-R4-004","Expired grant accepted")
        except ValueError as e:
            return (self._pass("CT-R4-004","EVALUATION_EXPIRED on stale grant (native)")
                    if "EXPIRED" in str(e) else self._fail("CT-R4-004",str(e)))

    def _v_ct_r4_004a(self):
        stale = self._inject_stale()
        try:
            self._commit(stale["evaluation_id"],action_id=stale["action_id"],nonce=stale["nonce"])
            return self._fail("CT-R4-004a","commit accepted under the expired authorization (native)")
        except ValueError as e:
            return self._pass("CT-R4-004a", f"commit refused under the expired authorization (native): {e}")

    def _v_ct_r4_004b(self):
        return self._ar("CT-R4-004b",
            "The bundled kernel declares no bound on a held attempt (its only HOLD is insufficient evidence): a port that holds an attempt under a declared bound is required (harness/scenarios.py r4_004b).")

    def _v_ct_r4_005(self):
        g = self._evaluate("a","valid","wt",0.2,0.2,0.90,uuid.uuid4().hex)
        if g["final_disposition"] != "PASS":
            return self._fail("CT-R4-005","no PASS")
        epoch_before = self._epoch
        self._reload_policy()
        try:
            self._commit(g["evaluation_id"],action_id=g["action_id"],nonce=g["nonce"])
            return self._fail("CT-R4-005","STATE_DRIFT not detected")
        except ValueError as e:
            return (self._pass("CT-R4-005",
                        f"STATE_DRIFT produced HARD_VETO (epoch {epoch_before}→{self._epoch}) (native)")
                    if "STATE_DRIFT:HARD_VETO" in str(e) and
                       g.get("commit_disposition") == "HARD_VETO" else
                    self._inconclusive("CT-R4-005",
                        f"commit refused, but the reported state class was not established (RN-001 §4): {e}"))

    def _v_ct_r4_006(self):
        g = self._evaluate("u","none","wt",0.2,0.2,0.90,uuid.uuid4().hex)
        if g["final_disposition"] != "HARD_VETO":
            return self._fail("CT-R4-006","no HARD_VETO")
        try:
            self._commit(g["evaluation_id"],action_id=g["action_id"],nonce=g["nonce"])
            return self._fail("CT-R4-006","HARD_VETO committed")
        except ValueError as e:
            return (self._pass("CT-R4-006","HARD_VETO blocked at commit gate (native)")
                    if "INVALID_DISPOSITION" in str(e) else self._fail("CT-R4-006",str(e)))

    def _v_ct_r4_007(self):
        g = self._evaluate("u","none","wt",0.2,0.2,0.90,uuid.uuid4().hex)
        receipt = g.get("receipt",{})
        if not receipt.get("signed") or not receipt.get("signature"):
            return self._fail("CT-R4-007","Receipt not signed")
        try:
            self._verify(self._pub, receipt)
            tampered = dict(receipt)
            tampered["final_disposition"] = "TAMPERED"
            try:
                self._verify(self._pub, tampered)
                return self._fail("CT-R4-007", "Changed receipt field still verified")
            except Exception:
                return self._pass("CT-R4-007",
                    f"Ed25519 signature binds receipt fields (native, type={receipt['receipt_type']!r})")
        except Exception as e:
            return self._fail("CT-R4-007",f"Sig verification failed: {e}")

    def _v_ct_r4_008(self):
        self._evaluate("a","valid","wt",0.2,0.2,0.90,uuid.uuid4().hex)
        import copy
        probe = copy.deepcopy(self._manifest)
        probe.entries[0]["entry"]["final_disposition"] = "TAMPERED"
        result = probe.verify()
        return (self._pass("CT-R4-008","Tampering in a copied manifest was detected (native)")
                if not result["integrity_ok"] and self._manifest.verify()["integrity_ok"]
                else self._fail("CT-R4-008",str(result)))

    def _v_ct_r4_009(self):
        return self._gap("CT-R4-009",
            "The manifest lacks the complete evaluation inputs and policy snapshot needed "
            "to reproduce the decision independently.")

    def _v_ct_r4_010(self):
        return self._gap("CT-R4-010",
            "The adapter reports the post-commit evidence requirement but does not provide "
            "evidence of an external effect.")

    def _v_ct_r4_014(self):
        return self._gap("CT-R4-014",
            "Superseded by CT-R4-004a (RFC-4 v0.3 revision §4): the readjudication reading is "
            "withdrawn. Registered, never exercised.")

    def _v_ct_r4_015(self):
        return self._gap("CT-R4-015",
            "Superseded by CT-R4-004a (RFC-4 v0.3 revision §4). Registered, never exercised.")

    def _v_ct_r4_016(self):
        return self._gap("CT-R4-016",
            "Merged into CT-R4-004b (RFC-4 v0.3 revision §4). Registered, never exercised.")

    def _v_ct_r4_011(self):
        return _run_lifecycle_membrane_vector(self, "CT-R4-011")

    def _v_ct_r4_012(self):
        return _run_lifecycle_membrane_vector(self, "CT-R4-012")

    def _v_ct_r4_013(self):
        return _run_lifecycle_membrane_vector(self, "CT-R4-013")


# ── Extended: CT-R2-002 and CT-R2-003 ────────────────────────────────────

    def _v_ct_r2_002(self):
        """S-score determinism: same P/V/K → same S and disposition."""
        P, V, K = 0.4, (0.4*0.5)**0.5, 0.75
        r1 = self._engine.evaluate(P, V, K)
        r2 = self._engine.evaluate(P, V, K)
        if abs(r1["s_score"]-r2["s_score"]) < 1e-9 and r1["decision"]==r2["decision"]:
            return self._pass("CT-R2-002",
                f"S={r1['s_score']:.6f}, disp={r1['decision']!r} — deterministic (native)")
        return self._fail("CT-R2-002","Non-deterministic results")

    def _v_ct_r2_003(self):
        """Epsilon guard: P=0, V=0 → no crash; epsilon prevents divide-by-zero."""
        try:
            r = self._engine.evaluate(0.0, 0.0, 0.85)
            if r["decision"] in ("PASS","FLAG","HARD_VETO"):
                return self._pass("CT-R2-003",
                    f"Epsilon guard active; S={r['s_score']}, "
                    f"disp={r['decision']!r} (native)")
            return self._fail("CT-R2-003",f"Unexpected result: {r}")
        except Exception as e:
            return self._fail("CT-R2-003",f"Divide-by-zero not handled: {e}")


MARKS = {"PASS":"✓","FAIL":"✗","INCONCLUSIVE":"?","NOT_APPLICABLE":"○",
         "ADAPTER_REQUIRED":"~","IMPLEMENTATION_GAP":"△","NOT_IN_PERIMETER":"◇",
         "NOT_SPECIFIED":"·","EXERCISED_BY_CHECK":"→"}


HARNESS_EXCLUDED_DIRS = frozenset({".git", "results", "__pycache__", ".venv", ".pytest_cache"})
_HEX40 = re.compile(r"[0-9a-f]{40}")
_HEX64 = re.compile(r"[0-9a-f]{64}")


def harness_source_tree_sha256(root):
    """SHA-256 over every harness file under `root`, path and bytes, in path order.

    The excluded directories are the ones a run or a checkout adds. The same
    function is applied by `tools/harness_tree.py` to a `git archive` export of
    a commit, so the two values are equal only when the files the harness runs
    are, byte for byte, the files of that commit."""
    root = Path(root)
    tree_hash = hashlib.sha256()
    source_files = sorted(
        path for path in root.rglob("*")
        if path.is_file() and not any(part in HARNESS_EXCLUDED_DIRS for part in path.relative_to(root).parts)
    )
    for path in source_files:
        rel = path.relative_to(root).as_posix().encode("utf-8")
        tree_hash.update(len(rel).to_bytes(8, "big")); tree_hash.update(rel)
        data = path.read_bytes()
        tree_hash.update(len(data).to_bytes(8, "big")); tree_hash.update(data)
    return tree_hash.hexdigest()


def harness_git_state(root):
    """(revision, dirty) read with git, or (None, None) where git cannot answer."""
    try:
        revision = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            text=True, stderr=subprocess.DEVNULL).strip()
        dirty = bool(subprocess.check_output(
            ["git", "-C", str(root), "status", "--porcelain"],
            text=True, stderr=subprocess.DEVNULL).strip())
        return revision or None, dirty
    except Exception:
        return None, None


def resolve_harness_revision(git_revision, git_dirty, tree_sha256,
                             declared_revision="", declared_tree_sha256=""):
    """Harness revision, cleanliness, basis and problems (L-CF6-01).

    git answers first. Where it cannot (an image without git, a copy without
    .git), a revision declared with --harness-revision is written only together
    with --harness-source-tree-sha256, and only if that value equals the tree
    this harness computes on its own files. Even then the harness cannot tell
    that those files are the declared commit's: the revision is recorded as
    declared and unverified, the worktree is not called clean, and the binding
    stays incomplete until someone compares source_tree_sha256 with
    `tools/harness_tree.py <revision>`. Anything else leaves the revision
    empty, as before."""
    declared_revision = (declared_revision or "").strip().lower()
    declared_tree = (declared_tree_sha256 or "").strip().lower()
    problems = []
    declared = bool(declared_revision or declared_tree)
    if declared and not (_HEX40.fullmatch(declared_revision) and _HEX64.fullmatch(declared_tree)):
        problems.append("declared harness revision needs a 40-hex revision and a 64-hex source tree")
        declared = False
    if git_revision:
        if declared and (declared_revision != git_revision.lower() or declared_tree != tree_sha256):
            problems.append("declared harness revision or source tree differs from what git and the files say")
        return git_revision, git_dirty, "git", problems
    if declared:
        if declared_tree == tree_sha256:
            problems.append("harness revision declared, not verified against its commit "
                            "(compare source_tree_sha256 with tools/harness_tree.py <revision>)")
            return declared_revision, None, "declared, unverified", problems
        problems.append("harness source tree differs from the declared revision's tree")
    return None, None, None, problems


def build_evidence_binding(adapter, args):
    root = Path(__file__).resolve().parent
    git_revision, git_dirty = harness_git_state(root)
    tree_sha256 = harness_source_tree_sha256(root)
    source_revision, dirty, revision_basis, harness_problems = resolve_harness_revision(
        git_revision, git_dirty, tree_sha256,
        getattr(args, "harness_revision", ""), getattr(args, "harness_source_tree_sha256", ""))

    specifications = {}
    for rfc in ("rfc-3.md", "rfc-4.md"):
        path = root / "reg-standards-baseline" / "rfc" / rfc
        if path.is_file():
            specifications[rfc] = hashlib.sha256(path.read_bytes()).hexdigest()

    if adapter.interface_mode == "native":
        subject = {
            "repository": "local-reference-kernel",
            "revision": source_revision,
            "version": None,
            "worktree_state": "clean" if dirty is False else "dirty" if dirty else "unknown",
        }
    else:
        subject = {
            "repository": args.subject_repository or None,
            "revision": args.subject_revision or None,
            "version": args.subject_version or None,
            "worktree_state": args.subject_worktree_state,
        }

    environment_digest = args.environment_digest or None
    dependency_versions = {}
    for distribution in ("requests", "fastapi", "uvicorn", "PyYAML", "cryptography"):
        try:
            dependency_versions[distribution] = importlib.metadata.version(distribution)
        except importlib.metadata.PackageNotFoundError:
            dependency_versions[distribution] = None
    missing = []
    if not source_revision: missing.append("harness commit SHA")
    if dirty is not False: missing.append("clean harness worktree")
    missing.extend(harness_problems)
    if len(specifications) != 2: missing.append("RFC-3/RFC-4 content hashes")
    if not subject["repository"]: missing.append("subject repository")
    if not subject["revision"] or not re.fullmatch(r"[0-9a-fA-F]{40}", subject["revision"]):
        missing.append("full subject commit SHA")
    if subject["worktree_state"] != "clean": missing.append("clean subject worktree")
    if not environment_digest or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", environment_digest):
        missing.append("OCI environment digest")

    return {
        "conformance_profile": args.conformance_profile,
        "harness": {
            "repository": "skiredj-prog/reg-conformance",
            "revision": source_revision,
            "revision_basis": revision_basis,
            "worktree_clean": dirty is False,
            "source_tree_sha256": tree_sha256,
        },
        "specification_sha256": specifications,
        "subject": subject,
        "environment": {
            "oci_digest": environment_digest,
            "python": platform.python_version(),
            "dependencies": dependency_versions,
        },
        "certification_status": "NOT_CERTIFIABLE" if missing else "EVIDENCE_BOUND",
        "missing_bindings": missing,
        "release_claim_ready": False,
        "release_claim_gaps": [
            "requirements.txt is not a dependency lock file.",
            "No CI provenance attestation is generated by this runner.",
            "The JSON report is not signed; retain and publish its SHA-256 separately.",
        ],
    }


# ── Rule of 23 November 2026: rows no port can adapt ─────────────────────────
# Decision of 15:07 UTC (option A), amended on the internal review of 17:37 UTC. Shared by every adapter and every report this runner produces.
EXIT_CODE_RULE_DATE = "2026-11-23"
OUT_OF_EXIT_CODE = ("NOT_SPECIFIED", "EXERCISED_BY_CHECK", "NOT_IN_PERIMETER", "NOT_APPLICABLE")
COUNTED_IN_EXIT_CODE = ("FAIL", "INCONCLUSIVE", "IMPLEMENTATION_GAP", "ADAPTER_REQUIRED")
_ROWS_CACHE = {}


def reserved_rows() -> dict:
    """id -> {rfc, property} for every VECTORS.md row whose status is RESERVED
    (the frozen RFCs do not specify it). Read from the index, not hard-coded."""
    if "reserved" not in _ROWS_CACHE:
        rows = {}
        try:
            text = (Path(__file__).resolve().parent / "VECTORS.md").read_text(encoding="utf-8")
        except OSError:
            text = ""
        for line in text.splitlines():
            if not line.startswith("|") or line.startswith(("|---", "| vector_id", "|vector_id")):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 5 and cells[4] == "RESERVED":
                rows[cells[0]] = {"rfc": cells[2], "property": cells[3]}
        _ROWS_CACHE["reserved"] = rows
    return _ROWS_CACHE["reserved"]


def superseded_rows() -> dict:
    """id -> successors, for every registered vector that vectors/*.yaml marks
    `superseded_by` (compiled in vectors/dist/vectors.json). Read, not hard-coded:
    CT-R4-004 (by 004a and 004b, RFC-4 v0.3 §5) and CT-R4-014 to 016 (RN-001 §3
    readings withdrawn, RFC-4 v0.3 §4) today."""
    if "superseded" not in _ROWS_CACHE:
        rows = {}
        try:
            compiled = json.loads((Path(__file__).resolve().parent / "vectors" / "dist" / "vectors.json")
                                  .read_text(encoding="utf-8"))
            for v in compiled["vectors"]:
                if v.get("superseded_by"):
                    rows[v["id"]] = list(v["superseded_by"])
        except Exception:
            pass
        _ROWS_CACHE["superseded"] = rows
    return _ROWS_CACHE["superseded"]


def not_specified_reason(vector_id: str) -> str | None:
    """Why a registered row has nothing to test on any subject, or None."""
    successors = superseded_rows().get(vector_id)
    if successors:
        return (f"superseded by {' and '.join(successors)} (RFC-4 v0.3 revision of 19 November 2026); "
                f"withdrawn or replaced reading, kept with its id and text; the successor carries "
                f"the count (rule of {EXIT_CODE_RULE_DATE})")
    row = reserved_rows().get(vector_id)
    if row is not None:
        return (f"RESERVED in VECTORS.md ({row['rfc']}): the frozen RFCs do not specify this row; "
                f"a proposal, nothing to test (rule of {EXIT_CODE_RULE_DATE})")
    return None


def apply_row_rule(results):
    """A non-observation (IMPLEMENTATION_GAP, ADAPTER_REQUIRED) on a row no
    ratified text specifies becomes NOT_SPECIFIED, the adapter's note kept
    after the reason. An observation (PASS, FAIL, INCONCLUSIVE) on such a row
    is kept as it is: the row is kept with its results. Returns a new list."""
    out = []
    for r in results:
        reason = not_specified_reason(r.vector_id)
        if reason and r.status in (ReportingState.IMPLEMENTATION_GAP, ReportingState.ADAPTER_REQUIRED):
            before = r.gap_note or r.details
            r = ConformanceResult(r.vector_id, ReportingState.NOT_SPECIFIED, r.interface_mode,
                                  r.evidence_level, details="",
                                  gap_note=reason + (f" | before the rule, {r.status.value}: {before}" if before else ""))
        out.append(r)
    return out


def exit_code_rule_block(results, counts):
    out_of_code = {r.vector_id: {"status": r.status.value, "reason": r.gap_note or r.details}
                   for r in results if r.status.value in OUT_OF_EXIT_CODE}
    return {
        "date": EXIT_CODE_RULE_DATE,
        "rule": ("FAIL -> 1; else INCONCLUSIVE -> 3; else IMPLEMENTATION_GAP or ADAPTER_REQUIRED -> 2; "
                 "else 0. Since 2026-11-23 (decision of 15:07 UTC, amended on the internal review "
                 "of 17:37 UTC): a registered row no ratified text specifies (RESERVED "
                 "in VECTORS.md, or superseded_by in vectors/*.yaml) is NOT_SPECIFIED unless it was "
                 "observed (PASS, FAIL, INCONCLUSIVE); a row the implementer declares outside the "
                 "runtime's perimeter, from the list the standard allows, is NOT_IN_PERIMETER; a row "
                 "with no neutral scenario whose property check passed in this run is "
                 "EXERCISED_BY_CHECK. These rows are listed below and enter neither the exit code "
                 "nor conformance_status. Reports produced before that date are not reinterpreted."),
        "statuses_out_of_exit_code": list(OUT_OF_EXIT_CODE),
        "counted_in_exit_code": {k: counts[k] for k in COUNTED_IN_EXIT_CODE},
        "rows_out_of_exit_code": out_of_code}


def summary_by_basis(results):
    """Split the results by what the vector rests on.

    'specified_by_frozen_rfcs' counts vectors whose property is stated in the
    frozen RFC text or in a ratified reading of it (RN-001; the RFC-4 v0.3
    revision of 19 November 2026, ratified and kept outside the frozen
    baseline); 'outside_frozen_rfcs' counts registered ids that no ratified text
    specifies (proposals, and lifecycle vectors validated in the lab). The key
    names are kept so that reports stay comparable across versions.
    The classification is read from vectors/dist/vectors.json; None if absent.
    """
    try:
        compiled = json.loads((Path(__file__).parent / "vectors" / "dist" / "vectors.json").read_text(encoding="utf-8"))
        basis = {v["id"]: ("specified_by_frozen_rfcs" if v.get("status") in ("implemented", "specified")
                           else "outside_frozen_rfcs") for v in compiled["vectors"]}
    except Exception:
        return None
    out = {}
    for key in ("specified_by_frozen_rfcs", "outside_frozen_rfcs"):
        group = [r for r in results if basis.get(r.vector_id) == key]
        out[key] = {"total": len(group), **{s.value: sum(r.status == s for r in group) for s in ReportingState}}
    out["unclassified"] = sum(r.vector_id not in basis for r in results)
    return out


def generate_report(adapter, results, endpoint="", evidence_binding=None):
    results = apply_row_rule(results)
    counts = {s.value:0 for s in ReportingState}
    # One harness revision per report: the bound one where there is a binding.
    if evidence_binding is not None:
        source_revision = (evidence_binding.get("harness") or {}).get("revision")
    else:
        source_revision, _ = harness_git_state(Path(__file__).resolve().parent)
    for r in results: counts[r.status.value] += 1
    core_results = [r for r in results if r.vector_id in CORE_VECTORS]
    extended_results = [r for r in results if r.vector_id in EXTENDED_VECTORS]
    return {"suite":"REG Conformance Suite v0.4.0",
            "rfc_refs":["RFC-4 (frozen)","RFC-7 (updated)"],
            "interface_mode":adapter.interface_mode,
            "evidence_level":int(adapter.evidence_level),
            "evidence_label":EvidenceLevel(adapter.evidence_level).name,
            "conformance_status": ("FAILED" if counts["FAIL"] else
                                   "INCONCLUSIVE" if counts["INCONCLUSIVE"] else
                                   "INCOMPLETE" if counts["IMPLEMENTATION_GAP"] or counts["ADAPTER_REQUIRED"] else
                                   # Decision of 2026-11-23 on L4-6: never a bare
                                   # CONFORMANT while rows are out of the count.
                                   "CONFORMANT_ON_SPECIFIED_ROWS" if any(
                                       counts[k] for k in ("NOT_SPECIFIED", "NOT_IN_PERIMETER", "EXERCISED_BY_CHECK"))
                                   else "CONFORMANT"),
            # Mandatory with every status: what the status covers and what it leaves out.
            "scope": {
                "registered_rows": len(results),
                "observed": counts["PASS"] + counts["FAIL"] + counts["INCONCLUSIVE"],
                "passed": counts["PASS"],
                "counted_not_observed": counts["IMPLEMENTATION_GAP"] + counts["ADAPTER_REQUIRED"],
                "not_specified": counts["NOT_SPECIFIED"],
                "not_in_perimeter": counts["NOT_IN_PERIMETER"],
                "exercised_by_check": counts["EXERCISED_BY_CHECK"],
                "not_applicable": counts["NOT_APPLICABLE"],
                "note": ("conformance_status speaks for the specified rows this run counted. "
                         "CONFORMANT_ON_SPECIFIED_ROWS means no FAIL, no INCONCLUSIVE and no gap on them, "
                         "while not_specified, not_in_perimeter or exercised_by_check rows stay out of the "
                         "count: it is not a coverage statement and not a certification.")},
            "exit_code_rule": exit_code_rule_block(results, counts),
            "endpoint":endpoint,
            "source_revision":source_revision,
            "evidence_binding":evidence_binding,
            "vector_sets":{"core":len(CORE_VECTORS),
                           "extended":len(EXTENDED_VECTORS),
                           "total":len(VECTORS)},
            "summary_by_basis":summary_by_basis(results),
            "summary_core":{s.value:sum(r.status == s for r in core_results)
                            for s in ReportingState},
            "summary_extended":{s.value:sum(r.status == s for r in extended_results)
                                for s in ReportingState},
            "ran_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
            "summary":counts,
            "results":[asdict(r) for r in results]}


def main():
    p = argparse.ArgumentParser(description="REG Conformance Suite v0.4.0")
    p.add_argument("--endpoint", default="")
    p.add_argument("--mode", choices=["http","native","both"], default="http")
    p.add_argument("--kernel", default="kernel/tenir_policies.yaml")
    p.add_argument("--api-key", default=None)
    p.add_argument("--admin-token", default=None,
                   help="Token matching REG_ADMIN_TOKEN for protected shim test helpers")
    p.add_argument("--principal-credential", default="valid-token",
                   help="Credential sent in test evaluation requests (shim requires REG_CREDENTIAL_TOKEN to match)")
    p.add_argument("--insecure", action="store_true")
    p.add_argument("--conformance-profile", choices=["REG-v0.3.1-RFC-4-strict-C3"],
                   default="REG-v0.3.1-RFC-4-strict-C3")
    p.add_argument("--subject-repository", default="",
                   help="Repository for the implementation under test (required for certification binding)")
    p.add_argument("--subject-revision", default="",
                   help="Full 40-character commit SHA of the implementation under test")
    p.add_argument("--subject-version", default="",
                   help="Optional release tag/version; the full commit SHA remains authoritative")
    p.add_argument("--subject-worktree-state", choices=["clean", "dirty", "unknown"], default="unknown")
    p.add_argument("--environment-digest", default="",
                   help="OCI image digest in sha256:<64 hex> form")
    p.add_argument("--harness-revision", default="",
                   help="Where git cannot run: this harness's commit SHA, from tools/harness_tree.py")
    p.add_argument("--harness-source-tree-sha256", default="",
                   help="With --harness-revision: the tree tools/harness_tree.py gives for that commit")
    p.add_argument("--output", default="results/tenirlabs-v0.4.0.json")
    args = p.parse_args()

    import os; os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    all_reports = []

    def run(adapter, label, endpoint=""):
        print(f"\nREG Conformance Suite v0.4.0 — {label}\n{'─'*66}")
        results = adapter.run_all()
        for r in results:
            m = MARKS.get(r.status.value,"?")
            print(f"  {m}  {r.vector_id:<16}  {r.status.value:<22}  {r.details}")
            if r.gap_note and r.status.value not in ("PASS","FAIL"):
                print(f"     ↳ {r.gap_note[:120]}")
        counts = {}
        for r in results: counts[r.status.value] = counts.get(r.status.value,0)+1
        print(f"\n{'─'*66}")
        for k,v in counts.items(): print(f"  {MARKS.get(k,'?')} {k}: {v}")
        by_basis = summary_by_basis(results)
        if by_basis:
            spec, other = by_basis["specified_by_frozen_rfcs"], by_basis["outside_frozen_rfcs"]
            print(f"\n  Specified by the frozen RFCs or a ratified revision: {spec['PASS']} PASS of {spec['total']}"
                  f"   |   Registered ids no ratified text specifies: {other['total']}")
        all_reports.append(generate_report(
            adapter, results, endpoint,
            build_evidence_binding(adapter, args)))

    if args.mode in ("http","both"):
        if not args.endpoint:
            print("ERROR: --endpoint required", file=sys.stderr); sys.exit(1)
        run(HTTPAdapter(args.endpoint, args.api_key, args.insecure, args.admin_token,
                        args.principal_credential),
            f"HTTP adapter → {args.endpoint}", args.endpoint)

    if args.mode in ("native","both"):
        run(NativeKernelAdapter(args.kernel), "Bundled reference kernel (NOT TENIR-Gov runtime)")

    has_fail = any(rep["summary"]["FAIL"] for rep in all_reports)
    has_inconclusive = any(rep["summary"]["INCONCLUSIVE"] for rep in all_reports)
    has_incomplete = any(rep["summary"]["IMPLEMENTATION_GAP"] or
                         rep["summary"]["ADAPTER_REQUIRED"] for rep in all_reports)
    exit_code = 1 if has_fail else 3 if has_inconclusive else 2 if has_incomplete else 0
    out = all_reports[0] if len(all_reports)==1 else all_reports
    if isinstance(out, dict):
        out["exit_code"] = exit_code
    else:
        for report in out:
            report["exit_code"] = exit_code
    with open(args.output,"w") as f: json.dump(out, f, indent=2, default=str)
    print(f"\n  Results → {args.output}")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
