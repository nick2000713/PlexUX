"""Small Kodi boundary doubles for running the helper's regressions on a PC."""
import sys
import types
from pathlib import Path


class Window:
    windows = {}

    def __new__(cls, *args, **kwargs):
        if cls is Window:
            return cls.windows.setdefault(args[0], object.__new__(cls))
        obj = object.__new__(cls)
        obj.props = {}
        return obj

    def __init__(self, *args, **kwargs):
        if not hasattr(self, 'props'):
            self.props = {}

    def setProperty(self, key, value):
        self.props[key] = value

    def getProperty(self, key):
        return self.props.get(key, '')

    def clearProperty(self, key):
        self.props.pop(key, None)

    def close(self):
        pass

    def doModal(self):
        pass


class Player:
    def __init__(self):
        self.playing = False
        self.position = 0
        self.duration = 1200
        self.seeks = []

    def isPlayingVideo(self):
        return self.playing

    def getTime(self):
        return self.position

    def getTotalTime(self):
        return self.duration

    def seekTime(self, value):
        self.seeks.append(value)


class Addon:
    def __init__(self, *args):
        pass

    def getAddonInfo(self, key):
        return str(Path(__file__).resolve().parents[1]) if key == 'path' else ''

    def getLocalizedString(self, key):
        return str(key)


def install():
    root = str(Path(__file__).resolve().parents[1])
    sys.path.insert(0, root)
    xbmc = types.ModuleType('xbmc')
    xbmc.getGlobalIdleTime = lambda: 0
    xbmc.Player = Player
    xbmc.Monitor = lambda: types.SimpleNamespace(abortRequested=lambda: False)
    xbmc.LOGINFO, xbmc.LOGWARNING, xbmc.LOGERROR, xbmc.ISO_639_1, xbmc.ENGLISH_NAME = range(5)
    xbmc.log = lambda *args: None
    xbmc.getLanguage = lambda *args: 'en'
    xbmc.convertLanguage = lambda code, fmt: {'eng': 'English', 'en': 'English', 'ger': 'German', 'de': 'German'}.get(code, '')
    xbmc.executeJSONRPC = lambda *args: '{"result": {}}'
    xbmc.getCondVisibility = lambda *args: False
    xbmc.getInfoLabel = lambda *args: ''
    xbmc.getLocalizedString = str
    xbmc.executebuiltin = lambda *args: None
    xbmcgui = types.ModuleType('xbmcgui')
    xbmcgui.Window = Window
    xbmcgui.WindowXMLDialog = Window
    xbmcgui.getCurrentWindowId = lambda: 10000
    xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PREVIOUS_MENU = 92, 10
    addon = types.ModuleType('xbmcaddon')
    addon.Addon = Addon
    vfs = types.ModuleType('xbmcvfs')
    # the profile (hold files, given-back settings) in a scratch folder, not in a 'special:' folder of the repo
    import tempfile
    profile = tempfile.mkdtemp(prefix='plexux-tests-') + '/'
    vfs.translatePath = lambda path: path.replace('special://profile/', profile, 1)
    sys.modules.update(xbmc=xbmc, xbmcgui=xbmcgui, xbmcaddon=addon, xbmcvfs=vfs, xbmcplugin=types.ModuleType('xbmcplugin'))
