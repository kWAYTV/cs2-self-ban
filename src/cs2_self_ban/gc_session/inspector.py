import logging

from cs2_self_ban.gc_protocol import (
    AccountStatus,
    GameCoordinatorError,
    GcMessage,
    decode_frame,
    is_protobuf,
    message_id_of,
    parse_account_status,
)

log = logging.getLogger(__name__)

_MAX_CLIENT_VERSION = 0xFFFFFFFF
_PROTOBUF_ONLY = {
    GcMessage.CLIENT_VERSION_UPDATED,
    GcMessage.CLIENT_WELCOME,
    GcMessage.MATCHMAKING_HELLO,
    GcMessage.LOGON_FATAL_ERROR,
}
_STATUS_MESSAGES = {GcMessage.CLIENT_WELCOME, GcMessage.MATCHMAKING_HELLO}


class GcMessageInspector:
    """Validates incoming GC messages and tracks the client version the GC asks for."""

    def __init__(self, steam_id: int, client_version: int) -> None:
        self.steam_id = steam_id
        self.client_version = client_version
        self._warned_about_penalty = False

    def inspect(self, message) -> AccountStatus | None:
        message_id = message_id_of(message.msgtype)
        if message_id in _PROTOBUF_ONLY and not is_protobuf(message.msgtype):
            raise GameCoordinatorError("GC response is not protobuf.")
        if message_id == GcMessage.CLIENT_VERSION_UPDATED:
            self._apply_version_update(message.payload)
        elif message_id in _STATUS_MESSAGES:
            return self._read_status(message.payload, GcMessage(message_id))
        elif message_id == GcMessage.LOGON_FATAL_ERROR:
            self._raise_logon_failure(message.payload)
        return None

    def _apply_version_update(self, payload: bytes) -> None:
        required = decode_frame(payload, GcMessage.CLIENT_VERSION_UPDATED).varint(1)
        if not required:
            return
        if required > _MAX_CLIENT_VERSION:
            raise GameCoordinatorError("Invalid GC client version.")
        if required != self.client_version:
            self.client_version = required
            log.info("GC requested client version %d.", required)

    def _read_status(self, payload: bytes, message: GcMessage) -> AccountStatus:
        status = parse_account_status(payload, message, self.steam_id)
        if status.has_penalty and not self._warned_about_penalty:
            log.warning("Warning: this account already has a ban or cooldown. Continuing.")
            self._warned_about_penalty = True
        return status

    def _raise_logon_failure(self, payload: bytes) -> None:
        body = decode_frame(payload, GcMessage.LOGON_FATAL_ERROR)
        code = body.varint(1, 0)
        text = body.length_delimited(2, b"").decode("utf-8", errors="replace")
        raise GameCoordinatorError(f"GC login failed ({code}): {text[:200]!r}")
