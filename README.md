# cs2-self-ban

Permanently ban your own Steam account from Counter-Strike 2.

`cs2-self-ban` signs in to your Steam account, connects to the CS2 Game Coordinator and sends one empty GC9144 message. About 30 minutes later the account gets a permanent CS2 game ban.

> [!WARNING]
> **This is irreversible.** The account is permanently banned from CS2 on VAC-secured servers and its CS2 items are locked. Use a disposable account you own and can afford to lose. There is no guarantee either way about whether the ban carries over to linked accounts.

## Usage

You'll need Python 3.11+ and [uv](https://docs.astral.sh/uv/) (or plain pip). Keep CS2 closed, then run

```sh
uv run cs2-self-ban
# or: python -m pip install . && cs2-self-ban
```

Enter your Steam login and follow any Steam Guard prompts. The message sends automatically after login and initial account checks. A JSON receipt (`gc9144-<timestamp>.json`) is written next to where you ran it.

Use `--client-version N` to override the starting GC client version.

## Layout

The code is grouped by what it does, not by technical layer:

```
src/cs2_self_ban/
  cli/            console entry point: options, prompts, logging, error messages
  self_ban/       the use case: sign in -> GC handshake -> send GC9144 once -> receipt
  steam_account/  Steam sign-in, Steam Guard, identity checks, one CM connection
  gc_session/     live Game Coordinator session: presence, inbox, hello/welcome handshake
  gc_protocol/    GC message ids, frames, Steam envelope, account-status parsing
  protobuf_wire/  schema-less protobuf wire reader/encoder
  errors/         DisplayableError, the base for messages safe to show the user
tests/            mirrors the packages above
```

Dependencies only point downward: `cli -> self_ban -> steam_account, gc_session -> gc_protocol -> protobuf_wire`.

## Development

```sh
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

[WTFPL](LICENSE). Do what the fuck you want to.
