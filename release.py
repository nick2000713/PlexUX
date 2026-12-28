#!/usr/bin/env python3
"""Packs what other people install: the skin, the add-on and PlexKodiConnect as zip files for Kodi, and the repository
through which Kodi finds them and their updates.

    python3 native/build.py && python3 pkc/build.py && python3 -m unittest discover -s script.plexux.helper/tests && python3 release.py

    dist/release    the zip files, attached to a release on GitHub
    dist/pages      the web page whose address is typed into Kodi: the repository add-on and the list of what there is

Stops when something private is in a package (names, addresses, tokens). Nothing is uploaded, publish.py does that.
For a test: release.py --test http://127.0.0.1:8000/ also makes dist/fresh, to be served under that address
"""
import argparse
import getpass
import hashlib
import io
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tarfile
import xml.dom.minidom
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, 'dist', 'release')
PAGES = os.path.join(ROOT, 'dist', 'pages')
SITE = 'https://nick2000713.github.io/PlexUX/'
FILES = 'https://github.com/nick2000713/PlexUX/releases/download/'
# the skin's dependencies come from their author's own repository
OTHERS = 'https://raw.githubusercontent.com/jurialmunkey/repository.jurialmunkey/master/repo/zips/'
REPOSITORY, REPOSITORY_VERSION = 'repository.plexux', '1.0.0'
HELPER = 'script.plexux.helper'
PKC = [f'plugin.video.plexkodiconnect{x}' for x in ('', '.movies', '.tvshows')]
PACKED = []
NOT_SHIPPED = ('tests', '__pycache__', 'special:')
# /home/<name>, but not Kodi's special://home/ or Plex's /hubs/home/
PRIVATE = [rb'(?<![/\w])/home/[a-z]', rb'10[.]10[.]\d+[.]\d+', rb'192[.]168[.]\d+[.]\d+', rb'X-Plex-Token=[A-Za-z0-9_-]{8,}',
           rb'[A-Za-z0-9._+-]+@(?:gmail|gmx|outlook|proton|bluewin|icloud|hotmail)[.]']


def words():
    """This person's own names, asked from the machine so that they stand in no file."""
    found = {getpass.getuser(), pwd.getpwuid(os.getuid()).pw_gecos.split(',')[0]}
    for key in ('user.name', 'user.email'):
        for scope in ('--global', '--local'):
            value = subprocess.run(['git', 'config', scope, key], capture_output=True, text=True, cwd=ROOT).stdout.strip()
            if 'noreply' in value:
                continue
            found.add(value)
            if '@' in value:
                found.update(re.split(r'[^A-Za-z]+', value.split('@')[0].split('+')[0]))
    extra = os.path.join(ROOT, '.private-words')         # one per line, not in git
    if os.path.exists(extra):
        with open(extra, encoding='utf-8') as f:
            found.update(f.read().split())
    # who wrote a public pull request under a name has published it already
    authors = set()
    for where, _, files in os.walk(os.path.join(ROOT, 'pkc', 'patches')):
        for file in files:
            with open(os.path.join(where, file), encoding='utf-8') as f:
                authors.update(re.findall(r'^From: ([^<\n]+) <([^>\n]+)>', f.read(), re.M))
    return [re.escape(w.encode()) for w in found - {x for a in authors for x in a} if len(w) > 3]


def private():
    return re.compile(b'|'.join(PRIVATE + words()), re.I)


def originals(name):
    """The files of PlexKodiConnect as croneter published them: what stands in there is public."""
    with open(os.path.join(ROOT, 'pkc', 'upstream.json'), encoding='utf-8') as f:
        info = json.load(f)[name]
    data = subprocess.run(['git', '-C', os.path.join(ROOT, 'upstream', info['folder']), 'archive', info['commit']], check=True,
                          stdout=subprocess.PIPE).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}


def tag():
    """Name of the release: the version of the add-on."""
    with open(os.path.join(ROOT, HELPER, 'addon.xml'), encoding='utf-8') as f:
        return 'v' + re.search(r'<addon[^>]*?\sversion="([^"]+)"', f.read(), re.S)[1]


def entry(folder, file):
    """The add-on's own description for the list, with the zip file and the pictures where they really are."""
    name = os.path.basename(folder)
    with open(os.path.join(folder, 'addon.xml'), encoding='utf-8') as f:
        text = re.sub(r'<\?xml[^>]*\?>\s*', '', f.read()).strip()
    pictures = os.path.join(PAGES, tag(), name)

    def picture(m):
        source = os.path.join(folder, m[2])
        if not os.path.exists(source):
            return ''
        os.makedirs(os.path.dirname(os.path.join(pictures, m[2])), exist_ok=True)
        shutil.copyfile(source, os.path.join(pictures, m[2]))
        return f'<{m[1]}>{name}/{m[2]}</{m[1]}>'
    text = re.sub(r'<(icon|fanart|screenshot)>([^<]+)</\1>', picture, text)
    return re.sub(r'(<extension point="(?:xbmc|kodi)\.addon\.metadata"[^>]*>)', rf'\1\n        <path>{tag()}/{file}</path>', text, count=1)


