"""Builds the Rust programs into the add-on: python3 native/build.py

Needs once: rustup target add aarch64-unknown-linux-musl. Devices without a binary use the Python version of the same
code (resources/lib/search.py, artwork.py), so other processors are optional: add them to TARGETS.
"""
import glob
import json
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'script.plexux.helper', 'resources', 'bin')
PROGRAMS = {'search': OUT, 'art': OUT, 'list': None}      # list is for PlexKodiConnect: pkc/build.py takes it from here
TARGETS = {'aarch64': 'aarch64-unknown-linux-musl'}      # platform.machine() -> Rust target



def notices():
    """The licences of the libraries inside the programs go with them: resources/bin/LICENSES.txt"""
    texts = {}
    for name in PROGRAMS:
        out = subprocess.run(['cargo', '+stable', 'metadata', '--offline', '--format-version', '1', '--filter-platform', TARGETS['aarch64']],
                             cwd=os.path.join(HERE, name), check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
        for package in json.loads(out)['packages']:
            if not package['source']:
                continue
            folder = os.path.dirname(package['manifest_path'])
            files = sorted(glob.glob(os.path.join(folder, 'LICENSE*')))
            # MIT where there is a choice; what comes on top (Unicode) as well
            chosen = [f for f in files if 'MIT' in f or 'UNICODE' in f] or [f for f in files if 'APACHE' not in f]
            if not chosen:
                raise SystemExit(f"{package['name']}: no licence text")
            text = []
            for file in chosen:
                with open(file, encoding='utf-8') as f:
                    text.append(f.read().strip())
            texts[f"{package['name']} {package['version']} ({package['license']})"] = '\n\n'.join(text)
    with open(os.path.join(OUT, 'LICENSES.txt'), 'w', encoding='utf-8') as f:
        f.write('Libraries in the Rust programs of PlexUX\n')
        for name in sorted(texts):
            f.write(f"\n{'=' * 80}\n{name}\n{'=' * 80}\n\n{texts[name]}\n")


if __name__ == '__main__':
    # the compiler writes the paths of its sources into a program, and with them the name of whoever built it
    home = os.path.expanduser('~')
    os.environ['RUSTFLAGS'] = f'--remap-path-prefix={os.path.abspath(HERE)}=native --remap-path-prefix={home}=home'
    for name, out in PROGRAMS.items():
        crate = os.path.join(HERE, name)
        subprocess.run(['cargo', '+stable', 'test', '--quiet'], cwd=crate, check=True)
        for machine, target in TARGETS.items():
            subprocess.run(['cargo', '+stable', 'build', '--release', '--quiet', '--target', target], cwd=crate, check=True)
            built = os.path.join(crate, 'target', target, 'release', f'plexux-{name}')
            if out:
                os.makedirs(os.path.join(out, machine), exist_ok=True)
                built = shutil.copy(built, os.path.join(out, machine))
            print(machine, name, os.path.getsize(built) // 1024, 'KB')
    notices()
