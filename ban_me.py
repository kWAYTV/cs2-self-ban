#!/usr/bin/env python3
"""Send one empty CS2 GC9144 message."""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import getpass
import json
import logging
import struct
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    import steam
    from steam import utils
    from steam._const import STATE
    from steam.errors import WSException
    from steam.gateway import SteamWebSocket
    from steam.protobufs import auth, client_server, client_server_2, login
    from steam.protobufs.emsg import EMsg
except ImportError:
    raise SystemExit("Install dependencies first: python -m pip install -r requirements.txt") from None

APP_ID = 730
PROTO = 0x80000000
PACKET = bytes.fromhex("b823008000000000")
DEFAULT_CLIENT_VERSION = 2000951


class Stop(Exception):
    """An error suitable for display."""


def varint(value: int) -> bytes:
    result = bytearray()
    while value > 127:
        result.append((value & 127) | 128)
        value >>= 7
    result.append(value)
    return bytes(result)


def fields(data: bytes) -> dict[int, list[tuple[int, int | bytes]]]:
    """Read only protobuf wire data; preserve field presence and duplicates."""
    offset = 0
    result: dict[int, list[tuple[int, int | bytes]]] = {}

    def integer() -> int:
        nonlocal offset
        value = 0
        for shift in range(0, 70, 7):
            if offset >= len(data):
                raise Stop("Truncated protobuf integer.")
            byte = data[offset]
            offset += 1
            if shift == 63 and byte > 1:
                raise Stop("Overflowing protobuf integer.")
            value |= (byte & 127) << shift
            if not byte & 128:
                return value
        raise Stop("Invalid protobuf integer.")

    while offset < len(data):
        key = integer()
        number, wire = key >> 3, key & 7
        if not 0 < number < 2**29:
            raise Stop("Invalid protobuf field number.")
        if wire == 0:
            value = integer()
        elif wire in (1, 2, 5):
            length = integer() if wire == 2 else (8 if wire == 1 else 4)
            if length > len(data) - offset:
                raise Stop("Truncated protobuf field.")
            value = data[offset:offset + length]
            offset += length
        else:
            raise Stop("Unsupported protobuf wire type.")
        result.setdefault(number, []).append((wire, value))
    return result


def one(parsed: dict, number: int, wire: int, default=None):
    entries = parsed.get(number)
    if entries is None:
        return default
    if len(entries) != 1 or entries[0][0] != wire:
        raise Stop("Ambiguous or incorrectly typed protobuf field.")
    return entries[0][1]


def gc_fields(packet: bytes, message_id: int) -> dict:
    if len(packet) < 8:
        raise Stop("Truncated GC packet.")
    inner_id, header_length = struct.unpack_from("<II", packet)
    if inner_id != message_id | PROTO or header_length > len(packet) - 8:
        raise Stop("Invalid GC frame.")
    return fields(packet[8 + header_length:])


def account_status(packet: bytes, message_id: int, steam_id: int) -> dict:
    body = gc_fields(packet, message_id)
    timestamp = None
    if message_id == 4004:
        timestamp = one(body, 7, 0)
        nested = one(body, 6, 2)
        if nested is None or timestamp is None or abs(time.time() - timestamp) > 120:
            raise Stop("GC Welcome lacks fresh account status.")
        body = fields(nested)
    elif message_id != 9110:
        raise Stop("Unexpected account-status message.")
    status = {
        "account_id": one(body, 1, 0), "penalty_seconds": one(body, 4, 0, 0),
        "penalty_reason": one(body, 5, 0, 0), "vac_banned": one(body, 6, 0),
        "welcome_timestamp": timestamp,
    }
    if status["account_id"] != steam_id & 0xFFFFFFFF:
        raise Stop("GC account identity does not match the authenticated account.")
    return status


def hello_packet(version: int) -> bytes:
    # CMsgClientHello: version=1, session_need=3, client_launcher=4, steam_launcher=9.
    return struct.pack("<II", 4006 | PROTO, 0) + b"\x08" + varint(version) + b"\x18\x00\x20\x00\x48\x00"


def envelope(steam_id: int, session_id: int, message_id: int, packet: bytes) -> bytes:
    message = client_server_2.CMsgGcClientToGC(appid=APP_ID, msgtype=message_id | PROTO, payload=packet)
    message.header.routing_app_id = APP_ID
    message.header.steam_id = steam_id
    message.header.session_id = session_id
    return bytes(message)


