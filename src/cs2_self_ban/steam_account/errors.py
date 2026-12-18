from cs2_self_ban.errors import DisplayableError


class SteamLoginError(DisplayableError):
    """Raised when signing in fails or Steam answers for a different account."""
