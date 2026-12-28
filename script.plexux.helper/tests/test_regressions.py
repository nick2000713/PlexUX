import concurrent.futures
import io
import json
import os
import re
import threading
import time
import types
import contextlib
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from kodi_fakes import install

install()
from resources.lib import addonpatch, details, ops, player, plex


class TransitionTests(unittest.TestCase):
    def setUp(self):
        player.HOME.props.clear()
        with patch.object(player, 'release_refresh_rate'):
            self.playback = player.Playback()
        self.target = {'episodeid': 2, 'season': 1, 'episode': 2, 'title': 'Second'}

    def test_overlapping_next_commands_open_episode_once(self):
        entered, release = threading.Event(), threading.Event()
        opened = []

        def open_episode(kind, dbid, resume, cancelled):
            opened.append(dbid)
            entered.set()
            release.wait(2)

        with patch.object(self.playback, '_cover', return_value=player.WaitScreen()), \
                patch.object(self.playback, '_uncover'), patch.object(ops, 'play', side_effect=open_episode):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                first = pool.submit(self.playback._play, 'next', self.target)
                self.assertTrue(entered.wait(1))
                try:
                    second = pool.submit(self.playback._play, 'next', self.target)
                    second.result(timeout=1)
                finally:
                    release.set()
                first.result(timeout=1)
        self.assertEqual(opened, [2])

    def refresh_changes(self, setting):
        changes = []

        def rpc(method, **params):
            if method == 'Settings.GetSettingValue':
                return {'value': setting}
            changes.append(params['value'])
            return {}

        with patch.object(player, 'jsonrpc', side_effect=rpc), \
                patch.object(player, '_hold_file', return_value='/tmp/plexux-refresh-test'):
            player.hold_refresh_rate()
        return changes

    def test_episode_switch_keeps_the_video_rate_through_the_stop(self):
        # 'off' let the old episode's stop return to the GUI's 60 Hz and the next episode then played at it
        self.assertEqual(self.refresh_changes(player.REFRESH_ON_START_STOP), [player.REFRESH_ON_START])

    def test_episode_switch_holds_always_too(self):
        # 'always' also returns to the menu's rate at a stop (the old episode's stop)
        self.assertEqual(self.refresh_changes(player.REFRESH_ALWAYS), [player.REFRESH_ON_START])

    def test_episode_switch_leaves_other_refresh_settings_alone(self):
        for setting in (player.REFRESH_OFF, player.REFRESH_ON_START):
            self.assertEqual(self.refresh_changes(setting), [])

    def test_av_start_keeps_detail_page_waiting_until_transition_finishes(self):
        player.HOME.setProperty('plexux_switching', '9999999999')
        self.playback._switch_lock.acquire()
        try:
            with patch.object(self.playback, '_load'):
                self.playback.onAVStarted()
            self.assertTrue(player.switching())
        finally:
            self.playback._switch_lock.release()

    def test_external_av_start_clears_previous_cards_waiting_deadline(self):
        player.HOME.setProperty('plexux_switching', '9999999999')
        with patch.object(self.playback, '_load'):
            self.playback.onAVStarted()
        self.assertFalse(player.switching())

    def test_failed_start_releases_transition_and_closes_cover(self):
        screen = player.WaitScreen()
        with patch.object(self.playback, '_cover', return_value=screen), \
                patch.object(ops, 'play', side_effect=RuntimeError('cannot open')), \
                patch.object(screen, 'close') as close, patch.object(player, 'release_refresh_rate'):
            try:
                self.playback._play('next', self.target)
            except RuntimeError:
                pass
            self.assertFalse(player.switching())
            close.assert_called_once()

    def test_restore_error_does_not_disable_future_episode_switches(self):
        with patch.object(self.playback, '_play_once'), \
                patch.object(player, 'release_refresh_rate', side_effect=RuntimeError('restore failed')):
            with self.assertRaises(RuntimeError):
                self.playback._play('next', self.target)
        self.assertFalse(self.playback._switch_lock.locked())
        self.assertFalse(player.switching())

    def test_queued_command_from_previous_video_does_not_restart_new_video(self):
        self.playback._session = 1
        with patch.object(ops, 'play') as open_episode:
            self.playback._play('next', self.target, session=0)
        open_episode.assert_not_called()

    def test_external_video_started_while_cover_fades_is_not_replaced(self):
        def cover(target, dark=False):
            self.playback._session += 1
            return player.WaitScreen()

        with patch.object(self.playback, '_cover', side_effect=cover), \
                patch.object(self.playback, '_uncover'), patch.object(ops, 'play') as open_episode:
            self.playback._play('next', self.target, session=0)
        open_episode.assert_not_called()

    def test_stop_during_cover_fade_cancels_episode_start(self):
        def cover(target, dark=False):
            self.playback.playing = False
            self.playback.onPlayBackStopped()
            return player.WaitScreen()

        with patch.object(self.playback, '_cover', side_effect=cover), \
                patch.object(self.playback, '_uncover'), patch.object(ops, 'play') as open_episode:
            self.playback._play('next', self.target)
        open_episode.assert_not_called()

    def test_natural_end_during_cover_fade_still_starts_next_episode(self):
        def cover(target, dark=False):
            self.playback.playing = False
            self.playback.onPlayBackEnded()
            return player.WaitScreen()

        with patch.object(self.playback, '_cover', side_effect=cover), \
                patch.object(self.playback, '_uncover'), patch.object(ops, 'play') as open_episode:
            self.playback._play('next', self.target)
        self.assertEqual(open_episode.call_args_list, [unittest.mock.call('episode', 2, resume=True, cancelled=unittest.mock.ANY)])

    def test_delayed_card_worker_does_not_open_over_a_new_video(self):
        self.playback._session = 1
        with patch.object(player.UpNextCard, 'doModal') as show:
            self.playback._card(self.target, 20, session=0)
        show.assert_not_called()

    def test_stale_upnext_card_cannot_start_an_episode_after_external_switch(self):
        card = player.UpNextCard(episode=self.target, player=self.playback, session=0)
        self.playback._session = 1
        card.onClick(10)
        self.assertNotEqual(card.result, 'play')


class ConnectionTests(unittest.TestCase):
    """Connections to the Plex server stay open: a new one with encryption costs 27 ms each time."""

    def setUp(self):
        import http.server
        test = self
        self.connections, self.asked, self.close = 0, [], False

        class Server(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def setup(self):
                test.connections += 1
                super().setup()

            def do_GET(self):
                test.asked.append(self.path)
                body = b'{"a": 1}'
                self.send_response(404 if 'gone' in self.path else 200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                if test.close:              # what a server does with a connection nobody uses for a while
                    self.close_connection = True

            def log_message(self, *a):
                pass
        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Server)
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.forget)
        self.forget()
        self.use(self.server.server_port)

    @staticmethod
    def forget():
        while plex._idle:
            plex._idle.pop()[1].close()

    @staticmethod
    def use(port):
        plex._conf.update(base=f'http://127.0.0.1:{port}', token='test')

    def test_one_connection_for_all_questions(self):
        for _ in range(5):
            self.assertEqual(plex.request('/x', a='b c'), {'a': 1})
        self.assertEqual((self.connections, self.asked[0]), (1, '/x?a=b+c'))

    def test_one_the_server_has_closed_is_replaced(self):
        self.close = True
        for _ in range(3):
            self.assertEqual(plex.request('/x'), {'a': 1})
            time.sleep(0.05)
        self.assertEqual(len(self.asked), 3)

    def test_an_error_is_an_error_and_the_connection_is_still_good(self):
        with self.assertRaises(OSError) as caught:
            plex.request('/gone', secret='1')
        self.assertEqual(caught.exception.code, 404)
        self.assertNotIn('secret', caught.exception.filename)
        plex.request('/x')
        self.assertEqual(self.connections, 1)

    def test_server_that_does_not_answer(self):
        plex.request('/x')
        self.forget()
        self.use(1)
        with self.assertRaises(OSError):
            plex.request('/x', timeout=1)

    def test_other_server_gets_its_own_connection(self):
        plex.request('/x')
        plex._idle[0] = ('http://elsewhere:1', plex._idle[0][1])
        plex.request('/x')
        self.assertEqual(self.connections, 2)

    def test_address_at_home_is_read_from_the_name(self):
        connection = plex._connect('https://10-0-0-5.abc123.plex.direct:32400', 3)
        with patch.object(plex.socket, 'create_connection') as create:
            connection._create_connection((connection.host, 32400), 3)
        self.assertEqual(create.call_args[0][0], ('10.0.0.5', 32400))
        self.assertEqual(connection.host, '10-0-0-5.abc123.plex.direct', 'the certificate is checked against it')

    def test_before_the_sign_in_nothing_is_remembered(self):
        plex._conf.clear()
        with patch.object(plex, '_pkc_settings', lambda: lambda key: ''), self.assertRaises(OSError):
            plex.request('/x')
        self.assertEqual(plex._conf, {})


class HintTests(unittest.TestCase):
    """A page whose library has not been read yet."""

    def test_first_row_says_it(self):
        from resources.lib import widgets
        self.assertEqual(len(widgets.waiting({'info': 'recent', 'section': '5'})), 1)
        for params in ({'info': 'recent', 'type': 'show'}, {'info': 'continue', 'section': '5'}):
            self.assertEqual(widgets.waiting(params), [])

    def test_ok_on_it_does_nothing(self):
        from resources.lib import actions
        with patch.object(actions, 'jsonrpc', return_value={'ListItem.Property(plexux_hint)': '1'}), \
                patch.object(actions, 'default_select') as select:
            actions.on_select()
        select.assert_not_called()


class MetadataTests(unittest.TestCase):
    def setUp(self):
        # Reset the public module state between fixtures without adding test-only production methods.
        if hasattr(plex, '_metadata_cache'):
            plex._metadata_cache.clear()
        plex._conf.update(base='http://example.invalid', token='test')

    def test_parallel_metadata_consumers_share_one_request(self):
        entered, release = threading.Event(), threading.Event()
        calls = []

        def fetch(base, method, path, headers, timeout):
            calls.append(path)
            entered.set()
            release.wait(1)
            return json.dumps({'MediaContainer': {'Metadata': [{'ratingKey': '7', 'title': 'Show'}]}}).encode()

        with patch.object(plex, '_answer', side_effect=fetch):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                first = pool.submit(plex.metadata, '7')
                self.assertTrue(entered.wait(1))
                second = pool.submit(plex.metadata, '7')
                release.set()
                self.assertEqual(first.result()['title'], 'Show')
                self.assertEqual(second.result()['title'], 'Show')
        self.assertEqual(len(calls), 1)

    def test_successful_metadata_is_reused_without_network(self):
        payload = {'MediaContainer': {'Metadata': [{'ratingKey': '8', 'title': 'Movie'}]}}
        with patch.object(plex, '_answer', side_effect=lambda *a: json.dumps(payload).encode()) as fetch:
            self.assertEqual(plex.metadata('8')['title'], 'Movie')
            self.assertEqual(plex.metadata('8')['title'], 'Movie')
        self.assertEqual(fetch.call_count, 1)

    def test_failed_metadata_does_not_poison_cache(self):
        with patch.object(plex, 'request', side_effect=[OSError('offline'), {'MediaContainer': {'Metadata': [{'ratingKey': '9'}]}}]):
            self.assertEqual(plex.metadata('9'), {})
            self.assertEqual(plex.metadata('9'), {'ratingKey': '9'})

    def test_expired_metadata_is_refetched(self):
        clock = [0]
        with patch.object(plex.time, 'monotonic', side_effect=lambda: clock[0]), \
                patch.object(plex, 'request', side_effect=[{'MediaContainer': {'Metadata': [{'ratingKey': '10', 'userRating': 3}]}},
                                                        {'MediaContainer': {'Metadata': [{'ratingKey': '10', 'userRating': 8}]}}]):
            self.assertEqual(plex.metadata('10')['userRating'], 3)
            clock[0] = 100
            self.assertEqual(plex.metadata('10')['userRating'], 8)

    def test_rating_change_invalidates_cached_rating(self):
        with patch.object(plex, 'request', side_effect=[{'MediaContainer': {'Metadata': [{'ratingKey': '11', 'userRating': 3}]}},
                                                       {}, {'MediaContainer': {'Metadata': [{'ratingKey': '11', 'userRating': 8}]}}]):
            self.assertEqual(plex.metadata('11')['userRating'], 3)
            plex.rate('11', 8)
            self.assertEqual(plex.metadata('11')['userRating'], 8)


