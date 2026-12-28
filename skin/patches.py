"""PlexUX's changes to Arctic Fuse 3, applied by build.py to a pinned upstream version.

Every patch finds its spot by structure and raises PatchError when Arctic Fuse changed there: a new upstream version
then stops the build with the name of the patch instead of shipping a half-patched skin. See UPDATE.md.
"""
import json
import re


class PatchError(RuntimeError):
    pass


LI = '$PARAM[listitem]'
MARKER_OBJECTS = '<!-- PlexUX: home progress uses a bar instead of the circular indicator -->'
MARKER_LAYOUTS = '<!-- PlexUX: subtle home progress bar -->'
MARKER_WATCHED_HIDE = '<!-- PlexUX: watched ring replaced by a Plex badge on the hubs -->'
MARKER_WATCHED_BADGE = '<!-- PlexUX: Plex watched badge v2 -->'
MARKER_BUSY = '<!-- PlexUX: no busy spinner over its waiting screens -->'
BUSY_VISIBLE = re.compile(r'(<include content="Furniture_Busy">.*?<param name="visible">)(.*?)(</param>)', re.S)
MARKER_TOPMENU = '<!-- PlexUX: top menu not over its pages -->'
TOPMENU_VISIBLE = re.compile(r'(<window type="dialog" id="1182">\s*<visible>)(.*?)(</visible>)', re.S)
MEDIA = 'special://home/addons/script.plexux.helper/resources/skins/default/media/'
_TAG = {}
FOLDER = ''         # the skin being built, for patches that read a second file


def replace(text, old, new, count=1):
    """Exact replacement that must hit `count` times."""
    if text.count(old) != count:
        raise PatchError(f'expected {count}x, found {text.count(old)}x: {old.strip()[:90]!r}')
    return text.replace(old, new)


def resub(text, pattern, new, count=1):
    text, hits = re.subn(pattern, new, text, flags=re.S)
    if hits != count:
        raise PatchError(f'expected {count}x, found {hits}x: {pattern[:90]!r}')
    return text


def _element_end(text, start, tag='include'):
    """Index just after the element whose opening tag starts at `start` (nested elements of the same name and
    self-closing ones counted)."""
    pattern = _TAG.setdefault(tag, re.compile(r'<(/?)%s\b[^>]*?(/?)>' % tag))
    depth = 0
    for match in pattern.finditer(text, start):
        if match.group(1):
            depth -= 1
        elif not match.group(2):
            depth += 1
        if depth == 0:
            return match.end()
    raise PatchError(f'unbalanced <{tag}> in Arctic Fuse')


def _include_body(text, name):
    """(start, end) of the definition of include `name` (whole <include name=...> element)."""
    start = text.find(f'<include name="{name}">')
    if start < 0:
        return -1, -1
    return start, _element_end(text, start)


def _listitem(section):
    return LI if '<param name="listitem">' in section else 'ListItem'


def _indicator_param(text, name, marker):
    """Never shows Arctic Fuse's ring for progress / watched: it is green, sits on the bottom edge and flashed up
    whenever a window other than the hubs was active for a moment (a video starting under the library)."""
    pattern = re.compile(r'(?P<ind>[ \t]*)(?P<param><param name="%s">!Skin\.HasSetting\(Indicator\.Disable%s\)[^<]*)'
                         r'</param>' % (name, name.capitalize()))
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise PatchError(f'Arctic Fuse Object_Indicator {name} structure is not supported')
    m = matches[0]
    return (text[:m.start()] + f'{m["ind"]}{marker}\n{m["ind"]}{m["param"]} + false</param>'
            + text[m.end():]), True


def patch_objects(text):
    if MARKER_OBJECTS in text:
        return text, False
    return _indicator_param(text, 'progress', MARKER_OBJECTS)


def patch_layouts(text):
    if MARKER_LAYOUTS in text:
        return text, False
    start, end = _include_body(text, 'Layout_Poster')
    if start < 0:
        raise PatchError('Arctic Fuse Layout_Poster structure is not supported')
    section = text[start:end]
    image = section.find('<include content="Object_Layout_Image_Icon">')
    if image < 0:
        raise PatchError('Arctic Fuse poster image structure is not supported')
    # right after the poster image, inside the group that holds it (drawn on top of the image)
    at = start + _element_end(section, image)
    return text[:at] + POSTER_BAR.replace(LI, _listitem(section)) + text[at:], True


def patch_watched_hide(text):
    """Arctic Fuse's green watched ring (bottom edge, collides with the progress bar) off on the hubs."""
    if MARKER_WATCHED_HIDE in text:
        return text, False
    return _indicator_param(text, 'watched', MARKER_WATCHED_HIDE)


def patch_busy(text):
    """Kodi's busy dialog while PKC resolves the stream put Arctic Fuse's spinner into the corner of PlexUX's
    waiting / closing screen, which has its own (Window(Home).Property(plexux_waiting) while one is up)."""
    if MARKER_BUSY in text:
        return text, False
    match = BUSY_VISIBLE.search(text)
    if not match:
        raise PatchError('Arctic Fuse DialogBusy structure is not supported')
    condition = match.group(2) + ' + String.IsEmpty(Window(Home).Property(plexux_waiting))'
    return (text[:match.start()] + MARKER_BUSY + '\n        ' + match.group(1) + condition + match.group(3)
            + text[match.end():]), True


def patch_topmenu(text):
    """Arctic Fuse's top menu is a dialog of its own that opens whenever the hub becomes the active window again -
    also behind a PlexUX page or waiting screen (the clip of player.switch_ahead closes the fullscreen video), and
    a dialog opened later is drawn on top: the hub's menu showed over the waiting screen."""
    if MARKER_TOPMENU in text:
        return text, False
    match = TOPMENU_VISIBLE.search(text)
    if not match:
        raise PatchError('Arctic Fuse top menu overlay structure is not supported')
    condition = (f'[{match.group(2)}] + String.IsEmpty(Window(Home).Property(plexux_waiting)) + '
                 'String.IsEmpty(Window(Home).Property(plexux_details_open))')
    return (text[:match.start()] + match.group(1) + condition + match.group(3) + '\n    ' + MARKER_TOPMENU
            + text[match.end():]), True


def patch_watched_badge(text):
    """Plex's small, calm check in the top-right corner of watched posters on the hubs."""
    if MARKER_WATCHED_BADGE in text:
        return text, False
    if 'PlexUX: Plex watched badge' in text:     # older badge: take it out, then add the current one
        end_mark = '</control>\n                    </control>'
        a = text.index('\n                    <!-- PlexUX: Plex watched badge')
        b = text.index(end_mark, a) + len(end_mark)
        text = text[:a] + text[b:]
    start, stop = _include_body(text, 'Layout_Poster')
    anchor = text.find(MARKER_LAYOUTS, start, stop) if start >= 0 else -1
    end = text.find('</control>', anchor) + len('</control>') if anchor >= 0 else -1
    if start < 0 or anchor < 0 or end <= anchor:
        raise PatchError('Arctic Fuse poster progress structure is not supported')
    return text[:end] + WATCHED_BADGE.replace(LI, _listitem(text[start:stop])) + text[end:], True


def patch_marks(text):
    """The other kinds of tiles get the same bar and check as the posters (which bring their own, patch_layouts)."""
    a, b = _include_body(text, 'Object_Indicator')
    body = replace(text[a:b], '        <definition>\n', '''        <param name="marks">true</param>
        <definition>
            <include content="Object_PlexUX_Marks" condition="$PARAM[marks]">
                <param name="affix">$PARAM[affix]</param>
            </include>
''')
    text = text[:a] + body + text[b:]
    a, b = _include_body(text, 'Object_SelectBox')
    body = replace(text[a:b], '        <definition>\n', '        <param name="marks">true</param>\n        <definition>\n')
    body = replace(body, '<param name="selected">true</param>\n', '<param name="selected">true</param>\n                    <param name="marks">$PARAM[marks]</param>\n')
    text = text[:a] + body + text[b:]
    marks = (POSTER_BAR + WATCHED_BADGE).replace(LI, 'ListItem')
    a = text.index('    <include name="Object_Indicator">')
    return text[:a] + f'    <include name="Object_PlexUX_Marks">\n        <definition>{marks}\n        </definition>\n    </include>\n\n' + text[a:], True


def patch_poster_marks(text):
    a, b = _include_body(text, 'Layout_Poster')
    old = '                        <param name="affix">$PARAM[affix]</param>\n                    </include>\n                    <include content="Object_SelectBox"'
    body = replace(text[a:b], old, old.replace('</param>\n', '</param>\n                        <param name="marks">false</param>\n', 1))
    body = replace(body, '                        <param name="focusbounce">true</param>\n', '                        <param name="focusbounce">true</param>\n                        <param name="marks">false</param>\n')
    return text[:a] + body + text[b:], True


POSTER_BAR = '''
                    <!-- PlexUX: subtle home progress bar -->
                    <control type="progress">
                        <left>8</left>
                        <right>8</right>
                        <bottom>7</bottom>
                        <height>5</height>
                        <texturebg colordiffuse="66000000" border="12,0,12,0">progress/progress-nib.png</texturebg>
                        <midtexture colordiffuse="ffe5a00d" border="12,0,12,0">progress/progress-nib.png</midtexture>
                        <info>$VAR[Defs_PercentPlayed$PARAM[affix]]</info>
                        <visible>!Skin.HasSetting(Indicator.DisableProgress) + !$PARAM[listitem].IsCollection + [$PARAM[listitem].IsResumable | [!String.IsEmpty($PARAM[listitem].Property(WatchedProgress)) + !Integer.IsEqual($PARAM[listitem].Property(WatchedProgress),0) + !Integer.IsEqual($PARAM[listitem].Property(WatchedProgress),100)]]</visible>
                    </control>'''

