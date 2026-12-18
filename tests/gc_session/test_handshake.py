import asyncio
import struct
import time
from types import SimpleNamespace

import pytest

from cs2_self_ban.gc_protocol import (
    PROTOBUF_FLAG,
    GameCoordinatorError,
    GcMessage,
    encode_frame,
)
from cs2_self_ban.gc_session import GcHandshake, GcMessageInspector
from cs2_self_ban.protobuf_wire import WireReader, encode_varint

STEAM_ID = (1 << 56) | (1 << 52) | (1 << 32) | 12345
STATUS = b"\x08" + encode_varint(STEAM_ID & 0xFFFFFFFF) + b"\x30\x00"


def gc_message(message: GcMessage, packet: bytes) -> SimpleNamespace:
    return SimpleNamespace(msgtype=message | PROTOBUF_FLAG, payload=packet)


def welcome() -> SimpleNamespace:
    timestamp = encode_varint(int(time.time()))
    body = b"\x32" + encode_varint(len(STATUS)) + STATUS + b"\x38" + timestamp
    return gc_message(GcMessage.CLIENT_WELCOME, encode_frame(GcMessage.CLIENT_WELCOME, body))


def version_update(version: int) -> SimpleNamespace:
    body = b"\x08" + encode_varint(version)
    return gc_message(
        GcMessage.CLIENT_VERSION_UPDATED, encode_frame(GcMessage.CLIENT_VERSION_UPDATED, body)
    )


class FakeGc:
    """Answers each Client Hello with the next scripted batch of replies."""

    def __init__(self, inbox: asyncio.Queue, replies: list[list[SimpleNamespace]]) -> None:
        self.inbox = inbox
        self.replies = replies
        self.hello_versions: list[int] = []

    async def send(self, message: GcMessage, packet: bytes) -> None:
        assert message == GcMessage.CLIENT_HELLO
        header_length = struct.unpack_from("<II", packet)[1]
        self.hello_versions.append(WireReader.parse(packet[8 + header_length :]).varint(1))
        for reply in self.replies.pop(0) if self.replies else []:
            self.inbox.put_nowait(reply)


async def handshake(replies: list[list[SimpleNamespace]]):
    inbox: asyncio.Queue = asyncio.Queue()
    gc = FakeGc(inbox, replies)
    inspector = GcMessageInspector(STEAM_ID, client_version=100)
    status = await GcHandshake(gc, inbox, inspector).run()
    return status, gc, inspector


def test_welcome_completes_handshake():
    status, gc, _ = asyncio.run(handshake([[welcome()]]))
    assert status.account_id == STEAM_ID & 0xFFFFFFFF
    assert gc.hello_versions == [100]


def test_version_update_resends_hello_with_new_version():
    _, gc, inspector = asyncio.run(handshake([[version_update(200)], [welcome()]]))
    assert gc.hello_versions == [100, 200]
    assert inspector.client_version == 200


def test_version_update_right_after_welcome_restarts_handshake():
    _, gc, inspector = asyncio.run(handshake([[welcome(), version_update(200)], [welcome()]]))
    assert gc.hello_versions == [100, 200]
    assert inspector.client_version == 200


def test_logon_fatal_error_stops_handshake():
    body = b"\x08\x05\x12\x04nope"
    fatal = gc_message(GcMessage.LOGON_FATAL_ERROR, encode_frame(GcMessage.LOGON_FATAL_ERROR, body))
    with pytest.raises(GameCoordinatorError, match="GC login failed"):
        asyncio.run(handshake([[fatal]]))
