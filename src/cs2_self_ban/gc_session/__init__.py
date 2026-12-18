"""A live CS2 Game Coordinator session on top of a logged-on Steam connection."""

from cs2_self_ban.gc_session.game_presence import start_playing_cs2
from cs2_self_ban.gc_session.handshake import GcHandshake
from cs2_self_ban.gc_session.inbox import route_gc_messages
from cs2_self_ban.gc_session.inspector import GcMessageInspector
from cs2_self_ban.gc_session.sender import GcSender

__all__ = [
    "GcHandshake",
    "GcMessageInspector",
    "GcSender",
    "route_gc_messages",
    "start_playing_cs2",
]
