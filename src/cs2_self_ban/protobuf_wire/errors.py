from cs2_self_ban.errors import DisplayableError


class ProtobufError(DisplayableError):
    """Raised when wire data is malformed or a field is ambiguous."""
