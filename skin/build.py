#!/usr/bin/env python3
"""Builds skin.plexux from a pinned Arctic Fuse 3 version: upstream files + patches.py + overlay/.

    skin/build.py                      build the pinned version into dist/skin.plexux (+ zip with --zip)
    skin/build.py --compare v3.9.0     what an update would mean: which patches still fit, what changed upstream
    skin/build.py --tag v3.9.0         build another version (pin it in upstream.json when it works)

The original is cloned into upstream/af3-git the first time (address: upstream.json).
"""
import argparse
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import xml.dom.minidom
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CLONE = os.path.join(ROOT, 'upstream', 'af3-git')
sys.path.insert(0, HERE)
import patches  # noqa: E402

PKC = 'plugin.video.plexkodiconnect'
DROP = ('.git', '.github', '.gitignore', '.gitattributes', 'Readme.md')


def pin():
    with open(os.path.join(HERE, 'upstream.json'), encoding='utf-8') as f:
        return json.load(f)


def git(*args):
    return subprocess.run(['git', '-C', CLONE, *args], check=True, capture_output=True).stdout


def fetch(tag):
    """The original as a clone in upstream/, made the first time somebody builds this."""
    if not os.path.isdir(CLONE):
        subprocess.run(['git', 'clone', '-q', pin()['repository'], CLONE], check=True)
    if subprocess.run(['git', '-C', CLONE, 'rev-parse', '-q', '--verify', f'{tag}^{{commit}}'], capture_output=True).returncode:
        git('fetch', '-q', '--tags', 'origin')


def export(tag, target):
    fetch(tag)
    shutil.rmtree(target, ignore_errors=True)
    os.makedirs(target)
    with tarfile.open(fileobj=io.BytesIO(git('archive', '--format=tar', tag))) as tar:
        tar.extractall(target, filter='data')
    for name in DROP:
        path = os.path.join(target, name)
        shutil.rmtree(path) if os.path.isdir(path) else os.path.exists(path) and os.remove(path)


