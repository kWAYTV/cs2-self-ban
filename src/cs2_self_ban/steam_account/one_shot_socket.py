import asyncio
import logging

import steam
from steam.gateway import SteamWebSocket
from steam.protobufs import auth, login

from cs2_self_ban.steam_account.confirmations import restrict_confirmations
from cs2_self_ban.steam_account.errors import SteamLoginError
from cs2_self_ban.steam_account.identity_checks import verify_logon_response, verify_poll_result

log = logging.getLogger(__name__)

_RETRYABLE_CODE_RESULTS = (
    steam.Result.InvalidLoginAuthCode,
    steam.Result.ExpiredLoginAuthCode,
    steam.Result.TwoFactorCodeMismatch,
)
# Mobile approval can complete just before a typed code is submitted.
_ACCEPTED_CODE_RESULTS = (steam.Result.OK, steam.Result.DuplicateRequest)


class OneShotSocket(SteamWebSocket):
    """A steamio socket that signs in once, verifies identity at each step, and skips extras."""

    auth_steam_id: int
    _auth_poll_task: asyncio.Task | None = None

    def dispatch_ready(self) -> None:
        # Skip social-cache initialization.
        pass

    async def send_um_and_wait(self, message, **kwargs):
        response = await super().send_um_and_wait(message, **kwargs)
        if isinstance(response, auth.BeginAuthSessionViaCredentialsResponse):
            restrict_confirmations(response)
        return response

    async def send_proto_and_wait(self, message, **kwargs):
        response = await super().send_proto_and_wait(message, **kwargs)
        if isinstance(response, login.CMsgClientLogonResponse):
            verify_logon_response(response, self.auth_steam_id)
        return response

    async def update_auth_with_code(self, begin, confirmation):
        while True:
            code = await self._state.client.code()
            if not code:
                continue
            response = await self.send_um_and_wait(
                auth.UpdateAuthSessionWithSteamGuardCodeRequest(
                    client_id=begin.client_id,
                    steamid=begin.steamid,
                    code=code,
                    code_type=confirmation.confirmation_type,
                )
            )
            if response.result in _RETRYABLE_CODE_RESULTS:
                log.warning("Code rejected or expired. Try another.")
                continue
            if response.result not in _ACCEPTED_CODE_RESULTS:
                raise SteamLoginError(f"Steam Guard failed ({response.result.name}).")
            return await self.poll_auth_status(begin)

    async def poll_auth_status(self, begin):
        # Code entry and remote approval share one polling task.
        if self._auth_poll_task is None:
            self._auth_poll_task = self.tg.create_task(self.try_poll_auth_status(begin))
        return await asyncio.shield(self._auth_poll_task)

    async def try_poll_auth_status(self, begin):
        while True:
            result = await super().try_poll_auth_status(begin)
            if result.new_client_id:
                begin.client_id = result.new_client_id
            if result.refresh_token:
                self.auth_steam_id = int(begin.steamid)
                verify_poll_result(result, self._state.client.username, self.auth_steam_id)
                return result
            await asyncio.sleep(max(1, begin.interval))
