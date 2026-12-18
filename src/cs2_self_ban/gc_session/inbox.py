import asyncio

import steam
from steam.protobufs.emsg import EMsg

from cs2_self_ban.gc_protocol import CS2_APP_ID


def route_gc_messages(client: steam.Client) -> asyncio.Queue:
    """Redirect CS2 coordinator replies from the client's dispatcher into a local queue."""
    inbox: asyncio.Queue = asyncio.Queue()

    def enqueue_cs2(_state, message) -> None:
        if message.appid == CS2_APP_ID:
            inbox.put_nowait(message)

    parsers = dict(client._state.parsers)
    parsers[EMsg.ClientFromGC] = enqueue_cs2
    client._state.parsers = parsers
    return inbox
