"""python3 pkc/tests/test_signin.py  (after pkc/build.py: reads dist/plugin.video.plexkodiconnect)

A new installation asks for the Plex user only if there is something to choose.
"""
import importlib.util
import os
import sys
import types
import unittest

ADDON = os.environ.get('PKC') or os.path.join(os.path.dirname(__file__), '..', '..', 'dist', 'plugin.video.plexkodiconnect')


def module(name, **attributes):
    m = types.ModuleType(name)
    m.__dict__.update(attributes)
    sys.modules[name] = m
    return m


class BaseWindow:
    opened = []

    @classmethod
    def open(cls, users):
        cls.opened.append(users)
        return types.SimpleNamespace(user=users[0] if users else None, aborted=False)


def person(protected=False):
    return types.SimpleNamespace(id='1', title='a', isProtected=protected, authToken=None)


module('xbmc', executebuiltin=lambda *a: None)
module('xbmcgui')
plex_tv = module('pkcs.plex_tv')
root = module('pkcs', backgroundthread=module('pkcs.backgroundthread', Task=object), plex_tv=plex_tv,
              utils=module('pkcs.utils', settings=lambda name: name), variables=module('pkcs.variables', ADDON_PATH=''))
root.__path__ = []
windows = module('pkcs.windows', kodigui=module('pkcs.windows.kodigui', BaseWindow=BaseWindow))
windows.__path__ = []
spec = importlib.util.spec_from_file_location('pkcs.windows.userselect', os.path.join(ADDON, 'resources/lib/windows/userselect.py'))
userselect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(userselect)


class SignInTests(unittest.TestCase):
    def choose(self, users, token='token'):
        plex_tv.plex_home_users = lambda _: users
        plex_tv.switch_home_user = lambda *a: token
        BaseWindow.opened.clear()
        return userselect.start()

    def test_the_only_user_is_not_asked_for(self):
        user, aborted = self.choose([person()])
        self.assertEqual((user.authToken, aborted, BaseWindow.opened), ('token', False, []))

    def test_everything_else_opens_the_window(self):
        for users, token in (([person(), person()], 'token'), ([person(protected=True)], 'token'), ([person()], None), ([], None)):
            self.choose(users, token)
            self.assertEqual(BaseWindow.opened, [users])


if __name__ == '__main__':
    unittest.main()
