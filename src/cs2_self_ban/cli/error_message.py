from steam.errors import WSException

from cs2_self_ban.errors import DisplayableError


def describe_error(error: BaseException) -> str:
    """Turn any failure into a one-line message that never leaks unexpected details."""
    if isinstance(error, BaseExceptionGroup):
        return "; ".join(dict.fromkeys(describe_error(item) for item in error.exceptions))
    if isinstance(error, WSException):
        return f"Steam request failed ({error.code.name})"
    if isinstance(error, TimeoutError):
        return "Request timed out"
    if isinstance(error, DisplayableError):
        return str(error)
    return type(error).__name__
