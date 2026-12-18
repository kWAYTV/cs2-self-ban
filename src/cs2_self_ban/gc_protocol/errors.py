from cs2_self_ban.errors import DisplayableError


class GameCoordinatorError(DisplayableError):
    """Raised when the Game Coordinator sends something unexpected or refuses the session."""
