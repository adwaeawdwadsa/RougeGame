# -*- coding: utf-8 -*-
"""多人联机聊天框功能测试。"""
import time
import unittest

import pygame

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from main import (handle_chat_input_keydown, handle_text_editing_event,
                  handle_text_input_event, is_chat_open_key)
from events import EventSystem
from game_commands import apply_command
from game_state import GameState
from multiplayer_session import connect_client, start_host, start_multiplayer_game
from ui import UIRenderer


def _wait_until(predicate, timeout=5.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class MultiplayerChatTests(unittest.TestCase):
    def setUp(self):
        self._servers = []
        self._clients = []

    def tearDown(self):
        for client in self._clients:
            try:
                client.close()
            except Exception:
                pass
        for server in self._servers:
            try:
                server.stop()
            except Exception:
                pass

    def _make_coop(self):
        gs = make_game(0)
        gs.add_player('player_2', char_class='priest', name='牧师队友')
        gs.state = 'game'
        return gs, gs.player, gs.players['player_2']

    def _setup_session(self):
        gs = make_game(0)
        gs.state = 'game'
        server = start_host(gs, host='127.0.0.1', port=0, max_clients=2)
        self._servers.append(server)
        guest_state = GameState(event_system=EventSystem())
        client = connect_client(guest_state, '127.0.0.1', server.port, server.room_code,
                                name='客机玩家', class_name='priest')
        self._clients.append(client)
        client.set_ready(True)
        self.assertTrue(_wait_until(lambda: all(p.get('ready') for p in server.get_players())))
        self.assertTrue(start_multiplayer_game(gs))
        self.assertTrue(_wait_until(lambda: guest_state.state == 'game'))
        return gs, server, guest_state, client

    def test_chat_send_command_validation(self):
        gs = make_game(0)
        res = apply_command(gs, {'type': 'chat_send', 'text': 'hi'})
        self.assertFalse(res.ok)
        self.assertEqual(res.code, 'not_multiplayer')
        gs, host, ally = self._make_coop()
        res = apply_command(gs, {'type': 'chat_send', 'text': '   '}, actor_id='player')
        self.assertFalse(res.ok)
        self.assertEqual(res.code, 'empty_message')
        res = apply_command(gs, {'type': 'chat_send', 'text': '  你好 世界  '}, actor_id='player')
        self.assertTrue(res.ok, res.message)
        self.assertEqual(len(gs.chat_messages), 1)
        msg = gs.chat_messages[0]
        self.assertEqual(msg['sender'], 'player')
        self.assertEqual(msg['name'], host.name)
        self.assertEqual(msg['text'], '你好 世界')
        # 超长消息截断为 80 字
        apply_command(gs, {'type': 'chat_send', 'text': 'a' * 200}, actor_id='player_2')
        self.assertEqual(len(gs.chat_messages[-1]['text']), 80)
        self.assertEqual(gs.chat_messages[-1]['sender'], 'player_2')

    def test_chat_history_capped_at_50(self):
        gs, host, ally = self._make_coop()
        for i in range(60):
            apply_command(gs, {'type': 'chat_send', 'text': f'm{i}'}, actor_id='player')
        self.assertEqual(len(gs.chat_messages), 50)
        self.assertEqual(gs.chat_messages[-1]['text'], 'm59')
        self.assertEqual(gs.chat_messages[0]['text'], 'm10')

    def test_chat_input_dispatch_flow(self):
        gs, host, ally = self._make_coop()
        self.assertTrue(dispatch_action('chat_open', gs, None, None, None))
        self.assertTrue(gs.chat_input_active)
        self.assertEqual(gs.chat_input_text, '')
        gs.chat_input_text = '大家好'
        self.assertTrue(dispatch_action('chat_send', gs, None, None, None))
        self.assertFalse(gs.chat_input_active)
        self.assertEqual(gs.chat_input_text, '')
        self.assertEqual(gs.chat_messages[-1]['text'], '大家好')
        # 空消息发送只关闭输入框, 不产生记录
        dispatch_action('chat_open', gs, None, None, None)
        gs.chat_input_text = '   '
        dispatch_action('chat_send', gs, None, None, None)
        self.assertFalse(gs.chat_input_active)
        self.assertEqual(len(gs.chat_messages), 1)
        # 取消输入
        dispatch_action('chat_open', gs, None, None, None)
        gs.chat_input_text = '未发送'
        dispatch_action('chat_cancel', gs, None, None, None)
        self.assertFalse(gs.chat_input_active)
        self.assertEqual(gs.chat_input_text, '')
        self.assertEqual(len(gs.chat_messages), 1)
        # 弹窗/非游戏状态时不能打开聊天
        gs.active_menu = 'room_select'
        dispatch_action('chat_open', gs, None, None, None)
        self.assertFalse(gs.chat_input_active)
        gs.active_menu = None
        gs.state = 'inventory'
        dispatch_action('chat_open', gs, None, None, None)
        self.assertFalse(gs.chat_input_active)

    def test_chat_blocked_single_player(self):
        gs = make_game(0)
        gs.state = 'game'
        dispatch_action('chat_open', gs, None, None, None)
        self.assertFalse(gs.chat_input_active)
        self.assertTrue(any('单人' in m[0] for m in gs.log_messages))

    def test_network_chat_sync_both_directions(self):
        gs, server, guest_state, client = self._setup_session()
        host = gs.player
        # 客机发送
        res = client.send_command({'type': 'chat_send', 'text': '客机报到'}, timeout=5.0)
        self.assertTrue(res.ok, res.message)
        self.assertEqual(gs.chat_messages[-1]['text'], '客机报到')
        self.assertEqual(gs.chat_messages[-1]['sender'], client.actor_id)
        self.assertTrue(_wait_until(
            lambda: any(m.get('text') == '客机报到'
                        for m in guest_state.chat_messages)))
        # 主机通过 UI 派发发送
        dispatch_action('chat_open', gs, None, None, None)
        gs.chat_input_text = '主机收到'
        dispatch_action('chat_send', gs, None, None, None)
        self.assertTrue(_wait_until(
            lambda: any(m.get('text') == '主机收到' for m in guest_state.chat_messages)))
        host_msg = next(m for m in guest_state.chat_messages if m.get('text') == '主机收到')
        self.assertEqual(host_msg['sender'], 'player')
        self.assertEqual(host_msg['name'], host.name)
        # 新加入或重连后的聊天记录会随快照同步
        self.assertEqual(len(guest_state.chat_messages), len(gs.chat_messages))

    def test_battle_chat_key_does_not_conflict_with_enter_action(self):
        from types import SimpleNamespace
        gs, host, ally = self._make_coop()
        gs.mp_server = SimpleNamespace(_running=True)
        gs.battle_active = True
        gs.active_menu = 'action'
        enter_ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode='\r')
        t_ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t, unicode='t')
        # 战斗中 Enter 必须留给行动菜单，T 用来打开聊天
        self.assertFalse(is_chat_open_key(gs, enter_ev))
        self.assertTrue(is_chat_open_key(gs, t_ev))
        # 探索状态 Enter/T 都可以打开聊天
        gs.battle_active = False
        gs.active_menu = None
        self.assertTrue(is_chat_open_key(gs, enter_ev))
        self.assertTrue(is_chat_open_key(gs, t_ev))
        # 弹层菜单/单人模式不触发
        gs.active_menu = 'room_select'
        self.assertFalse(is_chat_open_key(gs, t_ev))
        single = make_game(0)
        single.state = 'game'
        self.assertFalse(is_chat_open_key(single, t_ev))

    def test_chat_ime_composition_and_commit(self):
        gs, host, ally = self._make_coop()
        dispatch_action('chat_open', gs, None, None, None)
        self.assertTrue(gs.chat_input_active)
        # 输入法组合阶段：显示临时文本，回车不发送
        handle_text_editing_event(gs, pygame.event.Event(pygame.TEXTEDITING, text='nihao',
                                                         start=0, length=5))
        self.assertEqual(gs.chat_ime_text, 'nihao')
        self.assertTrue(gs.chat_ime_active)
        handle_chat_input_keydown(gs, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
                                  None, None, None)
        self.assertTrue(gs.chat_input_active)
        self.assertEqual(len(gs.chat_messages), 0)
        # 输入法提交中文：写入输入框并清除组合状态
        handle_text_input_event(gs, pygame.event.Event(pygame.TEXTINPUT, text='你好'))
        self.assertEqual(gs.chat_input_text, '你好')
        self.assertEqual(gs.chat_ime_text, '')
        self.assertFalse(gs.chat_ime_active)
        # 提交后立刻来的回车只用于上屏，不立即发送
        handle_chat_input_keydown(gs, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
                                  None, None, None)
        self.assertTrue(gs.chat_input_active)
        # 超过防抖窗口后回车正常发送
        gs.chat_last_textinput_ts = pygame.time.get_ticks() - 500
        handle_chat_input_keydown(gs, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
                                  None, None, None)
        self.assertFalse(gs.chat_input_active)
        self.assertEqual(gs.chat_messages[-1]['text'], '你好')

    def test_join_form_and_password_support_chinese_ime(self):
        gs = make_game(0)
        gs.state = 'multiplayer_join'
        gs.mp_join_field = 3
        gs.mp_player_name = ''
        handle_text_editing_event(gs, pygame.event.Event(pygame.TEXTEDITING, text='xiaoming',
                                                         start=0, length=8))
        self.assertEqual(gs.mp_join_ime_text, 'xiaoming')
        handle_text_input_event(gs, pygame.event.Event(pygame.TEXTINPUT, text='小明'))
        self.assertEqual(gs.mp_player_name, '小明')
        self.assertEqual(gs.mp_join_ime_text, '')
        # 端口输入框只接受数字
        gs.mp_join_field = 1
        gs.mp_port = ''
        handle_text_input_event(gs, pygame.event.Event(pygame.TEXTINPUT, text='77a7b'))
        self.assertEqual(gs.mp_port, '777')
        # 房间密码模态框支持输入法预览与提交
        gs.state = 'multiplayer_lobby'
        gs.mp_password_modal_active = True
        gs.mp_password_input = ''
        handle_text_editing_event(gs, pygame.event.Event(pygame.TEXTEDITING, text='mi',
                                                         start=0, length=2))
        self.assertEqual(gs.mp_password_ime_text, 'mi')
        handle_text_input_event(gs, pygame.event.Event(pygame.TEXTINPUT, text='密'))
        self.assertEqual(gs.mp_password_input, '密')
        self.assertEqual(gs.mp_password_ime_text, '')

    def test_chat_overlay_renders(self):
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs, host, ally = self._make_coop()
            gs.chat_messages = [
                {'sender': 'player', 'name': host.name, 'text': '大家好，这是联机聊天测试消息', 'time': 0},
                {'sender': 'player_2', 'name': ally.name, 'text': '收到！', 'time': 0},
            ]
            renderer.render(gs, 0.016, 60)
            gs.chat_input_active = True
            gs.chat_input_text = '正在输入'
            gs.chat_ime_text = 'nihao'
            renderer.render(gs, 0.016, 60)
            self.assertIsNotNone(renderer.chat_input_rect, size)
            self.assertIsNotNone(renderer.screen, size)


if __name__ == '__main__':
    unittest.main()
