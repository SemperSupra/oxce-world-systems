#!/usr/bin/env python3
"""R31 — Regionally Divergent Historical Knowledge & Archive-vs-Ledger Layer.

Separates an immutable ground-truth event ledger from time-indexed
observations, assertions (with stemmatic root_assertion_id lineage),
transmissions (<= c), and regional/institutional archives.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
KNOWLEDGE_DOC = json.loads((HERE / "knowledge.json").read_text(encoding="utf-8"))
EPISTEMIC_STATUSES = set(KNOWLEDGE_DOC["epistemic_statuses"])
ACCESS_POLICIES = set(KNOWLEDGE_DOC["access_policies"])


class CausalOrderError(ValueError):
    """Raised when an observation, transmission, or retrieval violates causal order."""


class AccessDeniedError(PermissionError):
    """Raised when a requester lacks permission to read a restricted archive."""


def canon(obj: Any) -> str:
    def norm(o: Any) -> Any:
        if isinstance(o, bool):
            return o
        if isinstance(o, float) and o.is_integer():
            return int(o)
        if isinstance(o, dict):
            return {k: norm(v) for k, v in o.items()}
        if isinstance(o, list):
            return [norm(v) for v in o]
        return o

    return json.dumps(norm(obj), sort_keys=True, separators=(",", ":"))


def sha256_obj(obj: Any) -> str:
    return hashlib.sha256(canon(obj).encode("utf-8")).hexdigest()


def _event_year(ev: dict[str, Any]) -> float:
    for k in ("at", "year", "arrived"):
        if k in ev and ev[k] is not None:
            return float(ev[k])
    return 0.0


class ImmutableLedger:
    """Read-only canonical wrapper around a ground-truth host ledger."""

    def __init__(self, ledger: dict[str, Any]):
        self._events = tuple(dict(e) for e in ledger.get("events", []))
        self._digest = sha256_obj({"events": list(self._events)})

    @property
    def digest(self) -> str:
        return self._digest

    @property
    def events(self) -> tuple[dict[str, Any], ...]:
        return self._events

    def event_at(self, index: int) -> dict[str, Any]:
        return dict(self._events[index])


@dataclass
class Observation:
    observer_id: str
    event_index: int
    event_time: float
    observation_time: float


@dataclass
class Assertion:
    assertion_id: str
    root_assertion_id: str
    observer_id: str
    event_index: int
    record_time: float
    epistemic_status: str
    claim: dict[str, Any]
    issuer_drift: float = 0.0
    transmission_receipt_time: float | None = None
    drifted: bool = False


@dataclass
class Archive:
    archive_id: str
    owner_polity: str
    access_policy: str
    entries: dict[str, float] = field(default_factory=dict)  # assertion_id -> stored_time
    lost: bool = False
    lost_time: float | None = None
    lost_cause: str | None = None


class KnowledgeStore:
    """Epistemic and archival state layered above an ImmutableLedger."""

    def __init__(self, ledger: ImmutableLedger):
        self.ledger = ledger
        self.observations: list[Observation] = []
        self.assertions: dict[str, Assertion] = {}
        self.archives: dict[str, Archive] = {}
        self.epistemic_events: list[dict[str, Any]] = []

    def observe(
        self,
        observer_id: str,
        event_index: int,
        observation_time: float,
        *,
        in_horizon: bool = True,
    ) -> Observation | None:
        ev = self.ledger.event_at(event_index)
        ev_t = _event_year(ev)
        if observation_time < ev_t:
            raise CausalOrderError(
                f"observation_time {observation_time} < event_time {ev_t} for event {event_index}"
            )
        if not in_horizon:
            return None
        obs = Observation(
            observer_id=observer_id,
            event_index=event_index,
            event_time=ev_t,
            observation_time=observation_time,
        )
        self.observations.append(obs)
        self.epistemic_events.append({
            "type": "OBSERVATION",
            "observer": observer_id,
            "event_index": event_index,
            "at": observation_time,
        })
        return obs

    def record_assertion(
        self,
        assertion_id: str,
        observer_id: str,
        event_index: int,
        record_time: float,
        claim: dict[str, Any],
        *,
        epistemic_status: str = "direct-witness",
        root_assertion_id: str | None = None,
        issuer_drift: float = 0.0,
        observation_time: float | None = None,
    ) -> Assertion:
        if epistemic_status not in EPISTEMIC_STATUSES:
            raise ValueError(f"invalid epistemic_status {epistemic_status!r}")
        ev = self.ledger.event_at(event_index)
        ev_t = _event_year(ev)
        obs_t = observation_time if observation_time is not None else ev_t
        if record_time < obs_t or obs_t < ev_t:
            raise CausalOrderError(
                f"record_time {record_time} precedes observation_time {obs_t} / event_time {ev_t}"
            )
        root_id = root_assertion_id or assertion_id
        asr = Assertion(
            assertion_id=assertion_id,
            root_assertion_id=root_id,
            observer_id=observer_id,
            event_index=event_index,
            record_time=record_time,
            epistemic_status=epistemic_status,
            claim=dict(claim),
            issuer_drift=issuer_drift,
        )
        self.assertions[assertion_id] = asr
        self.epistemic_events.append({
            "type": "ASSERTION",
            "assertion_id": assertion_id,
            "root_assertion_id": root_id,
            "observer": observer_id,
            "status": epistemic_status,
            "at": record_time,
        })
        return asr

    def transmit_assertion(
        self,
        new_assertion_id: str,
        source_assertion_id: str,
        from_colony: str,
        to_colony: str,
        send_time: float,
        leg_ly: float,
        speed_c: float,
        *,
        receiver_drift: float = 0.0,
        drift_threshold: float = 0.4,
    ) -> Assertion:
        src = self.assertions[source_assertion_id]
        if send_time < src.record_time:
            raise CausalOrderError(f"send_time {send_time} < record_time {src.record_time}")
        if speed_c <= 0 or leg_ly < 0:
            raise ValueError("speed_c must be > 0 and leg_ly >= 0")
        receipt_time = round(send_time + leg_ly / speed_c, 6)
        drifted = abs(receiver_drift - src.issuer_drift) >= drift_threshold
        asr = Assertion(
            assertion_id=new_assertion_id,
            root_assertion_id=src.root_assertion_id,
            observer_id=to_colony,
            event_index=src.event_index,
            record_time=receipt_time,
            epistemic_status="transmitted",
            claim=dict(src.claim),
            issuer_drift=receiver_drift if drifted else src.issuer_drift,
            transmission_receipt_time=receipt_time,
            drifted=drifted,
        )
        self.assertions[new_assertion_id] = asr
        self.epistemic_events.append({
            "type": "ASSERTION_FORK" if drifted else "RECEIVE",
            "assertion_id": new_assertion_id,
            "root_assertion_id": src.root_assertion_id,
            "from": from_colony,
            "to": to_colony,
            "at": receipt_time,
        })
        return asr

    def create_archive(self, archive_id: str, owner_polity: str, access_policy: str = "public") -> Archive:
        if access_policy not in ACCESS_POLICIES:
            raise ValueError(f"invalid access_policy {access_policy!r}")
        arch = Archive(archive_id=archive_id, owner_polity=owner_polity, access_policy=access_policy)
        self.archives[archive_id] = arch
        return arch

    def store_in_archive(self, archive_id: str, assertion_id: str, stored_time: float) -> None:
        arch = self.archives[archive_id]
        asr = self.assertions[assertion_id]
        earliest = max(asr.record_time, asr.transmission_receipt_time or 0.0)
        if stored_time < earliest:
            raise CausalOrderError(f"stored_time {stored_time} < earliest causal time {earliest}")
        arch.entries[assertion_id] = stored_time

    def lose_archive(self, archive_id: str, lost_time: float, cause: str = "vault") -> None:
        arch = self.archives[archive_id]
        arch.lost = True
        arch.lost_time = lost_time
        arch.lost_cause = cause
        self.epistemic_events.append({
            "type": "ARCHIVE_LOST",
            "archive_id": archive_id,
            "cause": cause,
            "at": lost_time,
        })

    def retrieve(self, archive_id: str, requester_polity: str, retrieval_time: float) -> list[Assertion]:
        arch = self.archives[archive_id]
        if arch.lost and (arch.lost_time is None or retrieval_time >= arch.lost_time):
            return []
        if arch.access_policy == "restricted" and requester_polity != arch.owner_polity:
            self.epistemic_events.append({
                "type": "ACCESS_DENIED",
                "archive_id": archive_id,
                "requester": requester_polity,
                "at": retrieval_time,
            })
            raise AccessDeniedError(f"archive {archive_id!r} is restricted to {arch.owner_polity!r}")

        out: list[Assertion] = []
        for aid, stored_t in arch.entries.items():
            asr = self.assertions[aid]
            earliest = max(asr.record_time, asr.transmission_receipt_time or 0.0, stored_t)
            if retrieval_time < earliest:
                raise CausalOrderError(
                    f"retrieval_time {retrieval_time} < causal receipt/record time {earliest} for {aid}"
                )
            out.append(asr)
        return out

    def retract_assertion(self, assertion_id: str, retrieval_time: float) -> None:
        asr = self.assertions[assertion_id]
        if retrieval_time < asr.record_time:
            raise CausalOrderError(f"retrieval_time {retrieval_time} < record_time {asr.record_time}")
        asr.epistemic_status = "retracted"

    @staticmethod
    def independent_witness_count(assertions: list[Assertion]) -> int:
        return len({a.root_assertion_id for a in assertions if a.epistemic_status != "retracted"})
