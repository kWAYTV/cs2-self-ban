import getpass
from dataclasses import dataclass, field

from cs2_self_ban.errors import DisplayableError


@dataclass(frozen=True, slots=True)
class Credentials:
    username: str
    password: str = field(repr=False)


def prompt_credentials() -> Credentials:
    username = input("Steam account login name: ").strip()
    password = getpass.getpass("Steam password (hidden): ")
    if not username or not password:
        raise DisplayableError("Empty login name or password.")
    return Credentials(username, password)
