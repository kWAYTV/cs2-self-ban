import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from cs2_self_ban.gc_protocol import AccountStatus, GcMessage, ban_trigger_packet


class ReceiptPhase(StrEnum):
    NOT_SENT = "not_sent"
    SEND_ATTEMPTED = "send_attempted"
    TRANSPORT_SEND_COMPLETED = "transport_send_completed"


@dataclass
class Receipt:
    """A JSON record of what was sent, written before and after the send."""

    path: Path
    client_version: int
    phase: ReceiptPhase = ReceiptPhase.NOT_SENT
    steamid64: str | None = None
    initial_status: AccountStatus | None = None
    sent_utc: str | None = None
    packet: bytes = field(default_factory=ban_trigger_packet)

    @staticmethod
    def default_path() -> Path:
        return Path(f"gc9144-{datetime.now(UTC):%Y%m%dT%H%M%S%fZ}.json")

    def mark_send_attempted(self) -> None:
        self.phase = ReceiptPhase.SEND_ATTEMPTED
        self.sent_utc = datetime.now(UTC).isoformat()
        self.save()

    def mark_transport_sent(self) -> None:
        self.phase = ReceiptPhase.TRANSPORT_SEND_COMPLETED
        self.save()

    def save(self) -> None:
        self.path.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")

    def to_dict(self) -> dict:
        record = {
            "message_id": int(GcMessage.BAN_TRIGGER),
            "packet_hex": self.packet.hex(),
            "client_version": self.client_version,
            "phase": str(self.phase),
            "steamid64": self.steamid64,
            "initial_status": self.initial_status and self.initial_status.to_dict(),
            "sent_utc": self.sent_utc,
        }
        return {key: value for key, value in record.items() if value is not None}
