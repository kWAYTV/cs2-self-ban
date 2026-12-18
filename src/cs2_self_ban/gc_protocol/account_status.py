import time
from dataclasses import asdict, dataclass

from cs2_self_ban.gc_protocol.errors import GameCoordinatorError
from cs2_self_ban.gc_protocol.frame import decode_frame
from cs2_self_ban.gc_protocol.messages import GcMessage
from cs2_self_ban.protobuf_wire import WireFields, WireReader

WELCOME_MAX_AGE_SECONDS = 120


@dataclass(frozen=True, slots=True)
class AccountStatus:
    account_id: int | None
    penalty_seconds: int
    penalty_reason: int
    vac_banned: int | None
    welcome_timestamp: int | None

    @property
    def has_penalty(self) -> bool:
        return any((self.vac_banned, self.penalty_seconds, self.penalty_reason))

    def to_dict(self) -> dict:
        return asdict(self)


def parse_account_status(packet: bytes, message: GcMessage, steam_id: int) -> AccountStatus:
    """Read account status from a Welcome or Matchmaking Hello, bound to the given SteamID."""
    body = decode_frame(packet, message)
    timestamp = None
    if message == GcMessage.CLIENT_WELCOME:
        body, timestamp = _unwrap_welcome(body)
    elif message != GcMessage.MATCHMAKING_HELLO:
        raise GameCoordinatorError("Unexpected account-status message.")

    status = AccountStatus(
        account_id=body.varint(1),
        penalty_seconds=body.varint(4, 0),
        penalty_reason=body.varint(5, 0),
        vac_banned=body.varint(6),
        welcome_timestamp=timestamp,
    )
    if status.account_id != steam_id & 0xFFFFFFFF:
        raise GameCoordinatorError("GC account identity does not match the authenticated account.")
    return status


def _unwrap_welcome(welcome: WireFields) -> tuple[WireFields, int]:
    timestamp = welcome.varint(7)
    nested = welcome.length_delimited(6)
    if (
        nested is None
        or timestamp is None
        or abs(time.time() - timestamp) > WELCOME_MAX_AGE_SECONDS
    ):
        raise GameCoordinatorError("GC Welcome lacks fresh account status.")
    return WireReader.parse(nested), timestamp