class Tasks(asyncio.TaskGroup):
    def __init__(self):
        super().__init__()
        self.started = []

    def create_task(self, coro, **kwargs):
        task = super().create_task(coro, **kwargs)
        self.started.append(task)
        return task

    def cancel_remaining(self):
        for task in self.started:
            if not task.done():
                task.cancel()


class ConsoleClient(steam.Client):
    async def code(self):
        loop = asyncio.get_running_loop()
        future = loop.create_future()

        def finish(value):
            if future.done():
                return
            if value is None:
                future.set_exception(Stop("Steam Guard input closed."))
            else:
                future.set_result(value)

        def read():
            try:
                value = input("Steam Guard code: ").strip()
            except (EOFError, OSError):
                value = None
            with contextlib.suppress(RuntimeError):
                loop.call_soon_threadsafe(finish, value)

        # A pending code prompt can outlive mobile approval or cancellation.
        threading.Thread(target=read, daemon=True).start()
        return await future


class OneShotSocket(SteamWebSocket):
    def dispatch_ready(self):
        # Skip social-cache initialization.
        pass

    async def send_um_and_wait(self, message, **kwargs):
        response = await super().send_um_and_wait(message, **kwargs)
        if isinstance(response, auth.BeginAuthSessionViaCredentialsResponse):
            if response.result != steam.Result.OK:
                raise Stop(f"Steam authentication failed ({response.result.name}).")
            guard = auth.EAuthSessionGuardType
            offered = response.allowed_confirmations
            unguarded = [item for item in offered if item.confirmation_type == guard.NONE]
            approvals = [item for item in offered if item.confirmation_type in (
                guard.DeviceConfirmation, guard.EmailConfirmation,
            )]
            codes = [item for item in offered if item.confirmation_type in (
                guard.DeviceCode, guard.EmailCode,
            )]
            # Keep one code prompt alongside any remote approval options.
            response.allowed_confirmations = unguarded[:1] or approvals + codes[:1]
            if not response.allowed_confirmations:
                raise Stop("Steam requested an unsupported sign-in method.")
        return response

    async def update_auth_with_code(self, begin, confirmation):
        while True:
            code = await self._state.client.code()
            if not code:
                continue
            response = await self.send_um_and_wait(auth.UpdateAuthSessionWithSteamGuardCodeRequest(
                client_id=begin.client_id, steamid=begin.steamid,
                code=code, code_type=confirmation.confirmation_type,
            ))
            if response.result in (
                steam.Result.InvalidLoginAuthCode, steam.Result.ExpiredLoginAuthCode,
                steam.Result.TwoFactorCodeMismatch,
            ):
                print("Code rejected or expired. Try another.")
                continue
            # Mobile approval can complete just before the code is submitted.
            if response.result not in (steam.Result.OK, steam.Result.DuplicateRequest):
                raise Stop(f"Steam Guard failed ({response.result.name}).")
            return await self.poll_auth_status(begin)

    async def poll_auth_status(self, begin):
        # Code entry and remote approval share the same polling session.
        if not hasattr(self, "_auth_poll_task"):
            self._auth_poll_task = self.tg.create_task(self.try_poll_auth_status(begin))
        return await asyncio.shield(self._auth_poll_task)

    async def try_poll_auth_status(self, begin):
        while True:
            result = await super().try_poll_auth_status(begin)
            if result.new_client_id:
                begin.client_id = result.new_client_id
            if result.refresh_token:
                if result.account_name.casefold() != self._state.client.username.casefold():
                    raise Stop("Authentication returned a different account name.")
                self.auth_steam_id = int(begin.steamid)
                if int(utils.decode_jwt(result.refresh_token)["sub"]) != self.auth_steam_id:
                    raise Stop("Authentication returned a different SteamID.")
                return result
            await asyncio.sleep(max(1, begin.interval))

    async def send_proto_and_wait(self, message, **kwargs):
        response = await super().send_proto_and_wait(message, **kwargs)
        if isinstance(response, login.CMsgClientLogonResponse):
            if response.result != steam.Result.OK:
                raise Stop(f"Steam logon failed ({response.result.name}).")
            if response.header.steam_id != self.auth_steam_id:
                raise Stop("Steam logon did not confirm the authenticated account.")
        return response