WATCHED_BADGE = '''
                    <!-- PlexUX: Plex watched badge v2 -->
                    <control type="group">
                        <top>8</top><right>8</right><width>38</width><height>38</height>
                        <visible>!Skin.HasSetting(Indicator.DisableWatched) + !$PARAM[listitem].IsResumable + [String.IsEqual($PARAM[listitem].Overlay,OverlayWatched.png) | [!Integer.IsEqual($PARAM[listitem].PlayCount,0) + [String.IsEqual($PARAM[listitem].DBType,movie) | String.IsEqual($PARAM[listitem].DBType,tvshow) | String.IsEqual($PARAM[listitem].DBType,season) | String.IsEqual($PARAM[listitem].DBType,episode) | String.IsEqual($PARAM[listitem].DBType,video)]]]</visible>
                        <control type="image">
                            <texture colordiffuse="D9000000">indicator/circle-colordiffuse.png</texture>
                        </control>
                        <control type="image">
                            <left>8</left><top>8</top><width>22</width><height>22</height>
                            <texture colordiffuse="FFFFFFFF">indicator/checkmark.png</texture>
                        </control>
                    </control>
                    <!-- PlexUX: this tile stands for several new episodes -->
                    <control type="group">
                        <visible>!String.IsEmpty($PARAM[listitem].Property(plexux_group))</visible>
                        <centerleft>50%</centerleft><bottom>10</bottom><width>148</width><height>38</height>
                        <control type="image">
                            <texture colordiffuse="E6000000" border="19">plexux/pill.png</texture>
                        </control>
                        <control type="label">
                            <align>center</align>
                            <aligny>center</aligny>
                            <font>font_tiny_bold</font>
                            <textcolor>FFFFFFFF</textcolor>
                            <label>$INFO[$PARAM[listitem].Property(plexux_group)]</label>
                        </control>
                    </control>'''


# ---------------------------------------------------------------- identity
def patch_ids(text):
    """The skin's own id everywhere (settings, skinvariables folders)."""
    return text.replace('skin.arctic.fuse.3', 'skin.plexux'), True


def patch_language(text):
    text = text.replace('skin.arctic.fuse.3', 'skin.plexux')
    return text.replace('Arctic Fuse 3', 'PlexUX'), True


# ---------------------------------------------------------------- hubs: Plex tabs, no hub cycling
HUB_TABS_ANCHOR = '                    <include content="Hub_VertMenu" condition="Skin.HasSetting(HomeSwitcher.Vertical)">'
PLEX_HUB = 'Control.IsVisible(9000)'          # true only on hubs that show the Plex tabs
ROWS_THERE = '$EXP[Exp_Hub_RowsThere]'          # this page has its rows (see patch_hub_change)
HUB_SHIFT = 40                                 # logo + info sit this much lower there (room for the tabs)


def _tabs(first, extra):
    return (f"""
                            <left>54</left><top>18</top><width>1400</width><height>56</height>
                            <orientation>horizontal</orientation><itemgap>6</itemgap>{extra}"""
            + _hub_tab(first, 't_rec', active=True) + _hub_tab(first + 1, 't_lib', message='library')
            + _hub_tab(first + 2, 't_col', message='collections') + _hub_tab(first + 3, 't_cat', message='categories'))


def _hub_tab(cid, prop, active=False, message=None):
    # like Plex: moving along the tabs only moves the focus, OK opens the page; the side menu folds in
    # Back goes to the side menu, as in a row (the group's own onback is not asked). Straight to Home, the page kept its
    # focus on the tabs and pulled the user out of the side menu when it was entered again.
    click = 'SetFocus(602)' if active else f'NotifyAll(plexux,lib_{message})'
    texture = MEDIA + 'plexux_tab_active.png' if active else ''
    return f"""
                            <control type="button" id="{cid}">
                                <width>auto</width><height>56</height><font>font_main</font>
                                <textoffsetx>26</textoffsetx><align>left</align><aligny>center</aligny>
                                <textcolor>{'FFFFFFFF' if active else 'B3FFFFFF'}</textcolor><focusedcolor>FF1A1A1A</focusedcolor>
                                <texturefocus border="12" colordiffuse="FFFFFFFF">{MEDIA}plexux_round.png</texturefocus>
                                <texturenofocus border="24,0,24,0">{texture}</texturenofocus>
                                <label>$INFO[Window(Home).Property(plexux_{prop})]</label>
                                <onfocus>ClearProperty(HomeSwitcher.IsVisible,Home)</onfocus>
                                <onback>300</onback>
                                <onclick>{click}</onclick>
                            </control>"""


HUB_TABS = f"""                    <!-- PlexUX: Plex library tabs. They are the same on every page, so they stand still when the page changes:
                         not in the group that fades, a fade of their own only next to a page without tabs -->
                    <control type="group">
                        <!-- the library page has the same tabs and takes over (library.py take_tabs) -->
                        <animation effect="fade" start="100" end="0" time="1" reversible="false" condition="!String.IsEmpty(Window(Home).Property(plexux_l_tabs))">Conditional</animation>
                        <include content="Hub_Window_Slide_OnSpotlight" condition="Skin.HasSetting(Spotlight.EnableSlide) + $PARAM[spotlight]">
                            <param name="window">$PARAM[window]</param>
                        </include>
                        <control type="grouplist" id="9010">
                            <visible>String.IsEmpty(Window(Home).Property(plexux_tabs_$PARAM[window]))</visible>
                            <animation effect="fade" start="0" end="0" time="0" condition="String.IsEmpty(Window(Home).Property(plexux_before_tabs))">Conditional</animation>
                            <animation effect="fade" start="100" end="0" time="150" tween="sine" easing="in" condition="{ROWS_THERE}">Conditional</animation>{_tabs(9011, '')}
                        </control>
                        <control type="grouplist" id="9000">
                            <animation effect="fade" start="0" end="100" time="150" tween="sine" easing="out" condition="String.IsEmpty(Window(Home).Property(plexux_before_tabs))">WindowOpen</animation>
                            <visible>!String.IsEmpty(Window(Home).Property(plexux_tabs_$PARAM[window]))</visible>
                            <onleft>SetFocus(300)</onleft>
                            <onup>SetProperty(Bumper.Direction,Up,Home)</onup>
                            <onup>ActivateWindow(1180)</onup>
                            <ondown>SetFocus(602)</ondown>{_tabs(9001, '')}
                        </control>
                    </control>

"""


def patch_hub_tabs(text):
    """Plex's tab bar (Recommended | Library | Collections | Categories) above the hub widgets; Up from the first
    widget row goes to it. Kodi runs every matching <onup>, so Arctic Fuse's own edge actions need the opposite
    condition (its jump to the previous hub fired together with ours and threw the user out of the library)."""
    start = text.find('    <include name="Hub_Window">')
    anchor = text.find(HUB_TABS_ANCHOR, start)
    if start < 0 or anchor < 0:
        raise PatchError('hub window structure')
    text = text[:anchor] + HUB_TABS + text[anchor:]
    a, b = _include_body(text, 'Hub_Edge_OnUp')
    if a < 0:
        raise PatchError('Hub_Edge_OnUp')
    body = text[a:b]
    if body.count('<onup condition="$PARAM[condition] + ') != 4:
        raise PatchError('Hub_Edge_OnUp handlers')
    body = body.replace('<onup condition="$PARAM[condition] + ', '<onup condition="$PARAM[condition] + !%s + ' % PLEX_HUB)
    body = body.replace('<definition>', '<definition>\n            <onup condition="$PARAM[condition] + %s">'
                        'SetFocus(9001)</onup>' % PLEX_HUB, 1)
    text = text[:a] + body + text[b:]
    # logo + info move down on the hubs with tabs; no ratings line under the plot in the Plex style
    a, b = _include_body(text, 'Hub_Combined_Info')
    body = text[a:b]
    body = replace(body, '<param name="visible_meta">true</param>',
                   '<param name="visible_meta">Skin.String(InfoTags.Style)</param>')
    body = replace(body, '    <include name="Hub_Combined_Info">\n        <control type="group">'.lstrip(),
                   '<include name="Hub_Combined_Info">\n        <control type="group">\n            <animation '
                   f'effect="slide" start="0,0" end="0,{HUB_SHIFT}" time="0" condition="{PLEX_HUB}">Conditional</animation>')
    return text[:a] + body + text[b:], True


def patch_expressions(text):
    """Up / Down at the edge of a hub never jumps into another hub."""
    return replace(text, '[Skin.HasSetting(HomeSwitcher.Vertical) + !Skin.HasSetting(HomeSwitcher.DisableCycleHubs) + '
                         '!$EXP[Exp_Hubs_Window_IsMultiSearch]]',
                   '[Skin.HasSetting(HomeSwitcher.EnableCycleHubs) + Skin.HasSetting(HomeSwitcher.Vertical)]'), True


# ---------------------------------------------------------------- side menu
MENU = 'Window(Home).Property(plexux_menu)'      # '', 'search' or 'settings': entries that need OK


def _page_fades(indent):
    """What lies on a hub's picture goes while a page of PlexUX opens over it, and comes back with it. Back is quick: most of
    it is still under the page's colour, which then uncovers it."""
    return ''.join(f'{indent}<animation effect="fade" start="{start}" end="{end}" time="{time}" tween="sine" easing="{easing}" reversible="false" '
                   f'condition="!String.IsEmpty(Window(Home).Property({name}))">Conditional</animation>\n'
                   for start, end, time, easing, name in ((100, 0, PAGE_FADE, 'inout', 'plexux_page'), (0, 100, 80, 'out', 'plexux_page_back')))


