"""python3 pkc/tests/test_texts.py  (after pkc/build.py: reads dist/plugin.video.plexkodiconnect)

Titles and descriptions in another language: what is asked for, what ends up in Kodi's database, and the way back.
plex.tv is a small server on this computer.
"""
import http.server
import importlib.util
import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.parse
import xml.etree.ElementTree as ET

ADDON = os.environ.get('PKC') or os.path.join(os.path.dirname(__file__), '..', '..', 'dist', 'plugin.video.plexkodiconnect')
FOLDER = tempfile.mkdtemp()
SETTINGS, ASKED = {}, []
PLEX = {        # what plex.tv knows, in English
    'm1': {'type': 'movie', 'title': 'The Matrix', 'summary': 'A hacker', 'tagline': 'Free your mind', 'Genre': [{'tag': 'Science Fiction'}, {'tag': 'Action'}]},
    'm2': {'type': 'movie', 'title': 'Up', 'titleSort': 'Up!', 'summary': '', 'Genre': [{'tag': 'Comedy'}]},
    's1': {'type': 'show', 'title': 'Attack on Titan', 'summary': 'Walls', 'Genre': [{'tag': 'Action'}]},
    'a1': {'type': 'season', 'title': 'Season 1', 'summary': 'The first'},
    'a2': {'type': 'season', 'title': 'Season 2', 'summary': ''},
    **{f'e{n}': {'type': 'episode', 'title': f'Episode number {n}', 'summary': f'About {n}'} for n in range(1, 8)}}
CHILDREN = {'s1': ['a1', 'a2'], 'a1': ['e1', 'e2', 'e3', 'e4'], 'a2': ['e5', 'e6']}       # e7 is not where it was


class Provider(http.server.BaseHTTPRequestHandler):
    broken = False

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        key, _, children = url.path.split('/library/metadata/')[1].partition('/')
        ASKED.append((key + ('/' + children if children else ''), self.headers['X-Plex-Language'], self.headers['X-Plex-Token']))
        if Provider.broken or key not in PLEX:
            self.send_response(500 if Provider.broken else 404)
            self.end_headers()
            return
        keys = CHILDREN.get(key, []) if children else [key]
        start = int(dict(urllib.parse.parse_qsl(url.query)).get('X-Plex-Container-Start', 0))
        found = [dict(PLEX[k], ratingKey=k, guid=f"plex://{PLEX[k]['type']}/{k}") for k in keys][start:start + T.PAGE]
        body = json.dumps({'MediaContainer': {'Metadata': found}}).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class KodiVideoDB:
    def __enter__(self):
        self.conn = sqlite3.connect(os.path.join(FOLDER, 'video.db'))
        self.cursor = self.conn.cursor()
        return self

    def __exit__(self, *_):
        self.conn.commit()
        self.conn.close()

    def modify_genres(self, kodi_id, kodi_type, genres):
        self.cursor.execute('DELETE FROM genre_link WHERE id = ? AND type = ?', (kodi_id, kodi_type))
        self.cursor.executemany('INSERT INTO genre_link VALUES (?, ?, ?)', [(kodi_id, kodi_type, g) for g in genres])


class Thread(threading.Thread):
    _suspended = False

    def should_cancel(self):
        return False


def settings(name, value=None):
    if value is None:
        return SETTINGS.get(name, '')
    SETTINGS[name] = value


