# PlexUX

A Plex interface for Kodi on small TV boxes: home, libraries, search, detail pages and playback controls that look and
feel like Plex, on top of Kodi's own player. Built and tested on CoreELEC with Kodi 22.

**State: private beta.** It runs every day on one box. An installation for others (one repository add-on that brings
everything along) is not finished yet.

## Parts

| Folder | What it is |
|---|---|
| `skin/` | `skin.plexux`: a pinned version of [Arctic Fuse 3](https://github.com/jurialmunkey/skin.arctic.fuse.3) by jurialmunkey plus our patches |
| `script.plexux.helper/` | the add-on with the pages, the search, home rows and playback controls |
| `pkc/` | our version of [PlexKodiConnect](https://github.com/croneter/PlexKodiConnect) by croneter: a pinned version plus patches, among them open pull requests |
| `native/` | small programs in Rust for what Python is too slow or too hungry for. Without them the same work is done in Python |

The originals are not in here. The build scripts fetch them at the pinned version and apply the patches; a patch that does
not fit stops the build.

## Build

    rustup target add aarch64-unknown-linux-musl
    python3 native/build.py
    python3 pkc/build.py
    python3 release.py          # builds the skin and packs everything into dist/release

Tests: `python3 -m unittest discover -s script.plexux.helper/tests`, `python3 pkc/tests/test_playstates.py`

Taking over new versions of the originals: `skin/UPDATE.md`, `pkc/UPDATE.md`.

## Licences

Every part keeps its own licence, see `LICENCES.md`. The skin must not be sold.

Not affiliated with Plex Inc. or the Kodi Foundation.
