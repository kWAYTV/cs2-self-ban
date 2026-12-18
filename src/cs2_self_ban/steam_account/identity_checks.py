"""Guards that every stage of sign-in refers to the same Steam account."""

import steam
from steam import utils
from steam.protobufs import login

from cs2_self_ban.steam_account.errors import SteamLoginError


def verify_poll_result(result, expected_username: str, expected_steam_id: int) -> None:
    if result.account_name.casefold() != expected_username.casefold():
        raise SteamLoginError("Authentication returned a different account name.")
    if int(utils.decode_jwt(result.refresh_token)["sub"]) != expected_steam_id:
        raise SteamLoginError("Authentication returned a different SteamID.")


def verify_logon_response(response: login.CMsgClientLogonResponse, expected_steam_id: int) -> None:
    if response.result != steam.Result.OK:
        raise SteamLoginError(f"Steam logon failed ({response.result.name}).")
    if response.header.steam_id != expected_steam_id:
        raise SteamLoginError("Steam logon did not confirm the authenticated account.")


def verify_logged_on(ws, client: steam.Client) -> None:
    if int(ws.id64) != ws.auth_steam_id or int(client.user.id64) != ws.auth_steam_id:
        raise SteamLoginError("Logged-on SteamID does not match authentication.")
