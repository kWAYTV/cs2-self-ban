from cs2_self_ban.gc_protocol.frame import encode_frame
from cs2_self_ban.gc_protocol.messages import GcMessage
from cs2_self_ban.protobuf_wire import encode_varint

# CMsgClientHello fields after `version`: session_need=0, client_launcher=0, steam_launcher=0.
_HELLO_TRAILER = b"\x18\x00\x20\x00\x48\x00"


def client_hello_packet(client_version: int) -> bytes:
    return encode_frame(
        GcMessage.CLIENT_HELLO, b"\x08" + encode_varint(client_version) + _HELLO_TRAILER
    )


def ban_trigger_packet() -> bytes:
    """The complete eight-byte packet: a frame header with no fields and no job ID."""
    return encode_frame(GcMessage.BAN_TRIGGER)
