import asyncio
import contextlib
from collections.abc import Iterator

import steam
from steam._const import STATE

from cs2_self_ban.steam_account.errors import SteamLoginError
from cs2_self_ban.steam_account.guard_prompt_client import GuardPromptClient
from cs2_self_ban.steam_account.identity_checks import verify_logged_on
from cs2_self_ban.steam_account.one_shot_socket import OneShotSocket

LOGIN_TIMEOUT_SECONDS = 180
CLOSE_TIMEOUT_SECONDS = 5


class SteamConnection:
    """Owns one steamio client and connects it directly, so there is exactly one session."""

    def __init__(self, username: str, password: str) -> None:
        self.client = GuardPromptClient(intents=steam.Intents.NONE)
        self.client.username = username
        self.client.password = password
        self.client.clear()

    @property
    def username(self) -> str:
        return self.client.username

    @contextlib.contextmanager
    def bound_state(self) -> Iterator[None]:
        """steamio resolves its connection state through a context variable."""
        token = STATE.set(self.client._state)
        try:
            yield
        finally:
            STATE.reset(token)

    async def open(self, tasks: asyncio.TaskGroup) -> OneShotSocket:
        self.client._tg = tasks
        try:
            ws = await asyncio.wait_for(
                OneShotSocket.from_client(self.client), timeout=LOGIN_TIMEOUT_SECONDS
            )
        except TimeoutError:
            raise SteamLoginError("Steam login timed out.") from None
        ws.tg = tasks
        self.client.password = None
        verify_logged_on(ws, self.client)
        return ws

    async def close(self) -> None:
        self.client.password = None
        self.client._closed = True
        ws = self.client.ws
        if ws is not None:
            if hasattr(ws, "_keep_alive"):
                ws._keep_alive.stop()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(ws.socket.close(), CLOSE_TIMEOUT_SECONDS)
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self.client.http.close(), CLOSE_TIMEOUT_SECONDS)
