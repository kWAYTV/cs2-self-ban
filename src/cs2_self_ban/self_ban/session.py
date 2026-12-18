import asyncio
import logging

from cs2_self_ban.gc_protocol import GcMessage
from cs2_self_ban.gc_session import (
    GcHandshake,
    GcMessageInspector,
    GcSender,
    route_gc_messages,
    start_playing_cs2,
)
from cs2_self_ban.self_ban.receipt import Receipt
from cs2_self_ban.self_ban.tracked_task_group import TrackedTaskGroup
from cs2_self_ban.steam_account import OneShotSocket, SteamConnection

log = logging.getLogger(__name__)


class SelfBanSession:
    """Signs in, completes the GC handshake, then sends the ban-trigger packet exactly once."""

    def __init__(self, connection: SteamConnection, receipt: Receipt) -> None:
        self._connection = connection
        self._receipt = receipt

    async def run(self) -> None:
        with self._connection.bound_state():
            inbox = route_gc_messages(self._connection.client)
            async with TrackedTaskGroup() as tasks:
                try:
                    ws = await self._connection.open(tasks)
                    await self._send_ban_trigger(ws, inbox)
                finally:
                    tasks.cancel_remaining()
                    await self._connection.close()

    async def _send_ban_trigger(self, ws: OneShotSocket, inbox: asyncio.Queue) -> None:
        self._receipt.steamid64 = str(ws.id64)
        log.info("Authenticated account: %s / %s", self._connection.username, ws.id64)

        async with ws.poll():
            await start_playing_cs2(ws)
            sender = GcSender(ws)
            inspector = GcMessageInspector(int(ws.id64), self._receipt.client_version)
            self._receipt.initial_status = await GcHandshake(sender, inbox, inspector).run()
            self._receipt.client_version = inspector.client_version

            self._receipt.mark_send_attempted()
            await sender.send(GcMessage.BAN_TRIGGER, self._receipt.packet)
            self._receipt.mark_transport_sent()