def dual_audio(selected):
    """A German + English file like The Mentalist's: German flagged default, Plex selecting `selected`."""
    audio = [{'streamType': 2, 'languageCode': code, 'languageTag': tag, 'selected': tag == selected,
              'default': tag == 'de'} for code, tag in (('ger', 'de'), ('eng', 'en'))]
    return {'Media': [{'Part': [{'Stream': [{'streamType': 1}] + audio}]}]}


class AudioLanguageTests(unittest.TestCase):
    HOLD = '/tmp/plexux-audio-hold-test'

    def setUp(self):
        import os
        if os.path.exists(self.HOLD):
            os.remove(self.HOLD)
        self.setting = 'mediadefault'
        self.calls = []
        self.pick = '0'
        self.patches = [patch.object(ops, '_audio_hold_file', return_value=self.HOLD),
                        patch.object(plex, 'audio_pick', side_effect=lambda: self.pick),
                        patch.object(ops, 'jsonrpc', side_effect=self.rpc),
                        patch.object(ops, 'get', return_value={'file': 'plugin://pkc/?plex_id=5'})]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def rpc(self, method, **params):
        self.calls.append((method, params))
        if method == 'Settings.GetSettingValue':
            return {'value': self.setting}
        if method == 'Settings.SetSettingValue':
            self.setting = params['value']
        return 'OK' if method == 'Player.Open' else {}

    def test_start_opens_the_audio_track_plex_selected(self):
        # PKC's switch 6 s in made Kodi seek back to the first keyframe: start twice, sound ahead
        with patch.object(plex, 'metadata', return_value=dual_audio('en')):
            ops.play('episode', 7, resume=True)
        methods = [(m, p.get('value')) for m, p in self.calls if m in ('Settings.SetSettingValue', 'Player.Open')]
        self.assertEqual(methods, [('Settings.SetSettingValue', 'English'), ('Player.Open', None)])

    def test_language_is_given_back_once_the_item_runs(self):
        with patch.object(plex, 'metadata', return_value=dual_audio('en')):
            ops.play('episode', 7, resume=True)
        ops.release_audio_language(('episode', 3))       # e.g. the old episode or a trailer: not yet
        self.assertEqual(self.setting, 'English')
        ops.release_audio_language(('episode', 7))
        self.assertEqual(self.setting, 'mediadefault')

    def test_quick_second_start_keeps_the_users_setting(self):
        with patch.object(plex, 'metadata', return_value=dual_audio('en')):
            ops.play('episode', 7, resume=True)
            ops.play('episode', 8, resume=True)
        ops.release_audio_language(('episode', 8))
        self.assertEqual(self.setting, 'mediadefault')

    def test_unfinished_start_gives_the_language_back_later(self):
        with patch.object(plex, 'metadata', return_value=dual_audio('en')):
            ops.play('episode', 7, resume=True)
        with patch.object(ops.time, 'time', return_value=ops.time.time() + ops.AUDIO_HOLD_MAX + 1):
            ops.release_audio_language()
        self.assertEqual(self.setting, 'mediadefault')

    def test_nothing_to_choose_leaves_the_setting_alone(self):
        single = {'Media': [{'Part': [{'Stream': [{'streamType': 2, 'languageCode': 'ger', 'selected': True}]}]}]}
        for md in (single, {}):
            with patch.object(plex, 'metadata', return_value=md):
                ops.play('episode', 7, resume=True)
        self.assertEqual(self.setting, 'mediadefault')

    def test_kodi_picks_in_pkc_leaves_the_setting_alone(self):
        self.pick = '1'
        with patch.object(plex, 'metadata', return_value=dual_audio('en')):
            ops.play('episode', 7, resume=True)
        self.assertEqual(self.setting, 'mediadefault')

    def test_failed_open_gives_the_language_back(self):
        def rpc(method, **params):
            return {} if method == 'Player.Open' else self.rpc(method, **params)

        with patch.object(plex, 'metadata', return_value=dual_audio('en')), patch.object(ops, 'jsonrpc', side_effect=rpc):
            ops.play('episode', 7, resume=True)
        self.assertEqual(self.setting, 'mediadefault')

    def test_av_start_releases_the_hold_for_the_started_item(self):
        player.HOME.props.clear()
        with patch.object(player, 'release_refresh_rate'), patch.object(ops, 'release_audio_language'):
            playback = player.Playback()
        item = {'item': {'type': 'episode', 'id': 7, 'tvshowid': -1}}
        with patch.object(player, 'jsonrpc', side_effect=lambda m, **p: [{'playerid': 1, 'type': 'video'}]
                          if m == 'Player.GetActivePlayers' else item), \
                patch.object(ops, 'release_audio_language') as release:
            playback._load(playback._token)
        release.assert_called_once_with(('episode', 7))


class PkcSettingTests(unittest.TestCase):
    def test_audio_pick_follows_pkc_settings_at_every_start(self):
        import xbmcvfs
        text = ['<setting id="audioStreamPick">1</setting>']
        pkc_file = type('File', (), {'__init__': lambda self, path: None, '__enter__': lambda self: self,
                                     '__exit__': lambda self, *exc: False, 'read': lambda self: text[0]})
        with patch.object(xbmcvfs, 'File', pkc_file, create=True):
            self.assertEqual(plex.audio_pick(), '1')
            text[0] = '<setting id="audioStreamPick" default="true">0</setting>'
            self.assertEqual(plex.audio_pick(), '0')
            text[0] = ''                      # never set: PKC's default, Plex
            self.assertEqual(plex.audio_pick(), '0')


class DetailOpeningTests(unittest.TestCase):
    def test_opening_detail_page_does_not_wait_for_plex(self):
        item = {'movieid': 1, 'title': 'Movie', 'file': 'plugin://pkc/?plex_id=7', 'art': {}}
        with patch.object(ops, 'get', return_value=item), patch.object(plex, 'metadata') as network:
            details.open_state({'page': 'movie', 'movieid': 1})
        network.assert_not_called()

    def test_initial_kodi_data_is_reused_by_first_render(self):
        item = {'movieid': 1, 'title': 'Movie', 'cast': [{'name': 'Actor'}]}
        window = details.Details(state={'page': 'movie', 'movieid': 1}, initial_item=item)
        with patch.object(ops, 'get', return_value=item) as fetch:
            self.assertEqual(window.get_item('movie', 1, details.MOVIE_PROPS)['cast'], [{'name': 'Actor'}])
        fetch.assert_not_called()


