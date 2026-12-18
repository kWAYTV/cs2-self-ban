![Steam profile showing 0 hours on record and 1 game ban](assets/header.png)

# Counter-Strike 2 self-ban

I don't know why anyone would ever want this, but here you go.

A tiny 100% vibe-coded Python script that sends one empty GC9144 message on your own Steam account. For some reason, this will get your account permanently banned from CS2 after about 30 minutes.

**This will permanently ban you from playing CS2 on VAC-secured servers. This will also lock your CS2 items. Use a disposable account.**

Absolutely no guarantees regarding the ban transferring or not transferring to affiliated accounts. Never happened in my testing, though.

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
