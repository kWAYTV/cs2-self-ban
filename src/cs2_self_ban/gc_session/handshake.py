import asyncio
import time

from cs2_self_ban.gc_protocol import (
    AccountStatus,
    GameCoordinatorError,
    GcMessage,
    client_hello_packet,
    message_id_of,
)
from cs2_self_ban.gc_session.inspector import GcMessageInspector
from cs2_self_ban.gc_session.sender import GcSender

HANDSHAKE_TIMEOUT_SECONDS = 45
HELLO_INTERVAL_SECONDS = 5
WELCOME_SETTLE_SECONDS = 0.5


class GcHandshake:
    """Repeats Client Hello until the GC answers with a Welcome for the current client version."""

    def __init__(
        self, sender: GcSender, inbox: asyncio.Queue, inspector: GcMessageInspector
    ) -> None:
        self._sender = sender
        self._inbox = inbox
        self._inspector = inspector

    async def run(self) -> AccountStatus:
        deadline = time.monotonic() + HANDSHAKE_TIMEOUT_SECONDS
        next_hello = 0.0
        hello_version: int | None = None
        while True:
            now = time.monotonic()
            if now >= deadline:
                raise GameCoordinatorError("No GC Welcome received.")
            if now >= next_hello or hello_version != self._inspector.client_version:
                hello_version = await self._send_hello()
                next_hello = now + HELLO_INTERVAL_SECONDS

            message = await self._receive_until(min(next_hello, deadline))
            if message is None:
                continue
            status = self._inspector.inspect(message)
            is_welcome = message_id_of(message.msgtype) == GcMessage.CLIENT_WELCOME
            if is_welcome and await self._settled():
                return status

    async def _send_hello(self) -> int:
        version = self._inspector.client_version
        await self._sender.send(GcMessage.CLIENT_HELLO, client_hello_packet(version))
        return version

    async def _receive_until(self, moment: float):
        try:
            return await asyncio.wait_for(self._inbox.get(), moment - time.monotonic())
        except TimeoutError:
            return None

    async def _settled(self) -> bool:
        """Drain late messages; a version update arriving after Welcome means hello again."""
        welcome_version = self._inspector.client_version
        await asyncio.sleep(WELCOME_SETTLE_SECONDS)
        while not self._inbox.empty():
            self._inspector.inspect(self._inbox.get_nowait())
        return self._inspector.client_version == welcome_version
