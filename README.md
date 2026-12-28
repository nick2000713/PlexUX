<h1 align="center">PlexUX</h1>

<p align="center"><b>Plex on Kodi, the way Plex feels. Only faster.</b></p>

<p align="center"><img src="docs/browse.webp" alt="From Home to Movies, into Dune: Part Two and back, on to Anime and TV Shows, through the library and into a collection" width="896"></p>

<p align="center"><b>Look around.</b> Movies, Anime, TV Shows, the library, a collection.</p>

<p align="center"><img src="docs/watch.webp" alt="Typing ATT finds Attack on Titan. Five stars, season 1, an episode, play, Skip intro and the controls" width="896"></p>

<p align="center"><b>Find it, rate it, watch it.</b> Three letters, five stars, play.</p>

<p align="center"><i>Filmed on the box itself. Not sped up.</i></p>

Kodi is the better player: remuxes, Dolby Vision and TrueHD arrive bit for bit. Plex is the nicer place to be. With PlexUX you
don't have to choose any more. Home, libraries, shows, search and the player look and work like the Plex app, and underneath
it is still Kodi.

It is made for small TV boxes with 4 GB of memory and a remote control, and it is made to be **fast**.

## Fast

| | before | with PlexUX |
|---|---:|---:|
| Open the page of a film or an episode | 364–443 ms | **83–279 ms** |
| Search, for every letter you type | 110–146 ms | **21–42 ms** |
| Open a collection for the first time | 400 ms of empty page | **70 ms** |
| Press play until the video is on the screen | 4.0 s | **2.5 s** |
| Rebuild the menus | 74 s | **3.5 s** |
| Compare the library with Plex after a start | 24.7 s | **16.8 s** |
| Memory for the search | 59 MB | **6.4 MB** |

Measured on an Ugoos AM9 Pro (CoreELEC, Kodi 22) with thousands of films and more than 20,000 episodes. "Before" is Arctic Fuse 3 with
PlexKodiConnect, or the first version of PlexUX that was all Python.

How it gets there:

- **Small Rust programs** do what Python is too slow or too hungry for: the search, the artwork, comparing the library. Between
  0.4 and 1.3 MB each, nothing to install. Where they don't run, Python does the same work.
- **Pictures are there before you are.** Posters, logos, backgrounds and faces are stored while the box has nothing to do.
- **Pages start from what is known already.** The first titles stand there at once, the rest comes in behind them.

## Your library, like in the Plex app

<p align="center"><img src="docs/library.webp" alt="The Anime library: Library, Collections with one of them opened, and Categories" width="896"></p>

- **Recommended, Library, Collections and Categories** as tabs on every library, with Plex's own filters and sorting.
- **New episodes come as one tile**, "S4 E1–8 · 8 new episodes", not as eight posters of the same show.
- **Hold OK** on anything: play from the start, mark as watched, rate it, take it out of Continue Watching. Plex knows at once.

## Nothing jumps

<p align="center"><img src="docs/pages.webp" alt="From the Movies page into Dune: Part Two and back, the picture behind stays where it is" width="896"></p>

- **Open a title and the picture behind it stays.** The rest of the page dissolves around it, there and back.
- **Every page takes the colours of its artwork**, the same ones Plex uses.
- **No black flashes between pages.** A film has one loading screen, and it melts into the video.
- The film's collection, the cast and similar films are one step further down.

## Shows start with their seasons

<p align="center"><img src="docs/search.webp" alt="Typing ATT finds Attack on Titan. Five stars, then season 1 and its episodes" width="896"></p>

- **OK on a show opens the show**: the seasons, and the episode you are at. No folder lists, no info window in between.
- **Search with every letter.** *Attack on Titan* is there with `att`, and with `tit` as well.
- **Stars go to Plex** and come back from there. Some shows get five of them out of principle.

## The player

<p align="center"><img src="docs/playing.webp" alt="Play, Skip intro, the controls, the episodes that follow and the Up Next card" width="896"></p>

- **Skip Intro, Skip Credits and Up Next** from Plex's markers, with a countdown if you like.
- **Audio, subtitles and the next episodes** are there while you watch.
- **More than one version of a film?** You see size, resolution, HDR and languages, and PlexUX remembers what you took.
- **Changed your mind while it loads?** Back calls it off. Nothing starts behind your back.

<sub>The video behind the controls is a scene we calculated ourselves. The clips show a small demo library.</sub>

## Compared with the parts on their own

| | Arctic Fuse 3 + PlexKodiConnect | PlexUX |
|---|---|---|
| OK on a show | Kodi's lists | its page: seasons, episodes, where you left off |
| Libraries | Kodi nodes | Plex's tabs, filters, sorting, collections, categories |
| Between two pages | a new window with a new picture | the picture stays, the rest dissolves |
| Play | Kodi starts a Python twice for each video | PlexUX tells PlexKodiConnect directly |
| Watched states | all of them written again with every sync | only what has changed |
| Settings | spread over several add-ons | in one place, with the way to the others |
| Theme updates | change your set-up whenever they come | pinned, tested, then taken over |

## State

It runs every day on one box and has not been tried on many others. What is missing for everybody else:

- **one source to install from**, so that Kodi gets PlexUX and its updates by itself
- a test on a fresh Kodi, and on other devices than Amlogic boxes

Until then you build it yourself, it takes four commands. If you try it, tell me in an issue what worked and what didn't. That helps a lot.

## Build and install

You need Python 3, git and Rust.

```sh
rustup target add aarch64-unknown-linux-musl
python3 native/build.py      # the Rust programs
python3 pkc/build.py         # PlexKodiConnect with our patches
python3 release.py           # the skin, then everything as zip files in dist/release
```

In Kodi, install the zips in this order: the three `plugin.video.plexkodiconnect` ones, `script.plexux.helper`,
`skin.plexux`. PlexKodiConnect then asks for your Plex account. **Make a backup first** if you already use
PlexKodiConnect: this one takes its place.

Tests:

```sh
python3 -m unittest discover -s script.plexux.helper/tests
python3 pkc/tests/test_playstates.py
python3 pkc/tests/test_direct.py
```

## What is in here

| Folder | |
|---|---|
| `skin/` | `skin.plexux`: patches for a pinned version of [Arctic Fuse 3](https://github.com/jurialmunkey/skin.arctic.fuse.3) |
| `script.plexux.helper/` | pages, search, home rows, playback controls |
| `pkc/` | patches for a pinned version of [PlexKodiConnect](https://github.com/croneter/PlexKodiConnect), among them open pull requests |
| `native/` | the Rust programs |

The originals are not in here. The build fetches them at the pinned version and applies the patches; a patch that no longer
fits stops it. How new versions are taken over: `skin/UPDATE.md`, `pkc/UPDATE.md`.

## Thanks

PlexUX stands on [Arctic Fuse 3](https://github.com/jurialmunkey/skin.arctic.fuse.3) by jurialmunkey and
[PlexKodiConnect](https://github.com/croneter/PlexKodiConnect) by croneter and everybody who sent fixes to it. If you like
PlexUX, they are the first to thank.

## Licences

Each part keeps its own, see [LICENCES.md](LICENCES.md). The skin is CC BY-NC-SA: share it, change it, but do not sell it.

Not affiliated with Plex Inc. or the Kodi Foundation. Posters and titles in the pictures belong to their owners.
