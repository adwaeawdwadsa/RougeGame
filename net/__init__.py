# -*- coding: utf-8 -*-
"""联机网络同步层：协议、权威服务器、客户端与状态快照。"""
from net.protocol import (MAX_FRAME_SIZE, PROTOCOL_VERSION, ProtocolError,
                          make_error, pack_message, recv_message,
                          send_message, unpack_messages)
from net.sync import (SNAPSHOT_VERSION, apply_snapshot_delta,
                      compute_snapshot_delta, decode_snapshot_payload,
                      deserialize_game_state, encode_snapshot_payload,
                      serialize_game_state)
from net.server import ClientSession, GameServer
from net.client import GameClient, NetworkError

__all__ = [
    'PROTOCOL_VERSION', 'MAX_FRAME_SIZE', 'ProtocolError',
    'pack_message', 'unpack_messages', 'send_message', 'recv_message', 'make_error',
    'SNAPSHOT_VERSION', 'serialize_game_state', 'deserialize_game_state',
    'compute_snapshot_delta', 'apply_snapshot_delta',
    'encode_snapshot_payload', 'decode_snapshot_payload',
    'GameServer', 'ClientSession', 'GameClient', 'NetworkError',
]
