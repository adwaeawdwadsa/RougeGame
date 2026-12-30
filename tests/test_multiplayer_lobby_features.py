# -*- coding: utf-8 -*-
"""联机大厅房主管理（踢人/密码/复制/成员信息）与大厅聊天回归测试。"""
import time
import unittest

from tests.helpers import ensure_screen, make_game

from action_dispatch import dispatch_action
from multiplayer_session import (connect_client, start_host, stop_session)
from net import NetworkError
from ui import UIRenderer


def _wait_until(predicate, timeout=3.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


class LobbyFeatureTests(unittest.TestCase):
    def setUp(self):
        self._clients = []
        self._gs = None

    def tearDown(self):
        for client in self._clients:
            try:
                client.close()
            except Exception:
                pass
        if self._gs is not None:
            stop_session(self._gs)

    def _start_host(self, password=''):
        gs = make_game(0)
        gs.state = 'multiplayer_lobby'
        gs.multiplayer_role = 'host'
        gs.local_player_id = 'player'
        start_host(gs, host='127.0.0.1', port=0, max_clients=3, password=password)
        self._gs = gs
        return gs, gs.mp_server

    def _join(self, gs, server, name='队友', password=''):
        guest_state = make_game(0)
        guest_state.state = 'multiplayer_lobby'
        guest_state.multiplayer_role = 'client'
        client = connect_client(guest_state, '127.0.0.1', server.port, gs.mp_room_code,
                                name=name, class_name='mage', password=password)
        self._clients.append(client)
        self.assertTrue(_wait_until(
            lambda: len(server.get_players()) >= 1))
        return client, guest_state

    def test_password_join_and_host_set_password(self):
        gs, server = self._start_host(password='secret')
        with self.assertRaises(NetworkError) as ctx:
            self._join(gs, server, name='无密码')
        self.assertIn('密码', str(ctx.exception))

        client, guest_state = self._join(gs, server, name='有密码', password='secret')
        self.assertTrue(client.connected)
        self.assertTrue(guest_state.mp_room_has_password)

        # 房主通过模态框修改密码并同步给客户端
        self.assertTrue(dispatch_action('mp_password_open', gs, None, None, None))
        self.assertTrue(gs.mp_password_modal_active)
        gs.mp_password_input = 'newpass'
        self.assertTrue(dispatch_action('mp_password_confirm', gs, None, None, None))
        self.assertFalse(gs.mp_password_modal_active)
        self.assertEqual(server.password, 'newpass')
        self.assertEqual(gs.mp_room_password, 'newpass')
        self.assertTrue(_wait_until(lambda: guest_state.mp_room_has_password))

        # 留空确认可清除密码
        dispatch_action('mp_password_open', gs, None, None, None)
        gs.mp_password_input = ''
        dispatch_action('mp_password_confirm', gs, None, None, None)
        self.assertEqual(server.password, '')
        self.assertFalse(gs.mp_room_has_password)

    def test_host_kick_removes_guest_and_invalidates_token(self):
        gs, server = self._start_host()
        client, guest_state = self._join(gs, server, name='待踢队友')
        old_actor = client.actor_id
        old_token = client.reconnect_token
        self.assertIn(old_actor, gs.players)

        dispatch_action(f'mp_kick_{client.player_id}', gs, None, None, None)
        self.assertTrue(_wait_until(lambda: len(server.get_players()) == 0))
        self.assertNotIn(old_actor, gs.players)
        self.assertTrue(_wait_until(lambda: not client.connected))
        self.assertNotIn(old_token, server._reconnect_tokens)
        self.assertIn('移出', guest_state.mp_notice_text)

    def test_lobby_chat_and_quick_phrases(self):
        gs, server = self._start_host()
        client, guest_state = self._join(gs, server, name='聊天队友')
        self.assertTrue(_wait_until(lambda: len(guest_state.players) >= 2))

        # 大厅打开聊天
        self.assertTrue(dispatch_action('chat_open', gs, None, None, None))
        self.assertTrue(gs.chat_input_active)
        gs.chat_input_text = '大厅你好'
        self.assertTrue(dispatch_action('chat_send', gs, None, None, None))
        self.assertFalse(gs.chat_input_active)
        self.assertTrue(_wait_until(
            lambda: any(m.get('text') == '大厅你好' for m in guest_state.chat_messages)))

        # 快捷短语
        dispatch_action('mp_quick_chat_0', gs, None, None, None)
        self.assertTrue(_wait_until(
            lambda: any(m.get('text') == '大家好' for m in guest_state.chat_messages)))

        # 客机在大厅也能发消息
        self.assertTrue(dispatch_action('chat_open', guest_state, None, None, None))
        guest_state.chat_input_text = '客机报到'
        self.assertTrue(dispatch_action('chat_send', guest_state, None, None, None))
        self.assertTrue(_wait_until(
            lambda: any(m.get('text') == '客机报到' for m in gs.chat_messages)))

    def test_lobby_ui_buttons_bounds_and_modals(self):
        sizes = ((800, 600), (1024, 600), (1280, 720))
        try:
            for size in sizes:
                screen = ensure_screen(size)
                renderer = UIRenderer(screen)
                gs = make_game(0)
                gs.state = 'multiplayer_lobby'
                gs.multiplayer_role = 'host'
                gs.mp_room_code = 'ABC123'
                gs.mp_room_password = 'secret'
                gs.mp_players = [
                    {'player_id': 'player', 'name': '房主', 'actor_id': 'player',
                     'ready': True, 'host': True, 'class_name': 'warrior', 'level': 3},
                    {'player_id': 'player_2', 'name': '队友', 'actor_id': 'player_2',
                     'ready': False, 'host': False, 'class_name': 'mage', 'level': 2},
                ]
                renderer.render(gs, 0.016, 60)
                actions = {b['action'] for b in renderer.buttons}
                self.assertTrue({'mp_start', 'mp_leave', 'chat_open', 'mp_copy_code',
                                 'mp_password_open', 'mp_kick_player_2'} <= actions)
                self._assert_buttons_ok(screen, renderer.buttons)

                # 客户端视角没有踢人/设置密码按钮
                gs.multiplayer_role = 'client'
                gs.local_player_id = 'player_2'
                gs.mp_room_has_password = True
                renderer.render(gs, 0.016, 60)
                actions = {b['action'] for b in renderer.buttons}
                self.assertTrue({'mp_ready', 'mp_leave', 'chat_open', 'mp_copy_code'} <= actions)
                self.assertFalse(any(a.startswith('mp_kick_') for a in actions))
                self.assertNotIn('mp_password_open', actions)
                self._assert_buttons_ok(screen, renderer.buttons)

                # 聊天模态框拦截底层按钮
                gs.chat_input_active = True
                renderer.render(gs, 0.016, 60)
                actions = {b['action'] for b in renderer.buttons}
                self.assertIn('mp_quick_chat_0', actions)
                self.assertNotIn('mp_leave', actions)
                self._assert_buttons_ok(screen, renderer.buttons)
                gs.chat_input_active = False

                # 密码模态框拦截底层按钮
                gs.multiplayer_role = 'host'
                gs.mp_password_modal_active = True
                renderer.render(gs, 0.016, 60)
                actions = {b['action'] for b in renderer.buttons}
                self.assertEqual(actions, {'mp_password_confirm', 'mp_password_cancel'})
                self._assert_buttons_ok(screen, renderer.buttons)
                gs.mp_password_modal_active = False
        finally:
            ensure_screen((1280, 720))

    def _assert_buttons_ok(self, screen, buttons):
        screen_rect = screen.get_rect()
        for button in buttons:
            self.assertTrue(screen_rect.contains(button['rect']), button)
        for i in range(len(buttons)):
            for j in range(i + 1, len(buttons)):
                self.assertFalse(buttons[i]['rect'].colliderect(buttons[j]['rect']),
                                 (buttons[i], buttons[j]))


if __name__ == '__main__':
    unittest.main()