async def send_once(username: str, password: str, version: int, output: Path) -> None:
    client = ConsoleClient(intents=steam.Intents.NONE)
    client.username, client.password = username, password
    client.clear()
    state_token = STATE.set(client._state)
    incoming: asyncio.Queue = asyncio.Queue()
    # Route CS2 replies into the local queue.
    client._state.parsers = dict(client._state.parsers)
    client._state.parsers[EMsg.ClientFromGC] = lambda state, msg: incoming.put_nowait(msg) if msg.appid == APP_ID else None
    receipt = {"message_id": 9144, "packet_hex": PACKET.hex(), "client_version": version, "phase": "not_sent"}
    warned_penalty = False

    def save():
        output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")

    async def inspect_pending(msg):
        nonlocal warned_penalty, version, next_hello
        message_id = msg.msgtype & ~PROTO
        if message_id in (2528, 4004, 9110, 9187) and not msg.msgtype & PROTO:
            raise Stop("GC response is not protobuf.")
        if message_id == 2528:
            required_version = one(gc_fields(msg.payload, message_id), 1, 0)
            if required_version:
                if required_version > 0xFFFFFFFF:
                    raise Stop("Invalid GC client version.")
                if required_version != version:
                    version = required_version
                    receipt["client_version"] = version
                    next_hello = 0.0
                    print(f"GC requested client version {version}.")
            return None
        if message_id in (4004, 9110):
            status = account_status(msg.payload, message_id, int(ws.id64))
            if not warned_penalty and any(status[key] for key in (
                "vac_banned", "penalty_seconds", "penalty_reason",
            )):
                print("Warning: this account already has a ban or cooldown. Continuing.")
                warned_penalty = True
            return status
        if message_id == 9187:
            body = gc_fields(msg.payload, message_id)
            code = one(body, 1, 0, 0)
            message = one(body, 2, 2, b"").decode("utf-8", errors="replace")
            raise Stop(f"GC login failed ({code}): {message[:200]!r}")
        return None

    try:
        async with Tasks() as tasks:
            client._tg = tasks
            try:
                # Connect directly to keep one session.
                try:
                    ws = await asyncio.wait_for(OneShotSocket.from_client(client), timeout=180)
                except TimeoutError:
                    raise Stop("Steam login timed out.") from None
                ws.tg = tasks
                client.password = None
                if int(ws.id64) != ws.auth_steam_id or int(client.user.id64) != ws.auth_steam_id:
                    raise Stop("Logged-on SteamID does not match authentication.")
                receipt["steamid64"] = str(ws.id64)
                print(f"Authenticated account: {username} / {ws.id64}")
                async with ws.poll():
                    license_response = await asyncio.wait_for(ws.send_proto_and_wait(
                        client_server_2.CMsgClientRequestFreeLicense(appids=[APP_ID]),
                        check=lambda msg: isinstance(msg, client_server_2.CMsgClientRequestFreeLicenseResponse),
                    ), timeout=30)
                    if license_response.eresult != 1:
                        raise Stop(f"Free CS2 license request failed (result {license_response.eresult}).")
                    await ws.change_presence(apps=[client_server.CMsgClientGamesPlayedGamePlayed(game_id=APP_ID)])
                    deadline = time.monotonic() + 45
                    next_hello = 0.0
                    while True:
                        now = time.monotonic()
                        if now >= deadline:
                            raise Stop("No GC Welcome received.")
                        if now >= next_hello:
                            await ws.socket.send_bytes(envelope(int(ws.id64), ws.session_id, 4006, hello_packet(version)))
                            next_hello = now + 5
                        try:
                            msg = await asyncio.wait_for(incoming.get(), min(next_hello, deadline) - time.monotonic())
                        except TimeoutError:
                            continue
                        status = await inspect_pending(msg)
                        if msg.msgtype & ~PROTO == 4004 and status is not None:
                            welcome_version = version
                            await asyncio.sleep(0.5)
                            while not incoming.empty():
                                await inspect_pending(incoming.get_nowait())
                            if version != welcome_version:
                                continue
                            receipt["initial_status"] = status
                            break
                    receipt.update(phase="send_attempted", sent_utc=datetime.now(timezone.utc).isoformat())
                    save()
                    # The complete packet is eight bytes with no fields or job ID added.
                    await ws.socket.send_bytes(envelope(int(ws.id64), ws.session_id, 9144, PACKET))
                    receipt["phase"] = "transport_send_completed"
                    save()
            finally:
                client.password = None
                client._closed = True
                tasks.cancel_remaining()
                if client.ws is not None:
                    if hasattr(client.ws, "_keep_alive"):
                        client.ws._keep_alive.stop()
                    with contextlib.suppress(Exception):
                        await asyncio.wait_for(client.ws.socket.close(), 5)
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(client.http.close(), 5)
    finally:
        STATE.reset(state_token)


