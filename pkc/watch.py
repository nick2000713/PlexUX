"""What is new at PlexKodiConnect? python3 pkc/watch.py  (asks GitHub without a login, changes nothing)

Lists commits since our pinned version, releases, and open pull requests that are neither among our patches nor in
"looked_at" of upstream.json. Look at one: add .patch to its address. Decided against it: note number and reason in looked_at.
"""
import json
import os
import re
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
API = 'https://api.github.com/repos/croneter/PlexKodiConnect/'
BRANCH = 'python3-beta'


def ask(path):
    request = urllib.request.Request(API + path, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'python'})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return json.load(answer)


def taken():
    """Numbers of the pull requests that the changelog in our patches names."""
    folder, found = os.path.join(HERE, 'patches', 'plugin.video.plexkodiconnect'), set()
    for name in os.listdir(folder):
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            for line in re.findall(r'^\+- .*', f.read(), re.M):
                found.update(int(n) for n in re.findall(r'#(\d+)', line))
    return found


def news(commits, pulls, ours, looked_at):
    """(lines for commits, lines for pull requests that need a look, our patches that are no longer open)"""
    lines = [f"{c['sha'][:8]} {c['commit']['message'].splitlines()[0]}" for c in commits if len(c['parents']) < 2]
    numbers = {p['number'] for p in pulls}
    new = [f"#{p['number']} {p['updated_at'][:10]} {p['title']} ({p['user']['login']})\n    {p['html_url']}"
           for p in pulls if p['number'] not in ours and str(p['number']) not in looked_at]
    return lines, new, sorted(ours - numbers)


def main():
    with open(os.path.join(HERE, 'upstream.json'), encoding='utf-8') as f:
        info = json.load(f)['plugin.video.plexkodiconnect']
    compared = ask(f"compare/{info['commit']}...{BRANCH}")
    pulls = [p for page in (1, 2) for p in ask(f'pulls?state=open&per_page=100&page={page}')]
    commits, new, closed = news(compared['commits'], pulls, taken(), info['looked_at'])
    print(f"since {info['version']}: {len(commits)} commits, newest release {ask('releases/latest')['tag_name']}")
    print('\n'.join(commits))
    print(f'\npull requests nobody here has looked at: {len(new)}')
    print('\n'.join(new))
    if closed:
        print('\nno longer open, taken over there? ' + ' '.join(f'#{n}' for n in closed))


if __name__ == '__main__':
    main()
