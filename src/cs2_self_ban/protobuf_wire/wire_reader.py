from cs2_self_ban.protobuf_wire.errors import ProtobufError
from cs2_self_ban.protobuf_wire.wire_fields import FieldEntries, FieldValue, WireFields
from cs2_self_ban.protobuf_wire.wire_type import WireType

_MAX_FIELD_NUMBER = 2**29
_FIXED_LENGTHS = {WireType.FIXED64: 8, WireType.FIXED32: 4}


class WireReader:
    """Reads raw protobuf wire data without a schema."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self._offset = 0

    @classmethod
    def parse(cls, data: bytes) -> WireFields:
        return cls(data).read_all()

    def read_all(self) -> WireFields:
        entries: FieldEntries = {}
        while self._offset < len(self._data):
            key = self._read_varint()
            number, wire = key >> 3, key & 7
            if not 0 < number < _MAX_FIELD_NUMBER:
                raise ProtobufError("Invalid protobuf field number.")
            wire_type = self._wire_type(wire)
            entries.setdefault(number, []).append((wire_type, self._read_value(wire_type)))
        return WireFields(entries)

    def _wire_type(self, wire: int) -> WireType:
        if wire not in WireType._value2member_map_:
            raise ProtobufError("Unsupported protobuf wire type.")
        return WireType(wire)

    def _read_value(self, wire_type: WireType) -> FieldValue:
        if wire_type is WireType.VARINT:
            return self._read_varint()
        if wire_type is WireType.LENGTH_DELIMITED:
            return self._read_bytes(self._read_varint())
        return self._read_bytes(_FIXED_LENGTHS[wire_type])

    def _read_varint(self) -> int:
        value = 0
        for shift in range(0, 70, 7):
            if self._offset >= len(self._data):
                raise ProtobufError("Truncated protobuf integer.")
            byte = self._data[self._offset]
            self._offset += 1
            if shift == 63 and byte > 1:
                raise ProtobufError("Overflowing protobuf integer.")
            value |= (byte & 0x7F) << shift
            if not byte & 0x80:
                return value
        raise ProtobufError("Invalid protobuf integer.")

    def _read_bytes(self, length: int) -> bytes:
        if length > len(self._data) - self._offset:
            raise ProtobufError("Truncated protobuf field.")
        value = self._data[self._offset : self._offset + length]
        self._offset += length
        return value
