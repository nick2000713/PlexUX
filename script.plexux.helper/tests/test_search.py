"""The search answers the same with the Rust index as with the Python one that replaces it on other devices."""
import random
import subprocess
import unittest
from pathlib import Path

try:
    import kodi_fakes
except ImportError:
    from tests import kodi_fakes
kodi_fakes.install()

from resources.lib import search

CRATE = Path(__file__).resolve().parents[2] / 'native' / 'search'
NAMES = ['The Mentalist', 'Mental', 'Men', 'Mad Men', 'Women', 'Testament', 'Spider-Man', 'Spider-Man: No Way Home',
         'Phantom Hawk', 'Tom Hanks', 'Die fabelhafte Welt der Amélie', "Schindler's List", 'Schindlers Liste',
         'Groß & Klein', 'Æon Flux', 'Œuvre', 'Łódź', '進撃の巨人', 'Attack on Titan', '...', '3 %', 'S.W.A.T.',
         'M*A*S*H', 'Ein Platz an der Sonne', 'Odan, der Sonderbotschafter', 'A', 'I, Robot', 'The', 'İstanbul', 'ﬁn']


def native_binary():
    """Built for this PC; None without Rust."""
    try:
        subprocess.run(['cargo', '+stable', 'build', '--release', '--quiet'], cwd=CRATE, check=True, timeout=100)
    except (OSError, subprocess.SubprocessError):
        return None
    return CRATE / 'target' / 'release' / 'plexux-search'


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = random.Random(1)
        words = ' '.join(NAMES).split()
        rows = NAMES + [' '.join(rng.choice(words) for _ in range(rng.randint(1, 5))) for _ in range(3000)]
        cls.text = '\n'.join(f'{i}\t{name}' for i, name in enumerate(rows))
        cls.rows = rows
        cls.python = search.Fallback()
        cls.python.load('movie', cls.text)

    @staticmethod
    def titles(term, limit=5):
        engine = search.Fallback()
        engine.load('movie', '\n'.join(f'{i}\t{name}' for i, name in enumerate(NAMES)))
        return [NAMES[i] for i in engine.find(term, {'movie': limit})['movie']]

    def test_best_match_first(self):
        self.assertEqual(self.titles('men', 1), ['Men'])
        self.assertEqual(self.titles('amelie', 1), ['Die fabelhafte Welt der Amélie'])
        self.assertIn('Spider-Man', self.titles('spider man', 1))
        self.assertEqual(self.titles('gross and', 1), ['Groß & Klein'])

    def test_nothing_typed_or_found(self):
        self.assertEqual(self.titles('...'), [])
        self.assertEqual(self.titles('qqqq'), [])

    def test_native_index_gives_the_same_answers(self):
        binary = native_binary()
        if not binary:
            self.skipTest('Rust is not installed')
        native = search.Native.__new__(search.Native)
        native.process = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        native.kinds = []
        try:
            self.assertEqual(native.load('movie', self.text), len(self.rows))
            self.assertEqual(native.load('movie', self.text), len(self.rows))      # replaces, not doubles
            folded = [search.fold(n) for n in NAMES]
            terms = {n[:k] for n in NAMES + folded for k in range(1, len(n) + 1)} | {n.replace(' ', '') for n in folded}
            for term in sorted(terms):
                for limit in (3, 40):
                    # equal titles have no order of their own: compare the titles, not the ids
                    answers = [[search.fold(self.rows[i]) for i in engine.find(term, {'movie': limit})['movie']]
                               for engine in (native, self.python)]
                    self.assertEqual(*answers, f'{term!r} limit {limit}')
        finally:
            native.close()


if __name__ == '__main__':
    unittest.main()
