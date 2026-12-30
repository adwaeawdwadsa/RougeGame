# -*- coding: utf-8 -*-
"""联机大厅保存服务器功能测试：本地保存、去重、表单自动填充、快速加入入口与界面按钮。"""
import os
import tempfile
import unittest

from tests.helpers import ensure_screen, make_game

import mp_servers
from action_dispatch import dispatch_action, get_multiplayer_menu_options
from game_state import GameState
from multiplayer_session import handle_class_selected
from ui import UIRenderer


class SavedServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_file = mp_servers.MP_SERVERS_FILE
        mp_servers.MP_SERVERS_FILE = os.path.join(self.tmp.name, 'config', 'mp_servers.json')

    def tearDown(self):
        mp_servers.MP_SERVERS_FILE = self.old_file
        self.tmp.cleanup()

    def test_save_dedup_and_persist(self):
        ok, entry = mp_servers.save_server('mcxzll.cn', '7778', room_code='abc123',
                                           password='1234', player_name='小明', class_name='priest')
        self.assertTrue(ok, entry)
        self.assertEqual(entry['room_code'], 'ABC123')
        self.assertEqual(mp_servers.get_last_server()['host'], 'mcxzll.cn')

        # 相同服务器再次保存：不重复，移到最前并更新字段
        mp_servers.save_server('other.example', '7777', room_code='ZZZ999')
        mp_servers.save_server('mcxzll.cn', '7778', room_code='ABC123', password='5678')
        servers = mp_servers.list_saved_servers()
        self.assertEqual(len(servers), 2)
        self.assertEqual(servers[0]['host'], 'mcxzll.cn')
        self.assertEqual(servers[0]['password'], '5678')

        # 空主机地址拒绝保存
        ok, msg = mp_servers.save_server('   ', '7777')
        self.assertFalse(ok)
        self.assertIn('不能为空', msg)

    def test_join_form_save_button_and_prefill(self):
        gs = make_game(0)
        gs.state = 'multiplayer_join'
        gs.mp_host_address = 'mcxzll.cn'
        gs.mp_port = '7778'
        gs.mp_room_input = 'ABC123'
        gs.mp_room_password_input = '1234'
        gs.mp_player_name = '小明'
        gs.mp_client_class = 'priest'
        dispatch_action('mp_save_server', gs, None, None, None)
        self.assertEqual(gs.mp_saved_servers[0]['host'], 'mcxzll.cn')
        self.assertIn('已保存服务器', gs.mp_notice_text)

        # 选择职业进入加入表单时自动填充上次保存的服务器
        gs2 = GameState()
        gs2.multiplayer_pending_role = 'client'
        handle_class_selected(gs2, 'warrior')
        self.assertEqual(gs2.state, 'multiplayer_join')
        self.assertEqual(gs2.mp_host_address, 'mcxzll.cn')
        self.assertEqual(gs2.mp_port, '7778')
        self.assertEqual(gs2.mp_room_input, 'ABC123')
        self.assertEqual(gs2.mp_room_password_input, '1234')
        self.assertEqual(gs2.mp_client_class, 'warrior')

    def test_menu_quick_join_option_and_notice(self):
        gs = make_game(0)
        actions = [a for _, a, _ in get_multiplayer_menu_options(gs)]
        self.assertNotIn('mp_quick_join', actions)
        self.assertEqual(actions[-1], 'mp_back')

        dispatch_action('mp_quick_join', gs, None, None, None)
        self.assertIn('还没有保存过服务器', gs.mp_notice_text)

        mp_servers.save_server('127.0.0.1', '1', room_code='ABC123')
        gs.mp_saved_servers = mp_servers.list_saved_servers()
        actions = [a for _, a, _ in get_multiplayer_menu_options(gs)]
        self.assertIn('mp_quick_join', actions)

    def test_ui_renders_save_server_and_quick_join(self):
        gs = make_game(0)
        mp_servers.save_server('mcxzll.cn', '7778', room_code='ABC123')
        gs.mp_saved_servers = mp_servers.list_saved_servers()
        for size in ((800, 600), (1024, 600), (1280, 720)):
            screen = ensure_screen(size)
            renderer = UIRenderer(screen)
            gs.state = 'multiplayer_join'
            renderer.render(gs, 0.016, 60)
            actions = {b['action']: b['rect'] for b in renderer.buttons}
            self.assertIn('mp_save_server', actions, size)
            for rect in actions.values():
                self.assertGreaterEqual(rect.left, 0, (size, rect))
                self.assertGreaterEqual(rect.top, 0, (size, rect))
                self.assertLessEqual(rect.right, size[0], (size, rect))
                self.assertLessEqual(rect.bottom, size[1], (size, rect))
            self.assertFalse(actions['mp_save_server'].colliderect(actions['mp_connect']), size)
            self.assertFalse(actions['mp_save_server'].colliderect(actions['mp_back']), size)

            gs.state = 'multiplayer_menu'
            renderer.render(gs, 0.016, 60)
            actions = {b['action']: b['rect'] for b in renderer.buttons}
            self.assertIn('mp_quick_join', actions, size)


if __name__ == '__main__':
    unittest.main()
