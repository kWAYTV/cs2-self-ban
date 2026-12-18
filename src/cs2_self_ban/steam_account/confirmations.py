import steam
from steam.protobufs import auth

from cs2_self_ban.steam_account.errors import SteamLoginError

_Guard = auth.EAuthSessionGuardType
_REMOTE_APPROVALS = (_Guard.DeviceConfirmation, _Guard.EmailConfirmation)
_CODE_ENTRIES = (_Guard.DeviceCode, _Guard.EmailCode)


def restrict_confirmations(response: auth.BeginAuthSessionViaCredentialsResponse) -> None:
    """Keep no guard if possible; otherwise every remote approval plus a single code prompt."""
    if response.result != steam.Result.OK:
        raise SteamLoginError(f"Steam authentication failed ({response.result.name}).")

    offered = response.allowed_confirmations
    unguarded = [item for item in offered if item.confirmation_type == _Guard.NONE]
    approvals = [item for item in offered if item.confirmation_type in _REMOTE_APPROVALS]
    codes = [item for item in offered if item.confirmation_type in _CODE_ENTRIES]

    response.allowed_confirmations = unguarded[:1] or approvals + codes[:1]
    if not response.allowed_confirmations:
        raise SteamLoginError("Steam requested an unsupported sign-in method.")