def patch_home(text):
    """Search and settings in the side menu are selected like every other entry and open with OK. Arctic Fuse
    opened the search window (with its keyboard) just by moving over it and had no settings entry."""
    text = resub(text, r'<param name="action">RunScript\(script\.skinvariables,run_multisearch,[^<]*</param>',
                 '<param name="action">SetProperty(plexux_menu,search,Home)</param>')
    text = replace(text, '<property name="action">ActivateWindow(1170)</property>\n'
                         '                    <visible>$EXP[Exp_Hubs_Power_IsEnabled]</visible>',
                   '<property name="action">SetProperty(plexux_menu,settings,Home)</property>')
    # the list holds a second copy of the entries before the current one for wrap-around: it ends with settings
    text = replace(text, '<visible>!$EXP[Exp_Hubs_Menu_Loopback]</visible>', '<visible>true</visible>')
    empty = f'String.IsEmpty({MENU})'
    text = replace(text, '<onup condition="Skin.HasSetting(HomeSwitcher.Vertical)">'
                         '$INFO[Container(399).ListItem(-1).Property(action)]</onup>',
                   f'<onup condition="Skin.HasSetting(HomeSwitcher.Vertical) + {empty}">'
                   '$INFO[Container(399).ListItem(-1).Property(action)]</onup>\n'
                   f'                <onup condition="String.IsEqual({MENU},settings)">ClearProperty(plexux_menu,Home)</onup>')
    text = replace(text, '<ondown condition="Skin.HasSetting(HomeSwitcher.Vertical) + ![$PARAM[multisearch]]">',
                   f'<ondown condition="String.IsEqual({MENU},search)">ClearProperty(plexux_menu,Home)</ondown>\n'
                   f'                <ondown condition="Skin.HasSetting(HomeSwitcher.Vertical) + ![$PARAM[multisearch]] + {empty}">')
    text = replace(text, '<param name="condition">$PARAM[onclick_condition]</param>\n                </include>',
                   f'<param name="condition">[$PARAM[onclick_condition]] + {empty}</param>\n                </include>\n'
                   f'                <onclick condition="String.IsEqual({MENU},search)">NotifyAll(plexux,search)</onclick>\n'
                   f'                <onclick condition="String.IsEqual({MENU},settings)">ActivateWindow(1170)</onclick>\n'
                   '                <onfocus>ClearProperty(plexux_menu,Home)</onfocus>')
    text = replace(text, '<onright>400</onright>\n\n    </include>', '<onright>ClearProperty(plexux_menu,Home)</onright>\n'
                         '        <onright>400</onright>\n\n    </include>')
    # icons: the selected entry is the open hub, or search / settings while one of them is selected
    a, b = _include_body(text, 'Home_Switcher_Vert')
    body = text[a:b]
    body = replace(body, '<param name="window">script-skinvariables-multisearch-generated.xml</param>',
                   '<param name="window">plexux-search.xml</param>\n                        <param name="label">$LOCALIZE[137]</param>\n'
                   '                        <param name="entry">search</param>')
    body = replace(body, '<param name="window">home</param>',
                   '<param name="window">home</param>\n                        <param name="label">$VAR[Hub_Label_home]</param>')
    body = replace(body, '<include content="Home_Object_VertIcon" condition="$EXP[Exp_Hubs_Power_IsEnabled]">',
                   '<include content="Home_Object_VertIcon">')
    body = replace(body, '<param name="icon">$VAR[Home_Icon_power]</param>',
                   '<param name="icon">special://skin/extras/icons/gear.png</param>\n'
                   '                        <param name="label">$LOCALIZE[5]</param>\n'
                   '                        <param name="entry">settings</param>')
    # a page opened from the menu (search) stands on the hub's own picture: the menu goes with the rest of the hub, it shone
    # through the keys of the search
    group = '            <texture colordiffuse="shadow_hard">common/white.png</texture>\n        </control>\n        <control type="group">\n'
    body = replace(body, group, group + _page_fades('            '))
    text = text[:a] + body + text[b:]
    a, b = _include_body(text, 'Home_Object_VertIcon')
    text = text[:a] + VERT_ICON + text[b:]
    return text, True


# every entry with its name next to it while the menu is open (two libraries can share an icon)
VERT_ICON = f"""<include name="Home_Object_VertIcon">
        <param name="background">true</param>
        <param name="visible">True</param>
        <param name="is_power">false</param>
        <param name="label" />
        <param name="entry">none</param>
        <definition>
            <control type="group">
                <visible>$PARAM[visible]</visible>
                <height>80</height>
                <width>80</width>
                <control type="group">
                    <visible>[[Window.IsVisible($PARAM[window]) + String.IsEmpty({MENU})] | String.IsEqual({MENU},$PARAM[entry])]</visible>
                    <control type="image">
                        <include>Texture_Circle_Highlight_H</include>
                    </control>
                    <control type="image">
                        <include>Home_Grouplist_Icon_Definition</include>
                        <texture background="$PARAM[background]" colordiffuse="$VAR[ColorSelected]">$PARAM[icon]</texture>
                    </control>
                </control>
                <control type="image">
                    <visible>![[Window.IsVisible($PARAM[window]) + String.IsEmpty({MENU})] | String.IsEqual({MENU},$PARAM[entry])]</visible>
                    <include>Home_Grouplist_Icon_Definition</include>
                    <texture background="$PARAM[background]" colordiffuse="main_fg_50">$PARAM[icon]</texture>
                </control>
                <control type="label">
                    <left>100</left><width>330</width><height>80</height><aligny>center</aligny>
                    <font>font_main_bold</font><textcolor>main_fg_100</textcolor>
                    <visible>[[Window.IsVisible($PARAM[window]) + String.IsEmpty({MENU})] | String.IsEqual({MENU},$PARAM[entry])]</visible>
                    <label>$PARAM[label]</label>
                </control>
                <control type="label">
                    <left>100</left><width>330</width><height>80</height><aligny>center</aligny>
                    <font>font_main</font><textcolor>main_fg_50</textcolor>
                    <visible>![[Window.IsVisible($PARAM[window]) + String.IsEmpty({MENU})] | String.IsEqual({MENU},$PARAM[entry])]</visible>
                    <label>$PARAM[label]</label>
                </control>
            </control>
        </definition>
    </include>"""


# ---------------------------------------------------------------- Plex info line (default style)
INFO_LINE_PLEX = """    <!-- PlexUX: the info line of its detail pages: one line of text and the user's own stars. PlexUX's widgets bring
         the finished text along (Property(plexux_info)), other lists get year, runtime and age rating. -->
    <include name="Info_Line_Plex">
        <definition>
            <include content="Info_Line_Plex_Text">
                <param name="colordiffuse">$PARAM[colordiffuse]</param>
                <param name="visible">!$PARAM[player] + !String.IsEmpty($PARAM[source].Property(plexux_info))</param>
                <param name="label">$INFO[$PARAM[source].Property(plexux_info)]</param>
            </include>
            <include content="Info_Line_Plex_Text">
                <param name="colordiffuse">$PARAM[colordiffuse]</param>
                <param name="visible">[$PARAM[player] | String.IsEmpty($PARAM[source].Property(plexux_info))] + String.IsEqual($PARAM[dbtype],episode)</param>
                <param name="label">S$INFO[$PARAM[source].Season] E$INFO[$PARAM[source].Episode]$INFO[$PARAM[source].Premiered,  ·  ]$INFO[$PARAM[source].Duration(m),  ·  , $LOCALIZE[31073]]$INFO[$PARAM[source].MPAA,  ·  ]</param>
            </include>
            <include content="Info_Line_Plex_Text">
                <param name="colordiffuse">$PARAM[colordiffuse]</param>
                <param name="visible">[$PARAM[player] | String.IsEmpty($PARAM[source].Property(plexux_info))] + !String.IsEqual($PARAM[dbtype],episode)</param>
                <param name="label">$INFO[$PARAM[source].Year]$INFO[$PARAM[source].Duration(m),  ·  , $LOCALIZE[31073]]$INFO[$PARAM[source].MPAA,  ·  ]</param>
            </include>
            <include content="Info_Line_StarRating_Stars">
                <param name="colordiffuse">$PARAM[colordiffuse]_90</param>
                <param name="rating">$PARAM[source].UserRating</param>
                <param name="visible">!String.IsEmpty($PARAM[source].UserRating) + !String.IsEqual($PARAM[source].UserRating,0)</param>
                <param name="left">6</param>
            </include>
        </definition>
    </include>
    <include name="Info_Line_Plex_Text">
        <definition>
            <control type="label">
                <visible>$PARAM[visible]</visible>
                <width max="1300">auto</width><height>80</height><aligny>center</aligny>
                <font>font_main</font><textcolor>$PARAM[colordiffuse]_90</textcolor>
                <label>$PARAM[label]</label>
            </control>
        </definition>
    </include>

"""


def patch_info(text):
    a, b = _include_body(text, 'InfoLine_Content')
    if a < 0:
        raise PatchError('InfoLine_Content')
    body = text[a:b]
    body = replace(body, '<include content="Info_Line_VideoQuality_Resolution" condition="Skin.String(InfoTags.Style)">',
                   '<include content="Info_Line_Plex" condition="!Skin.String(InfoTags.Style)">\n'
                   '                        <param name="colordiffuse">$PARAM[colordiffuse]</param>\n'
                   '                        <param name="player">$PARAM[player]</param>\n'
                   '                        <param name="dbtype">$PARAM[dbtype]</param>\n'
                   '                        <param name="source">$PARAM[source]</param>\n'
                   '                    </include>\n'
                   '                    <include content="Info_Line_VideoQuality_Resolution" '
                   'condition="Skin.String(InfoTags.Style) + !Skin.String(InfoTags.Style,Flag)">')
    body = replace(body, '<include content="Info_Line_Flag" condition="!Skin.String(InfoTags.Style)">',
                   '<include content="Info_Line_Flag" condition="Skin.String(InfoTags.Style,Flag)">')
    body = replace(body, '<include content="InfoLine_Badges">',
                   '<include content="InfoLine_Badges" condition="Skin.String(InfoTags.Style)">')
    body = replace(body, '<include content="Info_Line_Labels" condition="!Skin.String(InfoTags.Style)">',
                   '<include content="Info_Line_Labels" condition="Skin.String(InfoTags.Style,Flag)">')
    text = text[:a] + body + text[b:]
    text = text[:text.rfind('\n', 0, a) + 1] + INFO_LINE_PLEX + text[text.rfind('\n', 0, a) + 1:]
    a, b = _include_body(text, 'Info_Line_Badge')
    return text[:a] + _flag_style(text[a:b]) + text[b:], True


def _flag_style(text):
    """Arctic Fuse's own default style (no value) is now called 'Flag'; no value means Plex."""
    text = text.replace('!Skin.String(InfoTags.Style)', '\0').replace('Skin.String(InfoTags.Style)', '\1')
    return (text.replace('\0', '[!Skin.String(InfoTags.Style) | Skin.String(InfoTags.Style,Flag)]')
            .replace('\1', '[Skin.String(InfoTags.Style) + !Skin.String(InfoTags.Style,Flag)]'))


def patch_infoline(text):
    if text.count('Skin.String(InfoTags.Style)') < 40:
        raise PatchError('Includes_InfoLine style conditions')
    return _flag_style(text), True


def patch_dialog_infoline(text):
    return replace(text, '<onclick condition="String.IsEmpty(Skin.String(InfoTags.Style))">Skin.SetString(InfoTags.Style,Pill)</onclick>',
                   '<onclick condition="String.IsEmpty(Skin.String(InfoTags.Style))">Skin.SetString(InfoTags.Style,Flag)</onclick>\n'
                   '            <onclick condition="Skin.String(InfoTags.Style,Flag)">Skin.SetString(InfoTags.Style,Pill)</onclick>'), True


def patch_labels(text):
    a = text.find('<variable name="Label_Setting_InfoTags_Style">')
    b = text.find('</variable>', a)
    if a < 0:
        raise PatchError('Label_Setting_InfoTags_Style')
    body = replace(text[a:b], '<value>$LOCALIZE[31942]</value>',
                   '<value condition="Skin.String(InfoTags.Style,Flag)">$LOCALIZE[31942]</value>\n        <value>Plex</value>')
    return text[:a] + body + text[b:], True


# ---------------------------------------------------------------- colours, start picture
PLEX_ORANGE = 'ffe5a00d'


def patch_palette(text):
    """Plex orange unless the user picks another highlight colour in the skin settings."""
    a = text.find('<variable name="ColorHighlight">')
    b = text.find('</variable>', a)
    if a < 0:
        raise PatchError('ColorHighlight')
    return text[:a] + replace(text[a:b], '<value>ffffffff</value>', f'<value>{PLEX_ORANGE}</value>') + text[b:], True


