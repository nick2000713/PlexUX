"""python3 pkc/tests/test_artwork.py  (after pkc/build.py: reads dist/plugin.video.plexkodiconnect)

Pictures go into Kodi's cache without its web server: nobody has to switch that on for PlexUX.
"""
import importlib.util
import os
import sys
import types
import unittest
import urllib.parse
import xml.etree.ElementTree as etree

ADDON = os.environ.get('PKC') or os.path.join(os.path.dirname(__file__), '..', '..', 'dist', 'plugin.video.plexkodiconnect')
OPENED = []


def module(name, **attributes):
    m = types.ModuleType(name)
    m.__dict__.update(attributes)
    sys.modules[name] = m
    return m


class File:
    def __init__(self, path):
        OPENED.append(path)
        if 'broken' in path:
            raise OSError

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def size(self):
        return 0 if 'missing' in OPENED[-1] else 1


module('xbmcvfs', File=File)
module('pkca.kodi_db', KodiVideoDB=None, KodiMusicDB=None, KodiTextureDB=None)
root = module('pkca', app=module('pkca.app'), backgroundthread=module('pkca.backgroundthread', KillableThread=object),
              utils=module('pkca.utils', quote=urllib.parse.quote))
root.__path__ = []
spec = importlib.util.spec_from_file_location('pkca.artwork', os.path.join(ADDON, 'resources/lib/artwork.py'))
artwork = importlib.util.module_from_spec(spec)
spec.loader.exec_module(artwork)


class Lenient(types.ModuleType):
    """Everything the tested part does not need."""
    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        return name


for name in ('pkca.variables', 'pkca.downloadutils', 'pkca.plex_api', 'pkca.plex_api.fanart_lookup'):
    sys.modules[name] = Lenient(name)
sys.modules['pkca.plex_api'].__path__ = []
sys.modules['pkca.plex_api'].fanart_lookup = sys.modules['pkca.plex_api.fanart_lookup']
root.variables, root.downloadutils = sys.modules['pkca.variables'], sys.modules['pkca.downloadutils']
root.variables.KODI_TO_PLEX_ARTWORK = {}
root.app.CONN = types.SimpleNamespace(server='http://pms')
spec = importlib.util.spec_from_file_location('pkca.plex_api.artwork', os.path.join(ADDON, 'resources/lib/plex_api/artwork.py'))
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


class LogoTests(unittest.TestCase):
    def artwork(self, xml, kind='PLEX_TYPE_MOVIE'):
        item = api.Artwork()
        item.xml, item.plex_type = etree.fromstring(xml), kind
        item.attach_plex_token_to_url = lambda url: url + '&token'
        return item.artwork()

    def test_the_logo_comes_from_plex_with_its_transparency(self):
        xml = '<Video><Image type="background" url="/b"/><Image type="clearLogo" url="/library/metadata/1/clearLogo/2"/></Video>'
        for kind in ('PLEX_TYPE_MOVIE', 'PLEX_TYPE_SHOW'):
            url = self.artwork(xml, kind)['clearlogo']
            self.assertIn('format=png', url)
            self.assertTrue(url.endswith('&url=/library/metadata/1/clearLogo/2&token'))

    def test_without_one_the_title_stays_text(self):
        self.assertEqual(self.artwork('<Video><Image type="background" url="/b"/></Video>'), {})
        self.assertEqual(self.artwork('<Video/>'), {})


class ArtworkTests(unittest.TestCase):
    def test_the_picture_is_opened_under_the_name_kodi_gives_it(self):
        artwork.cache_url('http://pms:32400/library/metadata/1/thumb/2?a=b c')
        self.assertEqual(OPENED.pop(), 'image://http%3A%2F%2Fpms%3A32400%2Flibrary%2Fmetadata%2F1%2Fthumb%2F2%3Fa%3Db%20c/')

    def test_a_picture_that_is_gone_stops_nothing(self):
        artwork.cache_url('http://pms/missing')
        artwork.cache_url('http://pms/broken')

    def test_nothing_asks_for_the_web_server(self):
        for where, _, files in os.walk(os.path.join(ADDON, 'resources', 'lib')):
            for name in files:
                if name.endswith('.py'):
                    with open(os.path.join(where, name), encoding='utf-8') as f:
                        self.assertNotIn('services.webserver', f.read(), name)


if __name__ == '__main__':
    unittest.main()
