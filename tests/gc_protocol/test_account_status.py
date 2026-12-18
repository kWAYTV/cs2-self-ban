import struct
import time

import pytest

from cs2_self_ban.gc_protocol import (
    PROTOBUF_FLAG,
    GameCoordinatorError,
    GcMessage,
    parse_account_status,
)
from cs2_self_ban.protobuf_wire import ProtobufError, encode_varint

# Synthetic individual-account SteamID used only for offline framing checks.
STEAM_ID = (1 << 56) | (1 << 52) | (1 << 32) | 12345
CLEAN = b"\x08" + encode_varint(STEAM_ID & 0xFFFFFFFF) + b"\x30\x00"


def welcome(body: bytes, timestamp: int | None = None) -> bytes:
    timestamp = int(time.time()) if timestamp is None else timestamp
    header = struct.pack("<II", GcMessage.CLIENT_WELCOME | PROTOBUF_FLAG, 0)
    return header + b"\x32" + encode_varint(len(body)) + body + b"\x38" + encode_varint(timestamp)


def parse(packet: bytes, steam_id: int = STEAM_ID):
    return parse_account_status(packet, GcMessage.CLIENT_WELCOME, steam_id)


def test_clean_account():
    status = parse(welcome(CLEAN))
    assert status.vac_banned == 0
    assert not status.has_penalty


def test_absent_vac_field_is_none():
    assert parse(welcome(CLEAN[:-2])).vac_banned is None


def test_penalty_reason():
    assert parse(welcome(CLEAN + b"\x28\x0e")).penalty_reason == 14


def test_vac_banned():
    status = parse(welcome(CLEAN[:-2] + b"\x30\x01"))
    assert status.vac_banned == 1
    assert status.has_penalty


@pytest.mark.parametrize(
    "packet",
    [
        welcome(CLEAN + b"\x30\x00"),
        welcome(CLEAN, int(time.time()) - 1000),
        welcome(CLEAN)[:-1],
    ],
    ids=["duplicate-field", "stale-welcome", "truncated"],
)
def test_invalid_status_is_rejected(packet):
    with pytest.raises((GameCoordinatorError, ProtobufError)):
        parse(packet)


def test_wrong_account_is_rejected():
    with pytest.raises(GameCoordinatorError):
        parse(welcome(CLEAN), STEAM_ID + 1)