def load():
    def module(name, **attributes):
        m = types.ModuleType(name)
        m.__dict__.update(attributes)
        sys.modules[name] = m
        return m

    def error():
        raise
    v = module('pkc.variables', PLEX_TYPE_MOVIE='movie', PLEX_TYPE_SHOW='show', PLEX_TYPE_SEASON='season', PLEX_TYPE_EPISODE='episode',
               KODITYPE_FROM_PLEXTYPE={'movie': 'movie', 'show': 'tvshow'}, DB_PLEX_PATH=os.path.join(FOLDER, 'plex.db'),
               DB_VIDEO_PATH=os.path.join(FOLDER, 'video.db'))
    app = module('pkc.app', APP=types.SimpleNamespace(is_playing_video=False, register_thread=lambda t: None, deregister_thread=lambda t: None))
    root = module('pkc', app=app, variables=v, backgroundthread=module('pkc.backgroundthread', KillableThread=Thread),
                  db=module('pkc.db', LockedDatabase=type('LockedDatabase', (Exception, ), {})),
                  kodi_db=module('pkc.kodi_db', KodiVideoDB=KodiVideoDB), utils=module('pkc.utils', settings=settings, ERROR=error))
    root.__path__ = []
    module('pkc.library_sync', update_kodi_library=lambda **_: REFRESHED.append(1))
    spec = importlib.util.spec_from_file_location('pkc.texts', os.path.join(ADDON, 'resources/lib/texts.py'))
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


REFRESHED = []
T = load()
SERVER = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
threading.Thread(target=SERVER.serve_forever, daemon=True).start()
T.PROVIDER = f'http://127.0.0.1:{SERVER.server_port}/library/metadata/'