def patch_actions(text):
    """The palette's 'tropical' orange next to it is Plex's."""
    return text.replace('fff4511e', PLEX_ORANGE), 'fff4511e' in text


def patch_addon_browser(text):
    """The browser sets its focus a moment after it has opened. When the skin was chosen from there, Kodi's "Keep skin?" is
    in front by then, loses its focus, takes no key any more and goes back to the old skin after ten seconds."""
    return replace(text, '<onload>AlarmClock(refocus,',
                   '<onload condition="Skin.HasSetting(PlexUX.Defaults)">AlarmClock(refocus,'), 1


def patch_startup_background(text):
    """Arctic Fuse's landscape (season, time of day and weather are read live, so it never gets stuck on one season)
    stays the start picture; Skin.HasSetting(Startup.Neutral) or a missing image add-on shows PlexUX's plain one."""
    landscape = '!Skin.HasSetting(Startup.Neutral) + System.HasAddon(resource.images.arctic.splash)'
    return replace(text, '<include condition="!$EXP[Exp_StartUp_CustomImage]">Background_StartUp_SelectedScene</include>',
                   f'<include condition="!$EXP[Exp_StartUp_CustomImage] + {landscape}">Background_StartUp_SelectedScene</include>\n'
                   f'            <include condition="!$EXP[Exp_StartUp_CustomImage] + ![{landscape}]">Background_StartUp_Neutral</include>') \
        .replace('    <include name="Background_StartUp">',
                 '    <include name="Background_StartUp_Neutral">\n        <control type="image">\n'
                 '            <texture>plexux/startup.jpg</texture>\n        </control>\n    </include>\n\n'
                 '    <include name="Background_StartUp">', 1), True


def patch_startup_logo(text):
    """The login screens show the name, not Kodi's logo with "Arctic Fuse 3" below it."""
    a, b = _include_body(text, 'Object_StartUp_Logo')
    if a < 0 or text[a:b].count('<control type="grouplist">') != 2:
        raise PatchError('Object_StartUp_Logo')
    return text[:a] + '''<include name="Object_StartUp_Logo">
        <definition>
            <control type="label">
                <height>80</height>
                <centertop>480</centertop>
                <align>center</align>
                <aligny>center</aligny>
                <font>font_title_huge</font>
                <textcolor>main_fg_90</textcolor>
                <shadowcolor>main_bg_30</shadowcolor>
                <label>PlexUX</label>
            </control>
        </definition>
    </include>''' + text[b:], True


def patch_splash_busy(text):
    """Start screen: the landscape with the weather and a plain ring, no logo and no status text."""
    a, b = _include_body(text, 'Hub_Widget_Splash')
    if a < 0:
        raise PatchError('Hub_Widget_Splash')
    body = replace(text[a:b], '<include>Object_StartUp_Weather</include>',
                   '<include condition="!Skin.HasSetting(Startup.Neutral)">Object_StartUp_Weather</include>')
    i = body.find('<control type="group">\n                    <include>Animation_StartUp_Offset</include>')
    j = body.find('<include content="Furniture_Busy"')
    if not 0 < i < j:
        raise PatchError('Hub_Widget_Splash: logo and status text')
    body = body[:i] + body[j:]
    body = replace(body, '<param name="icon">special://skin/extras/icons/kodi.png</param>', '<param name="hasicon">false</param>')
    return text[:a] + body + text[b:], True


# ---------------------------------------------------------------- start
# Arctic Fuse starts with two scripts that ask Kodi about 100 questions one after the other. Each answer waits for the
# next drawn frame, so the start picture stayed for many seconds. The same steps as <onload> lines run inside Kodi.
DEFAULTS = ['Skin.SetBool(HomeSwitcher.Vertical)', 'Skin.SetBool(HomeSwitcher.DisableFirstWidgetFocus)',
            'Skin.SetBool(Header.DisableWeather)', 'Skin.SetBool(Background.DisableVideo)',
            'Skin.SetBool(TMDbHelper.EnableBlur)', 'Skin.SetBool(TMDbHelper.EnableCrop)',
            'Skin.SetBool(TMDbHelper.EnableData)', 'Skin.SetBool(Widgets.DisableNoResultsItem)',
            'Skin.SetString(Background.DialogImage,Adaptive)',
            'Skin.SetString(Background.Image,special://skin/extras/backgrounds/blur/purple_blur.jpg)',
            'Skin.SetBool(SkinUserLogin.Disabled)', 'Skin.SetBool(Hub.Home.DisableSubmenu)',
            'Skin.SetBool(Options.DisableBottomTray)', 'Skin.SetString(Skin.FlixArt.Size,ExtraLarge)',
            'Skin.SetString(Generic.Style,orbit)', 'Skin.SetString(OSD_Timeout,5)',
            'Skin.SetBool(DefaultConfig.InitDone)', 'Skin.SetBool(PlexUX.Defaults)']
FIRST = '!Skin.HasSetting(PlexUX.Defaults) + !Skin.HasSetting(DefaultConfig.InitDone)'
LOGIN = '[[Skin.HasSetting(SkinUserLogin.StartupLoginScreen) + !Skin.HasSetting(SkinUserLogin.Disabled)] | $EXP[Exp_SkinUser_AutoLoginPending]]'
SKIP = ('SetupWizard', 'Spotlight', 'Home.Shortcut', 'InitStatus', 'SplashIsVisible', 'SplashTimeOut', 'ReplaceWindow')


def startup_lines(data):
    """The actions of skinvariables-startup.json as (condition, builtin); scripts and waiting are left out."""
    words = {k: f'$LOCALIZE[{v}]' for k, v in data.get('localize', {}).items()}
    words['palette_suffix'] = ''
    out = []

    def walk(actions, conditions):
        for action in actions if isinstance(actions, list) else [actions]:
            if isinstance(action, list):
                walk(action, conditions)
            elif isinstance(action, dict):
                rules = action.get('rules', [])
                if '!Skin.HasSetting(DefaultConfig.InitDone)' in rules:
                    continue                    # the first start is PlexUX's own, see DEFAULTS
                if any('{' in r.replace('{palette_suffix}', '') or '==' in r or '!=' in r or '||' in r for r in rules):
                    if 'ReplaceWindow' not in json.dumps(action) and 'StartupReplaceWindow' not in json.dumps(action):
                        raise PatchError(f'startup rule {rules}')
                    continue
                walk(action['value'], conditions + [r.replace('{palette_suffix}', '') for r in rules])
            elif action.startswith(('route=', 'sleep=', 'RunScript(')) or any(s in action for s in SKIP):
                continue
            else:
                name = re.sub(r'\{(\w+)\}', lambda m: words[m[1]], action)
                rules = [r for r in conditions if 'ReloadDone' not in r]
                out.append((' + '.join(f'[{r}]' if '|' in r else r for r in rules), name))
    walk(data['actions'], [])
    return out


def patch_startup(text):
    with open(f'{FOLDER}/shortcuts/skinvariables-startup.json', encoding='utf-8') as f:
        steps = startup_lines(json.load(f))
    if len(steps) < 60:
        raise PatchError(f'only {len(steps)} start steps found')
    lines = [(FIRST, d) for d in DEFAULTS] + steps
    lines += [('', 'AlarmClock(SplashTimeOut,noop,00:12,silent)'),
              ('Skin.HasSetting(Gradient.Enabled)', 'RunScript(script.skinvariables,run_executebuiltin=special://skin/shortcuts/'
                                                    'builtins/skinvariables-gradient.json,use_rules=True,startup=true)'),
              (LOGIN, 'ReplaceWindow(1195)'),
              (f'!{LOGIN} + !Window.IsVisible(LoginScreen.xml)', 'ReplaceWindow($INFO[System.StartupWindow])')]
    xml = '\n'.join(f'    <onload{f" condition={chr(34)}{c}{chr(34)}" if c else ""}>{a}</onload>' for c, a in lines)
    return resub(text, r'    <onload>RunScript\(script\.skinvariables,run_executebuiltin=special://skin/shortcuts/'
                       r'skinvariables-startup\.json[^<]*</onload>', xml.replace('\\', '\\\\')), True


READY = 'Window(Home).Property(plexux_ready)'     # set by the helper with the first row of Home


def patch_splash_dialog(text):
    """The start picture goes as soon as the first row is there, not after every hub was opened once."""
    return replace(text, '[System.HasAlarm(SplashTimeOut) + !String.IsEmpty(Window.Property(SplashIsVisible))]',
                   f'[System.HasAlarm(SplashTimeOut) + String.IsEmpty({READY})]'), True


def patch_splash_onload(text):
    """No script on the first visit of Home and the hubs: the start picture needs none any more."""
    a, b = _include_body(text, 'Hub_Splash_Onload')
    if a < 0 or 'skinvariables-splash.json' not in text[a:b]:
        raise PatchError('Hub_Splash_Onload')
    return text[:a] + '<include name="Hub_Splash_Onload">\n        <description>PlexUX: the start picture needs no script</description>\n    </include>' + text[b:], True


BUILT = {'Time': 'Skin.String(Shortcuts.RebuildDateTime)', 'Name': 'Skin.String(HomeSwitcher.Home.Name)',
         'Language': 'System.Language', 'Skin': 'System.AddonVersion(skin.plexux)'}


def patch_build_onload(text):
    """Arctic Fuse started a script on every visit of Home to see whether the menus changed. Kodi compares that itself."""
    same = ' + '.join(f'String.IsEqual(Skin.String(PlexUX.Built.{k}),{v})' for k, v in BUILT.items())
    text = replace(text, '<onload condition="Skin.HasSetting(Home.FirstRun) + !System.HasAlarm(rebuild_shortcuts)">',
                   f'<onload condition="Skin.HasSetting(Home.FirstRun) + !System.HasAlarm(rebuild_shortcuts) + ![{same}]">')
    return text, True


def patch_build_templates(text):
    """Remembers what the menus were built from, for patch_build_onload."""
    data = json.loads(text)
    value = data['actions'][0]['value']
    if not any(isinstance(v, str) and 'action=buildtemplate' in v for v in value):
        raise PatchError('buildtemplate')
    for name, label in BUILT.items():           # before the build: it ends with a skin reload, which compares again
        data['infolabels'][f'built_{name.lower()}'] = label
        value.insert(0, f'Skin.SetString(PlexUX.Built.{name},{{built_{name.lower()}}})')
    return json.dumps(data, indent=4, ensure_ascii=False) + '\n', True


