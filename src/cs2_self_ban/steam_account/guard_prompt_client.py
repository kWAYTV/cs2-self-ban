import asyncio
import contextlib
import threading

import steam

from cs2_self_ban.steam_account.errors import SteamLoginError

GUARD_CODE_PROMPT = "Steam Guard code: "


class GuardPromptClient(steam.Client):
    """A steamio client that asks for Steam Guard codes on the console."""

    async def code(self) -> str:
        loop = asyncio.get_running_loop()
        answer: asyncio.Future[str] = loop.create_future()

        def resolve(value: str | None) -> None:
            if answer.done():
                return
            if value is None:
                answer.set_exception(SteamLoginError("Steam Guard input closed."))
            else:
                answer.set_result(value)

        def read_line() -> None:
            try:
                value = input(GUARD_CODE_PROMPT).strip()
            except (EOFError, OSError):
                value = None
            with contextlib.suppress(RuntimeError):
                loop.call_soon_threadsafe(resolve, value)

        # A daemon thread, because a pending prompt can outlive mobile approval or cancellation.
        threading.Thread(target=read_line, daemon=True).start()
        return await answer
