"""python3 -m unittest pkc/tests/test_playstates.py  (after pkc/build.py: reads dist/plugin.video.plexkodiconnect)

The comparison of a whole library must find exactly the titles PKC's own loop would have changed.
"""
import importlib.util
import os
import sqlite3
import stat
import sys
import tempfile
import time
import types
import unittest
import xml.etree.ElementTree as ET

ADDON = os.environ.get('PKC') or os.path.join(os.path.dirname(__file__), '..', '..', 'dist', 'plugin.video.plexkodiconnect')


def load():
    def module(name, **attributes):
        m = types.ModuleType(name)
        m.__dict__.update(attributes)
        sys.modules[name] = m
        return m
    v = module('pkc.variables', PLEX_TYPE_MOVIE='movie', PLEX_TYPE_SHOW='show', PLEX_TYPE_SEASON='season', PLEX_TYPE_EPISODE='episode',
               PLEX_TO_KODI_TIMEFACTOR=1.0 / 1000.0, PLEX_TYPE_NUMBER_FROM_PLEX_TYPE={'movie': 1, 'show': 2, 'season': 3, 'episode': 4},
               ADDON_PATH=tempfile.mkdtemp())
    app = module('pkc.app', CONN=types.SimpleNamespace(server='http://127.0.0.1:1'), SYNC=types.SimpleNamespace(indicate_media_versions=False))
    root = module('pkc', app=app, variables=v, clientinfo=module('pkc.clientinfo', getXArgsDeviceInfo=lambda o: dict(o)),
                  plex_functions=module('pkc.plex_functions'),
                  timing=module('pkc.timing', plex_date_to_kodi=lambda t: time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(float(t)))),
                  utils=module('pkc.utils', undefused_etree=ET, cast=lambda f, x: None if x is None else f(float(x))))
    root.__path__ = []
    module('pkc.library_sync').__path__ = []
    spec = importlib.util.spec_from_file_location('pkc.library_sync.playstates', os.path.join(ADDON, 'resources/lib/library_sync/playstates.py'))
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


P = load()
T = 1_760_000_000
DATE = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(T))


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.plex, self.kodi = sqlite3.connect(':memory:'), sqlite3.connect(':memory:')
        self.plex.execute('CREATE TABLE episode(plex_id INTEGER PRIMARY KEY, section_id, kodi_id, kodi_fileid, kodi_fileid_2, last_sync)')
        self.plex.executemany('INSERT INTO episode VALUES (?,?,?,?,?,?)', [
            (1, 5, 11, 21, None, 100), (2, 5, 12, 22, 32, 100), (3, 5, 13, 23, None, 100), (4, 5, 14, 24, None, 100), (9, 7, 19, 29, None, 100)])
        self.kodi.executescript('''CREATE TABLE episode(idEpisode INTEGER PRIMARY KEY, userrating);
            CREATE TABLE files(idFile INTEGER PRIMARY KEY, playCount, lastPlayed);
            CREATE TABLE bookmark(idFile, timeInSeconds, totalTimeInSeconds, type);
            INSERT INTO episode VALUES (11, NULL), (12, 0), (13, 8), (14, NULL);
            INSERT INTO files VALUES (21, NULL, NULL), (22, 2, '%s'), (32, 2, '%s'), (23, NULL, NULL), (24, 0, NULL);
            INSERT INTO bookmark VALUES (23, 60.5, 1400, 1), (21, 5, 9, 0);''' % (DATE, DATE))

    def compare(self, rows):
        changed, unknown, gone = P.compare([list(map(str, r)) for r in rows], 'episode', 5, self.plex.cursor(), self.kodi.cursor())
        return [int(r[0]) for r in changed], [int(r[0]) for r in unknown], gone

    SAME = [(1, '', '', '', '', 1400000), (2, 2, '', T, '', 1400000), (3, '', 60500, '', '8.0', 1400999), (4, '', '', '', '', '')]

    def test_nothing_changed(self):
        self.assertEqual(self.compare(self.SAME), ([], [], set()))

    def test_every_kind_of_change_is_found(self):
        for number, row in ((1, (1, 1, '', T, '', 1400000)), (2, (2, '', '', '', '', 1400000)), (2, (2, 2, '', T + 60, '', 1400000)),
                            (3, (3, '', 90500, '', '8.0', 1400999)), (3, (3, '', '', '', '8.0', 1400999)),
                            (3, (3, '', 60500, '', '', 1400999)), (4, (4, '', 1000, '', '', 1400000))):
            rows = [row if r[0] == number else r for r in self.SAME]
            self.assertEqual(self.compare(rows)[0], [number], row)

    def test_second_file_of_a_title_counts(self):
        self.kodi.execute('UPDATE files SET playCount = NULL WHERE idFile = 32')
        self.assertEqual(self.compare(self.SAME)[0], [2])

    def test_new_moved_and_gone(self):
        rows = self.SAME[:3] + [(9, '', '', '', '', ''), (50, '', '', '', '', '')]
        self.assertEqual(self.compare(rows), ([], [9, 50], {4}))

    def test_only_what_is_gone_keeps_its_old_time(self):
        self.plex.execute('UPDATE episode SET last_sync = 500 WHERE plex_id = 3')       # moved: seen in another library before
        P.mark_synced(self.plex.cursor(), 'episode', 5, {3, 4}, 500)
        self.assertEqual(dict(self.plex.execute('SELECT plex_id, last_sync FROM episode')), {1: 500, 2: 500, 3: 500, 4: 100, 9: 100})

    def test_changed_row_reaches_pkc_as_its_own_xml(self):
        xml = P.as_xml(['3', '', '60500', '', '8.0', '1400999'], 'episode')
        self.assertEqual((xml.tag, xml.attrib), ('Video', {'ratingKey': '3', 'viewOffset': '60500', 'userRating': '8.0', 'duration': '1400999', 'type': 'episode'}))