def patch_hub_include(text):
    return replace(text, '    <param name="icon">$VAR[Home_Icon_{item_window}]</param>',
                   '    <param name="icon">$VAR[Home_Icon_{item_window}]</param>\n'
                   '    <param name="label">$VAR[Hub_Label_{item_window}]</param>'), True


# ---------------------------------------------------------------- pictures and changes between pages
ROWS = range(501, 513)          # the row lists of a hub


def _rows_in_use():
    """[(row, condition)]: the row that has or had the focus; on a page opened for the first time the first with titles."""
    focused = 'Integer.IsEqual(Window.Property(TMDbHelper.WidgetContainer),%d)'
    return [(n, focused % n) for n in ROWS] + [(n, focused % ROWS[0]) for n in ROWS[1:4]]


def _new_poster(n):
    """Condition: the row on top of this page has a title at place n."""
    more = 'Integer.IsGreater(Container(%d).NumItems,%d)'
    found = [f'[{when} + {more % (row, n)}]' for row, when in _rows_in_use()[:len(ROWS)]]
    for row, when in _rows_in_use()[len(ROWS):]:                 # the rows above this one are empty
        empty = ' + '.join('!' + more % (above, 0) for above in ROWS if above < row)
        found.append(f'[{when} + {empty} + {more % (row, n)}]')
    return ' | '.join(found)


def _row_values(art, shown):
    """<value>s of the row in use: its focused title has the picture `art`, `shown` is what they give."""
    return ''.join(
        f'\n        <value condition="{when} + !String.IsEmpty(Container({n}).ListItem.Art({art}))">'
        f'$INFO[Container({n}).ListItem.Art({shown})]</value>' for n, when in _rows_in_use())


def patch_pictures(text):
    """The rows bring the finished background of every title (resources/lib/artwork.py). Arctic Fuse waited for TMDb
    Helper to notice the new focus, so the background came late and opening a title quickly showed the previous one."""
    for name, shown in (('Image_Background', 'plexux_blur'), ('Image_Foreground', 'fanart')):
        text = resub(text, rf'(<variable name="{name}">\s*<value condition="\$EXP\[Exp_BackgroundArtwork_IsSimple\]">[^\n]*</value>)',
                     lambda m, s=shown: m.group(1) + _row_values('plexux_blur', s))
    return replace(text, '    <variable name="Image_Background">', _before_variables() + '    <variable name="Image_Background">'), True


def patch_episode_plot(text):
    """An episode's number and name stand in the info line already ("S1 E4 · name"): Arctic Fuse repeated both above the
    plot, which left two lines for the plot itself."""
    a, b = _include_body(text, 'Info_Panel_Details')
    plot = '        <include content="Info_Plot">\n'
    body = replace(text[a:b], plot, """        <control type="group">
            <visible>[$PARAM[visible_plot]] + String.IsEqual($PARAM[container]ListItem.DBType,episode)</visible>
            <height>120</height>
            <include content="Info_Plot_TextBox">
                <param name="label">$INFO[$PARAM[container]ListItem.Plot]</param>
                <param name="colordiffuse">$PARAM[colordiffuse]</param>
                <param name="height">120</param>
                <param name="width">$PARAM[plotwidth]</param>
            </include>
        </control>
""" + plot + '            <param name="include_episode">false</param>\n')
    return text[:a] + body + text[b:], True


def patch_title_logo(text):
    """The row's logo without its empty border, from the first frame. Arctic Fuse showed the original and moved it to
    its place when TMDb Helper had cut it, again on every visit."""
    a, b = _include_body(text, 'Info_Title')
    # while a detail page is open its own logo has this one's place and glides away from there
    body = replace(text[a:b], '            <control type="group">\n                <left>$PARAM[left]</left>\n',
                   '            <control type="group">\n                <visible>String.IsEmpty(Window(Home).Property(plexux_title_away))'
                   '</visible>\n                <left>$PARAM[left]</left>\n'
                   f'                <animation effect="slide" start="{LOGO_GLIDE},0" end="0,0" time="420" tween="cubic" easing="out" '
                   f'reversible="false" condition="{ROWS_THERE}">Conditional</animation>\n')
    logo = '$PARAM[container]$PARAM[listitem_art].Art(plexux_logo)'
    old = ('                <height>$PARAM[height]</height>\n'
           '                <control type="image">\n                    <height>$PARAM[logo_height]</height>')
    body = replace(body, old, f"""                <height>$PARAM[height]</height>
                <control type="image">
                    <height>$PARAM[logo_height]</height>
                    <aspectratio align="left" aligny="$PARAM[logo_aligny]">keep</aspectratio>
                    <fadetime>0</fadetime>
                    <texture>$INFO[{logo}]</texture>
                    <visible>!String.IsEmpty({logo})</visible>
                </control>
                <control type="group">
                <visible>String.IsEmpty({logo})</visible>
                <control type="image">
                    <height>$PARAM[logo_height]</height>""")
    end = body.rfind('            </control>\n        </definition>')
    if end < 0:
        raise PatchError('Info_Title end')
    return text[:a] + body[:end] + '                </control>\n' + body[end:] + text[b:], True


_SIZE = 'Skin.String(Skin.FlixArt.Size,%s)'
_MASK = 'special://skin/extras/diffuse/flixart/%s/flixart_edges.png'
FLIXART = [(_MASK % '1440x810', _SIZE % 'Large'), (_MASK % '1600x900', _SIZE % 'ExtraLarge'), ('', _SIZE % 'FullScreen'),
           (_MASK % '1280x720', ' + '.join('!' + _SIZE % s for s in ('Large', 'ExtraLarge', 'FullScreen')))]
BEFORE = 'Window(Home).Property(plexux_before%s)'
PAGE_FADE = 200                         # ms: a detail page over the hub (build_xml.py has the other half)
HUB_BACKGROUND, HUB_ROWS = 300, 300     # ms: dissolve of the background / of posters and title
LOGO_GLIDE = 48                         # px: the old title logo leaves to the left while the new one comes from the right
POSTERS = 8                             # on the screen, the last one is cut off


def patch_hub_change(text):
    """Page change in the side menu. Kodi closes one page and then opens the other, whose rows are empty at first: the
    background went black and the posters blinked. Now the new page starts with the pictures of the old one
    (Hub_Before, Background_Before) and fades to its own as soon as its rows are there."""
    a, b = _include_body(text, 'Hub_Window')
    body = replace(text[a:b], '                        <!-- Content -->\n', f"""                        <animation effect="fade" start="100" end="0" time="{HUB_ROWS}" tween="sine" easing="inout" condition="!{ROWS_THERE}">Conditional</animation>

                        <!-- Content -->
""")
    group = '                    <control type="group">\n\n                        <include content="Hub_Window_Slide_OnSpotlight"'
    body = replace(body, group, '                    <include>Hub_Before</include>\n' + group)
    # A detail page opens over the hub: the artwork stands still, only what lies on it (posters, texts, menu) fades
    # out and in again. The page used to draw the same picture once more on top, layer by layer: that flickered.
    window = '                <visible>!Window.IsVisible(pvrchannelguide)</visible>\n                <include>Animation_Group_Bumper</include>\n'
    body = replace(body, window, window + _page_fades('                '))
    text = text[:a] + body + text[b:]
    a, b = _include_body(text, 'Hub_Onload')
    names = ['', '_art', '_logo', '_info', '_plot', '_tabs'] + [f'_{n}' for n in range(2 * POSTERS)] + [
        f'_{mark}{n}' for mark in ('bar', 'tick', 'group') for n in range(POSTERS)]
    keep = ''.join(f'            <onunload>SetProperty(plexux_before{n},${"ESCVAR" if n in ("_info", "_plot") else "VAR"}[Before{n}],Home)'
                   '</onunload>\n' for n in names)       # ESC: a comma in a plot would end the value
    body = replace(text[a:b], '            <include>Hub_Splash_Onload</include>\n', '            <include>Hub_Splash_Onload</include>\n'
                   + keep + '            <onload>AlarmClock(plexux_before,"ClearProperty(plexux_before,Home)",00:01,silent)</onload>\n'
                   '            <onunload>ClearProperty(plexux_open,Home)</onunload>\n'
                   '            <onload>SetProperty(plexux_open,1,Home)</onload>\n'
                   # Kodi gives a page the focus it had before: a hub left from a row (Home key) and entered again from the
                   # side menu threw the user out of the menu
                   f'            <onunload condition="{" | ".join(f"Window.Next({w})" for w in ("home", 1101, 1102, 1103, 1104, 1106, 1107, 1108, 1109))}">SetFocus(300)</onunload>\n')
    text = text[:a] + body + text[b:]
    fade = '<animation effect="fade" start="100" end="0" time="%d" delay="%d" tween="sine" easing="inout" condition="' + ROWS_THERE + '%s">Conditional</animation>'
    # The first row stays whole until the new posters lie over it: two half clear pictures let the black through, the
    # posters blinked. What gets no new one over it (a shorter row, the second row) goes while the others come.
    dissolve = fade % (HUB_ROWS, 0, '')

    def leave(n):
        new = f' + $EXP[Exp_Hub_NewPoster_{n}]'
        return fade % (100, HUB_ROWS, new) + '\n                ' + fade % (HUB_ROWS, 0, new.replace('$', '!$'))
    posters = ''.join(f"""
            <control type="group">
                {leave(n) if n < POSTERS else dissolve}
                <left>{80 + n % POSTERS * 257.14:.2f}</left><top>{590 if n < POSTERS else 1030}</top><width>217.14</width><height>310</height>
                <control type="image">
                    <aspectratio scalediffuse="false">stretch</aspectratio><fadetime>0</fadetime>
                    <texture background="true" diffuse="diffuse/poster_w217_h310.png"{'' if n < POSTERS else ' colordiffuse="55ffffff"'}>$VAR[Image_Before_{n}]</texture>
                </control>{_before_marks(n) if n < POSTERS else ''}
            </control>""" for n in range(2 * POSTERS))
    there = ' | '.join(f'[{when} + Integer.IsGreater(Container({n}).NumItems,0)]' for n, when in _rows_in_use())
    covered = ''.join(f'    <expression name="Exp_Hub_NewPoster_{n}">[{_new_poster(n)}]</expression>\n' for n in range(POSTERS))
    return replace(text, '    <include name="Hub_Window">\n', covered + f"""    <!-- plexux_open: false when Kodi sets up the page, so that rows which are there at once fade in, too -->
    <expression name="Exp_Hub_RowsThere">[!String.IsEmpty(Window(Home).Property(plexux_open)) + [{there} | String.IsEmpty({BEFORE % ''})]]</expression>
    <include name="Hub_Before">
        <control type="group">
            <description>PlexUX: posters and title of the page before, until this one has its own</description>
            <control type="image">
                <animation effect="fade" start="100" end="0" time="180" tween="sine" easing="out" condition="{ROWS_THERE}">Conditional</animation>
                <animation effect="slide" end="-{LOGO_GLIDE},0" time="220" tween="quadratic" easing="in" condition="{ROWS_THERE}">Conditional</animation>
                <animation effect="slide" end="0,{HUB_SHIFT}" time="0" condition="!String.IsEmpty({BEFORE % '_tabs'})">Conditional</animation>
                <left>80</left><top>80</top><width>640</width><height>135</height>
                <aspectratio align="left" aligny="center">keep</aspectratio><fadetime>0</fadetime>
                <texture>$VAR[Image_Before_logo]</texture>
            </control>
            <control type="group">
                <description>its info line and plot, in the places Info_Panel gives them</description>
                <animation effect="fade" start="100" end="0" time="180" tween="sine" easing="out" condition="{ROWS_THERE}">Conditional</animation>
                <animation effect="slide" end="0,{HUB_SHIFT}" time="0" condition="!String.IsEmpty({BEFORE % '_tabs'})">Conditional</animation>
                <control type="label">
                    <left>80</left><top>220</top><width>1300</width><height>80</height><aligny>center</aligny>
                    <font>font_main</font><textcolor>main_fg_90</textcolor><label>$VAR[Image_Before_info]</label>
                </control>
                <control type="textbox">
                    <left>80</left><top>300</top><width>800</width><height>118</height><aligny>top</aligny>
                    <font>font_main_plot</font><textcolor>main_fg_70</textcolor><autoscroll>false</autoscroll><label>$VAR[Image_Before_plot]</label>
                </control>
            </control>{posters}
        </control>
    </include>

    <include name="Hub_Window">
"""), True


