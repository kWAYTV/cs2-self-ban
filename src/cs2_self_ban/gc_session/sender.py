from steam.gateway import SteamWebSocket

from cs2_self_ban.gc_protocol import GcMessage, wrap_for_steam


class GcSender:
    """Sends raw GC packets over the Steam socket, bypassing steamio's job tracking."""

    def __init__(self, ws: SteamWebSocket) -> None:
        self._ws = ws

    async def send(self, message: GcMessage, packet: bytes) -> None:
        envelope = wrap_for_steam(int(self._ws.id64), self._ws.session_id, message, packet)
        await self._ws.socket.send_bytes(envelope)
