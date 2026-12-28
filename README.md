<h1 align="center">PlexUX</h1>

<p align="center"><b>Plex on Kodi, the way Plex feels. Only faster.</b></p>

<p align="center"><img src="docs/browse.webp" alt="From Home to Movies, into Dune: Part Two and back, on to Anime and TV Shows, through the library and into a collection" width="896"></p>

<p align="center"><b>Look around.</b> Movies, Anime, TV Shows, the library, a collection.</p>

<p align="center"><img src="docs/watch.webp" alt="Typing ATT finds Attack on Titan. Five stars, season 1, an episode, play, Skip intro and the controls" width="896"></p>

<p align="center"><b>Find it, rate it, watch it.</b> Three letters, five stars, play.</p>

<p align="center"><i>Filmed on the box itself. Not sped up.</i></p>

**For people who come from Plex**, veteran Plex users above all, and want a modern interface on Kodi that they don't have to
learn. We think it is the best theme for Plex you can put on a Kodi box.

Kodi is the better player: remuxes, Dolby Vision and TrueHD arrive bit for bit. Plex is the nicer place to be. With PlexUX you
don't have to choose any more. Home, libraries, shows, search and the player look and work like the Plex app, and underneath
it is still Kodi.

It is built for the **Ugoos AM9 Pro**, a small box with 4 GB of memory and a remote control, and it is built to be **fast**.