def _before_marks(n):
    """Progress bar, check and badge of the poster before: without them they went out before the picture did."""
    text = POSTER_BAR + WATCHED_BADGE
    for old, new in ((r'<info>.*?</info>', f'<info>{BEFORE % f"_bar{n}"}</info>'),
                     (r'<visible>!Skin.HasSetting\(Indicator.DisableProgress\).*?</visible>',
                      f'<visible>!String.IsEmpty({BEFORE % ""}) + !String.IsEmpty({BEFORE % f"_bar{n}"})</visible>'),
                     (r'<visible>!Skin.HasSetting\(Indicator.DisableWatched\).*?</visible>',
                      f'<visible>!String.IsEmpty({BEFORE % ""}) + !String.IsEmpty({BEFORE % f"_tick{n}"})</visible>'),
                     (r'<visible>!String.IsEmpty\(\$PARAM\[listitem\].Property\(plexux_group\)\)</visible>',
                      f'<visible>!String.IsEmpty({BEFORE % ""}) + !String.IsEmpty({BEFORE % f"_group{n}"})</visible>'),
                     (r'\$INFO\[\$PARAM\[listitem\].Property\(plexux_group\)\]', f'$INFO[{BEFORE % f"_group{n}"}]')):
        text, count = re.subn(old, lambda _: new, text)
        if count != 1:
            raise PatchError(f'marks of the page before: {old}')
    return text