def repository(folders, site, files):
    """dist/pages: Kodi opens the address, finds one zip file, and that one knows this list."""
    listed = '\n'.join(entry(folder, file) for folder, file in folders)
    addons = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n{listed}\n</addons>\n'
    xml.dom.minidom.parseString(addons.encode())
    # in a folder of its own: Kodi has listed the first one when the user opened the address, and takes files there that
    # have no link for missing ones ("Could not connect to repository")
    os.makedirs(os.path.join(PAGES, 'list'), exist_ok=True)
    with open(os.path.join(PAGES, 'list', 'addons.xml'), 'w', encoding='utf-8') as f:
        f.write(addons)
    with open(os.path.join(PAGES, 'list', 'addons.xml.sha256'), 'w', encoding='utf-8') as f:
        f.write(hashlib.sha256(addons.encode()).hexdigest())
    own = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<addon id="{REPOSITORY}" name="PlexUX Repository" version="{REPOSITORY_VERSION}" provider-name="PlexUX">
    <extension point="xbmc.addon.repository" name="PlexUX Repository">
        <dir>
            <info compressed="false">{site}list/addons.xml</info>
            <checksum>{site}list/addons.xml.sha256</checksum>
            <datadir zip="true">{files}</datadir>
            <artdir>{site}</artdir>
        </dir>
        <dir>
            <info compressed="false">{OTHERS}addons.xml</info>
            <checksum>{OTHERS}addons.xml.md5</checksum>
            <datadir zip="true">{OTHERS}</datadir>
        </dir>
    </extension>
    <extension point="xbmc.addon.metadata">
        <summary lang="en_GB">PlexUX and its updates</summary>
        <summary lang="de_DE">PlexUX und seine Updates</summary>
        <description lang="en_GB">Install "PlexUX" under Program add-ons, it brings the rest. The add-ons by jurialmunkey that the skin needs come from their author's own repository.</description>
        <description lang="de_DE">Installiere "PlexUX" bei den Programm-Add-ons, es holt den Rest. Die Add-ons von jurialmunkey, die der Skin braucht, kommen aus dem Repository ihres Autors.</description>
        <platform>all</platform>
        <license>GPL-3.0-or-later</license>
        <assets>
            <icon>icon.png</icon>
        </assets>
    </extension>
</addon>
'''
    xml.dom.minidom.parseString(own.encode())
    file = f'{REPOSITORY}-{REPOSITORY_VERSION}.zip'
    with zipfile.ZipFile(os.path.join(PAGES, file), 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(f'{REPOSITORY}/addon.xml', own)
        z.write(os.path.join(ROOT, 'skin', 'overlay', 'icon.png'), f'{REPOSITORY}/icon.png')
    # Kodi lists the links whose text is their address
    with open(os.path.join(PAGES, 'index.html'), 'w', encoding='utf-8') as f:
        f.write('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>PlexUX</title></head><body>\n'
                '<p>Add this address as a source in Kodi\'s file manager, then install this file from zip:</p>\n'
                f'<a href="{file}">{file}</a>\n<p>The steps: github.com/nick2000713/PlexUX</p>\n</body></html>\n')
    open(os.path.join(PAGES, '.nojekyll'), 'w').close()


def pack(folder, skip=(), public=None):
    name = os.path.basename(folder)
    with open(os.path.join(folder, 'addon.xml'), encoding='utf-8') as f:
        version = re.search(r'<addon[^>]*?\sversion="([^"]+)"', f.read(), re.S)[1]
    secret = private()
    problems, path = [], os.path.join(OUT, f'{name}-{version}.zip')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for where, folders, files in os.walk(folder):
            folders[:] = sorted(d for d in folders if d not in skip)
            for file in sorted(files):
                if skip and where == folder and file.startswith('build_'):
                    continue
                full = os.path.join(where, file)
                with open(full, 'rb') as f:
                    data = f.read()
                before = (public or {}).get(os.path.relpath(full, folder), b'')
                hit = next((h for h in secret.finditer(data) if h[0] not in before), None)
                if hit:
                    problems.append(f'{os.path.relpath(full, folder)}: {hit[0][:12]!r}...')
                z.write(full, os.path.relpath(full, os.path.dirname(folder)))
    print(f'{os.path.relpath(path, ROOT)}  {os.path.getsize(path) / 1e6:.1f} MB')
    PACKED.append((folder, os.path.basename(path)))
    return problems


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--test', metavar='URL', help='also dist/fresh: the same with addresses under this one, for a server of your own')
    args = parser.parse_args()
    subprocess.run([sys.executable, os.path.join(ROOT, 'skin', 'build.py')], check=True, stdout=subprocess.DEVNULL)
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    shutil.rmtree(PAGES, ignore_errors=True)
    os.makedirs(PAGES)
    bad = pack(os.path.join(ROOT, HELPER), NOT_SHIPPED)
    bad += pack(os.path.join(ROOT, 'dist', 'skin.plexux'))
    for name in PKC:
        bad += pack(os.path.join(ROOT, 'dist', name), public=originals(name))
    if bad:
        shutil.rmtree(OUT)
        sys.exit('private data, no package made:\n' + '\n'.join(bad))
    repository(PACKED, SITE, FILES)
    if args.test:
        fresh = os.path.join(ROOT, 'dist', 'fresh')
        shutil.rmtree(fresh, ignore_errors=True)
        PAGES = os.path.join(fresh, 'pages')
        os.makedirs(PAGES)
        shutil.copytree(OUT, os.path.join(fresh, 'files', tag()))
        repository(PACKED, args.test + 'pages/', args.test + 'files/')
    print('no private data found')
