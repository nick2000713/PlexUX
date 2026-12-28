"""python3 pkc/tests/test_direct.py  (after pkc/build.py: reads dist/plugin.video.plexkodiconnect)

PlexUX starts a video through a socket, and the Python that Kodi starts for it gets the prepared answer there.
"""
import importlib.util
import os
import sys
import threading
import time
import types
import unittest

ADDON = os.environ.get('PKC') or os.path.join(os.path.dirname(__file__), '..', '..', 'dist', 'plugin.video.plexkodiconnect')
RESOLVED = []


def load():
    def module(name, **attributes):
        m = types.ModuleType(name)
        m.__dict__.update(attributes)
        sys.modules[name] = m
        return m

    class ListItem:
        def __init__(self, **k):
            self.label, self.path = k.get('label'), k.get('path')

        def __getattr__(self, name):
            return lambda *a, **k: None
    module('xbmcgui', ListItem=ListItem)
    module('xbmcplugin', setResolvedUrl=lambda *a: RESOLVED.append(a))

    class Task:
        def __init__(self):
            pass
    threader = types.SimpleNamespace(tasks=[], addTasksToFront=lambda tasks: [threading.Thread(target=t.run).start() for t in tasks])
    app = module('pkcd.app', CONN=types.SimpleNamespace(online=True), ACCOUNT=types.SimpleNamespace(authenticated=True),
                 PLAYSTATE=types.SimpleNamespace(item=None))
    root = module('pkcd', app=app, backgroundthread=module('pkcd.backgroundthread', Task=Task, BGThreader=threader),
                  playback=module('pkcd.playback'), playback_starter=module('pkcd.playback_starter'))
    root.__path__ = []
    out = []
    for name in ('direct_client', 'direct'):
        spec = importlib.util.spec_from_file_location('pkcd.' + name, os.path.join(ADDON, 'resources/lib', name + '.py'))
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        setattr(root, name, m)
        spec.loader.exec_module(m)
        out.append(m)
    return out


CLIENT, D = load()
CLIENT.ADDRESS = '\0plexkodiconnect-test-%d' % os.getpid()
DATA = {'label': 'x', 'label2': None, 'path': 'http://pms/1', 'info': {}, 'stream_info': [], 'art': {}, 'property': {}, 'subtitles': [],
        'contextmenu': None}
QUERY = '?mode=play&plex_id=7&plex_type=episode&filename=a b'


class DirectTests(unittest.TestCase):
    def setUp(self):
        self.started, self.resolve = [], lambda item: types.SimpleNamespace(data=DATA)
        RESOLVED.clear()

        def start(plex_id, plex_type, resume, announce):
            self.started.append((plex_id, plex_type, resume))
            announce(types.SimpleNamespace(plex_id=plex_id))
        D.playback.start = start
        D.playback.resolve_item = lambda item: self.resolve(item)
        D.app.CONN.online, D.app.PLAYSTATE.item, D.Prepared.current = True, None, None
        self.listener = D.Listener()
        self.listener.open()
        self.addCleanup(self.close)

    def close(self):
        self.listener.close()
        self.listener.join(2)
        self.assertFalse(self.listener.is_alive())

    def order(self, text='PLAY 7 episode 1'):
        answer = CLIENT.ask(text)
        time.sleep(0.05)
        return answer

    def test_start_and_prepared_answer(self):
        self.assertEqual(self.order(), b'ok')
        self.assertEqual(self.started, [(7, 'episode', True)])
        self.assertTrue(CLIENT.play(3, QUERY))
        self.assertEqual((RESOLVED[0][:2], RESOLVED[0][2].path), ((3, True), 'http://pms/1'))
        self.assertEqual(D.app.PLAYSTATE.item.plex_id, 7)
        self.assertFalse(CLIENT.play(3, QUERY))                  # only once

    def test_kodi_asks_before_the_answer_is_ready(self):
        self.resolve = lambda item: time.sleep(0.4) or types.SimpleNamespace(data=DATA)
        self.order()
        self.assertTrue(CLIENT.play(3, QUERY))
        self.assertTrue(RESOLVED[0][1])

    def test_user_cancelled(self):
        self.resolve = lambda item: None
        self.order()
        self.assertTrue(CLIENT.play(3, QUERY))
        self.assertIs(RESOLVED[0][1], False)

    def test_usual_way_for_everything_not_prepared(self):
        self.assertFalse(CLIENT.play(3, QUERY))                  # nobody started it here
        self.order('PLAY 8 episode 0')
        self.assertFalse(CLIENT.play(3, QUERY))                  # another one
        self.order()
        D.Prepared.current.until = 0
        self.assertFalse(CLIENT.play(3, QUERY))                  # long ago
        self.resolve = lambda item: 1 / 0
        with self.assertLogs('PLEX.direct', 'WARNING'):
            self.order()
        self.assertFalse(CLIENT.play(3, QUERY))
        self.assertFalse(CLIENT.play(-1, QUERY))
        self.assertFalse(CLIENT.play(3, ''))
        self.assertEqual(RESOLVED, [])

    def test_offline_and_nonsense(self):
        D.app.CONN.online = False
        self.assertEqual(self.order(), b'no')
        D.app.CONN.online = True
        self.assertEqual(self.order('COMMAND RESET-PKC'), b'no')
        self.assertEqual(self.started, [])

    def test_nobody_listens(self):
        self.listener.close()
        self.assertEqual(CLIENT.ask('PLAY 7 episode 1'), b'')


if __name__ == '__main__':
    unittest.main()
