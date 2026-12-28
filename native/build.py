"""Builds the Rust programs into the add-on: python3 native/build.py

Needs once: rustup target add aarch64-unknown-linux-musl. Devices without a binary use the Python version of the same
code (resources/lib/search.py, artwork.py), so other processors are optional: add them to TARGETS.
"""
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'script.plexux.helper', 'resources', 'bin')
PROGRAMS = {'search': OUT, 'art': OUT, 'list': None}      # list is for PlexKodiConnect: pkc/build.py takes it from here
TARGETS = {'aarch64': 'aarch64-unknown-linux-musl'}      # platform.machine() -> Rust target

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