def self_test():
    assert PACKET == struct.pack("<II", 9144 | PROTO, 0)
    assert hello_packet(DEFAULT_CLIENT_VERSION).hex() == "a60f00800000000008b7907a180020004800"
    # Synthetic individual-account ID used only for offline framing checks.
    steam_id = (1 << 56) | (1 << 52) | (1 << 32) | 12345
    now = int(time.time())
    clean = b"\x08" + varint(steam_id & 0xFFFFFFFF) + b"\x30\x00"

    def welcome(body, timestamp=now):
        return struct.pack("<II", 4004 | PROTO, 0) + b"\x32" + varint(len(body)) + body + b"\x38" + varint(timestamp)

    assert account_status(welcome(clean), 4004, steam_id)["vac_banned"] == 0
    assert account_status(welcome(clean[:-2]), 4004, steam_id)["vac_banned"] is None
    assert account_status(welcome(clean + b"\x28\x0e"), 4004, steam_id)["penalty_reason"] == 14
    assert account_status(welcome(clean[:-2] + b"\x30\x01"), 4004, steam_id)["vac_banned"] == 1
    for bad in (welcome(clean + b"\x30\x00"), welcome(clean, now - 1000), welcome(clean)[:-1]):
        try:
            account_status(bad, 4004, steam_id)
        except Stop:
            pass
        else:
            raise AssertionError("Invalid status was accepted")
    try:
        account_status(welcome(clean), 4004, steam_id + 1)
    except Stop:
        pass
    else:
        raise AssertionError("Wrong account was accepted")
    encoded = envelope(steam_id, 123, 9144, PACKET)
    outer_id, header_size = struct.unpack_from("<II", encoded)
    assert outer_id == int(EMsg.ClientToGC) | PROTO
    outer = fields(encoded[8 + header_size:])
    assert one(outer, 1, 0) == APP_ID and one(outer, 2, 0) == 9144 | PROTO
    assert one(outer, 3, 2) == PACKET
    print("Checks passed.")


def safe_error(exc: BaseException) -> str:
    if isinstance(exc, BaseExceptionGroup):
        return "; ".join(dict.fromkeys(safe_error(item) for item in exc.exceptions))
    if isinstance(exc, WSException):
        return f"Steam request failed ({exc.code.name})"
    if isinstance(exc, TimeoutError):
        return "Request timed out"
    return str(exc) if isinstance(exc, Stop) else type(exc).__name__


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-version", type=int, default=DEFAULT_CLIENT_VERSION,
                        help="starting GC client version")
    parser.add_argument("--self-test", action="store_true", help="check packet framing offline")
    args = parser.parse_args()
    if not 0 < args.client_version <= 0xFFFFFFFF:
        parser.error("--client-version must be a positive uint32")
    if args.self_test:
        self_test()
        return 0
    print("This can permanently ban your account from CS2. Use an account you own and can lose.")
    print("The message sends automatically after login.\n")
    username = input("Steam account login name: ").strip()
    password = getpass.getpass("Steam password (hidden): ")
    if not username or not password:
        raise Stop("Empty login name or password.")
    output = Path(f"gc9144-{datetime.now(timezone.utc):%Y%m%dT%H%M%S%fZ}.json")
    logging.getLogger("steam").setLevel(logging.CRITICAL)
    try:
        asyncio.run(send_once(username, password, args.client_version, output))
    finally:
        password = None
    print(f"Sent. Receipt saved to {output.resolve()}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        raise SystemExit(130)
    except Exception as exc:
        print(f"Stopped: {safe_error(exc)}.", file=sys.stderr)
        raise SystemExit(1)
