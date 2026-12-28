# PlexKConnect, our fork of PlexKodiConnect

`dist/plugin.video.plexkodiconnect*` = original at the commit in `upstream.json` + `patches/<add-on>/*.patch` + `plexux-list` (Rust, `native/list`).
The same state is the branch `main` of the fork, https://github.com/nick2000713/PlexKConnect: one commit for each patch. Its
other branches are the original's and those of our open pull requests, leave them alone.
Licence: GPL-2.0, like the original. The names in the patches are those of the people who wrote them.

Build: `python3 native/build.py`, `python3 pkc/build.py`, `python3 pkc/tests/test_playstates.py`

`python3 pkc/watch.py` shows what is new at the original: commits, releases, pull requests nobody here has looked at.

Taking over a new version:
1. Read the changes of the original since the commit in `upstream.json`; drop every patch it has taken over.
2. Set commit and version, build. A patch that does not fit stops the build: apply it by hand in a clone, export it again with `git format-patch`.
3. Back up Kodi's video database and `plex.db`, install. The first sync must log `0 changed` for nearly everything and no
   Traceback.
4. Play something for a few seconds, stop, check the watched state in Plex.
5. Export changed patches: `pkc/export.sh <clone of the fork> <add-on> <original commit>`, then push `main` of the fork. Author
   of our own commits is the GitHub account with its noreply address, never "PlexUX" (somebody else has that name).

Left out: PR 2260, it needs a change in Kodi that is not merged (xbmc/xbmc#31697).
