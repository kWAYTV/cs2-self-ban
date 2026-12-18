from cs2_self_ban.protobuf_wire.errors import ProtobufError
from cs2_self_ban.protobuf_wire.wire_type import WireType

FieldValue = int | bytes
FieldEntries = dict[int, list[tuple[WireType, FieldValue]]]


class WireFields:
    """Decoded fields that keep presence and duplicates, so lookups can be strict."""

    def __init__(self, entries: FieldEntries) -> None:
        self._entries = entries

    def varint(self, number: int, default: int | None = None) -> int | None:
        return self._single(number, WireType.VARINT, default)

    def length_delimited(self, number: int, default: bytes | None = None) -> bytes | None:
        return self._single(number, WireType.LENGTH_DELIMITED, default)

    def _single(self, number: int, wire_type: WireType, default: FieldValue | None):
        entries = self._entries.get(number)
        if entries is None:
            return default
        if len(entries) != 1 or entries[0][0] != wire_type:
            raise ProtobufError("Ambiguous or incorrectly typed protobuf field.")
        return entries[0][1]