def apply_patches(target):
    """[(file, function, note, error or None)]"""
    result = []
    for relative, patch, note in patches.PATCHES:
        paths = sorted(glob.glob(os.path.join(target, relative)))
        error = None if paths else 'file is gone'
        for path in paths:
            with open(path, encoding='utf-8') as f:
                text = f.read()
            try:
                new, _ = patch(text)
            except patches.PatchError as exc:
                error = str(exc)
                break
            if new != text:
                with open(path, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(new)
        result.append((relative, patch.__name__, note, error))
    return result


def helper_version():
    with open(os.path.join(ROOT, 'script.plexux.helper', 'addon.xml'), encoding='utf-8') as f:
        return re.search(r'<addon[^>]* version="([^"]+)"', f.read())[1]


def pkc_version():
    """An older or the original PlexKodiConnect is replaced with the skin. Where there is none, install.py brings it later:
    its questions would come up while Kodi changes the skin."""
    folder = os.path.join(ROOT, 'pkc', 'patches', PKC)
    found = []
    for name in sorted(os.listdir(folder)):
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            found += re.findall(r'^\+<addon [^>]*version="([^"]+)"', f.read(), re.M)
    return found[-1]


def write_addon_xml(target, conf, tag):
    path = os.path.join(target, 'addon.xml')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    text = patches.resub(text, r'<addon [^>]*>', f'<addon id="skin.plexux" name="PlexUX" '
                         f'provider-name="PlexUX, based on Arctic Fuse 3 by jurialmunkey" version="{conf["version"]}">')
    text = patches.replace(text, '    </requires>', f'        <import addon="script.plexux.helper" version="{helper_version()}" />\n'
                                             f'        <import addon="{PKC}" version="{pkc_version()}" optional="true" />\n    </requires>')
    # rows, pictures and logos come from script.plexux.helper: its services would only cost time and memory
    text = patches.resub(text, r'\n\s*<import addon="plugin\.video\.themoviedb\.helper"[^>]*/>', '')
    text = re.sub(r'\n\s*<(summary|description) lang="(?!en|de)[^>]*>.*?</\1>', '', text)
    text = patches.resub(text, r'<summary lang="en">.*?</summary>', '<summary lang="en">Plex-like interface for Kodi</summary>')
    text = patches.resub(text, r'<summary lang="de">.*?</summary>', '<summary lang="de">Oberfläche im Stil von Plex</summary>')
    credit = f'Arctic Fuse 3 {tag.lstrip("v")} by jurialmunkey with changes by PlexUX. Not affiliated with Plex Inc.'
    text = patches.resub(text, r'<description lang="en">.*?</description>', f'<description lang="en">{credit}</description>')
    text = patches.resub(text, r'<description lang="de">.*?</description>',
                         f'<description lang="de">Arctic Fuse 3 {tag.lstrip("v")} von jurialmunkey mit Änderungen von PlexUX. '
                         'Keine Verbindung zu Plex Inc.</description>')
    text = patches.replace(text, '<source />', f'<source>{conf["repository"]}</source>')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    with open(os.path.join(target, 'NOTICE.txt'), 'w', encoding='utf-8') as f:
        f.write(f'PlexUX skin {conf["version"]}\n\nBased on Arctic Fuse 3 {tag} by jurialmunkey\n{conf["repository"]}\n'
                'Licence: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (see LICENSE.txt).\n'
                'Changed by PlexUX: name, colours, hub tabs, side menu, info line, player bars, start picture.\n'
                'The changes are under the same licence. Not affiliated with or endorsed by Plex Inc. or the Kodi Foundation.\n')


def check_xml(target):
    bad = []
    for path in glob.glob(os.path.join(target, '1080i', '*.xml')) + [os.path.join(target, 'addon.xml')]:
        try:
            xml.dom.minidom.parse(path)
        except Exception as exc:
            bad.append(f'{os.path.relpath(path, target)}: {exc}')
    return bad


def build(tag, target):
    conf = pin()
    export(tag, target)
    patches.FOLDER = target
    result = apply_patches(target)
    failed = [r for r in result if r[3]]
    if not failed:
        write_addon_xml(target, conf, tag)
        shutil.copytree(os.path.join(HERE, 'overlay'), target, dirs_exist_ok=True)
    bad = check_xml(target)
    for relative, name, _, error in result:
        print(f'{"FAIL" if error else "ok  "} {name:26} {relative}{"  -> " + error if error else ""}')
    for line in bad:
        print('FAIL xml', line)
    return not failed and not bad


def make_zip(target, out):
    conf = pin()
    path = os.path.join(out, f'skin.plexux-{conf["version"]}.zip')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for folder, _, files in os.walk(target):
            for name in sorted(files):
                full = os.path.join(folder, name)
                z.write(full, os.path.relpath(full, os.path.dirname(target)))
    print(path, os.path.getsize(path) // 1024, 'KB')


def compare(new):
    """Upstream changes from the pinned version to `new`, sorted into the parts PlexUX touches."""
    conf = pin()
    old = conf['tag']
    target = os.path.join(ROOT, 'dist', 'compare')
    export(new, target)
    result = apply_patches(target)
    changed = [line.split('\t') for line in git('diff', '--name-status', old, new).decode().splitlines()]
    names = {c[-1]: c[0] for c in changed}
    ours = {r[0] for r in result} | {os.path.relpath(p, os.path.join(HERE, 'overlay')) for p in
                                     glob.glob(os.path.join(HERE, 'overlay', '**', '*.xml'), recursive=True)}
    lines = [f'# Update {old} -> {new}', '', '## Patches', '']
    for relative, name, note, error in result:
        mark = 'PASST NICHT: ' + error if error else 'Datei geändert, ansehen' if relative in names else 'unverändert'
        lines.append(f'- [ ] `{name}` ({relative}): {note}. {mark}')
    lines += ['', '## Ganze Dateien von uns, die sich im Original geändert haben', '']
    overlay = [n for n in names if os.path.exists(os.path.join(HERE, 'overlay', n))]
    lines += [f'- [ ] {n}: `git -C upstream/af3-git diff {old} {new} -- {n}`' for n in overlay] or ['- keine']
    lines += ['', '## Commits', ''] + [f'- {c}' for c in git('log', '--format=%h %s', f'{old}..{new}').decode().splitlines()]
    lines += ['', f'{len(changed)} Dateien geändert, davon {sum(n in ours for n in names)} mit Patches von uns.']
    path = os.path.join(ROOT, 'dist', f'update-{new}.md')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n'.join(lines[:40]))
    print('->', path)
    return not any(r[3] for r in result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--tag')
    parser.add_argument('--compare')
    parser.add_argument('--zip', action='store_true')
    args = parser.parse_args()
    os.makedirs(os.path.join(ROOT, 'dist'), exist_ok=True)
    if args.compare:
        sys.exit(0 if compare(args.compare) else 1)
    out = os.path.join(ROOT, 'dist', 'skin.plexux')
    ok = build(args.tag or pin()['tag'], out)
    if ok and args.zip:
        make_zip(out, os.path.dirname(out))
    sys.exit(0 if ok else 1)
