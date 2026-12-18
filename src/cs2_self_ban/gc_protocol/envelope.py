from steam.protobufs import client_server_2

from cs2_self_ban.gc_protocol.messages import CS2_APP_ID, PROTOBUF_FLAG, GcMessage


def wrap_for_steam(steam_id: int, session_id: int, message: GcMessage, packet: bytes) -> bytes:
    """Wrap a GC packet in the Steam CM envelope that routes it to the CS2 coordinator."""
    envelope = client_server_2.CMsgGcClientToGC(
        appid=CS2_APP_ID, msgtype=message | PROTOBUF_FLAG, payload=packet
    )
    envelope.header.routing_app_id = CS2_APP_ID
    envelope.header.steam_id = steam_id
    envelope.header.session_id = session_id
    return bytes(envelope)