**[Install it](#install)** with nothing but the remote, or [let an AI agent do it](#the-quick-way-let-an-ai-agent-do-it).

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

## The Shield killer for Plex

Everybody with a Plex server knows the search: what comes after the Nvidia Shield? It is from 2019, and nothing really took its
place. I had a Shield myself. With an AM9 Pro and PlexUX I don't miss it, for me this is miles better, and the best media
player I have ever had. That is an opinion. These are the reasons:

| Video | AM9 Pro with CoreELEC | Nvidia Shield TV Pro |
|---|:---:|:---:|
| H.264, H.265 / HEVC 10 bit, 4K | ✅ | ✅ |
| VP9, 4K | ✅ | ✅ |
| VP9 in 10 bit (HDR) | ✅ | ❌ |
| AV1, 4K 10 bit | ✅ | ❌ |
| H.266 / VVC, 4K 10 bit | ✅ | ❌ |
| MPEG-2, VC-1 | ✅ | ✅ |
| HDR10, Dolby Vision | ✅ ¹ | ✅ |
| HDR10+ | ✅ | not listed |
| Dolby Vision profile 7 with FEL (UHD Blu-ray remuxes) | new, being worked on ¹ | not listed |
| **Sound, bit for bit to the receiver** | | |
| Dolby TrueHD and Atmos | ✅ | ✅ |
| DTS-HD MA and DTS:X | ✅ | ✅ |

<sub>AM9 Pro: the decoders the box itself lists (CoreELEC, Kodi 22); HDR and sound from CoreELEC and its users. Shield:
[Nvidia's own list](https://www.nvidia.com/en-us/shield/shield-tv-pro/), VP9 in HDR from
[XDA](https://www.xda-developers.com/nvidia-shield-tv-pro-shield-tv-stick-announced/), AV1 from
[AnandTech](https://www.anandtech.com/show/15040); "not listed" means Nvidia does not name it.
¹ For Dolby Vision, CoreELEC needs a file called `dovi.ko`. FEL needs a special one, and there it works for some and not yet for
others: [CoreELEC forum](https://discourse.coreelec.org/t/ugoos-am9-pro-soc-s6-s905x5-j/58183).</sub>

- **It plays more** than any box I know, see above.
- **It is really fast**, see further above.
- **It feels like Plex**, so nobody in the house has to learn anything.
- **It is easy to set up**: one address, one yes, one code from plex.tv.

What the Shield still does better: Netflix and the other streaming apps, and games. This box is for your own library.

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

## A title opens where you expect it

<p align="center"><img src="docs/search.webp" alt="Typing ATT finds Attack on Titan. Five stars, then season 1 and its episodes" width="896"></p>

What opens depends on where you come from:

- **OK on a show**, in the library or in the search, opens the show: its seasons, and the episode you are at.
- **OK on an episode**, in Continue Watching for example, goes straight to that episode, in the middle of its season.
- **OK on "8 new episodes"** opens the season they are in.
- **Back** takes you to where you were, to the same tile.

That is on purpose. In Arctic Fuse with PlexKodiConnect you landed in one of Kodi's lists or in an info window, and had to find
your way from there. We spent a lot of time on details like this one, because they are what makes it feel right.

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
| Play | Kodi starts a Python twice for each video | PlexUX tells PlexKConnect directly |
| Watched states | all of them written again with every sync | only what has changed |
| Settings | spread over several add-ons | in one place, with the way to the others |
| Theme updates | change your set-up whenever they come | pinned, tested, then taken over |

## Install

**Built and tested on the Ugoos AM9 Pro with CoreELEC and Kodi 22. That is the box it is supported on.** It can run on other
devices with Kodi 22 as well, but nobody has tried many of them. The Rust programs are for 64 bit ARM boxes; elsewhere Python
does their work, slower. If you try it on something else, tell me in an issue what worked and what didn't.

You need no SSH, only the remote, and a phone or computer for the sign-in:

1. **Settings › System › Add-ons**: switch on *Unknown sources*.
2. **Settings › File manager › Add source**: `https://nick2000713.github.io/PlexUX/`, call it PlexUX.
3. **Settings › Add-ons › Install from zip file › PlexUX**: take the file that is there. Kodi now knows PlexUX and its updates.
4. **Install from repository › PlexUX Repository › Program add-ons › PlexUX › Install**.
5. PlexUX asks once whether to set itself up. Say yes. It fetches the interface and PlexKConnect and switches over by
   itself, that takes about a minute.
6. Sign in with the code at [plex.tv/link](https://plex.tv/link). Kodi restarts, and you choose your libraries.

That's it. You get **a page for every library you chose**, with Continue Watching, Recently Added, Recently Released,
Recommended and Unwatched, and a Home page over all of them. With more than one server or more than one person in your Plex Home
it asks for those too.

**The first time takes a while.** Kodi has to read your libraries once: 2,600 films took under three minutes here, tens of
thousands of episodes take longer. You can use everything meanwhile. The number at the bottom right shows how far it is, and the
pages fill up by themselves. Libraries Plex has no information about, like home videos, are switched off in the list; tick them if
you want them.

**Make a backup first if this Kodi is not new.** PlexKConnect empties Kodi's own video library when it is set up (your files
are not touched), and an installed PlexKodiConnect is replaced by PlexKConnect, our fork of it.

### Make it yours

Open *PlexUX settings* in the side menu, category *Look*:

- **Pages and their libraries**: which Plex library a page belongs to. It gets the tabs *Library*, *Collections* and
  *Categories* of that one. You can also add a page for a library that has none yet.
- **Edit menu and home rows**: names, order, and what stands in the rows. Nothing keeps you from mixing films and anime on one page. Tell
  such a page that it has no library, and it is one like Home, without tabs.
- *Create menu and rows again* in the category *Plex* brings the start back.

### The quick way: let an AI agent do it

Kodi can be set up to the last pixel, and you can lose an evening in its menus. The easiest way is to let somebody else do it:
switch on SSH on the box (CoreELEC settings › Services), give an AI agent like Claude Code or Codex access, and tell it what you
want. For example:

> Install PlexUX on my Kodi box: https://github.com/nick2000713/PlexUX. It is a CoreELEC box, `root@<address of the box>`. Make
> a backup of `/storage/.kodi` first. Tell me when I have to sign in to Plex, I do that myself. Then set up the menu: Home with
> Continue Watching and Recently Added, a page for Movies and one for TV Shows, and a page with my anime and documentaries mixed.

What it needs to know about the files is in [docs/SETUP.md](docs/SETUP.md). Don't leave SSH open with CoreELEC's default password.

### Remote control

Use the remote of the AM9 Pro. Its keys are part of PlexUX and need no setup: OK pauses, left and right jump ten seconds, up and
down open the controls, Back stops, **holding OK** opens the menu of a title.

The remote of your TV works too, over HDMI-CEC, but every TV sends something else. Holding OK can't work there, because the TV
reports too late that you let go; take the menu key instead. If keys do nothing or the wrong thing, map them in a file of your
own in `userdata/keymaps`; PlexUX leaves other files alone.

## Build it yourself

You need Python 3, git and Rust.

```sh
rustup target add aarch64-unknown-linux-musl
python3 native/build.py      # the Rust programs
python3 pkc/build.py         # PlexKConnect: PlexKodiConnect with our patches
python3 release.py           # the skin, then the zip files in dist/release and the repository in dist/pages
```

Tests:

```sh
python3 -m unittest discover -s script.plexux.helper/tests
python3 pkc/tests/test_playstates.py
python3 pkc/tests/test_direct.py
python3 pkc/tests/test_artwork.py
python3 pkc/tests/test_signin.py
python3 pkc/tests/test_texts.py
```

## What is in here

| Folder | |
|---|---|
| `skin/` | `skin.plexux`: patches for a pinned version of [Arctic Fuse 3](https://github.com/jurialmunkey/skin.arctic.fuse.3) |
| `script.plexux.helper/` | pages, search, home rows, playback controls |
| `pkc/` | patches for a pinned version of [PlexKodiConnect](https://github.com/croneter/PlexKodiConnect), the same as in my fork [PlexKConnect](https://github.com/nick2000713/PlexKConnect) |
| `native/` | the Rust programs |

The originals are not in here. The build fetches them at the pinned version and applies the patches; a patch that no longer
fits stops it. How new versions are taken over: `skin/UPDATE.md`, `pkc/UPDATE.md`.

## What about Jellyfin?

Possible, but I need help: I have no Jellyfin myself. PlexKConnect is an add-on of its own underneath PlexUX and fills
Kodi's library. Something that does the same for Jellyfin could take its place, and the parts of PlexUX that ask the Plex server
directly (search order, collections, categories, markers, ratings) would have to learn Jellyfin's answers. If you want to build
that, a pull request is very welcome. Open an issue first and I'll show you where things are.

## Thanks

PlexUX stands on [Arctic Fuse 3](https://github.com/jurialmunkey/skin.arctic.fuse.3) by jurialmunkey and
[PlexKodiConnect](https://github.com/croneter/PlexKodiConnect) by croneter and everybody who sent fixes to it. If you like
PlexUX, they are the first to thank.

## Licences

Each part keeps its own, see [LICENCES.md](LICENCES.md). The skin is CC BY-NC-SA: share it, change it, but do not sell it.

Not affiliated with Plex Inc. or the Kodi Foundation. Posters and titles in the pictures belong to their owners.
