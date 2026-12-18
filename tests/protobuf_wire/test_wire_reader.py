import pytest

from cs2_self_ban.protobuf_wire import ProtobufError, WireReader, encode_varint


def test_encode_varint_multibyte():
    assert encode_varint(300) == b"\xac\x02"


def test_reads_varint_and_bytes():
    fields = WireReader.parse(b"\x08\x96\x01\x12\x03abc")
    assert fields.varint(1) == 150
    assert fields.length_delimited(2) == b"abc"


def test_missing_field_returns_default():
    assert WireReader.parse(b"").varint(1, 7) == 7


def test_duplicate_field_is_ambiguous():
    with pytest.raises(ProtobufError):
        WireReader.parse(b"\x08\x01\x08\x02").varint(1)


def test_wrong_wire_type_is_rejected():
    with pytest.raises(ProtobufError):
        WireReader.parse(b"\x08\x01").length_delimited(1)


@pytest.mark.parametrize("data", [b"\x08", b"\x12\x05ab", b"\x0b", b"\x00\x00"])
def test_malformed_data_is_rejected(data):
    with pytest.raises(ProtobufError):
        WireReader.parse(data)
