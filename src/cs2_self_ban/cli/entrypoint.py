import asyncio
import sys

from cs2_self_ban.cli.console_logging import configure_console_logging
from cs2_self_ban.cli.credentials import prompt_credentials
from cs2_self_ban.cli.error_message import describe_error
from cs2_self_ban.cli.options import parse_options
from cs2_self_ban.self_ban import Receipt, SelfBanSession
from cs2_self_ban.steam_account import SteamConnection

WARNING = (
    "This can permanently ban your account from CS2. Use an account you own and can lose.\n"
    "The message sends automatically after login.\n"
)
EXIT_OK, EXIT_FAILED, EXIT_CANCELLED = 0, 1, 130


def run() -> int:
    try:
        return _main()
    except KeyboardInterrupt:
        print("\nCancelled.")
        return EXIT_CANCELLED
    except Exception as error:
        print(f"Stopped: {describe_error(error)}.", file=sys.stderr)
        return EXIT_FAILED


def _main() -> int:
    options = parse_options()
    print(WARNING)
    credentials = prompt_credentials()
    configure_console_logging()

    receipt = Receipt(path=Receipt.default_path(), client_version=options.client_version)
    connection = SteamConnection(credentials.username, credentials.password)
    asyncio.run(SelfBanSession(connection, receipt).run())

    print(f"Sent. Receipt saved to {receipt.path.resolve()}")
    return EXIT_OK
