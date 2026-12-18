"""Schema-less protobuf wire-format encoding and decoding."""

from cs2_self_ban.protobuf_wire.errors import ProtobufError
from cs2_self_ban.protobuf_wire.varint import encode_varint
from cs2_self_ban.protobuf_wire.wire_fields import WireFields
from cs2_self_ban.protobuf_wire.wire_reader import WireReader
from cs2_self_ban.protobuf_wire.wire_type import WireType

__all__ = ["ProtobufError", "WireFields", "WireReader", "WireType", "encode_varint"]
