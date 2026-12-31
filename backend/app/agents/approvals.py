"""Single-use approval records for trusted callers."""

import hashlib
import json

from dataclasses import dataclass, replace
from enum import StrEnum
from threading import Lock
from time import monotonic
from uuid import UUID, uuid4

from backend.app.agents.models import ToolCall


class ApprovalStatus(StrEnum):

    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"


@dataclass(frozen=True, slots=True)
class ApprovalRequest:

    approval_id: UUID

    tool_name: str

    arguments_json: str

    fingerprint: str

    expires_at: float

    status: ApprovalStatus = ApprovalStatus.PENDING


def canonical_arguments(call: ToolCall) -> str:

    return json.dumps(
        call.arguments,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False
    )


def fingerprint(call: ToolCall) -> str:

    return fingerprint_snapshot(
        call.call_id,
        call.tool_name,
        canonical_arguments(call)
    )


def fingerprint_snapshot(
    call_id: UUID,
    tool_name: str,
    arguments_json: str
) -> str:

    payload = json.dumps(
        {
            "call_id": str(call_id),
            "tool_name": tool_name,
            "arguments": arguments_json
        },
        sort_keys=True,
        ensure_ascii=False
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


class ApprovalStore:

    def __init__(
        self,
        ttl_seconds=120,
        clock=monotonic
    ):

        if (
            type(ttl_seconds) is not int
            or not 1 <= ttl_seconds <= 300
        ):

            raise ValueError("Invalid approval TTL")

        self.ttl = ttl_seconds

        self.clock = clock

        self._records = {}

        self._lock = Lock()

    def request(
        self,
        call: ToolCall
    ) -> ApprovalRequest:

        with self._lock:

            now = self.clock()

            self._records = {
                key: value
                for key, value in self._records.items()
                if value.expires_at > now
            }

            if len(self._records) >= 128:

                raise RuntimeError(
                    "Approval capacity reached"
                )

            arguments_json = canonical_arguments(call)

            record = ApprovalRequest(
                approval_id=uuid4(),
                tool_name=call.tool_name,
                arguments_json=arguments_json,
                fingerprint=fingerprint_snapshot(
                    call.call_id,
                    call.tool_name,
                    arguments_json
                ),
                expires_at=now + self.ttl
            )

            self._records[
                record.approval_id
            ] = record

            return record

    def decide(
        self,
        approval_id: UUID,
        *,
        confirmed: bool
    ) -> ApprovalRequest:

        if type(confirmed) is not bool:

            raise TypeError(
                "Explicit boolean decision required"
            )

        with self._lock:

            record = self._records.get(
                approval_id
            )

            if record is None:

                raise KeyError("Approval not found")

            if record.expires_at <= self.clock():

                raise PermissionError(
                    "Approval expired"
                )

            if record.status != ApprovalStatus.PENDING:

                raise PermissionError(
                    "Approval already decided"
                )

            status = (
                ApprovalStatus.APPROVED
                if confirmed
                else ApprovalStatus.DENIED
            )

            updated = replace(
                record,
                status=status
            )

            self._records[approval_id] = updated

            return updated

    def revoke(
        self,
        approval_id: UUID
    ) -> bool:

        with self._lock:

            record = self._records.get(approval_id)

            if record is None:

                return False

            if record.expires_at <= self.clock():

                del self._records[approval_id]

                return False

            if record.status == ApprovalStatus.DENIED:

                return False

            self._records[approval_id] = replace(
                record,
                status=ApprovalStatus.DENIED
            )

            return True

    def consume(
        self,
        approval_id: UUID,
        call: ToolCall
    ) -> bool:

        with self._lock:

            record = self._records.get(
                approval_id
            )

            if record is None:

                return False

            if record.expires_at <= self.clock():

                return False

            if record.status != ApprovalStatus.APPROVED:

                return False

            if record.fingerprint != fingerprint(call):

                return False

            del self._records[approval_id]

            return True
