"""Builds PlexUX's version of PlexKodiConnect and its two helpers: python3 pkc/build.py  ->  dist/<add-on>/

Original at a pinned commit (upstream.json) + patches/<add-on>/*.patch in their order + the Rust program (native/list).
A patch that does not fit stops the build. Taking over a new version: see UPDATE.md.
"""
import compileall
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import io
import xml.dom.minidom

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DIST = os.path.join(ROOT, 'dist')
NOT_NEEDED = ('.DS_Store', '.github', '.gitattributes', '.gitignore', '.codeclimate.yml', '.pylintrc', '.style.yapf', '.tx', 'CONTRIBUTING.md')
PROGRAMS = {'aarch64': 'aarch64-unknown-linux-musl'}            # os.uname().machine -> Rust target


def original(info, target):
    clone = os.path.join(ROOT, 'upstream', info['folder'])
    if not os.path.isdir(clone):
        subprocess.run(['git', 'clone', '-q', info['source'], clone], check=True)
    if subprocess.run(['git', '-C', clone, 'cat-file', '-e', info['commit']], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(['git', '-C', clone, 'fetch', '-q', 'origin'], check=True)
    data = subprocess.run(['git', '-C', clone, 'archive', info['commit']], check=True, stdout=subprocess.PIPE).stdout
    shutil.rmtree(target, ignore_errors=True)
    os.makedirs(target)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(target, filter='data')


def patch(addon, target):
    folder = os.path.join(HERE, 'patches', addon)
    # outside of any repository, else git leaves out what the project ignores (dist/)
    environment = {**os.environ, 'GIT_CEILING_DIRECTORIES': DIST}
    for name in sorted(os.listdir(folder)):
        done = subprocess.run(['git', 'apply', '--whitespace=nowarn', os.path.join(folder, name)], cwd=target, env=environment,
                              stderr=subprocess.PIPE, text=True)
        if done.returncode:
            sys.exit(f'{addon}: {name} does not fit\n{done.stderr}')
        print('ok  ', addon, name)


def main():
    with open(os.path.join(HERE, 'upstream.json'), encoding='utf-8') as f:
        addons = json.load(f)
    for addon, info in addons.items():
        target = os.path.join(DIST, addon)
        original(info, target)
        patch(addon, target)
        for name in NOT_NEEDED:
            path = os.path.join(target, name)
            shutil.rmtree(path) if os.path.isdir(path) else os.path.exists(path) and os.remove(path)
        xml.dom.minidom.parse(os.path.join(target, 'addon.xml'))
        with open(os.path.join(target, 'addon.xml'), encoding='utf-8') as f:
            version = re.search(r'<addon [^>]*?\sversion="([^"]+)"', f.read()).group(1)
        if not version.startswith(info['version'] + '+plexux.'):
            sys.exit(f'{addon}: version {version} is not {info["version"]}+plexux.<n>')
        if not compileall.compile_dir(target, quiet=1, legacy=False):
            sys.exit(f'{addon}: does not compile')
        for folder, _, _ in list(os.walk(target)):
            if folder.endswith('__pycache__'):
                shutil.rmtree(folder)
        print(addon, version)
    for machine, rust in PROGRAMS.items():
        built = os.path.join(ROOT, 'native', 'list', 'target', rust, 'release', 'plexux-list')
        if not os.path.exists(built):
            sys.exit('native/list is not built: python3 native/build.py')
        folder = os.path.join(DIST, 'plugin.video.plexkodiconnect', 'resources', 'bin', machine)
        os.makedirs(folder)
        os.chmod(shutil.copy(built, folder), 0o755)


if __name__ == '__main__':
    main()
