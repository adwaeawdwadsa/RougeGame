# -*- coding: utf-8 -*-
"""无头专用联机服务端（可部署到云服务器）。

示例：
    python dedicated_server.py --host 0.0.0.0 --port 7777 \
        --room-code ABC123 --password 1234 --max-players 4

特点：
- 不创建 pygame 窗口，使用权威 GameState 与 GameServer；
- 支持房间码/密码/人数/回合倒计时/自动开局；
- 第一个连接的玩家成为房主，可在游戏大厅内开始游戏、踢人、修改密码；
- 全员准备后若启用 --auto-start 会自动开始游戏。
"""
import argparse
import os
import signal
import sys
import time

# 无头环境兜底，避免依赖图形/音频设备
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

from game_state import GameState  # noqa: E402
from net.server import GameServer  # noqa: E402


def build_parser():
    parser = argparse.ArgumentParser(description='肉鸽RPG 无头联机服务端')
    parser.add_argument('--host', default='0.0.0.0', help='监听地址（默认 0.0.0.0）')
    parser.add_argument('--port', type=int, default=7777, help='监听端口（默认 7777）')
    parser.add_argument('--room-code', default='', help='房间码（留空则随机生成）')
    parser.add_argument('--password', default='', help='房间密码（留空表示无密码）')
    parser.add_argument('--max-players', type=int, default=4, help='最大玩家数（默认 4）')
    parser.add_argument('--turn-time-limit', type=float, default=30.0,
                        help='联机战斗每回合倒计时秒数（默认 30）')
    parser.add_argument('--client-timeout', type=float, default=30.0,
                        help='客户端心跳超时秒数（默认 30）')
    parser.add_argument('--heartbeat-interval', type=float, default=10.0,
                        help='心跳间隔秒数（默认 10）')
    parser.add_argument('--difficulty', default='normal',
                        choices=['easy', 'normal', 'hard'], help='游戏难度')
    parser.add_argument('--game-mode', default='normal',
                        choices=['normal', 'endless', 'chaos'], help='游戏模式')
    parser.add_argument('--floor', type=int, default=1, help='起始层数（默认 1）')
    parser.add_argument('--no-auto-start', action='store_true',
                        help='关闭全员准备后自动开始游戏')
    parser.add_argument('--log-commands', action='store_true',
                        help='在控制台输出每条命令结果')
    return parser


def create_headless_state(args):
    gs = GameState()
    gs.state = 'multiplayer_lobby'
    gs.active_menu = None
    gs.in_village = False
    gs.dungeon_floor = max(1, int(args.floor or 1))
    gs.game_mode = args.game_mode or 'normal'
    gs.settings['difficulty'] = args.difficulty or 'normal'
    gs.mp_dedicated = True
    try:
        gs.refresh_shop()
    except Exception:
        pass
    return gs


def main(argv=None):
    args = build_parser().parse_args(argv)
    gs = create_headless_state(args)

    def _on_client_event(event_name, info):
        info = info or {}
        name = info.get('name') or info.get('player_id') or '玩家'
        if event_name == 'joined':
            tag = '（房主）' if info.get('is_owner') else ''
            print(f"[房间] {name}{tag} 加入，当前玩家 {len(server.get_players())} 人", flush=True)
        elif event_name == 'left':
            print(f"[房间] 玩家 {info.get('player_id')} 离开", flush=True)
        elif event_name == 'ready':
            state = '已准备' if info.get('ready') else '取消准备'
            print(f"[房间] {name} {state}", flush=True)

    def _on_command_result(result):
        if args.log_commands:
            print(f"[命令] ok={result.ok} code={result.code} msg={result.message}", flush=True)

    server = GameServer(
        gs,
        host=args.host,
        port=args.port,
        room_code=args.room_code or None,
        max_clients=args.max_players,
        password=args.password,
        heartbeat_interval=args.heartbeat_interval,
        client_timeout=args.client_timeout,
        turn_time_limit=args.turn_time_limit,
        dedicated=True,
        auto_start=not args.no_auto_start,
        on_client_event=_on_client_event,
        on_command_result=_on_command_result,
    )
    server.start()
    stop_flag = {'stop': False}

    def _request_stop(signum=None, frame=None):
        stop_flag['stop'] = True

    try:
        signal.signal(signal.SIGINT, _request_stop)
        signal.signal(signal.SIGTERM, _request_stop)
    except Exception:
        pass

    print("=" * 56, flush=True)
    print("肉鸽RPG 无头联机服务端已启动", flush=True)
    print(f"监听地址: {args.host}:{server.port}", flush=True)
    print(f"房间码:   {server.room_code}", flush=True)
    print(f"房间密码: {args.password if args.password else '无'}", flush=True)
    print(f"最大人数: {args.max_players}", flush=True)
    print(f"回合倒计时: {args.turn_time_limit:g} 秒", flush=True)
    print(f"自动开局: {'开启（全员准备后自动开始）' if not args.no_auto_start else '关闭（由房主开始）'}",
          flush=True)
    try:
        from save_manager import MP_SAVE_DIR
        print(f"联机存档目录: {MP_SAVE_DIR}", flush=True)
    except Exception:
        pass
    print("客户端在「联机游戏 → 加入房间」填写上方公网地址/端口/房间码即可加入", flush=True)
    print("按 Ctrl+C 停止服务端", flush=True)
    print("=" * 56, flush=True)

    try:
        while not stop_flag['stop'] and getattr(server, '_running', False):
            time.sleep(0.5)
    finally:
        server.stop()
        print("服务端已停止", flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