class LatestTests(unittest.TestCase):
    """The list is loaded while others may write: what was watched in these seconds must not be set back."""
    ROW = ['7', '', '60000', '', '', '1400000']

    def test_few_changes_are_asked_for_again(self):
        asked = []
        answer = ET.fromstring('<MediaContainer><Video ratingKey="7" type="episode" viewCount="1" lastViewedAt="5"/></MediaContainer>')
        P.PF.GetPlexMetadata = lambda key: asked.append(key) or answer
        self.assertEqual([x.get('viewCount') for x in P.latest([self.ROW, ['8'] + self.ROW[1:]], 'episode')], ['1'])
        self.assertEqual(asked, ['7,8'])

    def test_nothing_changed_asks_nothing(self):
        P.PF.GetPlexMetadata = lambda key: self.fail('asked')
        self.assertEqual(P.latest([], 'episode'), [])

    def test_no_answer_is_an_error(self):
        for answer in (None, 401):
            P.PF.GetPlexMetadata = lambda key: answer
            with self.assertRaises(RuntimeError):
                P.latest([self.ROW], 'episode')

    def test_very_many_changes_use_the_list(self):
        P.PF.GetPlexMetadata = lambda key: self.fail('asked')
        xml = P.latest([[str(i)] + self.ROW[1:] for i in range(500)], 'episode')
        self.assertEqual((len(xml), xml[3].get('ratingKey'), xml[3].get('viewOffset')), (500, '3', '60000'))


class DownloadTests(unittest.TestCase):
    class Iterator(list):
        total = 2

    def setUp(self):
        P.PF.get_section_iterator = lambda *a, **k: self.Iterator([ET.Element('Video', ratingKey='1', viewCount='3'), ET.Element('Video', ratingKey='2')])

    def program(self, text):
        path = os.path.join(tempfile.mkdtemp(), 'plexux-list')
        with open(path, 'w') as f:
            f.write('#!/bin/sh\n' + text)
        os.chmod(path, stat.S_IRWXU)
        P.PROGRAM = path

    def test_program_answers(self):
        self.program("cat > /dev/null; printf '7\\t1\\t\\t9\\t\\t5\\n'")
        self.assertEqual(P.download(5, 'episode', lambda: False), [['7', '1', '', '9', '', '5']])

    def test_without_or_with_a_failing_program_python_does_it(self):
        for prepare in (lambda: setattr(P, 'PROGRAM', '/nowhere'), lambda: self.program('exit 1')):
            prepare()
            self.assertEqual(P.download(5, 'episode', lambda: False), [['1', '3', '', '', '', ''], ['2', '', '', '', '', '']])

    def test_incomplete_list_is_an_error(self):
        P.PROGRAM = '/nowhere'
        self.Iterator.total = 3
        try:
            with self.assertRaises(RuntimeError):
                P.download(5, 'episode', lambda: False)
        finally:
            self.Iterator.total = 2

    def test_stops_when_kodi_quits(self):
        self.program('exec sleep 20')
        started = time.time()
        self.assertEqual(P.download(5, 'episode', lambda: True), [])
        self.assertLess(time.time() - started, 3)


if __name__ == '__main__':
    unittest.main()
