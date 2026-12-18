import asyncio

from steam.gateway import SteamWebSocket
from steam.protobufs import client_server, client_server_2

from cs2_self_ban.gc_protocol import CS2_APP_ID, GameCoordinatorError

LICENSE_TIMEOUT_SECONDS = 30
_RESULT_OK = 1


async def start_playing_cs2(ws: SteamWebSocket) -> None:
    """Own the free CS2 license and appear in-game, which the coordinator requires."""
    await _claim_free_license(ws)
    await ws.change_presence(
        apps=[client_server.CMsgClientGamesPlayedGamePlayed(game_id=CS2_APP_ID)]
    )


async def _claim_free_license(ws: SteamWebSocket) -> None:
    response = await asyncio.wait_for(
        ws.send_proto_and_wait(
            client_server_2.CMsgClientRequestFreeLicense(appids=[CS2_APP_ID]),
            check=lambda msg: isinstance(msg, client_server_2.CMsgClientRequestFreeLicenseResponse),
        ),
        timeout=LICENSE_TIMEOUT_SECONDS,
    )
    if response.eresult != _RESULT_OK:
        raise GameCoordinatorError(f"Free CS2 license request failed (result {response.eresult}).")
