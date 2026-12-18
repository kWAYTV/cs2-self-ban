import struct

from cs2_self_ban.gc_protocol.errors import GameCoordinatorError
from cs2_self_ban.gc_protocol.messages import PROTOBUF_FLAG, GcMessage
from cs2_self_ban.protobuf_wire import WireFields, WireReader

# Inner GC frame: little-endian (message id | protobuf flag, header length), header, body.
_FRAME_HEADER = struct.Struct("<II")


def encode_frame(message: GcMessage, body: bytes = b"") -> bytes:
    return _FRAME_HEADER.pack(message | PROTOBUF_FLAG, 0) + body


def decode_frame(packet: bytes, message: GcMessage) -> WireFields:
    if len(packet) < _FRAME_HEADER.size:
        raise GameCoordinatorError("Truncated GC packet.")
    inner_id, header_length = _FRAME_HEADER.unpack_from(packet)
    body_start = _FRAME_HEADER.size + header_length
    if inner_id != message | PROTOBUF_FLAG or body_start > len(packet):
        raise GameCoordinatorError("Invalid GC frame.")
    return WireReader.parse(packet[body_start:])