class TextsTests(unittest.TestCase):
    def setUp(self):
        for name in os.listdir(FOLDER):
            os.remove(os.path.join(FOLDER, name))
        SETTINGS.clear()
        SETTINGS.update(textLanguage='en', plexToken='secret')
        ASKED.clear()
        REFRESHED.clear()
        Provider.broken = False
        plex, video = (sqlite3.connect(os.path.join(FOLDER, name + '.db')) for name in ('plex', 'video'))
        plex.executescript('''CREATE TABLE movie(plex_id INTEGER PRIMARY KEY, plex_guid, kodi_id);
            CREATE TABLE show(plex_id INTEGER PRIMARY KEY, plex_guid, kodi_id);
            CREATE TABLE season(plex_id INTEGER PRIMARY KEY, plex_guid, show_id, kodi_id);
            CREATE TABLE episode(plex_id INTEGER PRIMARY KEY, plex_guid, show_id, kodi_id);
            INSERT INTO movie VALUES (1, 'plex://movie/m1', 11), (2, 'plex://movie/m2', 12), (3, 'local://3', 13), (4, 'plex://movie/m1', 14),
                (5, 'plex://movie/unknown', 15), (6, NULL, 16);
            INSERT INTO show VALUES (20, 'plex://show/s1', 21), (30, 'local://30', 31);
            INSERT INTO season VALUES (21, 'plex://season/a1', 20, 41), (22, 'plex://season/a2', 20, 42), (31, 'local://31', 30, 43);''')
        plex.executemany('INSERT INTO episode VALUES (?, ?, ?, ?)', [(50 + n, f'plex://episode/e{n}', 20, 60 + n) for n in range(1, 8)])
        plex.execute("INSERT INTO episode VALUES (70, 'plex://episode/e1', 30, 80)")        # a show without a match
        video.executescript('''CREATE TABLE movie(idMovie INTEGER PRIMARY KEY, c00, c01, c03, c10, c14, c16);
            CREATE TABLE tvshow(idShow INTEGER PRIMARY KEY, c00, c01, c08, c09, c15);
            CREATE TABLE seasons(idSeason INTEGER PRIMARY KEY, name);
            CREATE TABLE episode(idEpisode INTEGER PRIMARY KEY, c00, c01);
            CREATE TABLE genre_link(id, type, name);
            INSERT INTO movie VALUES (11, 'Die Matrix', 'Ein Hacker', NULL, 'Matrix', 'Sci-Fi / Action', 'Die Matrix'),
                (12, 'Oben', 'Ein Haus', 'Hoch', 'Oben', 'Komödie', 'Oben'), (13, 'Ferien', 'Privat', NULL, 'Ferien', NULL, 'Ferien'),
                (14, 'Die Matrix', 'Ein Hacker', NULL, 'Matrix', 'Sci-Fi / Action', 'Die Matrix'), (15, 'Unbekannt', NULL, NULL, 'Unbekannt', NULL, 'Unbekannt'),
                (16, 'Nichts', NULL, NULL, 'Nichts', NULL, 'Nichts');
            INSERT INTO tvshow VALUES (21, 'Angriff der Titanen', 'Mauern', 'Action', 'Angriff der Titanen', 'Angriff'), (31, 'Eigenes', '', NULL, 'Eigenes', 'Eigenes');
            INSERT INTO seasons VALUES (41, 'Staffel 1'), (42, 'Staffel 2'), (43, 'Staffel 1');''')
        video.executemany('INSERT INTO episode VALUES (?, ?, ?)', [(60 + n, f'Folge {n}', f'Über {n}') for n in range(1, 8)])
        video.execute("INSERT INTO episode VALUES (80, 'Folge 1', 'Über 1')")
        for db in (plex, video):
            db.commit()
            db.close()

    @staticmethod
    def video(query):
        db = sqlite3.connect(os.path.join(FOLDER, 'video.db'))
        try:
            return db.execute(query).fetchall()
        finally:
            db.close()

    def all(self):
        return [self.video(f'SELECT * FROM {t} ORDER BY 1') for t in ('movie', 'tvshow', 'seasons', 'episode')]

    @staticmethod
    def run_thread():
        T.TextsThread().run()

    def test_everything_into_english(self):
        self.run_thread()
        movies = {row[0]: row[1:] for row in self.video('SELECT * FROM movie')}
        self.assertEqual(movies[11], ('The Matrix', 'A hacker', 'Free your mind', 'Matrix', 'Science Fiction / Action', 'Die Matrix'))
        self.assertEqual(movies[14], movies[11])                       # a second edition of the same film
        self.assertEqual(movies[12], ('Up', 'Ein Haus', 'Hoch', 'Up!', 'Comedy', 'Oben'))      # no English text: the old one stays
        self.assertEqual([movies[n][0] for n in (13, 15, 16)], ['Ferien', 'Unbekannt', 'Nichts'])
        self.assertEqual(self.video('SELECT * FROM tvshow WHERE idShow = 21'),
                         [(21, 'Attack on Titan', 'Walls', 'Action', 'Angriff der Titanen', 'Attack on Titan')])
        self.assertEqual(self.video('SELECT name FROM seasons ORDER BY 1'), [('Season 1',), ('Season 2',), ('Staffel 1',)])
        self.assertEqual(self.video('SELECT c00, c01 FROM episode WHERE idEpisode IN (61, 67) ORDER BY 1'),
                         [('Episode number 1', 'About 1'), ('Episode number 7', 'About 7')])
        self.assertEqual(self.video("SELECT name FROM genre_link WHERE id = 11"), [('Science Fiction',), ('Action',)])
        self.assertEqual(SETTINGS['textLanguageDone'], 'en')
        self.assertEqual({x[1:] for x in ASKED}, {('en', 'secret')})
        self.assertEqual(sorted(x[0] for x in ASKED), sorted(['m1', 'm2', 'unknown', 's1', 's1/children', 'a1/children', 'a2/children', 'e7']))
        self.assertEqual(REFRESHED, [1])

    def test_second_run_is_silent(self):
        self.run_thread()
        ASKED.clear()
        self.run_thread()
        self.assertEqual((ASKED, REFRESHED), ([], [1]))

    def test_back_to_the_server(self):
        before = self.all()
        self.run_thread()
        self.assertNotEqual(self.all(), before)
        ASKED.clear()
        SETTINGS['textLanguage'] = ''
        self.run_thread()
        after = self.all()
        self.assertEqual(after[1:], before[1:])
        self.assertEqual([r[1:3] + r[4:] for r in after[0]], [r[1:3] + r[4:] for r in before[0]])
        self.assertEqual((SETTINGS['textLanguageDone'], ASKED), ('', []))

    def test_another_language_keeps_the_servers_texts(self):
        before = self.all()
        self.run_thread()
        SETTINGS['textLanguage'] = 'fr'
        self.run_thread()
        self.assertEqual(SETTINGS['textLanguageDone'], 'fr')
        SETTINGS['textLanguage'] = ''
        self.run_thread()
        self.assertEqual(self.all()[1:], before[1:])

    def test_plex_is_down(self):
        before = self.all()
        Provider.broken = True
        self.run_thread()
        self.assertEqual((self.all(), SETTINGS.get('textLanguageDone', '')), (before, ''))
        Provider.broken = False
        self.run_thread()
        self.assertEqual(SETTINGS['textLanguageDone'], 'en')

    def test_pages(self):
        T.PAGE, page = 3, T.PAGE
        try:
            self.run_thread()
        finally:
            T.PAGE = page
        self.assertEqual(self.video("SELECT COUNT(*) FROM episode WHERE c00 LIKE 'Episode number%'"), [(8,)])

    def test_genre_names(self):
        self.run_thread()
        db = sqlite3.connect(T.DB_PATH)
        self.assertEqual(db.execute('SELECT * FROM genres ORDER BY pms').fetchall(),
                         [('en', 'Action', 'Action', 3), ('en', 'Komödie', 'Comedy', 1), ('en', 'Sci-Fi', 'Science Fiction', 2)])
        db.close()

    # ---------------- one item, as the sync gets it
    XML = ('<MediaContainer librarySectionTitle="Serien"><Video type="episode" guid="plex://episode/{}" title="Folge" summary="Etwas" '
           'parentGuid="plex://season/a1" parentTitle="Staffel 1" grandparentGuid="plex://show/s1" grandparentTitle="Angriff der Titanen">'
           '<Genre tag="Krieg"/><Media/></Video></MediaContainer>')

    def test_new_episode(self):
        self.run_thread()
        ASKED.clear()
        PLEX['e8'] = {'type': 'episode', 'title': 'Brand new', 'summary': 'New'}
        try:
            shown = T.put(ET.fromstring(self.XML.format('e8')))[0]
            self.assertEqual((shown.get('title'), shown.get('grandparentTitle'), ASKED), ('Folge', 'Attack on Titan', []))
            item = T.put(ET.fromstring(self.XML.format('e8')), fresh=True)[0]
        finally:
            del PLEX['e8']
        self.assertEqual((item.get('title'), item.get('summary'), item.get('titleOfPms'), item.get('parentTitle')), ('Brand new', 'New', 'Folge', 'Season 1'))
        self.assertEqual([g.get('tag') for g in item.findall('Genre')], ['Krieg'])
        self.assertEqual([x[0] for x in ASKED], ['e8'])
        T.put(ET.fromstring(self.XML.format('e8')), fresh=True)
        self.assertEqual(len(ASKED), 1)

    def test_new_movie_gets_genres(self):
        self.run_thread()
        item = T.put(ET.fromstring('<MediaContainer><Video type="movie" guid="plex://movie/m1" title="Die Matrix"><Genre tag="Sci-Fi"/><Role tag="K"/>'
                                   '</Video></MediaContainer>'))[0]
        self.assertEqual([g.get('tag') for g in item.findall('Genre')], ['Science Fiction', 'Action'])
        self.assertEqual((item.get('titleSort'), len(item.findall('Role'))), ('Matrix', 1))

    def test_nothing_changes_without_the_setting(self):
        for language, finished in (('', ''), ('en', '')):
            SETTINGS.update(textLanguage=language, textLanguageDone=finished)
            text = self.XML.format('e1')
            self.assertEqual(ET.tostring(T.put(ET.fromstring(text), fresh=True)), ET.tostring(ET.fromstring(text)))
        self.assertEqual(ASKED, [])
        for answer in (None, 401, True):
            self.assertIs(T.put(answer), answer)

    def test_item_arrives_although_plex_is_down(self):
        self.run_thread()
        Provider.broken = True
        item = T.put(ET.fromstring(self.XML.format('e9')), fresh=True)[0]
        self.assertEqual(item.get('title'), 'Folge')


if __name__ == '__main__':
    start = time.monotonic()
    unittest.main(verbosity=1)