def _before_variables():
    """Before*: what the page shows now, stored when it closes. Image_Before*: the same for the next page, for a second."""
    def row(n, art, base=0):
        return ''.join(f'\n        <value condition="Integer.IsEqual(Window.Property(TMDbHelper.WidgetContainer),{r}) + '
                       f'!String.IsEmpty(Container({r + base}).ListItem{n}.Art({art}))">$INFO[Container({r + base}).ListItem{n}.Art({art})]</value>'
                       for r in ROWS)
    def text(label):
        return ''.join(f'\n        <value condition="Integer.IsEqual(Window.Property(TMDbHelper.WidgetContainer),{r}) + '
                       f'!$EXP[Exp_Hubs_SlideInfo]">$INFO[Container({r}).ListItem.{label}]</value>' for r in ROWS)
    out = {'Before': '\n        <value>$VAR[Image_Background]</value>', 'Before_art': '\n        <value>$VAR[Image_Foreground]</value>',
           'Before_logo': row('', 'plexux_logo'),
           'Before_info': text('Property(plexux_info)'), 'Before_plot': text('Plot'),
           'Before_tabs': '\n        <value condition="Control.IsVisible(9000)">1</value>'}
    for n in range(POSTERS):
        def mark(value, when):
            return ''.join(f'\n        <value condition="Integer.IsEqual(Window.Property(TMDbHelper.WidgetContainer),{r}) + {when}">{value}</value>'
                           .replace('{li}', f'Container({r}).ListItemPosition({n})') for r in ROWS)
        out[f'Before_bar{n}'] = mark('$INFO[{li}.PercentPlayed]', '!Skin.HasSetting(Indicator.DisableProgress) + {li}.IsResumable')
        out[f'Before_tick{n}'] = mark('1', '!Skin.HasSetting(Indicator.DisableWatched) + !{li}.IsResumable + Integer.IsGreater({li}.PlayCount,0)')
        out[f'Before_group{n}'] = mark('$INFO[{li}.Property(plexux_group)]', '!String.IsEmpty({li}.Property(plexux_group))')
    for n in range(2 * POSTERS):
        out[f'Before_{n}'] = row(f'Position({n % POSTERS})', 'poster', n // POSTERS)
    for name in ['', '_art', '_logo', '_info', '_plot'] + [f'_{n}' for n in range(2 * POSTERS)]:
        out['Image_Before' + name] = (f'\n        <value condition="!String.IsEmpty({BEFORE % ""})">$INFO[{BEFORE % name}'
                                      f'{",,-tiled.jpg" if not name else ""}]</value>')
    return ''.join(f'    <variable name="{name}">{values}\n    </variable>\n' for name, values in out.items())


def patch_background_before(text):
    """The background of the page before, under the one of this page until that is there (see patch_hub_change)."""
    text = replace(text, '    <include name="Background_Main">\n', """    <include name="Background_Before">
        <control type="group">
            <visible>$EXP[Exp_Video_IsNotPlaying]</visible>
            <control type="group">
                <top>0</top>
                <right>0</right>
                <width>flixart_size_w</width>
                <height>flixart_size_h</height>
                <control type="image">
                    <top>0</top>
                    <right>0</right>
                    <width>200%</width>
                    <height>200%</height>
                    <fadetime>0</fadetime>
                    <aspectratio>scale</aspectratio>
                    <texture background="true">$VAR[Image_Before]</texture>
                </control>
            </control>
""" + ''.join(f"""            <include content="Background_Before_Art" condition="{when}">
                <param name="diffuse">{mask}</param>
            </include>
""" for mask, when in FLIXART) + """        </control>
    </include>

    <include name="Background_Open">
        <animation effect="fade" start="0" end="100" time="""+f'"{HUB_BACKGROUND}"'+""" tween="sine" easing="inout">WindowOpen</animation>
    </include>

    <include name="Background_Before_Art">
        <definition>
            <control type="image">
                <right>0</right>
                <top>0</top>
                <width>flixart_size_w</width>
                <height>flixart_size_h</height>
                <fadetime>0</fadetime>
                <aspectratio scalediffuse="false">scale</aspectratio>
                <texture background="true" diffuse="$PARAM[diffuse]">$VAR[Image_Before_art]</texture>
            </control>
        </definition>
    </include>

    <include name="Background_Main">
""")
    zoomed = """            <control type="group">
                <include content="Background_Main_Zoomer" condition="$PARAM[include_zoomer]">"""
    return replace(text, zoomed, '            <include condition="$PARAM[include_zoomer]">Background_Before</include>\n' + zoomed.replace(
        '<control type="group">\n', '<control type="group">\n                <include condition="$PARAM[include_zoomer]">Background_Open</include>\n')), True


def patch_row_open(text):
    """OK on a title of a row tells PlexUX at once which one it is and which background the hub shows for it. Asked afterwards, every answer took a frame. Rows
    that load within a moment show no placeholders."""
    text = replace(text, '    <include name="Widget_Action_OnClick">\n        <definition>\n', """    <include name="Widget_Action_OnClick">
        <definition>
            <onclick condition="Integer.IsGreater(ListItem.DBID,0) + [String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow) | String.IsEqual(ListItem.DBType,season) | String.IsEqual(ListItem.DBType,episode)]">NotifyAll(plexux,open,"[\\"$INFO[ListItem.DBType]\\",\\"$INFO[ListItem.DBID]\\",\\"$INFO[ListItem.Art(plexux_blur)]\\"]")</onclick>
""")
    a, b = _include_body(text, 'Widget_Busy')
    visible = '                <animation type="Visible" reversible="false">\n'
    body = replace(text[a:b], visible, '                <animation effect="fade" start="0" end="100" time="200" delay="300">WindowOpen</animation>\n' + visible)
    return text[:a] + body + text[b:], True


# (file or glob, patch, what to look at after an upstream update)
def patch_no_blur_script(text):
    """The plain backgrounds are blurred pictures already. Arctic Fuse started TMDb Helper to blur them once more, every
    time a settings page opened."""
    text = resub(text, r'(<variable name="Image_Current_Background">\s*<value condition="\$EXP\[Exp_BackgroundArtwork_IsSimple\]">)[^<]*',
                 lambda m: m.group(1) + '$VAR[Image_SimpleBackground]') if '<variable name="Image_Current_Background">' in text else text
    return re.sub(r'\n[ \t]*<on(load|click)[^>]*>RunScript\(plugin\.video\.themoviedb\.helper,blur_image=[^<]*</on\1>', '', text), True


PLEXUX_ITEM = """        <item>
            <label>PlexUX</label>
            <label2>$ADDON[script.plexux.helper 32200] / $ADDON[script.plexux.helper 32220] / $ADDON[script.plexux.helper 32240]</label2>
            <icon>special://skin/extras/icons/circle-play.png</icon>
            <onclick>Addon.OpenSettings(script.plexux.helper)</onclick>
        </item>
"""


def patch_settings_items(text):
    """PlexUX's own settings come first on the settings page."""
    head = '    <include name="Settings_Landing_Items">\n'
    return replace(text, head, head + PLEXUX_ITEM), True


def patch_settings_page(text):
    """Statistics and Watched only show what Trakt knows through TMDb Helper: without it two empty pages."""
    def cut(text, start, tag='control'):
        begin = text.rindex('\n', 0, start)
        return text[:begin] + text[_element_end(text, start, tag):]
    for category in ('Statistics', 'Watched'):
        button = text.find(f'<param name="category">{category}</param>')
        page = text.find(f'<visible>String.IsEqual(Window(Home).Property(Settings.Main.Category),{category})</visible>')
        if button < 0 or page < 0:
            raise PatchError(f'settings category {category} not found')
        text = cut(text, text.rindex('<control type="group"', 0, page))
        text = cut(text, text.rindex('<include content="Settings_Category_Button">', 0, button), 'include')
    totals = text.find('<control type="list" id="8505">')
    if totals < 0:
        raise PatchError('monthly totals not found')
    return cut(text, totals), True


# Kodi's own picture, sound and subtitle settings while a video runs: everything they can do, in the slim panel of PlexUX's
# track lists (script-plexux-tracks.xml), above the buttons of the controls, without the dark cover over the video.
PLAYER_ROW, PLAYER_W, PLAYER_RIGHT, PLAYER_BOTTOM = 60, 700, 96, 150
PLAYER_ROWS = {'osdvideosettings': 8, 'osdaudiosettings': 7, 'osdsubtitlesettings': 6}       # what Kodi lists, at most 8 fit
# The old look can't come up in the player any more: the three windows exist only there, and the fullscreen window comes up a
# moment after the video does (Player.HasVideo).
PLAYING = '[Player.HasVideo | ' + ' | '.join(f'Window.IsActive({w})' for w in PLAYER_ROWS) + ']'
_MEDIA = 'special://home/addons/script.plexux.helper/resources/skins/default/media/plexux_'


def _player_control(kind, number, more=''):
    return f"""
        <control type="{kind}" id="{number}">
            <width>{PLAYER_W - 24}</width><height>{PLAYER_ROW}</height><font>font_mini</font><align>left</align><aligny>center</aligny><textoffsetx>20</textoffsetx>
            <textcolor>E6FFFFFF</textcolor><focusedcolor>FF000000</focusedcolor><selectedcolor>E6FFFFFF</selectedcolor><disabledcolor>4DFFFFFF</disabledcolor>
            <texturefocus border="24" colordiffuse="FFFFFFFF">{_MEDIA}round.png</texturefocus><texturenofocus />
            <alttexturefocus border="24" colordiffuse="FFFFFFFF">{_MEDIA}round.png</alttexturefocus><alttexturenofocus />{more}
        </control>"""


def patch_player_settings(text):
    check = ''.join(f"""
            <textureradio{state} colordiffuse="{colour}">buttons/check-{picture}.png</textureradio{state}>""" for state, picture, colour in (
        ('onfocus', 'on', 'FF000000'), ('onnofocus', 'on', 'FFE5A00D'), ('offfocus', 'off', 'FF000000'), ('offnofocus', 'off', '99FFFFFF'),
        ('ondisabled', 'on', '4DFFFFFF'), ('offdisabled', 'off', '4DFFFFFF')))
    arrows = ''.join(f"""
            <texture{side}{state}{flip} colordiffuse="{colour}">buttons/triangle-down.png</texture{side}{state}>"""
                     for side, flip in (('up', ' flipy="true"'), ('down', ''))
                     for state, colour in (('', '66FFFFFF'), ('focus', 'FF000000'), ('disabled', '1AFFFFFF')))
    slider = f"""
            <textwidth>{PLAYER_W - 224}</textwidth><sliderwidth>130</sliderwidth><sliderheight>12</sliderheight><controloffsetx>20</controloffsetx><controloffsety>0</controloffsety>
            <texturesliderbar border="6" colordiffuse="33FFFFFF">slider/slider_bg.png</texturesliderbar>
            <texturesliderbarfocus border="6" colordiffuse="33000000">slider/slider_bg.png</texturesliderbarfocus>
            <textureslidernib border="6" colordiffuse="FFE5A00D">slider/slider_nib.png</textureslidernib>
            <textureslidernibfocus border="6" colordiffuse="FF000000">slider/slider_nib.png</textureslidernibfocus>"""
    hidden = ''.join(f"""
        <include content="Object_Hidden_Button">
            <param name="id">{n}</param>
        </include>""" for n in (30, 29, 28))
    templates = ''.join((
        _player_control('button', 7), _player_control('radiobutton', 8, f"""
            <radiowidth>28</radiowidth><radioheight>28</radioheight><radioposx>{PLAYER_W - 72}</radioposx>""" + check),
        _player_control('spincontrolex', 9, """
            <spinwidth>20</spinwidth><spinheight>20</spinheight><spinposx>16</spinposx>""" + arrows),
        _player_control('edit', 12), _player_control('sliderex', 13, slider), _player_control('colorbutton', 15)))
    rows = max(PLAYER_ROWS.values())
    height = 66 + rows * PLAYER_ROW + 14
    away = ' + '.join(f'!Window.IsVisible({w})' for w in PLAYER_ROWS)
    down = ''.join(f"""
            <animation effect="slide" end="0,{(rows - n) * PLAYER_ROW}" time="0" condition="Window.IsVisible({w})">Conditional</animation>"""
                   for w, n in PLAYER_ROWS.items() if n < rows)
    plates = ''.join(f"""
            <control type="image">
                <width>{PLAYER_W}</width><height>{height - (rows - n) * PLAYER_ROW}</height>
                <texture border="32" colordiffuse="F2141414">{_MEDIA}round.png</texture>
                <visible>Window.IsVisible({w}){f' | [{away}]' if n == rows else ''}</visible>
            </control>""" for w, n in PLAYER_ROWS.items())
    return replace(text, '    <include name="DialogSettings_Main">\n', f"""    <include name="DialogSettings_Player">{hidden}{templates}
        <control type="image" id="11"><visible>false</visible></control>
        <control type="label" id="6"><visible>false</visible></control>
        <control type="label" id="14"><width>{PLAYER_W - 24}</width><height>{PLAYER_ROW}</height><font>font_tiny_bold</font><textcolor>99FFFFFF</textcolor></control>
        <control type="group">
            <right>{PLAYER_RIGHT}</right><bottom>{PLAYER_BOTTOM}</bottom><width>{PLAYER_W}</width><height>{height}</height>
            <visible>!Window.IsVisible(DialogSlider.xml) + !Window.IsVisible(DialogSelect.xml)</visible>
            <animation effect="fade" start="0" end="100" time="150">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="120">WindowClose</animation>{down}{plates}
            <control type="label" id="2">
                <left>28</left><top>16</top><width>{PLAYER_W - 56}</width><height>44</height><aligny>center</aligny>
                <font>font_tiny_bold</font><textcolor>FFE5A00D</textcolor>
            </control>
            <control type="grouplist" id="5">
                <left>12</left><top>66</top><width>{PLAYER_W - 24}</width><height>{rows * PLAYER_ROW}</height>
                <orientation>vertical</orientation><itemgap>0</itemgap><scrolltime tween="cubic" easing="out">150</scrolltime>
                <onleft>noop</onleft><onright>noop</onright>
            </control>
        </control>
    </include>

    <include name="DialogSettings_Main">
"""), True


def patch_player_settings_window(text):
    line = '        <include>DialogSettings</include>\n'
    playing = PLAYING
    return replace(text, line, f'        <include condition="!{playing}">DialogSettings</include>\n'
                               f'        <include condition="{playing}">DialogSettings_Player</include>\n'), True


def patch_player_select(text):
    """The choices of such a setting (view mode, audio stream): the same panel with other rows, not a second window."""
    rows, height = 8, 66 + 8 * PLAYER_ROW + 14
    fewer = ''.join(f"""
            <animation effect="slide" end="0,{(rows - n) * PLAYER_ROW}" time="0" condition="Control.IsVisible(3) + Integer.IsEqual(Container(3).NumItems,{n})">Conditional</animation>"""
                    for n in range(1, rows))
    plates = ''.join(f"""
            <control type="image">
                <width>{PLAYER_W}</width><height>{height - (rows - n) * PLAYER_ROW}</height>
                <texture border="32" colordiffuse="F2141414">{_MEDIA}round.png</texture>
                <visible>{f'Control.IsVisible(3) + Integer.IsEqual(Container(3).NumItems,{n})' if n < rows
                          else f'Control.IsVisible(6) | Integer.IsGreater(Container(3).NumItems,{rows - 1})'}</visible>
            </control>""" for n in range(1, rows + 1))

    def row(focus, tall):
        text, h = ('FF000000' if focus else 'E6FFFFFF'), PLAYER_ROW * (2 if tall else 1)
        plate = f"""
                    <control type="image"><width>{PLAYER_W - 24}</width><height>{h}</height><texture border="24">{_MEDIA}round.png</texture><visible>Control.HasFocus({6 if tall else 3})</visible></control>""" if focus else ''
        second = f"""
                    <control type="label"><left>20</left><top>58</top><width>{PLAYER_W - 110}</width><height>40</height><aligny>center</aligny><font>font_tiny</font><textcolor>{'B3000000' if focus else '99FFFFFF'}</textcolor><label>$INFO[ListItem.Label2]</label></control>""" if tall else ''
        return f"""{plate}
                    <control type="label"><left>20</left><top>{14 if tall else 0}</top><width>{PLAYER_W - 110}</width><height>{46 if tall else h}</height><aligny>center</aligny><font>font_mini</font><textcolor>{text}</textcolor><selectedcolor>{text}</selectedcolor><label>$INFO[ListItem.Label]</label></control>{second}
                    <control type="image"><left>{PLAYER_W - 72}</left><top>{(h - 28) // 2}</top><width>28</width><height>28</height><texture colordiffuse="{'FF000000' if focus else 'FFE5A00D'}">buttons/check-on.png</texture><visible>ListItem.IsSelected</visible></control>"""

    def rows_of(number, tall):
        return f"""
            <control type="list" id="{number}">
                <left>12</left><top>66</top><width>{PLAYER_W - 24}</width><height>{rows * PLAYER_ROW}</height>
                <orientation>vertical</orientation><scrolltime tween="cubic" easing="out">150</scrolltime>
                <onleft>noop</onleft><onright>9001</onright><onup>{number}</onup><ondown>{number}</ondown>
                <itemlayout width="{PLAYER_W - 24}" height="{PLAYER_ROW * (2 if tall else 1)}">{row(False, tall)}
                </itemlayout>
                <focusedlayout width="{PLAYER_W - 24}" height="{PLAYER_ROW * (2 if tall else 1)}">{row(True, tall)}
                </focusedlayout>
            </control>"""
    return replace(text, '    <include name="DialogSelect_Standard">\n', f"""    <include name="DialogSelect_Player">
        <control type="label" id="2"><visible>false</visible></control>
        <control type="group">
            <right>{PLAYER_RIGHT}</right><bottom>{PLAYER_BOTTOM}</bottom><width>{PLAYER_W}</width><height>{height}</height>
            <animation effect="fade" start="0" end="100" time="150">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="120">WindowClose</animation>{fewer}{plates}
            <control type="label" id="1">
                <left>28</left><top>16</top><width>{PLAYER_W - 260}</width><height>44</height><aligny>center</aligny>
                <font>font_tiny_bold</font><textcolor>FFE5A00D</textcolor>
            </control>
            <!-- OK of a list with several choices -->
            <control type="button" id="9001">
                <left>{PLAYER_W - 212}</left><top>12</top><width>200</width><height>46</height><align>center</align><aligny>center</aligny><font>font_tiny_bold</font>
                <textcolor>E6FFFFFF</textcolor><focusedcolor>FF000000</focusedcolor>
                <texturefocus border="22" colordiffuse="FFFFFFFF">{_MEDIA}round.png</texturefocus><texturenofocus border="22" colordiffuse="1FFFFFFF">{_MEDIA}round.png</texturenofocus>
                <label>$INFO[Control.GetLabel(5)]</label><onclick>SendClick(5)</onclick>
                <onleft>3</onleft><ondown>3</ondown><onleft condition="Control.IsVisible(6)">6</onleft><ondown condition="Control.IsVisible(6)">6</ondown>
                <visible>Control.IsEnabled(5) + Control.IsVisible(5)</visible>
            </control>{rows_of(3, False)}{rows_of(6, True)}
        </control>
    </include>

    <include name="DialogSelect_Standard">
"""), True


def patch_player_select_window(text):
    line = '<include condition="$EXP[Exp_DialogSelect_Standard]">DialogSelect_Standard</include>'
    playing = PLAYING
    return replace(text, line, line.replace(']">', f'] + !{playing}">') + '\n        '
                   + line.replace(']">', f'] + {playing}">').replace('>DialogSelect_Standard<', '>DialogSelect_Player<')), True


def patch_autoscroll(text):
    """Long plots scrolled by themselves. The user finds that restless, and Kodi drew the whole page 24 times a second for
    it, all night on an idle box (1.5 times without). Off unless switched on in the skin settings, and then only until a
    minute after the last key."""
    old = '!Skin.HasSetting(Textboxes.DisableAutoscroll)'
    on = 'Skin.HasSetting(Textboxes.Autoscroll)'
    new = re.sub(r'(<autoscroll[^>]*>)' + re.escape(old), rf'\g<1>{on} + !System.IdleTime(60)', text)
    new = new.replace(old, on).replace('Skin.ToggleSetting(Textboxes.DisableAutoscroll)', 'Skin.ToggleSetting(Textboxes.Autoscroll)')
    return new, new != text


def patch_picker(text):
    """PlexUX's own rows as the first choice of "Add item", so a removed row can be added again."""
    data = json.loads(text)
    found = data['grouping://shortcuts/']
    if any(isinstance(e, dict) and e.get('name') == 'PlexUX' for e in found):
        return text, False
    found.insert(1, {'name': 'PlexUX', 'path': 'plugin://script.plexux.helper/?info=menu', 'link': 'false', 'node': 'videos',
                     'icon': 'special://skin/extras/icons/plexux-library.png'})
    return json.dumps(data, indent=4, ensure_ascii=False) + '\n', True


def patch_row_style(text):
    """A row added from PlexUX looks like the others: posters, unless the user picks another style."""
    a = text.index('<rules name="widget_include">')
    b = text.index('</rules>', a)
    last = text.rindex('        <rule>', a, b)
    if 'List_Landscape_Row' not in text[last:b]:
        return text, False
    rule = ('        <rule>\n            <condition>plugin://script.plexux.helper/>>{item_path}</condition>\n'
            '            <value>List_Poster_Row</value>\n        </rule>\n')
    return text[:last] + rule + text[last:], True


def patch_row_sort(text):
    """Kodi loads every row without a fixed order again whenever a video starts or stops: six Pythons right while the player
    opens the video. Our rows come in their order and say themselves when they changed. By track number, which no video has,
    the order stays as it is (Kodi sorts stable and leaves folders where they are)."""
    old = '    <value name="widget_sortby">{item_widget_sortby}</value>\n'
    if text.count(old) != 1:
        return text, False
    return text.replace(old, '''    <rules name="widget_sortby">
        <rule>
            <condition>plugin://script.plexux.helper/>>{item_path}</condition>
            <value>track</value>
        </rule>
        <rule>
            <condition>True</condition>
            <value>{item_widget_sortby}</value>
        </rule>
    </rules>
'''), True


PATCHES = [
    ('1080i/*.xml', patch_ids, 'Skin-Id'),
    ('shortcuts/skinvariables-generator.json', patch_ids, 'Skin-Id des Menü-Generators'),
    ('language/*/strings.po', patch_language, 'Name in den Texten'),
    ('1080i/Includes_Objects.xml', patch_objects, 'Kein Fortschrittsring auf Kacheln'),
    ('1080i/Includes_Layouts.xml', patch_layouts, 'Poster: Fortschrittsbalken'),
    ('1080i/Includes_Objects.xml', patch_watched_hide, 'Kein grüner Gesehen-Ring, in keinem Fenster'),
    ('1080i/Includes_Objects.xml', patch_marks, 'Balken und Häkchen auf allen Kachelarten'),
    ('1080i/Includes_Layouts.xml', patch_watched_badge, 'Poster: Häkchen oben rechts'),
    ('1080i/Includes_Layouts.xml', patch_poster_marks, 'Poster bringen Balken und Häkchen selbst mit'),
    ('1080i/Includes_Hubs.xml', patch_hub_tabs, 'Library-Tabs; Hoch aus der ersten Reihe landet auf den Tabs'),
    ('1080i/Includes_Hubs.xml', patch_splash_busy, 'Startbild: Landschaft und Ladering, ohne Logo und Text'),
    ('1080i/Includes_Expressions.xml', patch_expressions, 'Hoch/Runter am Rand springt nicht in den nächsten Hub'),
    ('1080i/Includes_Home.xml', patch_home, 'Seitenmenü: Namen, Suche und Einstellungen öffnen mit OK'),
    ('1080i/Includes_Info.xml', patch_info, 'Infozeile im Plex-Stil'),
    ('1080i/Includes_InfoLine.xml', patch_infoline, 'Infozeilen-Stile Flag/Pill/Text weiterhin wählbar'),
    ('1080i/Dialog_InfoLine.xml', patch_dialog_infoline, 'Umschalter für den Infozeilen-Stil'),
    ('1080i/Includes_Labels.xml', patch_labels, 'Name des Infozeilen-Stils'),
    ('1080i/Includes_DefaultPalette.xml', patch_palette, 'Markierung in Plex-Orange'),
    ('1080i/Includes_Actions.xml', patch_actions, 'Plex-Orange in der Farbauswahl'),
    ('1080i/Includes_Background.xml', patch_startup_background, 'Startbild: Landschaft nach Jahreszeit (Standard) oder neutral'),
    ('1080i/Includes_Objects.xml', patch_startup_logo, 'Anmeldebildschirm zeigt PlexUX statt Arctic Fuse'),
    ('1080i/DialogBusy.xml', patch_busy, 'Kein zweiter Ladekreis über dem Wartebild'),
    ('1080i/Custom_1182_Dialog_Topmenu_Overlay.xml', patch_topmenu, 'Kopfmenü nicht über PlexUX-Seiten'),
    ('1080i/Dialog_DialogSettings.xml', patch_player_settings, 'Bild-, Ton- und Untertitel-Einstellungen im Player als schmales Feld'),
    ('1080i/DialogSettings.xml', patch_player_settings_window, 'Dasselbe: welches Aussehen gilt, solange ein Video läuft'),
    ('1080i/Dialog_DialogSelect.xml', patch_player_select, 'Auswahllisten im Player im selben schmalen Feld'),
    ('1080i/DialogSelect.xml', patch_player_select_window, 'Dasselbe: welches Aussehen gilt, solange ein Video läuft'),
    ('shortcuts/generator/data/parts/hub_include.xmltemplate', patch_hub_include, 'Namen der Hubs im Seitenmenü'),
    ('1080i/AddonBrowser.xml', patch_addon_browser, 'Kodis Frage nach dem Wechsel des Skins behält den Fokus'),
    ('1080i/Startup.xml', patch_startup, 'Start ohne Skripte; Voreinstellungen beim ersten Start'),
    ('1080i/Custom_1198_Dialog_Startup.xml', patch_splash_dialog, 'Startbild weg, sobald die erste Reihe da ist'),
    ('1080i/Includes_Hubs.xml', patch_splash_onload, 'Kein Skript beim ersten Öffnen der Hubs'),
    ('1080i/*.xml', patch_no_blur_script, 'Schlichte Hintergründe ohne TMDb Helper'),
    ('1080i/Settings.xml', patch_settings_page, 'Einstellungen ohne leere Trakt-Seiten'),
    ('1080i/Includes_Settings.xml', patch_settings_items, 'PlexUX als erster Eintrag der Einstellungen'),
    ('1080i/Includes_Images.xml', patch_pictures, 'Hintergrund kommt fertig mit der Reihe'),
    ('1080i/Includes_Info.xml', patch_episode_plot, 'Folgentitel nicht doppelt über der Handlung'),
    ('1080i/Includes_Info.xml', patch_title_logo, 'Titellogo sitzt von Anfang an richtig'),
    ('1080i/Includes_Hubs.xml', patch_hub_change, 'Weicher Wechsel zwischen den Seiten'),
    ('1080i/Includes_Background.xml', patch_background_before, 'Alter Hintergrund bleibt, bis der neue da ist'),
    ('1080i/Includes_Widgets.xml', patch_row_open, 'OK auf einen Titel öffnet ihn sofort; keine Platzhalter bei schnellen Reihen'),
    ('1080i/Includes_Actions.xml', patch_build_onload, 'Menüs nur neu bauen, wenn sich etwas geändert hat'),
    ('shortcuts/skinvariables-build-templates.json', patch_build_templates, 'Merkt sich, woraus die Menüs gebaut wurden'),
    ('shortcuts/generator/data/setup/widgets_include_row.xml', patch_row_style, 'Neue PlexUX-Reihen als Poster'),
    ('shortcuts/generator/data/setup/widgets_row.xml', patch_row_sort, 'PlexUX-Reihen nicht bei jedem Abspielen neu laden'),
    ('shortcuts/skinvariables-shortcut-config.json', patch_picker, 'PlexUX-Reihen im Menü-Editor'),
    ('shortcuts/skinvariables-skinsettings.json', patch_autoscroll, 'Lauftext in Beschreibungen ist ab Werk aus'),
    ('1080i/Includes_Defaults.xml', patch_autoscroll, 'Lauftext in Beschreibungen ist ab Werk aus'),
    ('1080i/Includes_Layouts.xml', patch_autoscroll, 'Lauftext in Beschreibungen ist ab Werk aus'),
]
