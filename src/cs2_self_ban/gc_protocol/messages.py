from enum import IntEnum

CS2_APP_ID = 730
PROTOBUF_FLAG = 0x80000000


class GcMessage(IntEnum):
    CLIENT_VERSION_UPDATED = 2528
    CLIENT_WELCOME = 4004
    CLIENT_HELLO = 4006
    MATCHMAKING_HELLO = 9110
    BAN_TRIGGER = 9144
    LOGON_FATAL_ERROR = 9187


def message_id_of(msgtype: int) -> int:
    return msgtype & ~PROTOBUF_FLAG


def is_protobuf(msgtype: int) -> bool:
    return bool(msgtype & PROTOBUF_FLAG)
