# -*- coding: utf-8 -*-
"""网络协议：TCP 长度前缀 + UTF-8 JSON 消息帧。"""
import json
import struct

PROTOCOL_VERSION = 1
HEADER_SIZE = 4
MAX_FRAME_SIZE = 2 * 1024 * 1024  # 单条消息最大 2MB，防止恶意超大帧


class ProtocolError(Exception):
    """协议解析错误（非法帧、超长帧、非法 JSON 等）。"""


def validate_message(message):
    if not isinstance(message, dict):
        raise ProtocolError('消息必须是 JSON 对象')
    msg_type = message.get('type')
    if not isinstance(msg_type, str) or not msg_type:
        raise ProtocolError('消息缺少有效的 type 字段')
    return message


def pack_message(message):
    """把消息字典编码为 4 字节大端长度 + JSON 负载。"""
    validate_message(message)
    try:
        payload = json.dumps(
            message, ensure_ascii=False, separators=(',', ':'), default=str).encode('utf-8')
    except (TypeError, ValueError) as exc:
        raise ProtocolError(f'消息无法序列化: {exc}') from exc
    if len(payload) > MAX_FRAME_SIZE:
        raise ProtocolError(f'消息过大: {len(payload)} > {MAX_FRAME_SIZE}')
    return struct.pack('>I', len(payload)) + payload


def unpack_messages(buffer):
    """从字节缓冲区解析所有完整消息，返回 (messages, remaining_buffer)。"""
    if not isinstance(buffer, (bytes, bytearray)):
        raise ProtocolError('缓冲区必须是 bytes')
    data = bytes(buffer)
    messages = []
    offset = 0
    total = len(data)
    while total - offset >= HEADER_SIZE:
        length = struct.unpack('>I', data[offset:offset + HEADER_SIZE])[0]
        if length <= 0 or length > MAX_FRAME_SIZE:
            raise ProtocolError(f'非法帧长度: {length}')
        frame_end = offset + HEADER_SIZE + length
        if total < frame_end:
            break
        payload = data[offset + HEADER_SIZE:frame_end]
        try:
            message = json.loads(payload.decode('utf-8'))
        except (UnicodeDecodeError, ValueError) as exc:
            raise ProtocolError(f'JSON 解析失败: {exc}') from exc
        validate_message(message)
        messages.append(message)
        offset = frame_end
    return messages, data[offset:]


def _recv_exact(sock, size):
    chunks = []
    remaining = size
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise ConnectionError('连接已关闭')
        chunks.append(chunk)
        remaining -= len(chunk)
    return b''.join(chunks)


def recv_message(sock):
    """阻塞读取一条完整消息（用于握手或简单客户端）。"""
    header = _recv_exact(sock, HEADER_SIZE)
    length = struct.unpack('>I', header)[0]
    if length <= 0 or length > MAX_FRAME_SIZE:
        raise ProtocolError(f'非法帧长度: {length}')
    payload = _recv_exact(sock, length)
    try:
        message = json.loads(payload.decode('utf-8'))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ProtocolError(f'JSON 解析失败: {exc}') from exc
    return validate_message(message)


def send_message(sock, message, send_lock=None):
    """发送一条消息；可选 send_lock 保证多线程发送不交错。"""
    data = pack_message(message)
    if send_lock is not None:
        with send_lock:
            sock.sendall(data)
    else:
        sock.sendall(data)


def make_error(code, message, request_id=None):
    payload = {'type': 'error', 'code': code, 'message': message}
    if request_id is not None:
        payload['request_id'] = request_id
    return payload


def make_ping(server_time=None, request_id=None):
    payload = {'type': 'ping', 'server_time': server_time}
    if request_id is not None:
        payload['request_id'] = request_id
    return payload


def make_pong(server_time=None, request_id=None):
    payload = {'type': 'pong', 'server_time': server_time}
    if request_id is not None:
        payload['request_id'] = request_id
    return payload
