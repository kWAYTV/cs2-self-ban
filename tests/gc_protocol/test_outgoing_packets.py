import struct

from steam.protobufs.emsg import EMsg

from cs2_self_ban.gc_protocol import (
    CS2_APP_ID,
    PROTOBUF_FLAG,
    GcMessage,
    ban_trigger_packet,
    client_hello_packet,
    wrap_for_steam,
)
from cs2_self_ban.protobuf_wire import WireReader


def test_ban_trigger_is_bare_eight_byte_frame():
    assert ban_trigger_packet() == bytes.fromhex("b823008000000000")
    assert ban_trigger_packet() == struct.pack("<II", 9144 | PROTOBUF_FLAG, 0)


def test_client_hello_bytes():
    assert client_hello_packet(2000951).hex() == "a60f00800000000008b7907a180020004800"


def test_steam_envelope_carries_packet_to_cs2():
    encoded = wrap_for_steam(76561197960287930, 123, GcMessage.BAN_TRIGGER, ban_trigger_packet())
    outer_id, header_size = struct.unpack_from("<II", encoded)
    assert outer_id == int(EMsg.ClientToGC) | PROTOBUF_FLAG

    outer = WireReader.parse(encoded[8 + header_size :])
    assert outer.varint(1) == CS2_APP_ID
    assert outer.varint(2) == 9144 | PROTOBUF_FLAG
    assert outer.length_delimited(3) == ban_trigger_packet()
