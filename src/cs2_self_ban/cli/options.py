import argparse
from dataclasses import dataclass

import cs2_self_ban

DEFAULT_CLIENT_VERSION = 2000951
_MAX_UINT32 = 0xFFFFFFFF


@dataclass(frozen=True, slots=True)
class Options:
    client_version: int


def parse_options(argv: list[str] | None = None) -> Options:
    parser = argparse.ArgumentParser(prog="cs2-self-ban", description=cs2_self_ban.__doc__)
    parser.add_argument(
        "--client-version",
        type=int,
        default=DEFAULT_CLIENT_VERSION,
        help="starting GC client version",
    )
    args = parser.parse_args(argv)
    if not 0 < args.client_version <= _MAX_UINT32:
        parser.error("--client-version must be a positive uint32")
    return Options(client_version=args.client_version)