class CancelledStartTests(unittest.TestCase):
    """A start takes seconds in PlexKodiConnect. Meanwhile the page on top took every key: Back left the page and the video
    came up behind the menus, a second OK queued a second start that ran after the Stop (54 s on 2026-12-27)."""

    def setUp(self):
        self.home = details.HOME
        self.home.props.clear()
        self.page = details.Details(state={'page': 'movie', 'movieid': 1}, initial_item={'title': 'A', 'art': {}, 'file': ''})
        self.page.item = {'title': 'A', 'art': {}, 'file': ''}
        self.sent = []
        self.starts = []
        for patcher in (patch.object(details.versions, 'settle', return_value=True),
                        patch.object(details.threading, 'Thread', side_effect=self.thread),
                        patch.object(self.page, 'getControl', return_value=MagicMock(), create=True),
                        patch.object(details.xbmc, 'getInfoLabel', return_value='', create=True),
                        patch.object(ops, 'local_art', side_effect=lambda url: url),
                        patch.object(ops, 'get', return_value={}),
                        patch.object(ops, 'hold_audio_language'), patch.object(ops, 'release_audio_language'),
                        patch.object(ops, 'jsonrpc', side_effect=self.jsonrpc)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.running = None

    def thread(self, target=None, args=(), **kwargs):
        self.starts.append((target, args))
        return MagicMock()

    def jsonrpc(self, method, **params):
        self.sent.append(method)
        if method == 'Player.GetActivePlayers':
            return [{'playerid': 1, 'type': 'video'}] if self.running else []
        if method == 'Player.GetItem':
            return {'item': {'type': self.running[0], 'id': self.running[1]}}
        return 'OK'

    def press(self, key):
        self.page.onAction(types.SimpleNamespace(getId=lambda: key))

    def test_second_ok_does_not_start_again(self):
        self.page.play('movie', 1, True)
        self.page.play('movie', 1, True)
        self.assertEqual(len(self.starts), 1)

    def test_back_during_the_start_stays_on_the_page_and_sends_nothing(self):
        self.page.play('movie', 1, True)
        with patch.object(self.page, 'close_animated') as leave:
            self.press(details.xbmcgui.ACTION_NAV_BACK)
        leave.assert_not_called()
        self.assertEqual(self.page.getProperty('starting'), '')
        target, args = self.starts[0]
        with patch.object(self.page, '_close_when_playing') as wait:
            target(*args)
        self.assertNotIn('Player.Open', self.sent)
        wait.assert_not_called()

    def test_start_under_way_is_stopped_when_it_comes_up(self):
        ops.play('movie', 1, True)
        ops.cancel_start('movie', 1)
        self.running = ('movie', 1)
        self.assertTrue(ops.stop_cancelled())
        self.assertIn('Player.Stop', self.sent)

    def test_cancel_keeps_looking_while_kodi_opens_the_video(self):
        ops.cancel_start('movie', 1)
        target, args = self.starts[-1]
        self.assertEqual(target, ops.stop_cancelled)
        waits = []

        def tick(seconds):
            waits.append(seconds)
            self.running = [None, ('unknown', None), ('movie', 1)][min(len(waits) - 1, 2)]
            return False
        with patch.object(ops.xbmc, 'Monitor', return_value=types.SimpleNamespace(waitForAbort=tick)):
            self.assertTrue(target(*args))
        self.assertEqual(self.sent.count('Player.Stop'), 1)

    def test_another_video_is_left_alone(self):
        ops.cancel_start('movie', 1)
        self.running = ('episode', 1)
        self.assertFalse(ops.stop_cancelled())
        self.assertNotIn('Player.Stop', self.sent)

    def test_asking_again_wins_over_the_earlier_cancel(self):
        ops.cancel_start('movie', 1)
        ops.play('movie', 1, True)
        self.running = ('movie', 1)
        self.assertFalse(ops.stop_cancelled())

    def test_the_page_can_play_again_after_a_cancel(self):
        self.page.play('movie', 1, True)
        self.press(details.xbmcgui.ACTION_NAV_BACK)
        starts = len(self.starts)
        self.page.play('movie', 1, True)
        self.assertGreater(len(self.starts), starts)

    def test_back_cancels_the_switch_to_another_episode(self):
        from resources.lib import player
        screen = player.WaitScreen()
        screen.onAction(types.SimpleNamespace(getId=lambda: details.xbmcgui.ACTION_NAV_BACK))
        self.assertTrue(screen.cancelled.is_set())

    def hand_over(self, waiting_since, ticks=200):
        from resources.lib import player
        seen, clock = [], [1000.0]
        self.home.setProperty('plexux_page_waiting', str(clock[0] - waiting_since))
        self.home.setProperty('plexux_switching', '1')
        self.home.setProperty(player.IN_PLACE, '1')          # left over from the stop before

        def tick(seconds):
            clock[0] += seconds
            seen.append(self.home.getProperty('plexux_switching'))
            if len(seen) == ticks:
                self.home.setProperty(player.IN_PLACE, '1')
            return False
        with patch.object(player.time, 'time', side_effect=lambda: clock[0]), \
                patch.object(player.xbmc, 'Monitor', return_value=types.SimpleNamespace(waitForAbort=tick)):
            player.Playback._hand_over(MagicMock())
        return seen

    def test_switch_screen_stays_until_the_page_is_back(self):
        seen = self.hand_over(0.2, ticks=9)
        self.assertEqual(len(seen), 9)
        self.assertNotIn('1', seen)                          # the page may go on from the first moment

    def test_switch_screen_does_not_wait_for_a_page_that_is_not_there(self):
        self.assertEqual(self.hand_over(60), [])

    def test_switch_screen_goes_even_if_the_page_never_comes(self):
        self.assertLess(len(self.hand_over(0.2, ticks=10 ** 6)), 70)


class IdleTests(unittest.TestCase):
    """What the service asks Kodi four times a second while nobody does anything."""

    def labels(self, idle, focused, title=('movie', '7')):
        asked = []

        def label(name):
            asked.append(name)
            return title[0] if name.endswith('DBTYPE') else title[1]
        state = {'key': None, 'since': 0.0, 'fetched': None, 'at': details.time.monotonic(), 'busy': False, **focused}
        with patch.dict(details._focused, state), patch.object(details.threading, 'Thread') as thread, \
                patch.object(details.xbmcgui, 'getCurrentWindowId', return_value=10000, create=True), \
                patch.object(details.xbmc, 'getGlobalIdleTime', return_value=idle, create=True), \
                patch.object(details.xbmc, 'getInfoLabel', side_effect=label, create=True):
            details.HOME.props.clear()
            details.colors_prefetch_tick()
            return asked, thread.called, details._focused['key']

    def test_asks_nothing_once_the_title_is_done(self):
        done = {'key': ('movie', 7), 'fetched': ('movie', 7)}
        self.assertEqual(self.labels(30, done)[0], [])

    def test_a_key_press_wakes_it_up(self):
        done = {'key': ('movie', 7), 'fetched': ('movie', 7)}
        self.assertEqual(self.labels(0, done, title=('movie', '8'))[2], ('movie', 8))

    def test_a_title_not_fetched_yet_is_still_fetched_while_idle(self):
        self.assertTrue(self.labels(30, {'key': ('movie', 7), 'since': -100.0})[1])


class UpcomingTests(unittest.TestCase):
    """Down on the controls: the episodes that are left."""

    def open(self, key):
        from resources.lib import upcoming
        playback = types.SimpleNamespace(following=[{'episodeid': 1, 'season': 1}, {'episodeid': 2, 'season': 1}],
                                         isPlayingVideo=lambda: True, play_episode=MagicMock())
        press = types.SimpleNamespace(getId=lambda: key)
        with patch.object(upcoming, 'rows', return_value=[{'id': 1}, {'id': 2}]), \
                patch.object(upcoming.Upcoming, 'doModal', lambda self: self.onAction(press), create=True), \
                patch.object(upcoming.xbmcgui.WindowXMLDialog, 'onAction', lambda *a: None, create=True), \
                patch.object(upcoming.xbmc, 'executebuiltin', create=True) as builtin:
            upcoming.show(playback)
        return [call.args[0] for call in builtin.call_args_list]

    def test_up_returns_to_the_controls_and_back_to_the_video(self):
        self.assertEqual(self.open(3), ['ActivateWindow(videoosd)'])
        self.assertEqual(self.open(92), [])

    def test_hint_on_the_controls_is_short(self):
        from resources.lib import upcoming
        eps = [{'season': 1}, {'season': 1}, {'season': 2}]
        self.assertGreater(len(upcoming.left_text(eps)), len(upcoming.left_text(eps, short=True)))


class SearchIndexTests(unittest.TestCase):
    """The names are read again only when one came or went, not after every stop."""

    def setUp(self):
        import sqlite3
        from resources.lib import search
        self.search = search
        self.db = db = sqlite3.connect(':memory:')
        db.executescript("""
            CREATE TABLE movie (idMovie INTEGER, c00 TEXT, c16 TEXT); CREATE TABLE tvshow (idShow INTEGER, c00 TEXT, c09 TEXT);
            CREATE TABLE episode (idEpisode INTEGER, c00 TEXT); CREATE TABLE actor (actor_id INTEGER, name TEXT);
            CREATE TABLE actor_link (actor_id INTEGER, media_type TEXT);
            INSERT INTO movie VALUES (1, 'Alpha', ''); INSERT INTO actor VALUES (7, 'Ann Lee'), (8, 'Bob Ray');
            INSERT INTO actor_link VALUES (7, 'movie');""")
        self.index = search.Index()
        self.asked = []
        db.set_trace_callback(lambda sql: self.asked.append(sql))

    def prepare(self):
        self.asked.clear()
        self.index.stale = True
        with patch.object(self.search.store, 'connect', lambda: contextlib.nullcontext(self.db)), \
                patch.object(self.search, 'Native', side_effect=OSError):
            self.index.prepare()
        return any('actor_id ||' in sql for sql in self.asked)

    def test_names_are_read_again_only_after_a_change(self):
        limits = dict.fromkeys(self.search.Index.QUERIES, 5)
        self.assertTrue(self.prepare())
        self.assertFalse(self.prepare())
        self.assertEqual(self.index._engine.find('ann', limits)[self.search.PERSON], [7])
        self.db.execute("INSERT INTO actor_link VALUES (8, 'movie')")
        self.assertTrue(self.prepare())
        self.assertEqual(self.index._engine.find('bob', limits)[self.search.PERSON], [8])

    def test_a_new_film_is_still_found(self):
        self.prepare()
        self.db.execute("INSERT INTO movie VALUES (2, 'Beta', '')")
        self.prepare()
        self.assertEqual(self.index._engine.find('beta', dict.fromkeys(self.search.Index.QUERIES, 5))['movie'], [2])


class LongPressTests(unittest.TestCase):
    """Library, long press: Kodi's own menu opened on top of ours, and 'Play' left the library lying over the video."""

    def press(self, dialog, own):
        from resources.lib import actions
        with patch.object(actions.xbmcgui, 'getCurrentWindowDialogId', return_value=dialog, create=True), \
                patch.object(actions, 'info', return_value=own), \
                patch.object(actions.xbmc, 'executebuiltin', create=True) as builtin:
            actions.on_menu()
        return [call.args[0] for call in builtin.call_args_list]

    def test_own_page_gets_a_key_no_list_answers(self):
        self.assertEqual(self.press(13002, '1'), ['Action(Red)'])

    def test_other_script_windows_keep_their_menu(self):
        self.assertEqual(self.press(13002, ''), ['Action(ContextMenu)'])

    def choose(self, kind, item, label, **kwargs):
        from resources.lib import menu
        opened = []
        with patch.object(ops, 'get', return_value=item), patch.object(menu.plex, 'plex_id', return_value=None), \
                patch.object(menu.widgets, 'in_continue', return_value=False), \
                patch.object(ops, 'next_episode', return_value={'episodeid': 5}), \
                patch.object(ops, 'random_episode', return_value=9), \
                patch.object(menu, 'show', side_effect=lambda t, s, entries, **k: [e[0] for e in entries].index(label)):
            menu.item_menu(kind, 1, open_page=lambda what, wanted, start=None: opened.append((what, wanted, start)), **kwargs)
        return opened

    def test_video_starts_from_a_page(self):
        from resources.lib import strings as S
        movie = {'title': 'A', 'resume': {'position': 60}, 'file': ''}
        self.assertEqual(self.choose('movie', movie, S.get(S.RESUME)), [('movie', 1, True)])
        self.assertEqual(self.choose('movie', movie, S.get(S.RESTART)), [('movie', 1, False)])
        show = {'title': 'B', 'episode': 2, 'watchedepisodes': 0, 'file': ''}
        self.assertEqual(self.choose('tvshow', show, S.get(S.PLAY)), [('episode', 5, True)])
        self.assertEqual(self.choose('tvshow', show, S.get(S.SHUFFLE)), [('episode', 9, False)])

    def test_menu_of_a_page_plays_on_that_page(self):
        from resources.lib import strings as S
        played = []
        opened = self.choose('movie', {'title': 'A', 'file': ''}, S.get(S.PLAY), navigate=lambda *a: None,
                             play=lambda *a: played.append(a))
        self.assertEqual((played, opened), ([('movie', 1, True)], []))


class WarmTests(unittest.TestCase):
    """What a page needs is there before it opens: colours of every title, stills of the seasons behind the rows."""

    def setUp(self):
        from resources.lib import warm
        self.warm = warm
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        patcher = patch.object(warm, '_folder', lambda: self.folder)
        patcher.start()
        self.addCleanup(patcher.stop)

    def learn(self, stamp, titles):
        asked = []

        def request(path, **params):
            asked.append(path)
            if path == '/library/sections':
                return {'MediaContainer': {'Directory': [{'key': '8', 'type': 'movie', 'contentChangedAt': stamp},
                                                         {'key': '24', 'type': 'movie', 'contentChangedAt': 1}]}}
            start = params['X-Plex-Container-Start']
            return {'MediaContainer': {'Metadata': titles[start:start + params['X-Plex-Container-Size']]}}
        with patch.object(self.warm.plex, 'request', side_effect=request), \
                patch.object(self.warm.store, 'connect', lambda: contextlib.nullcontext(None)), \
                patch.object(self.warm.store, 'sections', return_value=[(8, 'Filme', 'movie')]):
            self.warm.learn_colours()
        return asked

    @staticmethod
    def title(key, colour):
        return {'ratingKey': str(key), 'UltraBlurColors': {'topLeft': colour, 'topRight': '222222', 'bottomLeft': '333333',
                                                          'bottomRight': '444444'}}

    def test_colours_come_back_for_the_right_title(self):
        self.learn(1, [self.title(12, 'aaaaaa'), {'ratingKey': '13'}, self.title(1, 'bbbbbb')])
        self.assertEqual(self.warm.colours('1')['topLeft'], 'bbbbbb')
        self.assertEqual(self.warm.colours(12), {'topLeft': 'aaaaaa', 'topRight': '222222', 'bottomLeft': '333333'})
        for unknown in ('13', '2', '', None):
            self.assertIsNone(self.warm.colours(unknown))

    def test_all_pages_are_read_and_unchanged_libraries_are_not(self):
        titles = [self.title(n, f'{n:06d}') for n in range(1, 1002)]
        self.assertEqual(self.learn(5, titles).count('/library/sections/8/all'), 3)
        self.assertEqual(self.warm.colours(1001)['topLeft'], '001001')
        self.assertEqual(self.learn(5, titles), ['/library/sections'])
        self.assertIn('/library/sections/8/all', self.learn(6, titles))

    def test_without_any_file(self):
        shutil.rmtree(self.folder)
        self.assertIsNone(self.warm.colours('1'))


class PictureTests(unittest.TestCase):
    """The cast row stayed empty until the internet had answered: only 6 % of the faces were on the box."""

    def setUp(self):
        from resources.lib import warm
        self.warm = warm
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        self.paths = {n: os.path.join(folder, n + '1.db') for n in ('MyVideos', 'Textures')}
        db = sqlite3.connect(self.paths['MyVideos'])
        db.executescript("""CREATE TABLE actor_link (actor_id, media_id, media_type, role, cast_order);
            CREATE TABLE art (media_id, media_type, type, url); CREATE TABLE episode (idEpisode, idShow, idSeason, c13);
            INSERT INTO episode VALUES (50, 3, 9, '1'); INSERT INTO art VALUES (50, 'episode', 'thumb', 'http://still');""")
        for kind, dbid, first in (('movie', 1, 100), ('tvshow', 3, 200), ('movie', 2, 300)):
            for n in range(10):
                db.execute('INSERT INTO actor_link VALUES (?, ?, ?, ?, ?)', (first + n, dbid, kind, '', n))
                db.execute('INSERT INTO art VALUES (?, ?, ?, ?)', (first + n, 'actor', 'thumb', f'http://{first + n}'))
        db.commit()
        db.close()
        cache = sqlite3.connect(self.paths['Textures'])
        cache.execute('CREATE TABLE texture (url)')
        cache.execute("INSERT INTO texture VALUES ('http://101')")
        cache.commit()
        cache.close()
        connection = sqlite3.connect(self.paths['MyVideos'])
        self.addCleanup(connection.close)
        for target, value in (('_database', self.paths.get), ('connect', lambda: contextlib.nullcontext(connection))):
            patcher = patch.object(warm.store, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    @staticmethod
    def entry(kind, dbid):
        return (0, 0, 0, 0, 0, [('setMediaType', kind), ('setDbId', dbid)])

    def missing(self, *gone):
        return self.warm.missing_pictures([self.entry('movie', 1), self.entry('episode', 50)], gone)

    def test_rows_first_then_the_library_and_nothing_twice(self):
        found = self.missing()
        self.assertEqual(found[0], 'http://still')
        self.assertEqual(found[1:16], [f'http://{n}' for n in (100, *range(102, 108), *range(200, 208))])
        self.assertEqual(sorted(found[16:]), [f'http://{n}' for n in range(300, 308)])

    def test_an_address_without_a_picture_is_not_asked_again(self):
        self.assertNotIn('http://300', self.missing('http://300', 'http://100'))
        self.assertNotIn('http://100', self.missing('http://300', 'http://100'))

    def test_little_room_on_the_box(self):
        with patch.object(self.warm, 'ROOM', 1 << 60):
            self.assertEqual(len(self.missing()), 16)


class FirstTitlesTests(unittest.TestCase):
    """A collection opened for the first time stayed empty for 0.4 s, until Kodi had read it."""

    TITLES = [{'type': 'tvshow', 'id': 1, 'sort': 'The Zebra', 'premiered': '2013-04-01'},
              {'type': 'tvshow', 'id': 2, 'sort': 'Apple', 'premiered': '2019-04-01'},
              {'type': 'episode', 'id': 3, 'sort': '', 'premiered': ''},
              {'type': 'tvshow', 'id': 4, 'sort': 'mango', 'premiered': '2013-09-01'}]

    def start(self, key, found=(10, 20, 30, 40), desc=False):
        from resources.lib import library
        with patch.object(library.store, 'connect', lambda: contextlib.nullcontext(None)), \
                patch.object(library.store, 'by_plex_ids', return_value=list(self.TITLES)) as asked:
            return library.Library.start_of(None, {'sort': (key, desc), 'found': found}), asked.called

    def test_in_kodis_order(self):
        self.assertEqual(self.start('titleSort')[0], ['tvshow', [2, 4, 1]])
        self.assertEqual(self.start('originallyAvailableAt')[0], ['tvshow', [4, 1, 2]])

    def test_only_what_can_be_known(self):
        for found, key in ((None, 'titleSort'), ((), 'titleSort'), (range(500), 'titleSort'), ((1,), 'rating')):
            self.assertEqual(self.start(key, found), (None, False))


class OtherLanguageTests(unittest.TestCase):
    """Titles in another language than the server's: the names of genres and the texts of seasons follow."""

    def setUp(self):
        from resources.lib import texts, widgets
        self.texts, self.widgets, self.settings = texts, widgets, {'textLanguage': '', 'textLanguageDone': 'en'}
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        path = os.path.join(folder, 'plex_texts.db')
        db = sqlite3.connect(path)
        db.executescript("""CREATE TABLE genres(language, pms, name, votes); CREATE TABLE texts(guid, language, title, summary);
            INSERT INTO genres VALUES ('en', 'Komödie', 'Action', 1), ('en', 'Komödie', 'Comedy', 90), ('fr', 'Komödie', 'Comédie', 99),
                ('en', 'Abenteuer', 'Adventure', 5), ('en', 'Zeichentrick', 'Animation', 5);
            INSERT INTO texts VALUES ('plex://season/a', 'en', 'Season 1', 'English'), ('plex://season/a', '', 'Staffel 1', 'Deutsch'),
                ('plex://season/b', 'en', 'Season 2', '');""")
        db.close()
        for p in (patch.object(texts.store, '_database', return_value=path),
                  patch.object(plex, 'pkc_setting', side_effect=lambda name: self.settings.get(name, '')),
                  patch.object(widgets, '_texts_path', return_value=os.path.join(folder, 'season_texts'))):
            p.start()
            self.addCleanup(p.stop)

    def test_genres(self):
        server = [{'key': '1', 'title': 'Abenteuer'}, {'key': '2', 'title': 'Komödie'}, {'key': '3', 'title': 'Unbekannt'}, {'key': '4', 'title': 'Zeichentrick'}]
        self.assertEqual([(g['key'], g['title']) for g in self.texts.genres(server)],
                         [('1', 'Adventure'), ('4', 'Animation'), ('2', 'Comedy'), ('3', 'Unbekannt')])
        self.settings['textLanguageDone'] = ''
        self.assertIs(self.texts.genres(server), server)

    def test_without_the_database(self):
        with patch.object(self.texts.store, '_database', side_effect=FileNotFoundError):
            self.assertEqual(self.texts.genres([{'title': 'Abenteuer'}]), [{'title': 'Abenteuer'}])
            self.assertEqual(self.texts.summaries(['plex://season/a']), {})

    def test_season_texts_follow_the_language(self):
        answer = {'MediaContainer': {'Metadata': [{'ratingKey': '7', 'guid': 'plex://season/a', 'summary': 'Deutsch'},
                                                  {'ratingKey': '8', 'guid': 'plex://season/b', 'summary': 'Nur Deutsch'}]}}
        rows = [(0, 0, 0, 0, [('plexux_season', '7')]), (0, 0, 0, 0, [('plexux_season', '8')])]
        with patch.object(self.widgets, 'menu_queries', return_value=['info=recent']), \
                patch.object(self.widgets.rowfile, 'read', return_value=rows), patch.object(plex, 'request', return_value=answer) as asked:
            self.assertTrue(self.widgets.fetch_season_texts())
            self.assertEqual(self.widgets.season_texts(), {'7': 'English', '8': 'Nur Deutsch', 'language': 'en'})
            self.assertFalse(self.widgets.fetch_season_texts())
            self.settings['textLanguageDone'] = ''
            self.assertTrue(self.widgets.fetch_season_texts())
            self.assertEqual(self.widgets.season_texts(), {'7': 'Deutsch', '8': 'Nur Deutsch'})
            self.assertEqual(asked.call_count, 2)

    def test_the_choice_reaches_plexkodiconnect_once(self):
        addon = MagicMock()
        addon.getSetting.side_effect = self.settings.get
        addon.setSetting.side_effect = self.settings.__setitem__
        for version, number, expected in (('3.12.6', 1, ''), ('3.12.6+plexux.2', 0, ''), ('3.12.6+plexux.2', 1, 'en'), ('3.12.6+plexux.2', 1, 'en'),
                                          ('3.12.6+plexux.2', 2, 'de'), ('3.12.6+plexux.2', 0, '')):
            addon.getAddonInfo.return_value = version
            with patch.object(self.texts.xbmcaddon, 'Addon', return_value=addon), patch.object(self.texts.options, 'number', return_value=number), \
                    patch.object(self.texts.xbmc, 'getLanguage', return_value='de'):
                self.texts.apply()
            self.assertEqual(self.settings['textLanguage'], expected)
        self.assertEqual(addon.setSetting.call_count, 3)


class EmptyCastTests(unittest.TestCase):
    def test_the_page_knows_before_the_row_is_emptied(self):
        page, order = MagicMock(), []
        page.setProperty.side_effect = lambda name, value: order.append((name, value))
        page.getControl.return_value.reset.side_effect = lambda: order.append('reset')
        with patch.object(details.xbmcgui, 'ListItem', MagicMock(), create=True):
            details.Details.fill_cast(page, [])
            details.Details.fill_cast(page, [{'name': 'A'}])
        self.assertEqual(order, [('no_cast', '1'), 'reset', ('no_cast', ''), 'reset'])


class VersionTests(unittest.TestCase):
    """A title with several files: PlexUX asks which one, the next episode takes the same kind."""

    def setUp(self):
        from resources.lib import versions
        self.versions, self.folder = versions, tempfile.mkdtemp()
        versions.HOME.props.clear()
        for p in (patch.object(versions, '_store', return_value=os.path.join(self.folder, 'versions.json')),
                  patch.object(plex, 'pkc_setting', return_value='false')):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.folder)

    def file(self, number, resolution, bitrate, **video):
        return {'id': number, 'videoResolution': resolution, 'bitrate': bitrate, 'videoCodec': 'hevc', 'container': 'mkv',
                'duration': 7140384, 'Part': [{'size': 8555148809, 'file': '/data/A film (2014) Bluray.mkv', 'Stream': [
                    {'streamType': 1, **video},
                    {'streamType': 2, 'codec': 'truehd', 'channels': 8, 'language': 'English', 'extendedDisplayTitle': 'English (TrueHD Atmos 7.1)'},
                    {'streamType': 2, 'codec': 'dca', 'profile': 'ma', 'channels': 6, 'language': 'Deutsch'},
                    {'streamType': 3, 'language': 'Deutsch', 'languageCode': 'deu', 'forced': True},
                    {'streamType': 3, 'language': 'English', 'languageCode': 'eng', 'forced': True},
                    {'streamType': 3, 'language': 'English', 'languageCode': 'eng'}]}]}

    def settle(self, key, files, answer=None):
        with patch.object(plex, 'metadata', return_value={'Media': files}), \
                patch.object(self.versions, 'choose', return_value=answer) as asked:
            going = self.versions.settle(key, ask=answer is not None)
        return going, self.versions.HOME.getProperty('plexux_version'), asked

    def test_what_a_file_says_about_itself(self):
        with patch.object(self.versions, 'language', side_effect=lambda code, name: name):
            found = self.versions.describe(self.file(1, '4k', 58200, DOVIPresent=True))
        self.assertEqual((found['picture'], found['size'], found['file']), ('4K  Dolby Vision', '8.6 GB', 'A film (2014) Bluray'))
        self.assertEqual(found['meta'], 'HEVC  ·  58.2 Mbit/s  ·  1 h 59 m  ·  MKV')
        self.assertEqual(found['audio'], 'English TrueHD 7.1 Atmos  ·  Deutsch DTS-HD MA 5.1')
        self.assertRegex(found['subtitles'], r'^Deutsch \(.*\)  ·  English$')       # English has whole ones, too
        self.assertEqual(self.versions.picture(self.file(2, '1080', 1, colorTrc='smpte2084')), ('1080p', 'HDR10'))

    def test_the_answer_reaches_plexkodiconnect(self):
        files = [self.file(1, '4k', 58000, DOVIPresent=True), self.file(2, '1080', 9000)]
        self.assertEqual(self.settle(5, files, 1)[:2], (True, '5:1'))
        self.assertEqual(self.versions.chosen('5'), 1)
        self.assertEqual(self.settle(5, files)[1], '5:1')                  # the start itself does not decide again
        self.assertEqual(self.settle(6, files)[1], '6:1')                  # the next episode: the same kind of file
        self.assertEqual(self.settle(6, files[::-1])[1], '6:1')            # ... which was decided on a moment ago

    def test_back_starts_nothing(self):
        self.assertEqual(self.settle(5, [self.file(1, '4k', 1), self.file(2, '1080', 1)], -1)[:2], (False, ''))

    def test_one_file_is_no_question(self):
        going, told, asked = self.settle(5, [self.file(1, '4k', 1)], 0)
        self.assertEqual((going, told, asked.called), (True, '', False))

    def test_last_file_of_a_title_is_offered_first(self):
        files = [self.file(1, '1080', 9000), self.file(2, '1080', 9100)]
        self.settle(5, files, 1)
        self.settle(7, [self.file(8, '4k', 60000), self.file(9, '1080', 100)], 0)
        self.assertEqual(self.versions.likely('5', files), 1)

    def test_sound_of_the_chosen_file(self):
        german, english = dual_audio('de')['Media'][0], dual_audio('en')['Media'][0]
        self.versions.HOME.setProperty('plexux_version', '5:1')
        with patch.object(plex, 'metadata', return_value={'Media': [german, english]}):
            self.assertEqual(ops.plex_audio_language('plugin://pkc/?plex_id=5'), 'English')
            self.versions.HOME.props.clear()
            self.assertIsNone(ops.plex_audio_language('plugin://pkc/?plex_id=5'))


class GroupTests(unittest.TestCase):
    """Several new episodes are one tile: it says how many, and never stands there without a text."""

    def setUp(self):
        import sqlite3
        self.db = sqlite3.connect(':memory:')
        self.db.executescript("""ATTACH ':memory:' AS plex; CREATE TABLE episode (idEpisode, idShow, idSeason, c13);
            CREATE TABLE tvshow (idShow, c01); CREATE TABLE plex.season (plex_id, kodi_id);
            INSERT INTO tvshow VALUES (1, 'the show'); INSERT INTO plex.season VALUES (700, 10);
            INSERT INTO episode VALUES (1, 1, 10, '1'), (2, 1, 10, '2'), (3, 1, 10, '3');""")

    def item(self, group, plot):
        return {'type': 'episode', 'id': 1, 'season_id': 10, 'show_id': 1, 'plot': plot, 'group': group}

    def test_whole_season_asks_for_the_seasons_text(self):
        from resources.lib import store
        whole, part, empty = store.add_plots(self.db, [self.item([(1, 1), (1, 2), (1, 3)], 'first'),
                                                       self.item([(1, 2), (1, 3)], 'second'), self.item([(1, 2), (1, 3)], '')])
        self.assertEqual((whole['season_key'], whole['plot']), (700, 'first'))
        self.assertEqual((part.get('season_key'), part['plot']), (None, 'second'))
        self.assertEqual(empty['plot'], 'the show')

    def test_a_season_is_one_tile(self):
        from resources.lib import widgets

        def ep(show, season, episode, added):
            return {'show_id': show, 'season': season, 'episode': episode, 'added': f'2026-12-{added} 10:00:00', 'playcount': 0}
        rows = [ep(1, 3, 5, 23), ep(1, 3, 4, 23), ep(2, 1, 1, 22), ep(1, 3, 1, 22), ep(1, 3, 3, 18), ep(1, 3, 2, 10),
                ep(2, 1, 9, 9), ep(1, 2, 10, 8), ep(3, 1, 2, 7), ep(3, 1, 1, '01')]
        found = widgets.group_episodes(rows, 30)
        self.assertEqual([(e['show_id'], e['season'], e['episode'], len(e.get('group') or [1])) for e in found],
                         [(1, 3, 1, 4), (2, 1, 1, 1), (1, 2, 10, 1), (3, 1, 1, 2)])
        self.assertEqual(len(widgets.group_episodes(rows, 2)), 2)

    def test_range_names_what_is_there(self):
        from resources.lib import widgets
        self.assertEqual(widgets.group_range([(2, 1), (2, 2), (2, 3)]), 'S2 E1–3')
        self.assertEqual(widgets.group_range([(2, 6), (2, 8), (2, 11)]), 'S2 E6, 8, 11')
        self.assertEqual(widgets.group_range([(2, 5), (2, 6)]), 'S2 E5–6')
        self.assertEqual(widgets.group_range([(1, 9), (2, 1)]), 'S1–2')


class StandStillTests(unittest.TestCase):
    """A page that opened over the same picture drew it once more, layer by layer: a dark flash on every way in and out."""

    def setUp(self):
        from resources.lib import library
        self.library, self.home = library, {}
        fake = SimpleNamespace(setProperty=self.home.__setitem__, clearProperty=lambda n: self.home.pop(n, None),
                               getProperty=lambda n: self.home.get(n, ''))
        patcher = patch.object(library, 'HOME', fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.page = {}
        self.win = SimpleNamespace(setProperty=self.page.__setitem__)

    def test_picture_of_the_hub_stays_and_its_posters_come_back_on_close(self):
        with self.library.stand_still(self.win, {'TMDbHelper.ListItem.BlurImage': '/a.jpg'}):
            self.assertEqual((self.page['still'], self.home['plexux_l_still']), ('1', '1'))
            self.home['plexux_page'] = '1'                # set by the page's onload
            self.library.bring_back()
            self.assertNotIn('plexux_page', self.home)
            self.assertEqual(self.home['plexux_page_back'], '1')
        self.assertEqual(self.home, {'plexux_l_still': ''} if 'plexux_l_still' in self.home else {})

    def test_without_a_picture_below_the_page_draws_its_own(self):
        with self.library.stand_still(self.win, {}):
            self.assertEqual(self.page['still'], '')
            self.library.bring_back()
            self.assertNotIn('plexux_page_back', self.home)

    def test_page_that_comes_back_after_a_video_draws_its_own(self):
        with self.library.stand_still(self.win, {'TMDbHelper.ListItem.BlurImage': '/a.jpg'}):
            self.library.stop_still(self.win)
            self.assertEqual(self.page['still'], '')
            self.library.bring_back()
            self.assertNotIn('plexux_page_back', self.home)


class SearchSelectTests(unittest.TestCase):
    """Arctic Fuse 3.5's multisearch: OK on a library title opens our page (addonpatch skinvariables-multisearch-
    plexux sends NotifyAll(plexux,search_select)); anything else must not bounce back as Action(Select), which the
    search answers with the same message again."""

    def labels(self, dbtype, dbid):
        return lambda label: {'ListItem.DBTYPE': dbtype, 'ListItem.DBID': dbid}.get(label, '')

    def test_library_title_opens_the_page(self):
        from resources.lib import actions
        with patch.object(actions, 'info', side_effect=self.labels('tvshow', '240')), \
                patch.object(details, 'open_details') as opened:
            actions.on_search_select()
        opened.assert_called_once_with('tvshow', 240)

    def test_other_results_do_not_loop(self):
        from resources.lib import actions
        with patch.object(actions, 'info', side_effect=self.labels('movie', '0')), \
                patch.object(actions, 'default_select') as select, patch.object(details, 'open_details') as opened:
            actions.on_search_select()
        select.assert_not_called()
        opened.assert_not_called()

    def test_patch_keeps_the_original_folder_and_play_actions(self):
        fix = next(f for f in addonpatch.FIXES if f[0] == 'skinvariables-multisearch-plexux')
        self.assertTrue(fix[3].startswith(fix[2].splitlines(True)[0]))
        self.assertTrue(fix[3].endswith(fix[2].splitlines(True)[1]))
        compile('class R:\n' + fix[3] + "            return 'ActivateWindow'\n        return 'PlayMedia'\n", 'r', 'exec')


class PrefetchTests(unittest.TestCase):
    """A show page queried seasons and the next episode one after the other in onInit (~650 ms to appear); they
    now start at the click. Each prefetched result is used once, anything else is queried as before."""

    def test_show_queries_start_at_once_and_are_used_once(self):
        with patch.object(details, 'query_seasons', return_value=[{'season': 1, 'label': 'Season 1'}]) as seasons, \
                patch.object(ops, 'next_episode', return_value={'episodeid': 5}):
            pre = details.Prefetch({'page': 'show', 'tvshowid': 7})
            self.assertEqual(pre.take('seasons', 7), [{'season': 1, 'label': 'Season 1'}])
            self.assertIsNone(pre.take('seasons', 7))          # second time: query again
            self.assertEqual(pre.take('next', 7), {'episodeid': 5})
        seasons.assert_called_once_with(7)

    def test_other_show_or_failed_query_falls_back(self):
        with patch.object(details, 'query_seasons', side_effect=RuntimeError('rpc')), \
                patch.object(details, 'query_episodes', return_value=[{'episodeid': 1}]):
            pre = details.Prefetch({'page': 'episodes', 'tvshowid': 7, 'season': 2})
            self.assertIsNone(pre.take('seasons', 7))
            self.assertIsNone(pre.take(('episodes', 2), 8))
        self.assertIsNone(details.NO_PREFETCH.take('seasons', 7))

    def test_a_slow_answer_is_taken_when_it_comes(self):
        """The page asks before the query is through: it must get the answer at once, not wait for the time limit."""
        go = threading.Event()
        with patch.object(details, 'query_seasons', return_value=['s']), \
                patch.object(details, 'query_episodes', side_effect=lambda *a: go.wait(2) and ['e']):
            pre = details.Prefetch({'page': 'episodes', 'tvshowid': 7, 'season': 2})
            threading.Timer(0.1, go.set).start()
            began = time.monotonic()
            self.assertEqual(pre.take(('episodes', 2), 7), ['e'])
            self.assertLess(time.monotonic() - began, 1)


class ColorPrefetchTests(unittest.TestCase):
    """The first opening of a title was dark first and coloured ~0.3 s later (colours from the server); the colours
    of the focused hub title are fetched after a short dwell, once, so the page opens in its colour."""

    def setUp(self):
        details._focused.update(key=None, since=0.0, busy=False, fetched=None, at=0.0)

    def tick(self, now, dbtype='episode', dbid='12'):
        labels = {'ListItem.DBTYPE': dbtype, 'ListItem.DBID': dbid}
        with patch.object(details.xbmc, 'getInfoLabel', side_effect=lambda l: labels.get(l, '')), \
                patch.object(details.xbmcgui, 'getCurrentWindowId', return_value=10000, create=True), \
                patch.object(details.time, 'monotonic', return_value=now), \
                patch.object(details.threading, 'Thread') as thread:
            details.colors_prefetch_tick()
        return thread

    def test_fetched_once_after_the_dwell(self):
        self.assertFalse(self.tick(100.0).called)             # just focused
        self.assertFalse(self.tick(100.2).called)             # scrolling past: no request
        started = self.tick(100.5)
        started.assert_called_once()
        self.assertEqual(started.call_args.kwargs['args'], (('episode', 12),))
        details._focused.update(busy=False, fetched=('episode', 12), at=100.6)
        self.assertFalse(self.tick(101.0).called)             # already in the cache
        self.assertFalse(self.tick(101.1, dbtype='', dbid='').called)   # not a library item

    def test_episode_uses_its_shows_plex_id(self):
        calls = []

        def get(kind, dbid, props):
            calls.append((kind, dbid))
            return {'tvshowid': 3} if kind == 'episode' else {'file': 'plugin://plugin.video.plexkodiconnect.tvshows/777/'}
        with patch.object(ops, 'get', side_effect=get), patch.object(plex, 'metadata') as md:
            details._fetch_colors(('episode', 12))
        self.assertEqual(calls, [('episode', 12), ('tvshow', 3)])
        md.assert_called_once_with('777')
        self.assertFalse(details._focused['busy'])


class RateSwitchTests(unittest.TestCase):
    """Kodi switches the TV's refresh rate when the video starts; the TV shows no picture meanwhile. The waiting
    screen comes up once, turns black behind the TV's black and the video fades in after it."""
    GUI, VIDEO = '3840x2160 @ 60.00 - Full Screen', '3840x2160 @ 25.00 - Full Screen'

    def setUp(self):
        player.HOME.props.clear()

    def video_start(self, modes, wait_for, timeline):
        """Run wait_for(mon) against a video that starts after 3 polls; modes: System.ScreenMode per poll.
        timeline collects (poll, dark) whenever 'dark' changes."""
        clock, kodi = [0], types.SimpleNamespace(playing=False, position=0.0)

        def advance(seconds):
            clock[0] += 1
            kodi.playing = clock[0] >= 3
            if clock[0] >= 8:                 # Kodi holds the picture back after the switch, then it moves
                kodi.position += seconds
            return False
        mon = types.SimpleNamespace(abortRequested=lambda: clock[0] > 200, waitForAbort=advance)
        fake = types.SimpleNamespace(isPlayingVideo=lambda: kodi.playing, getTime=lambda: kodi.position)

        def label(name):
            return modes[min(clock[0], len(modes) - 1)]
        with patch.object(details.xbmc, 'Monitor', return_value=mon), \
                patch.object(details.xbmc, 'Player', return_value=fake), \
                patch.object(details.xbmc, 'getInfoLabel', side_effect=label), \
                patch.object(details.xbmc, 'getCondVisibility', return_value=True):
            wait_for(fake, timeline)
        return clock[0]

    def test_detail_page_starts_the_video_at_once_and_goes_black_when_the_tv_switches(self):
        window = details.Details(state={'page': 'movie', 'movieid': 1})
        window._gui_mode = self.GUI
        window.setProperty('starting', '1')
        dark = []
        orig = window.setProperty
        window.setProperty = lambda k, v: (dark.append(v) if k == 'dark' else None, orig(k, v))
        self.video_start([self.GUI, self.GUI, self.VIDEO], lambda kodi, t: window._close_when_playing(threading.Event()), dark)
        # no black before the switch, black from the switch on, then the video fades in (reveal)
        self.assertEqual(dark, ['1'])
        self.assertEqual(window.getProperty('reveal'), '1')

    def test_detail_page_without_a_switch_stays_on_the_waiting_screen(self):
        window = details.Details(state={'page': 'movie', 'movieid': 1})
        window._gui_mode = self.GUI
        self.video_start([self.GUI], lambda kodi, t: window._close_when_playing(threading.Event()), [])
        self.assertEqual(window.getProperty('dark'), '')
        self.assertEqual(window.getProperty('reveal'), '1')

    def test_episode_switch_goes_black_when_the_tv_switches(self):
        with patch.object(player, 'release_refresh_rate'):
            playback = player.Playback()
        screen = player.WaitScreen()
        screen.mode = self.GUI
        playback._started.set()

        def uncover(kodi, timeline):
            with patch.object(playback, 'getTime', side_effect=kodi.getTime), \
                    patch.object(player, 'release_refresh_rate'):
                playback._uncover(screen)
        self.video_start([self.GUI, self.VIDEO], uncover, [])
        self.assertEqual(screen.getProperty('dark'), '1')
        self.assertEqual(screen.getProperty('reveal'), '1')

    def test_episode_switch_starts_the_next_episode_without_a_clip(self):
        with patch.object(player, 'release_refresh_rate'):
            playback = player.Playback()
        target = {'episodeid': 2, 'season': 4, 'episode': 1, 'title': 'Next', 'file': 'plugin://pkc/?plex_id=2'}
        screen, steps = player.WaitScreen(), []
        playback.playing = True
        with patch.object(playback, '_cover', side_effect=lambda t: steps.append('cover') or screen), \
                patch.object(player, 'hold_refresh_rate', side_effect=lambda: steps.append('hold')), \
                patch.object(player, 'jsonrpc', side_effect=lambda method, **p: steps.append(method) or {}), \
                patch.object(ops, 'play', side_effect=lambda *a, **k: steps.append('play')), \
                patch.object(playback, '_uncover', side_effect=lambda s: steps.append('uncover')):
            playback._play_once('next', target)
        # the old episode's stop keeps its rate (hold), the next one switches once on its start
        self.assertEqual(steps, ['cover', 'hold', 'play', 'uncover'])

    def test_no_zero_length_animation_waits_for_a_delay(self):
        # Kodi applies a zero-length effect at once, whatever its delay: the page vanished on Play and the hub
        # showed through until the waiting screen's black was up
        import re
        from pathlib import Path
        skins = Path(details.__file__).resolve().parents[1] / 'skins' / 'default' / '1080i'
        for path in skins.glob('*.xml'):
            for tag in re.findall(r'<animation [^>]*>', path.read_text(encoding='utf-8')):
                delay = re.search(r'delay="(\d+)"', tag)
                if delay and int(delay.group(1)):
                    self.assertNotIn('time="0"', tag, f'{path.name}: {tag}')

    def stop_page(self, modes, page_after=0):
        """finish_ending after the stop key; modes: System.ScreenMode readings after the stop."""
        window = details.Details(state={'page': 'movie', 'movieid': 1})
        window._gui_mode = self.GUI
        steps, playing, readings = [], [True], list(modes)
        mon = types.SimpleNamespace(abortRequested=lambda: False,
                                    waitForAbort=lambda seconds: wait(seconds))
        details.HOME.clearProperty(player.IN_PLACE)

        def wait(seconds):
            steps.append(('wait', seconds))
            if len(steps) > page_after:       # the page is filled again under the screen
                details.HOME.setProperty(player.IN_PLACE, '1')
            return False

        def builtin(command):
            steps.append((command, window.getProperty('covered')))
            playing[0] = False

        def label(name):
            return readings.pop(0) if len(readings) > 1 else readings[0]
        with patch.object(details.xbmc, 'Monitor', return_value=mon), \
                patch.object(details.xbmc, 'executebuiltin', side_effect=builtin), \
                patch.object(details.xbmc, 'Player', return_value=types.SimpleNamespace(isPlayingVideo=lambda: playing[0])), \
                patch.object(details.xbmc, 'getInfoLabel', side_effect=label), \
                patch.object(player, 'switch_back_coming', side_effect=lambda gui, video: modes[0] != self.GUI), \
                patch.object(player, 'tv_resync', return_value=1.5):
            window.setProperty('ending', '1')
            window.finish_ending(stop_key=True)
        return window, steps

    def test_stop_shows_the_closing_screen_until_the_menu_mode_is_back(self):
        window, steps = self.stop_page(['3840x2160 @ 25.00 - Full Screen', '3840x2160 @ 25.00 - Full Screen', self.GUI])
        # no black of its own before the switch (the TV's black is enough), stop once the screen is up
        self.assertEqual(steps[:2], [('wait', details.CLOSE_FADE), ('PlayerControl(Stop)', '1')])
        # black behind the TV's black, the page once Kodi has loaded its artwork again (display reset)
        self.assertEqual(window.getProperty('dark'), '1')
        self.assertEqual(steps[-1], ('wait', 1.7))
        self.assertEqual(window.getProperty('ending'), '')

    def test_stop_without_a_switch_goes_to_the_page_at_once(self):
        window, steps = self.stop_page([self.GUI])
        self.assertEqual(steps[1], ('PlayerControl(Stop)', '1'))
        self.assertLess(sum(seconds for step, seconds in steps[2:] if step == 'wait'), details.PICTURES + 0.2)
        self.assertEqual(window.getProperty('ending'), '')

    def test_closing_screen_waits_for_a_slow_page(self):
        window, steps = self.stop_page([self.GUI], page_after=12)
        self.assertGreater(len(steps), 12)
        self.assertEqual(window.getProperty('ending'), '')

    def test_a_given_back_setting_survives_a_kodi_crash(self):
        # Kodi writes guisettings.xml only when it exits: killed after the hold was given back, it came back with
        # 'on start' and the menu kept the video's refresh rate
        settings, guisettings = {player.REFRESH: player.REFRESH_ON_START_STOP}, ops.xbmcvfs.translatePath(
            'special://profile/guisettings.xml')

        def rpc(method, setting, value=None):
            if method == 'Settings.SetSettingValue':
                settings[setting] = value
            return {'value': settings[setting]}
        with patch.object(player, 'jsonrpc', side_effect=rpc), patch.object(ops, 'jsonrpc', side_effect=rpc):
            with open(guisettings, 'w') as stream:
                stream.write('saved during the hold')
            os.utime(guisettings, (1, 1))
            player.hold_refresh_rate()
            player.release_refresh_rate()
            settings[player.REFRESH] = player.REFRESH_ON_START       # what the killed Kodi loads from disk
            ops.restore_given_back('refresh')
            self.assertEqual(settings[player.REFRESH], player.REFRESH_ON_START_STOP)
            # saved by Kodi after that with another value: the user's own choice, left alone
            os.utime(guisettings, None)
            settings[player.REFRESH] = player.REFRESH_ON_START
            ops.restore_given_back('refresh')
            self.assertEqual(settings[player.REFRESH], player.REFRESH_ON_START)
            self.assertFalse(os.path.exists(ops._given_back_file('refresh')))

    def test_screens_use_kodis_local_copy_of_the_artwork(self):
        # remote images went through the large texture loader and vanished for a moment when the video started
        url = 'http://pms/photo/:/transcode?url=/library/metadata/1/art'
        with patch.object(ops, 'jsonrpc', return_value={'textures': [{'cachedurl': '9/9af67f31.jpg'}]}), \
                patch.object(ops.os.path, 'exists', return_value=True):
            self.assertEqual(ops.local_art(url), 'special://thumbnails/9/9af67f31.jpg')
        with patch.object(ops, 'jsonrpc', return_value={}):
            self.assertEqual(ops.local_art(url), url)          # not cached yet: the URL as before
        self.assertEqual(ops.local_art(''), '')

class SkinReloadTests(unittest.TestCase):
    """PKC reloads the skin after a stop between 60 s and 3 min; under a PlexUX page that crashed Kodi."""

    def pkc_after_stop(self, reload_skin):
        fix = next(f for f in addonpatch.FIXES if f[0] == 'pkc-plexux-reload-skin')
        calls = []
        kodi = type('xbmc', (), {'getInfoLabel': staticmethod(lambda label: player.HOME.getProperty('plexux_pages')),
                                 'executebuiltin': staticmethod(calls.append)})
        env = {'xbmc': kodi}
        exec('def cleanup(reload_skin):\n' + fix[3] + '    else:\n        xbmc.executebuiltin("Container.Refresh")\n', env)
        env['cleanup'](reload_skin)
        return calls

    def test_pkc_leaves_the_reload_to_the_helper_while_a_page_exists(self):
        from resources.lib import actions
        with actions.page_open():
            self.assertEqual(self.pkc_after_stop(True), ['SetProperty(plexux_reload_skin,1,home)', 'Container.Refresh'])
        self.assertEqual(self.pkc_after_stop(True), ['ReloadSkin()'])
        self.assertEqual(self.pkc_after_stop(False), ['Container.Refresh'])

    def test_pkc_leaves_the_rate_clip_alone(self):
        fix = next(f for f in addonpatch.FIXES if f[0] == 'pkc-plexux-rate-clip')
        body = fix[3].replace('        if method == "Player.OnPlay":\n', '        handled.append(method)\n')
        source = 'def on(method, data):\n        if data:\n            data = loads(data)\n' + body
        handled = []
        env = {'LOG': types.SimpleNamespace(debug=lambda *a: None), 'loads': json.loads, 'handled': handled}
        exec(source, env)
        env['on']('Player.OnPlay', json.dumps({'item': {'title': 'plexux_rate_25.mp4', 'type': 'movie'}}))
        env['on']('Player.OnStop', json.dumps({'end': False, 'item': {'title': 'plexux_rate_25.mp4'}}))
        env['on']('Player.OnPlay', json.dumps({'item': {'id': 8302, 'type': 'episode'}}))
        self.assertEqual(handled, ['Player.OnPlay'])

    def test_pages_count_until_the_last_one_is_gone(self):
        from resources.lib import actions
        with actions.page_open():          # library page
            with actions.page_open():      # detail page opened from it
                pass
            self.assertEqual(player.HOME.getProperty(actions.PAGES), '1')
        self.assertEqual(player.HOME.getProperty(actions.PAGES), '')


class SettingsEntryTests(unittest.TestCase):
    """Every button of the settings page opens something, and only once that page is gone."""

    @staticmethod
    def commands():
        import default
        return default

    def test_every_button_has_a_command(self):
        text = Path(__file__).resolve().parents[1].joinpath('resources/settings.xml').read_text(encoding='utf-8')
        names = re.findall(r'<data>RunScript\(script\.plexux\.helper,(\w+)\)</data>', text)
        self.assertEqual(len(names), text.count('type="action"'))
        self.assertLessEqual(set(names), set(self.commands().COMMANDS))

    def test_page_opens_after_the_settings_closed(self):
        # opened while the settings were still closing, the menu editor had no usable focus: right did nothing and OK
        # tried to play the hub ("Playback failed")
        default, seen = self.commands(), []
        dialogs = iter([10140, 10140, 9999])
        with patch.object(default.xbmcgui, 'getCurrentWindowDialogId', side_effect=lambda: seen.append('look') or next(dialogs), create=True), \
                patch.object(default.xbmc, 'sleep', create=True), \
                patch.object(default.xbmc, 'executebuiltin', side_effect=seen.append):
            default.COMMANDS['edit_menu']()
        self.assertEqual(seen, ['look', 'look', 'look', 'ActivateWindow(1115)'])


class PageTests(unittest.TestCase):
    """Which library a page belongs to: guessed from its rows until somebody chose; a mixed page needs no tabs."""

    def setUp(self):
        import tempfile
        from resources.lib import library, setup
        self.library, self.setup = library, setup
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name + '/'
        found = {'1': {'key': '1', 'title': 'Movies', 'type': 'movie'}, '2': {'key': '2', 'title': 'Shows', 'type': 'show'},
                 '8': {'key': '8', 'title': 'Knowledge', 'type': 'show'}, '9': {'key': '9', 'title': 'Music', 'type': 'artist'}}
        for target, name, value in ((setup, 'nodes', lambda *a: self.folder), (library, 'sections', lambda: found),
                                    (setup, 'sections', lambda: [('1', 'Movies', 'movie'), ('2', 'Shows', 'show'), ('8', 'Knowledge', 'show')])):
            change = patch.object(target, name, value)
            change.start()
            self.addCleanup(change.stop)
        setup.create(self.folder, [('1', 'Movies', 'movie'), ('2', 'Shows', 'show')])

    def test_new_menu_starts_with_movies_and_shows_and_ends_with_home_videos(self):
        from resources.lib import plex
        libraries = [('3', 'Knowledge', 'movie'), ('5', 'Shows', 'show'), ('6', 'Documentaries', 'movie'),
                     ('8', 'Movies', 'movie'), ('15', 'Anime', 'show')]
        answer = {'MediaContainer': {'Directory': [{'key': '3', 'agent': 'com.plexapp.agents.none'},
                                                   {'key': '8', 'agent': 'tv.plex.agents.movie'}]}}
        with patch.object(plex, 'request', lambda *a, **k: answer):
            self.assertEqual([s[0] for s in self.setup.in_order(libraries)], ['8', '5', '15', '6', '3'])
        with patch.object(plex, 'request', side_effect=OSError):          # no answer: still a menu
            self.assertEqual({s[0] for s in self.setup.in_order(libraries)}, {'3', '5', '6', '8', '15'})

    def edit(self, *answers):
        from resources.lib import pages
        seen, answers = [], iter(answers)

        def select(heading, lines, **kwargs):
            seen.append([getattr(x, 'text', x) for x in lines])
            return next(answers)
        with patch.object(pages.xbmcgui, 'Dialog', lambda: types.SimpleNamespace(select=select), create=True), \
                patch.object(pages.xbmcgui, 'ListItem', lambda a, b='': types.SimpleNamespace(text=(a, b)), create=True), \
                patch.object(self.library, 'publish_tabs'):
            return pages.edit(), seen

    def test_rows_decide_without_a_choice(self):
        self.assertEqual(self.library.hub_sections(), {1101: '1', 1102: '2'})

    def test_choice_wins_and_can_be_taken_back(self):
        from resources.lib import pages
        pages.choose('1101', '8')
        pages.choose('1102', '')
        self.assertEqual(self.library.hub_sections(), {1101: '8'})
        pages.choose('1101', None)
        pages.choose('1102', '9')            # music has no such pages
        self.assertEqual(self.library.hub_sections(), {1101: '1'})
        self.setup.create(self.folder, [('1', 'Movies', 'movie')])       # a new menu starts from its rows again
        self.assertEqual(pages.chosen(), {})

    def test_page_is_told_to_be_mixed(self):
        added, seen = self.edit(0, 1, -1)
        self.assertFalse(added)
        self.assertEqual([line[0] for line in seen[0]], ['Movies', 'Shows', 'Add a page: Knowledge'])
        self.assertEqual(seen[1][2:], ['Movies', 'Shows', 'Knowledge'])
        self.assertEqual(self.library.hub_sections(), {1102: '2'})

    def test_library_without_a_page_gets_one(self):
        added, seen = self.edit(2, -1)
        self.assertTrue(added)
        self.assertEqual([line[0] for line in seen[1]], ['Movies', 'Shows', 'Knowledge'])
        self.assertEqual(self.library.hub_sections(), {1101: '1', 1102: '2', 1103: '8'})
        self.assertEqual([h['window'] for h in self.setup.menu()], ['1101', '1102', '1103'])

    def test_every_page_has_its_keys(self):
        from resources.lib import actions
        text = Path(__file__).resolve().parents[1].joinpath('keymap/plexux.xml').read_text(encoding='utf-8')
        for window in self.setup.HUB_WINDOWS:
            for number in (int(window), int(window) + 10000):
                self.assertIn(f'<window{number}>', text)
                self.assertIn(number, actions.WIDGET_WINDOWS)


class RepositoryPageTests(unittest.TestCase):
    """The address somebody types into Kodi, and the list behind it."""

    def test_the_list_is_not_in_the_folder_that_kodi_has_opened(self):
        # Kodi remembers a web folder it has listed: every file there without a link "does not exist" afterwards, and the
        # repository said "Could not connect" (CFile::Open, CDirectoryCache::FileExists)
        import importlib.util
        import tempfile
        import zipfile
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        spec = importlib.util.spec_from_file_location('plexux_release', os.path.join(root, 'release.py'))
        release = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(release)
        with tempfile.TemporaryDirectory() as release.PAGES:
            release.repository([], 'https://example.org/PlexUX/', 'https://example.org/files/')
            zips = [f for f in os.listdir(release.PAGES) if f.endswith('.zip')]
            with zipfile.ZipFile(os.path.join(release.PAGES, zips[0])) as z:
                own = z.read('repository.plexux/addon.xml').decode()
            for tag in ('info compressed="false"', 'checksum'):
                address = re.search(rf'<{tag}>https://example.org/PlexUX/([^<]+)<', own)[1]
                self.assertIn('/', address)
                self.assertTrue(os.path.exists(os.path.join(release.PAGES, address)))


class AddonDescriptionTests(unittest.TestCase):
    def test_the_first_extension_puts_it_under_program_add_ons(self):
        # Kodi keeps only the first one of an add-on in a repository: with the service there it was listed under "Services"
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, 'addon.xml'), encoding='utf-8') as f:
            first = re.search(r'<extension point="([^"]+)"[^>]*>\s*(?:<provides>(\w+)</provides>)?', f.read())
        self.assertEqual((first[1], first[2]), ('xbmc.python.script', 'executable'))


