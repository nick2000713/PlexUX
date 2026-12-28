# Setting PlexUX up over SSH

For people and AI agents who set up the menu in files instead of Kodi's windows. Paths are those of CoreELEC; elsewhere
`/storage/.kodi` is Kodi's own folder. Make a backup of `/storage/.kodi` first.

## Rules

- Stop Kodi (`systemctl stop kodi`) before you change the files of a running installation, and start it afterwards.
- Never write into Kodi's or PlexKodiConnect's databases. PlexKodiConnect fills them.
- Signing in to Plex is up to the person: a code on the TV, entered at plex.tv/link. The token then stands in
  `userdata/addon_data/plugin.video.plexkodiconnect/settings.xml`. Don't print or copy that file.

## The menu

`/storage/.kodi/userdata/addon_data/script.skinvariables/nodes/skin.plexux/`

| File | |
|---|---|
| `skinvariables-shortcut-hubs.json` | the pages in the side menu, in their order |
| `skinvariables-shortcut-homewidgets.json` | the rows of Home |
| `skinvariables-shortcut-<window>widgets.json` | the rows of a page |
| `plexux-pages.json` | which Plex library a page belongs to |
| `plexux.json` | says that the menu exists. Without it PlexUX makes a new one from the libraries |

There are eight pages: the windows 1101, 1102, 1103, 1104, 1109, 1106, 1108 and 1107, used in that order. A page:

```json
{"label": "Movies", "icon": "special://skin/extras/icons/plexux-movies.png", "path": "noop",
 "window": "1101", "slot": "01", "guid": "guid-plexux-hub1101"}
```

`slot` is the end of the window's number. Icons of PlexUX: `movies`, `shows`, `anime`, `docs`, `kids`, `library`.

A row:

```json
{"label": "Recently Added", "target": "videos", "icon": "special://skin/extras/icons/film.png", "widget_style": "Poster",
 "guid": "guid-plexux-1-recent",
 "path": "plugin://script.plexux.helper/?info=recent&section=1&reload=$INFO[Window(Home).Property(plexux_reload_lib)]"}
```

| `info=` | with | |
|---|---|---|
| `continue` | `section=<id>` or nothing | Continue Watching. Its `reload` property is `plexux_reload_cw` |
| `recent`, `released`, `recommended` | `section=<id>` or `type=movie`, `type=show` | added, released, Plex's recommendations |
| `unwatched` | `section=<id>` | |
| `collection` | `key=<id of the collection>` | |

`section` is the number of the library in Plex: `source=<number>` in the address of Plex Web when the library is open. Every
row needs a `guid` of its own.

`plexux-pages.json` says which library's tabs a page shows, and an empty text means none (a mixed page). Pages that are not in
it follow their rows: `{"1101": "1", "1103": ""}`

## After a change

Start Kodi, then have the menu built again:

```sh
kodi-send --action="RunScript(script.plexux.helper,build_menu)"
```

Look at `/storage/.kodi/temp/kodi.log` for lines with `[plexux]`.