class InstallationTests(unittest.TestCase):
    """A fresh Kodi: one add-on is installed, it brings the skin, then PlexKodiConnect, then the menu."""

    def setUp(self):
        from resources.lib import install
        self.install = install
        self.there, self.skin, self.calls, self.busy = {install.REPOSITORY}, 'skin.estuary', [], False
        self.asks = False
        self.values = {install.UPDATES: 0}
        self.stored = {}
        self.asked, self.question, self.has_videos, self.internet = [], None, False, True
        self.built = True
        addon = types.SimpleNamespace(getSetting=lambda n: self.stored.get(n, ''), setSetting=self.stored.__setitem__)

        def rpc(method, setting, value=None):
            if method.endswith('GetSettingValue'):
                return {'value': self.values.get(setting)}
            self.calls.append((setting, value))
            self.values[setting] = value
            if setting == 'lookandfeel.skin':
                self.skin = value
                self.kodi_asks(install.KEEP)

        def condition(text):
            return self.has_videos if 'HasContent' in text else self.question is not None

        def yesno(heading, text, defaultbutton):
            self.asked.append(defaultbutton)
            return self.answer

        def builtin(command, wait=False):
            self.assertFalse(wait and 'Install' in command, 'stops all threads of the add-on')
            self.calls.append(command)
            if command == 'SendClick(10100,11)':
                self.question = None
            if command.startswith('InstallAddon('):
                threading.Thread(target=self.kodi_installs, args=(command[13:-1],)).start()
        for target, name, value in (
                (install, 'rpc', rpc), (install, 'has', self.there.__contains__), (install, 'busy', lambda: self.busy or self.asks), (install, 'asks', lambda: self.asks),
                (install.xbmc, 'executebuiltin', builtin), (install.xbmc, 'getSkinDir', lambda: self.skin),
                (install.xbmcaddon, 'Addon', lambda *a: addon),
                (install.xbmcgui, 'Dialog', lambda: types.SimpleNamespace(yesno=yesno, ok=lambda *a: True)),
                (install.xbmcgui, 'DLG_YESNO_YES_BTN', 'yes'), (install.xbmcgui, 'DLG_YESNO_NO_BTN', 'no'),
                (install.xbmc, 'getCondVisibility', condition), (install.xbmc, 'sleep', lambda ms: None),
                (install.xbmc, 'Monitor', lambda: types.SimpleNamespace(waitForAbort=lambda s: time.sleep(0.02))),
                (install.xbmc, 'getLocalizedString', lambda n: f'<{n}>'),
                (install.xbmc, 'getInfoLabel', lambda text: f'text <{self.question}> text'),
                (install, 'built', lambda: self.built), (install.setup, 'has_menu', lambda: True),
                (install.persistence, 'follow', lambda active: self.calls.append(('keys', active)))):
            change = patch.object(target, name, value, create=True)
            change.start()
            self.addCleanup(change.stop)
        self.answer = True
        self.work = install.Installation()

    def test_the_pages_do_not_wait_for_the_end_of_the_first_sync(self):
        # Kodi shows PlexKodiConnect's progress all the time: 25,000 titles are many minutes of an empty Home
        self.there |= {self.install.SKIN, self.install.PKC}
        self.skin, self.busy = self.install.SKIN, True
        self.looks(3)
        self.assertTrue(self.work.settled)

    def first_sync(self, reading=True):
        """PlexKodiConnect has just written down the libraries, there is no menu yet."""
        from resources.lib import library
        self.there |= {self.install.SKIN, self.install.PKC}
        self.skin, self.busy, self.reading, self.told, self.filled = self.install.SKIN, True, reading, [], []
        self.work = self.install.Installation(lambda: self.filled.append(1))
        for target, name, value in (
                (self.install.setup, 'has_menu', lambda: False), (self.install.setup, 'sections', lambda: [('1', 'Movies', 'movie')]),
                (self.install.setup, 'ensure_menu', lambda: self.calls.append('menu') or True),
                (self.install.setup, 'rebuild', lambda: self.calls.append('rebuild')),
                (self.install, 'first_sync', lambda: self.reading),
                (library, 'publish_tabs', lambda: None),
                (self.install.xbmcgui, 'Dialog', lambda: types.SimpleNamespace(ok=lambda *a: self.told.append(list(self.calls))))):
            change = patch.object(target, name, value, create=True)
            change.start()
            self.addCleanup(change.stop)

    def test_it_says_that_reading_takes_a_while_before_it_builds_the_pages(self):
        self.first_sync()
        for _ in range(8):
            self.looks(1)
            if self.work.worker:
                self.work.worker.join(2.0)
        self.assertEqual(len(self.told), 1)
        self.assertNotIn('rebuild', self.told[0], 'the skin must not load itself again under the window')
        self.assertEqual(self.calls.count('rebuild'), 1)
        self.assertEqual(len(self.filled), 2, 'the rows are made with the menu, not when the page opens')

    def test_the_progress_of_the_sync_comes_back_after_the_new_menu(self):
        self.first_sync()
        self.work.told = True
        self.looks(5)
        self.assertNotIn('ActivateWindow(extendedprogressdialog)', self.calls)
        self.busy = False                                   # the skin has loaded itself again
        self.looks(1)
        self.assertEqual(self.calls[-1], 'ActivateWindow(extendedprogressdialog)')
        self.work.reload_end = 0.0                          # and it is not opened for ever
        self.calls.clear()
        self.looks(3)
        self.assertEqual(self.calls, [])

    def test_the_rows_follow_the_first_sync_until_it_is_over(self):
        self.first_sync()
        self.work.told = self.work.settled = True

        def minute():
            self.work.fill_next = 0.0
            self.looks(1)
            return len(self.filled)
        self.assertEqual([minute(), minute()], [1, 2])
        self.reading = False
        self.assertEqual([minute(), minute()], [3, 3], 'once more at the end, then never again')

    def test_a_box_that_has_read_everything_is_left_alone(self):
        self.first_sync(reading=False)
        self.looks(3)
        self.assertEqual(self.filled, [])

    def test_the_pages_wait_while_a_question_is_open(self):
        self.there |= {self.install.SKIN, self.install.PKC}
        self.skin, self.asks = self.install.SKIN, True
        self.looks(5)
        self.assertFalse(self.work.settled)

    def kodi_asks(self, question):
        """Kodi's own window: nothing goes on before somebody has answered."""
        self.question = question
        end = time.monotonic() + 2.0
        while self.question and time.monotonic() < end:
            time.sleep(0.01)
        self.assertIsNone(self.question, 'nobody answered')

    def kodi_installs(self, addon):
        self.busy = True
        self.kodi_asks(self.install.DOWNLOAD)
        if self.internet and (self.values[self.install.UPDATES] == self.install.ANY or 'skin' not in addon):
            self.there.add(addon)
        self.busy = False

    def looks(self, count):
        for _ in range(count):
            self.work.next = 0.0
            self.work.tick()
            if self.work.worker:
                self.work.worker.join()

    def test_from_one_add_on_to_the_menu(self):
        install = self.install
        self.looks(2)
        # Kodi's own, older script.skinvariables would win otherwise; afterwards the setting is as before
        self.assertEqual(self.calls, [('keys', False), (install.UPDATES, 1), 'InstallAddon(skin.plexux)', 'SendClick(10100,11)',
                                      (install.UPDATES, 0), 'ActivateWindow(settings)', ('lookandfeel.skin', 'skin.plexux'),
                                      'SendClick(10100,11)', 'ActivateWindow(home)'])
        self.assertEqual(self.asked, ['yes'])
        self.calls.clear()
        self.looks(1)
        self.assertEqual(self.calls, [('keys', True), (install.UPDATES, 1), f'InstallAddon({install.PKC})',
                                      'SendClick(10100,11)', (install.UPDATES, 0)])
        made = []
        with patch.object(install.setup, 'has_menu', return_value=False), \
                patch.object(install.setup, 'sections', side_effect=[[], ['1'], ['1', '2'], ['1', '2'], ['1', '2']]), \
                patch.object(install.setup, 'ensure_menu', side_effect=lambda: made.append(1) or True), \
                patch.object(install.setup, 'rebuild'), patch('resources.lib.library.publish_tabs'):
            self.looks(4)
            self.assertEqual(made, [])           # the libraries are still being chosen
            self.looks(3)
        self.assertEqual(made, [1])

    def test_no_is_an_answer(self):
        self.answer = False
        self.looks(5)
        self.assertEqual(self.calls, [('keys', False)])

    def test_gives_up_when_nothing_was_installed(self):
        self.internet = False
        with patch.object(self.install.installed, '__defaults__', (0.6,)):
            self.assertFalse(self.install.fetch('skin.plexux'))
        self.assertEqual(self.values[self.install.UPDATES], 0)

    def test_no_is_the_default_where_a_library_would_be_lost(self):
        self.has_videos, self.answer = True, False
        self.looks(5)
        self.assertEqual(self.asked, ['no'])

    def test_the_plex_part_waits_for_the_first_menus_of_the_skin(self):
        self.there.add(self.install.SKIN)
        self.skin, self.built = self.install.SKIN, False
        self.looks(5)
        self.assertEqual(self.calls, [('keys', True)])
        self.built = True
        self.looks(1)                       # it loads itself again now
        self.assertEqual(self.calls, [('keys', True)])
        self.looks(2)
        self.assertIn(self.install.PKC, self.there)

    def test_goes_on_when_the_skin_never_gets_there(self):
        self.there.add(self.install.SKIN)
        self.skin, self.built = self.install.SKIN, False
        self.looks(int(self.install.BUILD / self.install.CHECK) + 3)
        self.assertIn(self.install.PKC, self.there)

    def test_other_questions_are_never_answered(self):
        self.question = 12345
        with self.install.agreed(self.install.DOWNLOAD):
            time.sleep(0.3)
        self.assertEqual((self.question, self.calls), (12345, []))

    def test_waits_while_kodi_installs_or_asks(self):
        self.busy = True
        self.looks(5)
        self.assertEqual(self.calls, [('keys', False)])

    def test_another_skin_is_left_alone(self):
        self.there.add(self.install.SKIN)
        self.looks(5)
        self.assertEqual(self.calls, [('keys', False)])

    def test_setting_is_put_back_when_the_installation_fails(self):
        with patch.object(self.install.xbmc, 'executebuiltin', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.install.fetch('skin.plexux')
        self.assertEqual(self.values[self.install.UPDATES], 0)


class PickerTests(unittest.TestCase):
    """PlexUX's rows in the menu editor: a row that was removed can be added again."""

    def entries(self, **params):
        from resources.lib import picker
        with patch.object(picker.store, 'connect', return_value=contextlib.nullcontext(None)), \
                patch.object(picker.store, 'sections', return_value=[('8', 'Filme', 'movie'), ('9', 'Anime', 'show')]), \
                patch.object(picker.sets, 'of_section', return_value=[{'rk': '77', 'title': 'Trilogie', 'chart': False}]):
            return picker.entries(params)

    def test_libraries_and_home_rows(self):
        found = self.entries()
        self.assertIn(('Filme', 'plugin://script.plexux.helper/?info=menu&section=8'), [e[:2] for e in found])
        self.assertTrue(any('info=continue&reload=$INFO[' in path for _, path, _ in found))

    def test_rows_of_a_library_are_the_ones_the_menu_uses(self):
        from resources.lib import setup
        paths = [path for _, path, _ in self.entries(section='8')]
        for row in setup.hub_rows('8', 'movie'):
            self.assertIn(row['path'], paths)

    def test_collections(self):
        found = self.entries(section='8', collections='1')
        self.assertEqual(found[0][0], 'Trilogie')
        self.assertIn('info=collection&key=77&reload=', found[0][1])


class ContinueListTests(unittest.TestCase):
    def test_plex_is_not_asked_for_its_stale_copy(self):
        # Plex kept answering with a title that had been removed from Continue Watching hours before (2026-12-27)
        from resources.lib import widgets
        asked = []
        with patch.object(plex, 'request', side_effect=lambda path, **kw: asked.append(path) or {'MediaContainer': {}}), \
                patch.object(widgets, 'cached_keys', return_value=(None, 0)), patch.object(widgets, '_keep_keys'), \
                patch.object(widgets.time, 'time_ns', side_effect=[1, 2]):
            for key in ('/hubs/sections/5/continueWatching/items', '/hubs/sections/5/continueWatching/items', '/library/collections/7/children'):
                widgets.fetch_keys(key)
        self.assertNotEqual(asked[0], asked[1])
        self.assertNotIn('plexux=', asked[2])


class IntroTests(unittest.TestCase):
    def setUp(self):
        player.HOME.props.clear()
        with patch.object(player, 'release_refresh_rate'):
            self.playback = player.Playback()
        self.playback.playing = True
        self.playback.position = 15

    def test_intro_marker_is_available_without_a_next_episode(self):
        md = {'Marker': [{'type': 'intro', 'startTimeOffset': 10000, 'endTimeOffset': 30000},
                         {'type': 'credits', 'startTimeOffset': 1100000, 'endTimeOffset': 1200000, 'final': True}]}
        with patch.object(plex, 'metadata', return_value=md):
            intros, start, end = player.playback_markers('plugin://pkc/?plex_id=1')
        self.assertEqual(intros, [player.Skip(10.0, 30.0, 'intro')])
        self.assertEqual((start, end), (1100.0, 1200.0))

    def test_ok_seeks_to_intro_end(self):
        with patch.object(player.SkipCard, 'doModal', lambda card: card.onClick(10)):
            self.playback._skip(player.Skip(10, 30, 'intro'), self.playback._session)
        self.assertEqual(self.playback.seeks, [30])

    def test_expired_intro_does_not_seek_back(self):
        def finish(card):
            self.playback.position = 35
            card.onClick(10)

        with patch.object(player.SkipCard, 'doModal', finish):
            self.playback._skip(player.Skip(10, 30, 'intro'), self.playback._session)
        self.assertEqual(self.playback.seeks, [])

    def test_video_switch_during_position_read_cannot_seek_the_new_video(self):
        def changed_position():
            self.playback._session += 1
            return 15

        with patch.object(player.SkipCard, 'doModal', lambda card: card.onClick(10)), \
                patch.object(self.playback, 'getTime', side_effect=changed_position):
            self.playback._skip(player.Skip(10, 30, 'intro'), self.playback._session)
        self.assertEqual(self.playback.seeks, [])

    def test_intro_dialog_is_offered_for_movies_too(self):
        self.playback.skips = [player.Skip(10, 30, 'intro')]
        with patch.object(self.playback, '_skip') as intro:
            self.playback.tick()
            # tick runs the card on a worker; wait for that single worker to finish.
            for thread in threading.enumerate():
                if thread is not threading.current_thread() and thread.name.startswith('Thread-'):
                    thread.join(0.1)
        intro.assert_called_once()

    def countdown(self, pause_until=0):
        import types
        clock = [0]
        self.playback.position = 10
        card = player.SkipCard(player=self.playback, marker=player.Skip(10, 50, 'intro'), session=self.playback._session)

        def advance(seconds):
            clock[0] += 1
            if clock[0] > pause_until:
                self.playback.position += 1
            return False

        mon = types.SimpleNamespace(abortRequested=lambda: clock[0] > 30, waitForAbort=advance)
        with patch.object(player.xbmc, 'Monitor', return_value=mon), \
                patch.object(player.time, 'monotonic', side_effect=lambda: clock[0]), \
                patch.object(player.xbmc, 'getCondVisibility', side_effect=lambda _: clock[0] < pause_until), \
                patch.object(card, '_show'):
            card._countdown()
        return card.result, clock[0]

    def test_intro_countdown_skips_after_ten_seconds(self):
        self.assertEqual(self.countdown(), ('skip', 10))

    def test_pause_holds_the_intro_countdown(self):
        result, elapsed = self.countdown(pause_until=5)
        self.assertEqual(result, 'skip')
        self.assertGreaterEqual(elapsed, 14)

    def test_back_keeps_the_intro_playing(self):
        import types
        card = player.SkipCard(player=self.playback, marker=player.Skip(10, 30, 'intro'), session=self.playback._session)
        card.onAction(types.SimpleNamespace(getId=lambda: player.xbmcgui.ACTION_NAV_BACK))
        self.assertEqual(card.result, 'stay')
        self.assertEqual(self.playback.seeks, [])

    def test_load_failure_returns_intro_ownership_to_pkc(self):
        player.HOME.setProperty('plexux_markers', 'pending')
        with patch.object(player, 'jsonrpc', side_effect=RuntimeError('unavailable')):
            self.playback._load(self.playback._token)
        self.assertEqual(player.HOME.getProperty('plexux_markers'), '')


class MarkerIntegrationTests(unittest.TestCase):
    def test_pkc_intro_falls_back_when_helper_is_not_responsible(self):
        # Exercise the patched PKC marker loop, including the real old-to-new transformation.
        from pathlib import Path
        source = Path(__file__).with_name('fixtures').joinpath('skip_plex_markers.py').read_text()
        for _, relative, before, after, *_ in addonpatch.FIXES:
            if relative.endswith('skip_plex_markers.py'):
                source = source.replace(before, after)
        source = '\n'.join(line for line in source.splitlines() if not line.startswith(('import ', 'from ')))
        created = []
        import types
        fake_dialog = lambda *a, **k: created.append(k) or types.SimpleNamespace(show=lambda: None)
        app = types.SimpleNamespace(APP=types.SimpleNamespace(player=types.SimpleNamespace(getTime=lambda: 12),
                                                            skip_markers_dialog=None))
        env = {'xbmc': player.xbmc, 'app': app, 'utils': types.SimpleNamespace(lang=str, settings=lambda key: 'true' if key == 'enableSkipIntro' else 'false'),
               'v': types.SimpleNamespace(ADDON_PATH='.'), 'SkipMarkerDialog': fake_dialog}
        exec(compile(source, 'patched_skip_markers.py', 'exec'), env)
        player.HOME.setProperty('plexux_markers', '1')
        with patch.object(player.xbmc, 'getInfoLabel', side_effect=lambda label: player.HOME.getProperty('plexux_markers')):
            env['skip_markers']([(10, 30, 'intro', False)], {})
        self.assertEqual(created, [])
        player.HOME.clearProperty('plexux_markers')
        with patch.object(player.xbmc, 'getInfoLabel', return_value=''):
            env['skip_markers']([(10, 30, 'intro', False)], {})
        self.assertEqual(len(created), 1)


class DirectStartTests(unittest.TestCase):
    """A start goes straight to our PlexKodiConnect; Kodi's way over the add-on path only if that does not answer."""

    def play(self, answer, **more):
        import socket
        import threading
        calls, orders = [], []
        address = '\0plexux-test-%d' % os.getpid()

        def rpc(method, **params):
            calls.append(method)
            return {'episodedetails': {'file': 'plugin://plugin.video.plexkodiconnect.tvshows/1/?plex_id=29'}} if 'Details' in method else 'OK'
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(address)
        listener.listen(1)

        def serve():
            connection, _ = listener.accept()
            with connection:
                orders.append(connection.recv(99))
                connection.sendall(answer)
        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        with patch.object(ops, 'DIRECT', address), patch.object(ops, 'jsonrpc', side_effect=rpc), \
                patch.object(ops, '_stored', return_value=None), patch.object(ops, 'hold_audio_language'), \
                patch('resources.lib.versions.settle'):
            ops.play('episode', 5, True, **more)
        thread.join(1)
        listener.close()
        return orders, calls

    def test_order_taken(self):
        orders, calls = self.play(b'ok')
        self.assertEqual(orders, [b'PLAY 29 episode 1'])
        self.assertNotIn('Player.Open', calls)

    def test_not_taken_goes_the_usual_way(self):
        self.assertIn('Player.Open', self.play(b'no')[1])


if __name__ == '__main__':
    unittest.main()
