"""Generates resources/skins/default/1080i/script-plexux-{details,menu}.xml.

Kodi window files can't use variables/includes of their own, so the hero block is
emitted once per data source (list 90 = movie/show item, list 200 = focused episode).
Run: python build_xml.py
"""
import os

import build_still as still

ACCENT = 'FFE5A00D'          # Plex yellow
FG, FG70, FG50 = 'FFFFFFFF', 'B3FFFFFF', '80FFFFFF'
GLYPH = 'font_mini_iconic'   # Font Awesome (from Arctic Fuse 3)

PAGE_EP = 'String.IsEqual(Window.Property(page),episodes)'
PAGE_MOVIE = 'String.IsEqual(Window.Property(page),movie)'
PAGE_SHOW = 'String.IsEqual(Window.Property(page),show)'
SCROLLED = 'Control.HasFocus(400)'
HAS_SET = 'String.IsEqual(Window.Property(has_collection),1)'     # a film's collection: the row right below the buttons


FANART = '$INFO[Window(Home).Property(plexux_d_fanart)]'
# FlixArt sizes (Skin.FlixArt.Size -> mask folder); the constants flixart_size_w/h follow the setting
FLIXART_SIZES = (('Large', '1440x810'), ('ExtraLarge', '1600x900'), (None, '1280x720'))


def flixart():
    """The title's fanart exactly like the PlexUX skin draws it on the hub (Background_FlixArt with
    Texture_FlixArt_Foreground): top right, a mask per size; FullScreen = the whole screen without a mask."""
    named = [f'Skin.String(Skin.FlixArt.Size,{name})' for name, _ in FLIXART_SIZES if name]
    out = []
    for name, size in FLIXART_SIZES:
        when = f'Skin.String(Skin.FlixArt.Size,{name})' if name else ' + '.join(
            f'!{n}' for n in named + ['Skin.String(Skin.FlixArt.Size,FullScreen)'])
        out.append(f'''
                <control type="image">
                    <right>0</right><top>0</top><width>flixart_size_w</width><height>flixart_size_h</height>
                    <fadetime>background_fadetime</fadetime>
                    <aspectratio scalediffuse="false">scale</aspectratio>
                    <texture background="true" diffuse="special://skin/extras/diffuse/flixart/{size}/flixart_edges.png">{FANART}</texture>
                    <visible>{when}</visible>
                </control>''')
    out.append(f'''
                <control type="image">
                    <fadetime>background_fadetime</fadetime>
                    <aspectratio>scale</aspectratio>
                    <texture background="true">{FANART}</texture>
                    <visible>Skin.String(Skin.FlixArt.Size,FullScreen)</visible>
                </control>''')
    return ''.join(out)


STAR, STAR_GAP, STAR_PAD = 28, 6, 14          # star size, gap, room left/right for the focus pill
STAR_ROW_W = 2 * STAR_PAD + 5 * STAR + 4 * STAR_GAP


def rating_row(li, rate_id):
    """Plex rating line: critic rating (if any), then the user's own stars - plain white stars like Arctic Fuse's
    info line (no frame around them); only when focused (OK = rate) a white pill with dark stars, like the buttons.
    The textures are 64 px (sharp at the 4K GUI): the 256 px ones drawn at 24 px looked jagged."""
    filled, empty = [], []
    for n in range(1, 6):
        x = STAR_PAD + (n - 1) * (STAR + STAR_GAP)
        box = f'<left>{x}</left><top>{(46 - STAR) // 2}</top><width>{STAR}</width><height>{STAR}</height>'
        full = f'Integer.IsGreaterOrEqual({li}.Property(urating),{2 * n})'
        half = f'String.IsEqual({li}.Property(urating),{2 * n - 1})'
        for tex, cond in (('plexux_star_64.png', full), ('plexux_star_half_64.png', half)):
            filled.append(f"""
                        <control type="image">{box}<texture colordiffuse="FF1A1A1A">{tex}</texture>
                            <visible>Control.HasFocus({rate_id}) + {cond}</visible></control>
                        <control type="image">{box}<texture colordiffuse="FFFFFFFF">{tex}</texture>
                            <visible>!Control.HasFocus({rate_id}) + {cond}</visible>
                            <animation effect="fade" start="0" end="100" time="350">Visible</animation></control>""")
        empty.append(f"""
                        <control type="image">{box}<texture colordiffuse="4DFFFFFF">plexux_star_64.png</texture>
                            <visible>!Control.HasFocus({rate_id})</visible></control>
                        <control type="image">{box}<texture colordiffuse="33000000">plexux_star_64.png</texture>
                            <visible>Control.HasFocus({rate_id})</visible></control>""")
    # empty stars first so the filled ones are drawn on top
    return f"""
                <control type="grouplist">
                    <width>1100</width><height>46</height><orientation>horizontal</orientation><itemgap>4</itemgap>
                    <control type="label">
                        <width>auto</width><height>46</height><font>font_mini_bold</font><textcolor>{FG}</textcolor>
                        <label>$INFO[{li}.Property(ratings)]</label>
                        <visible>!String.IsEmpty({li}.Property(ratings))</visible>
                    </control>
                    <control type="group">
                        <width>{STAR_ROW_W}</width><height>46</height>
                        <control type="button" id="{rate_id}">
                            <onup>{100 if rate_id == 311 else 'noop'}</onup><ondown>{200 if rate_id == 311 else 300}</ondown>
                            <onleft>noop</onleft><onright>noop</onright>
                            <left>0</left><top>0</top><width>{STAR_ROW_W}</width><height>46</height>
                            <texturenofocus></texturenofocus>
                            <texturefocus border="23" colordiffuse="{FG}">plexux_pill.png</texturefocus>
                            <label></label>
                        </control>{"".join(empty)}{"".join(filled)}
                    </control>
                </control>"""


def hero(c, visible, rate_id):
    '''Plex layout: bold title, (episode title), compact meta row with watched pill, genres, rating row,
    3-line plot, director - tight spacing like the Plex app.'''
    li = f'Container({c}).ListItem'
    return f'''
        <control type="grouplist">
            <visible>{visible}</visible>
            <left>0</left><top>0</top><width>1760</width><height>640</height>
            <orientation>vertical</orientation><itemgap>2</itemgap><usecontrolwidth>true</usecontrolwidth>
            <control type="label">
                <width>1500</width><height>40</height><font>font_main_bold</font><textcolor>{FG}</textcolor>
                <label>$INFO[{li}.Property(subtitle)]</label>
                <visible>!String.IsEmpty({li}.Property(subtitle))</visible>
            </control>
            <control type="grouplist">
                <width>1200</width><height>40</height><orientation>horizontal</orientation><itemgap>12</itemgap>
                <control type="label">
                    <width>auto</width><height>40</height><font>font_mini_bold</font><textcolor>{FG}</textcolor>
                    <label>$INFO[{li}.Property(meta)]</label>
                </control>
                <control type="button">
                    <width>auto</width><height>32</height><top>4</top><font>font_tiny_bold</font><textoffsetx>12</textoffsetx><align>left</align>
                    <textcolor>{FG}</textcolor><disabledcolor>{FG}</disabledcolor><enable>false</enable>
                    <texturenofocus border="8" colordiffuse="99000000">plexux_round.png</texturenofocus>
                    <label>$INFO[{li}.Property(watched_label)]</label>
                    <visible>!String.IsEmpty({li}.Property(watched_label))</visible>
                </control>
                <control type="button">
                    <width>auto</width><height>32</height><top>4</top><font>font_tiny_bold</font><textoffsetx>12</textoffsetx><align>left</align>
                    <textcolor>{ACCENT}</textcolor><disabledcolor>{ACCENT}</disabledcolor><enable>false</enable>
                    <texturenofocus border="8" colordiffuse="99000000">plexux_round.png</texturenofocus>
                    <label>$INFO[{li}.Property(remaining)]</label>
                    <visible>!String.IsEmpty({li}.Property(remaining))</visible>
                </control>
            </control>
            <control type="label">
                <width>1200</width><height>34</height><font>font_mini_bold</font><textcolor>{FG}</textcolor>
                <label>$INFO[{li}.Property(genres)]</label>
                <visible>!String.IsEmpty({li}.Property(genres))</visible>
            </control>
            <control type="image"><width>10</width><height>10</height><texture/></control>
            {rating_row(li, rate_id)}
            <control type="image"><width>10</width><height>10</height><texture/></control>
            <control type="textbox">
                <width>900</width><height>90</height><font>font_mini</font><textcolor>{FG}</textcolor>
                <autoscroll>false</autoscroll><label>$INFO[{li}.Property(plot)]</label>
            </control>
            <control type="label">
                <width>1200</width><height>36</height><font>font_mini</font><textcolor>{FG70}</textcolor>
                <label>$INFO[{li}.Property(director)]</label>
                <visible>!String.IsEmpty({li}.Property(director))</visible>
            </control>
        </control>'''


def progress_bar(left, top, width, height):
    """Watched part of a picture at left/top: a slim rounded bar near its lower edge on a soft shade, so it stays
    readable on bright pictures. ListItem.PercentPlayed: the resume point (seasons: watched episodes)."""
    bar = 'border="3,0,3,0"'
    return f'''<control type="group">
                            <visible>Integer.IsGreater(ListItem.PercentPlayed,0)</visible>
                            <control type="image">
                                <left>{left}</left><top>{top + height - 70}</top><width>{width}</width><height>70</height>
                                <texture colordiffuse="CC000000">plexux_shade_v.png</texture>
                            </control>
                            <control type="progress">
                                <left>{left + 16}</left><top>{top + height - 20}</top><width>{width - 32}</width><height>6</height>
                                <texturebg {bar} colordiffuse="59FFFFFF">plexux_bar.png</texturebg>
                                <midtexture {bar} colordiffuse="{ACCENT}">plexux_bar.png</midtexture>
                                <info>ListItem.PercentPlayed</info>
                            </control>
                        </control>'''


def badges(c, visible):
    li = f'Container({c}).ListItem'
    out = []
    for prop in ('b_res', 'b_audio', 'b_subs'):
        out.append(f'''
                <control type="button">
                    <width>auto</width><height>40</height><font>font_tiny_bold</font><textoffsetx>14</textoffsetx><align>left</align>
                    <textcolor>{FG}</textcolor><disabledcolor>{FG}</disabledcolor><enable>false</enable>
                    <texturenofocus border="10" colordiffuse="44000000">plexux_round.png</texturenofocus>
                    <label>$INFO[{li}.Property({prop})]</label>
                    <visible>!String.IsEmpty({li}.Property({prop}))</visible>
                </control>''')
    return f'''
        <control type="grouplist">
            <right>80</right><width>900</width><height>40</height><orientation>horizontal</orientation>
            <align>right</align><itemgap>12</itemgap>
            <visible>{visible}</visible>{"".join(out)}
        </control>'''


SET_H, CAST_H = 400, 420         # height of the collection row and of the cast row on a film page
SIMILAR = 'Integer.IsGreater(Container(460).NumItems,0)'
SCROLL = ''.join(
    f'\n            <animation effect="slide" end="0,-{by}" time="350" tween="cubic" easing="inout" condition="{when}">Conditional</animation>'
    for by, when in (
        (400, f'Control.HasFocus(400) + {PAGE_SHOW}'),
        (490, f'Control.HasFocus(400) + {PAGE_EP}'),
        # a film: cast and similar titles are one screen, with or without the collection above them. Without anything
        # below the cast the page moves just far enough to show the cast.
        (SET_H + 40, f'Control.HasFocus(400) + {HAS_SET} + !{SIMILAR}'),
        (SET_H + 590, f'{HAS_SET} + [Control.HasFocus(460) | [Control.HasFocus(400) + {SIMILAR}]]'),
        (560, f'{PAGE_MOVIE} + !{HAS_SET} + Control.HasFocus(460)'))).strip('\n')


def poster_row(cid, top, title, visible, width, moves, tiles=False):
    """A row of film posters with its title. tiles: the first ones open a whole collection (property 'all')."""
    height = width * 3 // 2
    # scrolled past the collection: no cut-off posters at the top edge
    gone = '''
                <animation effect="fade" start="100" end="0" time="250" tween="sine" easing="inout" condition="Control.HasFocus(460) | [Control.HasFocus(400) + Integer.IsGreater(Container(460).NumItems,0)]">Conditional</animation>''' if tiles else ''

    def tile(pill, text):
        y = height - 58
        return f'''
                        <control type="group">
                            <left>10</left><top>10</top><width>{width}</width><height>{height}</height>
                            <visible>!String.IsEmpty(ListItem.Property(all))</visible>
                            <control type="image"><top>{height - 170}</top><height>170</height><texture colordiffuse="F0FFFFFF">plexux_shade_v.png</texture></control>
                            <control type="image">
                                <left>12</left><top>{y}</top><width>{width - 24}</width><height>42</height>
                                <texture border="20" colordiffuse="{pill}">plexux_pill.png</texture>
                            </control>
                            <control type="label">
                                <left>12</left><top>{y}</top><width>{width - 24}</width><height>42</height><align>center</align><aligny>center</aligny>
                                <font>font_tiny_bold</font><textcolor>{text}</textcolor><label>$INFO[ListItem.Property(all)]</label>
                            </control>
                        </control>''' if tiles else ''

    def item(focused):
        frame = f'''
                        <control type="image"><left>4</left><top>4</top><width>{width + 12}</width><height>{height + 12}</height><texture border="10" colordiffuse="{FG}">plexux_round_border.png</texture><visible>Control.HasFocus({cid})</visible></control>''' if focused else ''
        label = f'<font>font_mini_bold</font><textcolor>{FG}</textcolor><scroll>true</scroll>' if focused else \
            f'<font>font_mini</font><textcolor>{FG70}</textcolor>'
        return f'''
                        <control type="image">
                            <left>10</left><top>10</top><width>{width}</width><height>{height}</height>
                            <texture colordiffuse="26FFFFFF">plexux_white.png</texture>
                        </control>
                        <control type="image">
                            <left>10</left><top>10</top><width>{width}</width><height>{height}</height>
                            <aspectratio>scale</aspectratio><texture background="true">$INFO[ListItem.Art(poster)]</texture>
                        </control>{tile(ACCENT, 'FF14141C') if focused else tile('40FFFFFF', FG)}{frame}
                        <control type="label">
                            <left>10</left><top>{height + 18}</top><width>{width}</width><height>34</height><align>center</align>
                            {label}<label>$INFO[ListItem.Label]</label>
                        </control>'''
    return f'''<control type="group">
                <left>70</left><top>{top}</top>
                <visible>{PAGE_MOVIE} + {visible} + Integer.IsGreater(Container({cid}).NumItems,0)</visible>
                <animation effect="fade" start="0" end="100" time="200" tween="sine" easing="out">Visible</animation>{gone}
                {row_label(f'$INFO[Window.Property({title})]')}
                <control type="list" id="{cid}">
                    <left>0</left><top>50</top><width>1790</width><height>{height + 60}</height>
                    <orientation>horizontal</orientation><scrolltime tween="cubic" easing="out">250</scrolltime>
                    {moves}
                    <itemlayout width="{width + 32}" height="{height + 60}">{item(False)}
                    </itemlayout>
                    <focusedlayout width="{width + 32}" height="{height + 60}">{item(True)}
                    </focusedlayout>
                </control>
            </control>'''


# Opened from the hub the page has no picture of its own (still): the hub's artwork below stays as it is, the skin fades
# out what lies on it (patch_hub_change) and only the title's colour comes on top. Nothing moves in the free area on the
# right. Everything below here is for the other cases: a title opened from a library page, another title on the same page
# or a running video underneath.
STILL = still.STILL
# Between hub and page only ONE thing may change at a time, otherwise black shows through: the page's layers are blended
# one by one, not as a whole. The dark ones (base, blur, overlay) are drawn at once or half way and hid the bright
# posters before the title's colour above them was there - a short black flash. So the colour comes first and goes last,
# the dark layers change underneath it. The artwork, the same as the hub's, is there before them and leaves after them:
# half a dark layer under half a picture is a darker picture. Without a colour (unknown yet) all take the plain fade.
_FADE = '!String.IsEqual(Window.Property(instant),1)'
_OPEN = _FADE + ' + !String.IsEqual(Window.Property(fromvideo),1)'
_COLOUR = 'String.IsEmpty(Window(Home).Property(plexux_d_c_tl))'
COVER = f'''<animation effect="fade" start="0" end="100" time="140" delay="110" tween="sine" easing="inout" condition="{_OPEN} + !{_COLOUR}">WindowOpen</animation>
                <animation effect="fade" start="0" end="100" time="220" tween="sine" easing="out" condition="{_OPEN} + {_COLOUR}">WindowOpen</animation>
                <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="inout" condition="{_FADE} + !{_COLOUR}">WindowClose</animation>
                <animation effect="fade" start="100" end="0" time="180" delay="70" tween="sine" easing="inout" condition="{_FADE} + {_COLOUR}">WindowClose</animation>'''
ART = f'''<animation effect="fade" start="0" end="100" time="110" tween="sine" easing="out" condition="{_OPEN}">WindowOpen</animation>
                <animation effect="fade" start="100" end="0" time="150" delay="90" tween="sine" easing="inout" condition="{_FADE}">WindowClose</animation>'''


def row_label(text, visible='true'):
    return f'''<control type="label">
                <left>10</left><top>0</top><width>1200</width><height>50</height>
                <font>font_main_bold</font><textcolor>{FG}</textcolor><label>{text}</label><visible>{visible}</visible>
            </control>'''


XML = f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- generated by build_xml.py - do not edit by hand -->
<window>
    <defaultcontrol>300</defaultcontrol>
    <onload>SetProperty(plexux_details_open,1,home)</onload>
    <!-- the hub's title goes in the frame in which the page's own appears -->
    <onload condition="String.IsEqual(Window(Home).Property(plexux_d_still),1) + String.IsEqual(Window(Home).Property(plexux_d_morph),1)">SetProperty(plexux_title_away,1,home)</onload>
    <onunload>ClearProperty(plexux_details_open,home)</onunload>
    <controls>
        <!-- the whole page. It stays untouched while the waiting/closing screen fades in over it (fading the page
             out at the same time showed the hub underneath) and is hidden once that screen covers it: fading
             the screen over a page that is still drawn let the background shine through at the very end. -->
        <!-- time="1", not "0": Kodi applies a zero-length effect at once and ignores its delay (CAnimation::
             Calculate), so the page vanished the moment Play was pressed and the hub showed until the black was up -->
        <control type="group">
        <animation effect="fade" start="100" end="0" time="1" delay="500" condition="String.IsEqual(Window.Property(starting),1)">Conditional</animation>
        <animation effect="fade" start="100" end="0" time="0" condition="String.IsEqual(Window.Property(ending),1) + !String.IsEqual(Window.Property(covered),1)">Conditional</animation>
        <!-- ============ background ============
             Arctic Fuse's own background, built from its own pieces so its settings apply (blur on/off, blur
             size/radius via TMDb Helper's file, FlixArt size, zoomer, simple background, overlay): it is the
             same picture the hub draws underneath, so opening/closing changes nothing but our tint. Only the
             video gating (Background_NotVideo) is left out: the page must stay opaque over a running video. -->
        <control type="group">
            <animation effect="fade" start="0" end="100" time="700" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="600" condition="String.IsEqual(Window.Property(reveal),1)">WindowClose</animation>
            <control type="image">
                <!-- opaque base: while the artwork is still loading (fast navigation, blur not made yet) nothing
                     of the hub underneath (tabs, logo, posters) may shine through. It fades in with the page;
                     see COVER for the order. -->
                <texture colordiffuse="$VAR[ColorBackground]">common/white.png</texture>
                {COVER}
                <visible>!{STILL}</visible>
            </control>
            <!-- blur + FlixArt are the hub's own picture (same files, masks, size), so they may fade out with the
                 base on Back: drawn opaque to the end they hid the hub's posters, which then popped in -->
            <control type="group">
                {COVER}
                <visible>!{STILL}</visible>
                <include content="Background_Main_Zoomer">
                    <param name="condition">[!$EXP[Exp_InfoDialogs] + $EXP[Hub_Spotlight_Visible_Expression]]</param>
                </include>
                <!-- Background_Blur_Quadrants 1:1, but fed directly with this title's blur file: AF3's
                     $VAR[Image_Background] (Window.Property) does not resolve inside this dialog -->
                <control type="group">
                    <top>0</top><right>0</right><width>flixart_size_w</width><height>flixart_size_h</height>
                    <visible>$EXP[Exp_TMDbHelper_IsBlur]</visible>
                    <control type="image">
                        <top>0</top><right>0</right><width>200%</width><height>200%</height>
                        <fadetime>background_fadetime</fadetime>
                        <aspectratio>scale</aspectratio>
                        <texture background="true">$INFO[Window(Home).Property(plexux_d_blur),,-tiled.jpg]</texture>
                    </control>
                </control>
                <control type="image">
                    <fadetime>background_fadetime</fadetime>
                    <aspectratio align="left">scale</aspectratio>
                    <texture background="true">$VAR[Image_SimpleBackground]</texture>
                    <visible>!$EXP[Exp_TMDbHelper_IsBlur]</visible>
                </control>
            </control>
            <control type="group">
                {ART}
                <visible>!{STILL}</visible>
                <include content="Background_Main_Zoomer">
                    <param name="condition">[!$EXP[Exp_InfoDialogs] + $EXP[Hub_Spotlight_Visible_Expression]]</param>
                </include>
{flixart()}
            </control>
            <control type="image">
                <right>-320</right>
                <texture colordiffuse="$VAR[ColorBackground]" border="0,0,1912,0">special://skin/extras/backgrounds/overlay/combined_flixart.png</texture>
                {COVER}
                <visible>!{STILL}</visible>
            </control>
            <control type="image">
                <right>-320</right>
                <texture colordiffuse="$VAR[ColorBackground]" border="0,0,1912,0">special://skin/extras/backgrounds/overlay/combined_overlay.png</texture>
                <visible>$EXP[Exp_BackgroundArtwork_IsOverlay]</visible>
                {COVER}
                <visible>!{STILL}</visible>
            </control>
        </control>
        <!-- our only layer: where Arctic Fuse darkens (its overlay), the title's Plex UltraBlur colour instead -->
        <control type="group">
            {still.ENTER.replace("condition=\"", "condition=\"" + STILL + " + ")}
            <animation effect="fade" start="0" end="100" time="180" tween="sine" easing="out" condition="!String.IsEqual(Window.Property(instant),1) + !String.IsEqual(Window.Property(fromvideo),1) + !{STILL}">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="160" delay="60" tween="sine" easing="inout" condition="!String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
            <control type="image">
                <right>-320</right>
                <texture colordiffuse="$INFO[Window(Home).Property(plexux_d_c_tl)]" border="0,0,1912,0">special://skin/extras/backgrounds/overlay/combined_flixart.png</texture>
                <visible>!String.IsEmpty(Window(Home).Property(plexux_d_c_tl))</visible>
                <animation effect="fade" start="0" end="100" time="500" tween="sine" easing="out">Visible</animation>
            </control>
        </control>

            <!-- title: Arctic Fuse's (cropped) clearlogo at exactly its hub position, text if there is none -->
        <control type="image">
            <left>80</left><top>80</top><width>640</width><height>135</height>
            <aspectratio align="left" aligny="center">keep</aspectratio><fadetime>0</fadetime>
            <texture background="false">$INFO[Window(Home).Property(plexux_d_logo)]</texture>
            <visible>!String.IsEmpty(Window(Home).Property(plexux_d_logo))</visible>
            <animation effect="slide" start="0,0" end="0,30" time="300" delay="40" tween="cubic" easing="out" condition="{PAGE_EP}">Conditional</animation>
{SCROLL}
            <animation effect="fade" start="0" end="100" time="700" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <animation effect="slide" start="0,0" end="0,-30" time="220" tween="cubic" easing="inout" condition="{PAGE_EP} + String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
            <!-- the logo only morphs when it came from the hub's own logo (Recommended); opened from a library
                 page it fades in and out together with everything else -->
            <animation effect="fade" start="0" end="100" time="200" delay="60" tween="sine" easing="out" condition="!String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1) + !String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <!-- hubs with the Plex tabs show their logo 40 px lower: glide up from there, and back on close - same timing
                 as the episode-page slide, so both add up to one straight movement (no overshoot) -->
            <animation effect="slide" start="0,40" end="0,0" time="300" delay="40" tween="cubic" easing="out" condition="String.IsEqual(Window.Property(morph),1) + String.IsEqual(Window.Property(morphshift),1) + !String.IsEqual(Window.Property(instant),1) + !String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <animation effect="slide" start="0,0" end="0,40" time="220" tween="cubic" easing="inout" condition="String.IsEqual(Window.Property(morph),1) + String.IsEqual(Window.Property(morphshift),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
            <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="in" condition="!String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
        </control>
        <control type="label">
            <left>80</left><top>80</top><width>1700</width><height>135</height><aligny>center</aligny>
            <font>font_title_main</font><textcolor>{FG}</textcolor><shadowcolor>66000000</shadowcolor>
            <label>$INFO[Container(90).ListItem.Property(title)]$INFO[Container(200).ListItem.Property(title)]</label>
            <visible>String.IsEmpty(Window(Home).Property(plexux_d_logo)) + !String.IsEqual(Window.Property(textmorph),1)</visible>
            <animation effect="slide" start="0,0" end="0,30" time="300" delay="40" tween="cubic" easing="out" condition="{PAGE_EP}">Conditional</animation>
{SCROLL}
            <animation effect="fade" start="0" end="100" time="700" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <animation effect="slide" start="0,0" end="0,-30" time="220" tween="cubic" easing="inout" condition="{PAGE_EP} + String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
            <!-- the logo only morphs when it came from the hub's own logo (Recommended); opened from a library
                 page it fades in and out together with everything else -->
            <animation effect="fade" start="0" end="100" time="200" delay="60" tween="sine" easing="out" condition="!String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1) + !String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <!-- hubs with the Plex tabs show their logo 40 px lower: glide up from there, and back on close - same timing
                 as the episode-page slide, so both add up to one straight movement (no overshoot) -->
            <animation effect="slide" start="0,40" end="0,0" time="300" delay="40" tween="cubic" easing="out" condition="String.IsEqual(Window.Property(morph),1) + String.IsEqual(Window.Property(morphshift),1) + !String.IsEqual(Window.Property(instant),1) + !String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <animation effect="slide" start="0,0" end="0,40" time="220" tween="cubic" easing="inout" condition="String.IsEqual(Window.Property(morph),1) + String.IsEqual(Window.Property(morphshift),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
            <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="in" condition="!String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
        </control>
        <!-- no clearlogo: the hub shows the title as text - same font, box and wrapping, so it morphs too -->
        <control type="label">
            <left>80</left><top>80</top><width>640</width><height>140</height><aligny>center</aligny><wrapmultiline>true</wrapmultiline>
            <font>font_title_midi</font><textcolor>main_fg_100</textcolor>
            <label>$INFO[Container(90).ListItem.Property(title)]$INFO[Container(200).ListItem.Property(title)]</label>
            <visible>String.IsEmpty(Window(Home).Property(plexux_d_logo)) + String.IsEqual(Window.Property(textmorph),1)</visible>
            <animation effect="slide" start="0,0" end="0,30" time="300" delay="40" tween="cubic" easing="out" condition="{PAGE_EP}">Conditional</animation>
{SCROLL}
            <animation effect="fade" start="0" end="100" time="700" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <animation effect="slide" start="0,0" end="0,-30" time="220" tween="cubic" easing="inout" condition="{PAGE_EP} + String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
            <!-- the logo only morphs when it came from the hub's own logo (Recommended); opened from a library
                 page it fades in and out together with everything else -->
            <animation effect="fade" start="0" end="100" time="200" delay="60" tween="sine" easing="out" condition="!String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1) + !String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <!-- hubs with the Plex tabs show their logo 40 px lower: glide up from there, and back on close - same timing
                 as the episode-page slide, so both add up to one straight movement (no overshoot) -->
            <animation effect="slide" start="0,40" end="0,0" time="300" delay="40" tween="cubic" easing="out" condition="String.IsEqual(Window.Property(morph),1) + String.IsEqual(Window.Property(morphshift),1) + !String.IsEqual(Window.Property(instant),1) + !String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <animation effect="slide" start="0,0" end="0,40" time="220" tween="cubic" easing="inout" condition="String.IsEqual(Window.Property(morph),1) + String.IsEqual(Window.Property(morphshift),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
            <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="in" condition="!String.IsEqual(Window.Property(morph),1) + !String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
        </control>

        <!-- hidden data list for movie/show pages -->
        <control type="list" id="90">
            <left>-2000</left><width>10</width><height>10</height>
            <itemlayout width="10" height="10"/><focusedlayout width="10" height="10"/>
        </control>

        <!-- shade behind the season tabs, below the clock -->
        <control type="group">
            <visible>String.IsEqual(Window.Property(ready),1)</visible>
            <animation effect="fade" start="0" end="100" time="200" tween="sine" easing="inout" condition="!String.IsEqual(Window.Property(instant),1)">Visible</animation>
            <animation effect="fade" start="100" end="0" time="140" tween="sine" easing="in" condition="!String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
            <control type="image">
                <left>0</left><top>0</top><width>1920</width><height>190</height>
                <texture flipy="true" colordiffuse="99FFFFFF">plexux_shade_v.png</texture>
                <visible>{PAGE_EP}</visible>
            </control>
        </control>

        <!-- clock -->
        <control type="label">
            <right>70</right><top>40</top><width>200</width><height>40</height><align>right</align>
            <font>font_main</font><textcolor>{FG70}</textcolor><label>$INFO[System.Time]</label>
            <animation effect="fade" start="0" end="100" time="300" condition="!String.IsEqual(Window.Property(instant),1)">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="200" condition="!String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
        </control>

        <!-- everything below slides up when the cast row is focused -->
        <control type="group">
            <visible>String.IsEqual(Window.Property(ready),1)</visible>
            <animation effect="fade" start="0" end="100" time="180" tween="sine" easing="out" condition="!String.IsEqual(Window.Property(instant),1) + !String.IsEqual(Window.Property(fromvideo),1) + !{STILL}">WindowOpen</animation>
            <animation effect="fade" start="0" end="100" time="700" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fromvideo),1)">WindowOpen</animation>
            <animation effect="fade" start="0" end="100" time="200" tween="sine" easing="inout" condition="!String.IsEqual(Window.Property(instant),1)">Visible</animation>
            <animation effect="fade" start="100" end="0" time="140" tween="sine" easing="in" condition="!String.IsEqual(Window.Property(instant),1)">WindowClose</animation>
{SCROLL}

            <!-- ============ season tabs (episodes page) ============ -->
            <control type="list" id="100">
                <left>70</left><top>12</top><width>1500</width><height>64</height>
                <orientation>horizontal</orientation><scrolltime>200</scrolltime>
                <onup>noop</onup><ondown>200</ondown>
                <visible>{PAGE_EP}</visible>
                <itemlayout width="190" height="64">
                    <control type="label">
                        <width>180</width><height>56</height><align>center</align><font>font_main</font>
                        <textcolor>{FG70}</textcolor><label>$INFO[ListItem.Label]</label>
                    </control>
                    <control type="image">
                        <left>40</left><top>54</top><width>100</width><height>6</height>
                        <texture border="3" colordiffuse="{ACCENT}">plexux_bar.png</texture>
                        <visible>ListItem.Property(active)</visible>
                    </control>
                </itemlayout>
                <focusedlayout width="190" height="64">
                    <control type="image">
                        <left>0</left><top>4</top><width>180</width><height>50</height>
                        <texture border="24" colordiffuse="{FG}">plexux_pill.png</texture>
                        <visible>Control.HasFocus(100)</visible>
                    </control>
                    <control type="label">
                        <width>180</width><height>56</height><align>center</align><font>font_main_bold</font>
                        <textcolor>{FG}</textcolor><label>$INFO[ListItem.Label]</label>
                        <visible>!Control.HasFocus(100)</visible>
                    </control>
                    <control type="label">
                        <width>180</width><height>56</height><align>center</align><font>font_main_bold</font>
                        <textcolor>FF000000</textcolor><label>$INFO[ListItem.Label]</label>
                        <visible>Control.HasFocus(100)</visible>
                    </control>
                    <control type="image">
                        <left>40</left><top>54</top><width>100</width><height>6</height>
                        <texture border="3" colordiffuse="{ACCENT}">plexux_bar.png</texture>
                        <visible>ListItem.Property(active) + !Control.HasFocus(100)</visible>
                    </control>
                </focusedlayout>
            </control>

            <!-- ============ hero ============ -->
            <control type="group">
                <left>80</left><top>256</top>
                {hero(200, PAGE_EP, 311)}
                <control type="group">
                    <top>-30</top>
                    {hero(90, '!' + PAGE_EP, 310)}
                </control>
            </control>

            <!-- ============ episodes row ============ -->
            <control type="group">
                <left>70</left><top>640</top>
                <visible>{PAGE_EP}</visible>
                <control type="list" id="200">
                    <left>0</left><top>0</top><width>1790</width><height>220</height>
                    <orientation>horizontal</orientation><scrolltime tween="cubic" easing="out">250</scrolltime>
                    <preloaditems>2</preloaditems>
                    <onup>311</onup><ondown>300</ondown>
                    <itemlayout width="372" height="220">
                        <control type="image">
                            <left>10</left><top>10</top><width>344</width><height>194</height>
                            <aspectratio>scale</aspectratio><texture background="true">$INFO[ListItem.Art(thumb)]</texture>
                        </control>
                        <control type="image">
                            <left>10</left><top>10</top><width>344</width><height>194</height>
                            <texture colordiffuse="33000000">plexux_white.png</texture>
                        </control>
                        <control type="image">
                            <left>250</left><top>20</top><width>92</width><height>38</height>
                            <texture border="10" colordiffuse="80000000">plexux_round.png</texture>
                        </control>
                        <control type="label">
                            <left>250</left><top>20</top><width>92</width><height>38</height><align>center</align><aligny>center</aligny>
                            <font>font_tiny_bold</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Property(badge)]</label>
                            <visible>!ListItem.Property(watched)</visible>
                        </control>
                        <control type="label">
                            <left>282</left><top>20</top><width>56</width><height>38</height><align>center</align><aligny>center</aligny>
                            <font>font_tiny_bold</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Property(badge)]</label>
                            <visible>ListItem.Property(watched)</visible>
                        </control>
                        <control type="label">
                            <left>262</left><top>20</top><width>30</width><height>38</height><aligny>center</aligny><font>font_itsy_iconic</font>
                            <textcolor>{FG}</textcolor><label></label>
                            <visible>ListItem.Property(watched)</visible>
                        </control>
                        {progress_bar(10, 10, 344, 194)}
                    </itemlayout>
                    <focusedlayout width="372" height="220">
                        <control type="image">
                            <left>10</left><top>10</top><width>344</width><height>194</height>
                            <aspectratio>scale</aspectratio><texture background="true">$INFO[ListItem.Art(thumb)]</texture>
                        </control>
                        <control type="image">
                            <left>4</left><top>4</top><width>356</width><height>206</height>
                            <texture border="10" colordiffuse="{FG}">plexux_round_border.png</texture>
                            <visible>Control.HasFocus(200)</visible>
                        </control>
                        <control type="image">
                            <left>250</left><top>20</top><width>92</width><height>38</height>
                            <texture border="10" colordiffuse="80000000">plexux_round.png</texture>
                        </control>
                        <control type="label">
                            <left>250</left><top>20</top><width>92</width><height>38</height><align>center</align><aligny>center</aligny>
                            <font>font_tiny_bold</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Property(badge)]</label>
                            <visible>!ListItem.Property(watched)</visible>
                        </control>
                        <control type="label">
                            <left>282</left><top>20</top><width>56</width><height>38</height><align>center</align><aligny>center</aligny>
                            <font>font_tiny_bold</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Property(badge)]</label>
                            <visible>ListItem.Property(watched)</visible>
                        </control>
                        <control type="label">
                            <left>262</left><top>20</top><width>30</width><height>38</height><aligny>center</aligny><font>font_itsy_iconic</font>
                            <textcolor>{FG}</textcolor><label></label>
                            <visible>ListItem.Property(watched)</visible>
                        </control>
                        {progress_bar(10, 10, 344, 194)}
                    </focusedlayout>
                </control>
            </control>

            <!-- ============ action buttons: circles, focused one white; its label below ============ -->
            <control type="group">
                <left>70</left><top>560</top>
                <animation effect="slide" end="0,330" time="0" condition="{PAGE_EP}">Conditional</animation>
                <animation effect="slide" end="0,-80" time="0" condition="{PAGE_SHOW}">Conditional</animation>
                <animation effect="slide" end="0,-40" time="0" condition="{PAGE_MOVIE}">Conditional</animation>
                <control type="list" id="300">
                    <left>0</left><top>0</top><width>1200</width><height>84</height>
                    <orientation>horizontal</orientation><scrolltime>0</scrolltime>
                    <onup condition="{PAGE_EP}">200</onup>
                    <onup condition="!{PAGE_EP}">310</onup>
                    <ondown condition="{PAGE_SHOW}">250</ondown>
                    <ondown condition="!{PAGE_SHOW} + !{HAS_SET}">400</ondown>
                    <ondown condition="{HAS_SET}">450</ondown>
                    <itemlayout width="90" height="84">
                        <control type="image">
                            <left>6</left><top>6</top><width>72</width><height>72</height>
                            <texture colordiffuse="33FFFFFF">plexux_circle.png</texture>
                        </control>
                        <control type="label">
                            <left>6</left><top>6</top><width>72</width><height>72</height><align>center</align><aligny>center</aligny>
                            <font>{GLYPH}</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Property(glyph)]</label>
                        </control>
                    </itemlayout>
                    <focusedlayout width="90" height="84">
                        <control type="image">
                            <left>6</left><top>6</top><width>72</width><height>72</height>
                            <texture colordiffuse="33FFFFFF">plexux_circle.png</texture>
                            <visible>!Control.HasFocus(300)</visible>
                        </control>
                        <control type="image">
                            <left>0</left><top>0</top><width>84</width><height>84</height>
                            <texture colordiffuse="{FG}">plexux_circle.png</texture>
                            <visible>Control.HasFocus(300)</visible>
                        </control>
                        <control type="label">
                            <left>6</left><top>6</top><width>72</width><height>72</height><align>center</align><aligny>center</aligny>
                            <font>{GLYPH}</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Property(glyph)]</label>
                            <visible>!Control.HasFocus(300)</visible>
                        </control>
                        <control type="label">
                            <left>6</left><top>6</top><width>72</width><height>72</height><align>center</align><aligny>center</aligny>
                            <font>{GLYPH}</font><textcolor>FF000000</textcolor><label>$INFO[ListItem.Property(glyph)]</label>
                            <visible>Control.HasFocus(300)</visible>
                        </control>
                    </focusedlayout>
                </control>
                <!-- friends' activity (Plex community API), right of the buttons: overlapping avatars, text right after -->
                <control type="group">
                    <left>500</left><top>13</top>
                    <visible>!String.IsEmpty(Window.Property(act_text))</visible>
                    <animation effect="slide" start="0,0" end="-270,0" time="0" condition="String.IsEqual(Window.Property(nbtn),2)">Conditional</animation>
                    <animation effect="slide" start="0,0" end="-180,0" time="0" condition="String.IsEqual(Window.Property(nbtn),3)">Conditional</animation>
                    <animation effect="slide" start="0,0" end="-90,0" time="0" condition="String.IsEqual(Window.Property(nbtn),4)">Conditional</animation>
                    <animation effect="slide" start="0,0" end="90,0" time="0" condition="String.IsEqual(Window.Property(nbtn),6)">Conditional</animation>
                    <animation effect="slide" start="0,0" end="180,0" time="0" condition="String.IsEqual(Window.Property(nbtn),7)">Conditional</animation>
                    <animation effect="slide" start="0,0" end="270,0" time="0" condition="String.IsEqual(Window.Property(nbtn),8)">Conditional</animation>
                    <animation effect="fade" start="0" end="100" time="400" tween="sine" easing="out">Visible</animation>
                    <control type="image"><left>72</left><width>58</width><height>58</height><aspectratio scalediffuse="false">scale</aspectratio>
                        <texture background="true" diffuse="plexux_circle_mask.png">$INFO[Window.Property(act_a3)]</texture>
                        <visible>!String.IsEmpty(Window.Property(act_a3))</visible></control>
                    <control type="image"><left>36</left><width>58</width><height>58</height><aspectratio scalediffuse="false">scale</aspectratio>
                        <texture background="true" diffuse="plexux_circle_mask.png">$INFO[Window.Property(act_a2)]</texture>
                        <visible>!String.IsEmpty(Window.Property(act_a2))</visible></control>
                    <control type="image"><left>0</left><width>58</width><height>58</height><aspectratio scalediffuse="false">scale</aspectratio>
                        <texture background="true" diffuse="plexux_circle_mask.png">$INFO[Window.Property(act_a1)]</texture></control>
                    <control type="label"><left>72</left><width>560</width><height>58</height><aligny>center</aligny>
                        <font>font_mini</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(act_text)]</label>
                        <visible>String.IsEmpty(Window.Property(act_a2))</visible></control>
                    <control type="label"><left>108</left><width>560</width><height>58</height><aligny>center</aligny>
                        <font>font_mini</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(act_text)]</label>
                        <visible>!String.IsEmpty(Window.Property(act_a2)) + String.IsEmpty(Window.Property(act_a3))</visible></control>
                    <control type="label"><left>144</left><width>560</width><height>58</height><aligny>center</aligny>
                        <font>font_mini</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(act_text)]</label>
                        <visible>!String.IsEmpty(Window.Property(act_a3))</visible></control>
                </control>
                <control type="label">
                    <left>6</left><top>92</top><width>1000</width><height>36</height>
                    <font>font_mini_bold</font><textcolor>{FG}</textcolor>
                    <label>$INFO[Container(300).ListItem.Label]$INFO[Container(300).ListItem.Label2,   [COLOR B3FFFFFF],[/COLOR]]</label>
                    <visible>Control.HasFocus(300)</visible>
                </control>
            </control>

            <!-- technical badges -->
            <control type="group">
                <top>590</top>
                <animation effect="slide" end="0,330" time="0" condition="{PAGE_EP}">Conditional</animation>
                <animation effect="slide" end="0,-80" time="0" condition="{PAGE_SHOW}">Conditional</animation>
                <animation effect="slide" end="0,-40" time="0" condition="{PAGE_MOVIE}">Conditional</animation>
                {badges(200, PAGE_EP)}
                {badges(90, '!' + PAGE_EP)}
            </control>

            <!-- ============ seasons row (show page) ============ -->
            <control type="group">
                <left>70</left><top>620</top>
                <visible>{PAGE_SHOW}</visible>
                {row_label('$INFO[Window.Property(l_seasons)]')}
                <control type="list" id="250">
                    <left>0</left><top>56</top><width>1790</width><height>380</height>
                    <orientation>horizontal</orientation><scrolltime tween="cubic" easing="out">250</scrolltime>
                    <onup>300</onup><ondown>400</ondown>
                    <itemlayout width="236" height="380">
                        <control type="image">
                            <left>10</left><top>10</top><width>204</width><height>306</height>
                            <aspectratio>scale</aspectratio><texture background="true">$INFO[ListItem.Art(poster)]</texture>
                        </control>
                        {progress_bar(10, 10, 204, 306)}
                        <control type="label">
                            <left>0</left><top>324</top><width>224</width><height>36</height><align>center</align>
                            <font>font_mini</font><textcolor>{FG70}</textcolor><label>$INFO[ListItem.Label]</label>
                        </control>
                        <control type="image">
                            <left>162</left><top>20</top><width>44</width><height>34</height>
                            <texture border="10" colordiffuse="B3000000">plexux_round.png</texture>
                            <visible>!String.IsEmpty(ListItem.Property(badge)) | ListItem.Property(watched)</visible>
                        </control>
                        <control type="label">
                            <left>162</left><top>20</top><width>44</width><height>34</height><align>center</align><aligny>center</aligny>
                            <font>font_tiny_bold</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Property(badge)]</label>
                            <visible>!ListItem.Property(watched)</visible>
                        </control>
                        <control type="label">
                            <left>162</left><top>20</top><width>44</width><height>34</height><align>center</align><aligny>center</aligny>
                            <font>font_hint_iconic</font><textcolor>{FG}</textcolor><label></label>
                            <visible>ListItem.Property(watched)</visible>
                        </control>
                    </itemlayout>
                    <focusedlayout width="236" height="380">
                        <control type="image">
                            <left>10</left><top>10</top><width>204</width><height>306</height>
                            <aspectratio>scale</aspectratio><texture background="true">$INFO[ListItem.Art(poster)]</texture>
                        </control>
                        {progress_bar(10, 10, 204, 306)}
                        <control type="image">
                            <left>4</left><top>4</top><width>216</width><height>318</height>
                            <texture border="10" colordiffuse="{FG}">plexux_round_border.png</texture>
                            <visible>Control.HasFocus(250)</visible>
                        </control>
                        <control type="label">
                            <left>0</left><top>324</top><width>224</width><height>36</height><align>center</align>
                            <font>font_mini_bold</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Label]</label>
                        </control>
                        <control type="image">
                            <left>162</left><top>20</top><width>44</width><height>34</height>
                            <texture border="10" colordiffuse="B3000000">plexux_round.png</texture>
                            <visible>!String.IsEmpty(ListItem.Property(badge)) | ListItem.Property(watched)</visible>
                        </control>
                        <control type="label">
                            <left>162</left><top>20</top><width>44</width><height>34</height><align>center</align><aligny>center</aligny>
                            <font>font_tiny_bold</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Property(badge)]</label>
                            <visible>!ListItem.Property(watched)</visible>
                        </control>
                        <control type="label">
                            <left>162</left><top>20</top><width>44</width><height>34</height><align>center</align><aligny>center</aligny>
                            <font>font_hint_iconic</font><textcolor>{FG}</textcolor><label></label>
                            <visible>ListItem.Property(watched)</visible>
                        </control>
                    </focusedlayout>
                </control>
            </control>

            <!-- ============ cast row ============ -->
            <control type="group">
                <left>70</left>
                <top>720</top>
                <animation effect="slide" end="0,450" time="0" condition="{PAGE_EP}">Conditional</animation>
                <animation effect="slide" end="0,370" time="0" condition="{PAGE_SHOW}">Conditional</animation>
                <animation effect="slide" end="0,-40" time="0" condition="{PAGE_MOVIE}">Conditional</animation>
                <animation effect="slide" end="0,{SET_H}" time="0" condition="{HAS_SET}">Conditional</animation>
                <visible>Integer.IsGreater(Container(400).NumItems,0)</visible>
                {row_label('$INFO[Window.Property(l_cast)]')}
                <control type="list" id="400">
                    <left>0</left><top>56</top><width>1790</width><height>300</height>
                    <ondown condition="{PAGE_MOVIE} + Integer.IsGreater(Container(460).NumItems,0)">460</ondown>
                    <orientation>horizontal</orientation><scrolltime tween="cubic" easing="out">250</scrolltime>
                    <onup condition="{PAGE_SHOW}">250</onup>
                    <onup condition="!{PAGE_SHOW} + !{HAS_SET}">300</onup>
                    <onup condition="{HAS_SET}">450</onup>
                    <itemlayout width="236" height="300">
                        <control type="image">
                            <left>18</left><top>10</top><width>200</width><height>200</height>
                            <texture colordiffuse="33FFFFFF">plexux_circle.png</texture>
                        </control>
                        <control type="image">
                            <left>18</left><top>10</top><width>200</width><height>200</height>
                            <aspectratio scalediffuse="false" aligny="top">scale</aspectratio>
                            <texture background="true" diffuse="plexux_circle_mask.png">$INFO[ListItem.Art(thumb)]</texture>
                        </control>
                        <control type="label">
                            <left>0</left><top>218</top><width>236</width><height>34</height><align>center</align>
                            <font>font_mini</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Label]</label>
                        </control>
                        <control type="label">
                            <left>0</left><top>250</top><width>236</width><height>30</height><align>center</align>
                            <font>font_tiny</font><textcolor>{FG50}</textcolor><label>$INFO[ListItem.Label2]</label>
                        </control>
                    </itemlayout>
                    <focusedlayout width="236" height="300">
                        <control type="image">
                            <left>18</left><top>10</top><width>200</width><height>200</height>
                            <texture colordiffuse="33FFFFFF">plexux_circle.png</texture>
                        </control>
                        <control type="image">
                            <left>18</left><top>10</top><width>200</width><height>200</height>
                            <aspectratio scalediffuse="false" aligny="top">scale</aspectratio>
                            <texture background="true" diffuse="plexux_circle_mask.png">$INFO[ListItem.Art(thumb)]</texture>
                        </control>
                        <control type="image">
                            <left>12</left><top>4</top><width>212</width><height>212</height>
                            <texture colordiffuse="{FG}">plexux_circle_border.png</texture>
                            <visible>Control.HasFocus(400)</visible>
                        </control>
                        <control type="label">
                            <left>0</left><top>218</top><width>236</width><height>34</height><align>center</align>
                            <font>font_mini_bold</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Label]</label>
                        </control>
                        <control type="label">
                            <left>0</left><top>250</top><width>236</width><height>30</height><align>center</align>
                            <font>font_tiny</font><textcolor>{FG70}</textcolor><label>$INFO[ListItem.Label2]</label>
                        </control>
                    </focusedlayout>
                </control>
            </control>

            <!-- ============ the film's collection: fits below the buttons, so going down moves only the focus ============ -->
            {poster_row(450, 680, 'l_collection', HAS_SET, 180, '<onup>300</onup><ondown condition="Integer.IsGreater(Container(400).NumItems,0)">400</ondown><ondown condition="!Integer.IsGreater(Container(400).NumItems,0)">460</ondown>', tiles=True)}

            <!-- ============ similar films ============ -->
            <control type="group">
                <animation effect="slide" end="0,{SET_H}" time="0" condition="{HAS_SET}">Conditional</animation>
                {poster_row(460, 680 + CAST_H, 'l_similar', 'true', 230, '<onup condition="Integer.IsGreater(Container(400).NumItems,0)">400</onup><onup condition="!Integer.IsGreater(Container(400).NumItems,0)">300</onup>')}
            </control>
        </control>

        </control>

        <!-- ============ waiting screen while the player starts (Play pressed) and closing screen after Stop ============
             the fanart grows to full screen, logo + episode centred, quiet spinner; when the video runs
             the whole screen dissolves into it (property reveal). After Stop the same screen fades in over the
             video (ending), covers the player's stop and the display switch back to the GUI mode; the finished
             page waits underneath (covered) and the screen dissolves into it as soon as the mode is back, so the
             TV's own black is followed by the page, not by the closing screen a second time. When Kodi changes
             the TV's refresh rate for the video, only the black stays (dark) behind the TV's own black, so the
             video fades in after it instead of the waiting screen coming back (details._close_when_playing,
             finish_ending). Fanart and logo (960, 961) are set from Python as local copies from Kodi's cache
             (ops.local_art): remote images vanished for ~0.6 s when the video started. -->
        <control type="group">
            <visible>String.IsEqual(Window.Property(starting),1) | String.IsEqual(Window.Property(ending),1)</visible>
            <animation effect="fade" start="0" end="100" time="450" tween="sine" easing="inout">Visible</animation>
            <animation effect="fade" start="100" end="0" time="500" tween="sine" easing="inout">Hidden</animation>
            <animation effect="fade" start="0" end="100" time="350" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(ending),1) + !String.IsEqual(Window.Property(covered),1)">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="600" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(reveal),1)">WindowClose</animation>
            <control type="image">
                <width>1920</width><height>1080</height><texture colordiffuse="FF000000">plexux_white.png</texture>
            </control>
            <control type="group">
                <visible>!String.IsEqual(Window.Property(dark),1)</visible>
                <animation effect="fade" start="0" end="100" time="450" tween="sine" easing="inout">Visible</animation>
                <animation effect="fade" start="100" end="0" time="200">Hidden</animation>
                <control type="image" id="960">
                    <width>1920</width><height>1080</height><aspectratio>scale</aspectratio>
                    <texture background="false"></texture>
                    <animation effect="zoom" start="100" end="103" center="auto" time="8000" tween="sine" easing="out" condition="String.IsEqual(Window.Property(starting),1)">Conditional</animation>
                </control>
                <control type="image">
                    <width>1920</width><height>1080</height><texture colordiffuse="C8000000">plexux_white.png</texture>
                </control>
                <control type="image">
                    <top>540</top><width>1920</width><height>540</height><texture colordiffuse="E6000000">plexux_shade_v.png</texture>
                </control>
                <control type="image" id="961">
                    <left>560</left><top>300</top><width>800</width><height>260</height>
                    <aspectratio align="center" aligny="center">keep</aspectratio>
                    <texture background="false"></texture>
                    <visible>!String.IsEmpty(Window(Home).Property(plexux_d_logo))</visible>
                </control>
                <control type="label">
                    <left>160</left><top>380</top><width>1600</width><height>100</height><align>center</align>
                    <font>font_title_main</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(w_title)]</label>
                    <visible>String.IsEmpty(Window(Home).Property(plexux_d_logo))</visible>
                </control>
                <control type="label">
                    <left>160</left><top>590</top><width>1600</width><height>50</height><align>center</align>
                    <font>font_main_bold</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(w_sub)]</label>
                </control>
                <control type="image">
                    <left>936</left><top>700</top><width>48</width><height>48</height>
                    <texture colordiffuse="CCFFFFFF">plexux_spinner.png</texture>
                    <animation effect="rotate" start="0" end="-360" center="auto" time="1100" loop="true" condition="true">Conditional</animation>
                </control>
            </control>
        </control>
    </controls>
</window>
'''


MENU_X, MENU_TOP = 780, 240          # the options, beside the poster
MENU_W, MENU_ROW = 760, 68


def menu_page(default, body):
    '''The frame both menus share: the title's own blurred artwork, its poster on the left, logo or name on the right.'''
    M = 'Window(Home).Property(plexux_m_%s)'
    blur, logo = M % 'blur', M % 'logo'

    def colour(name, texture):
        return f'''
            <control type="image">
                <texture colordiffuse="$INFO[{M % name}]">{texture}</texture>
                <visible>String.IsEmpty({blur}) + !String.IsEmpty({M % name})</visible>
            </control>'''
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- generated by build_xml.py - do not edit by hand -->
<window>
    <defaultcontrol always="true">{default}</defaultcontrol>
    <controls>
        <control type="group">
            <animation effect="fade" start="0" end="100" time="160" tween="sine" easing="out">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="160" tween="sine" easing="inout">WindowClose</animation>
            <control type="image"><texture colordiffuse="FF14141C">plexux_white.png</texture></control>{colour('c_tl', 'plexux_white.png')}{colour('c_tr', 'plexux_ramp_h.png')}{colour('c_bl', 'plexux_ramp_v.png')}
            <control type="image">
                <aspectratio>scale</aspectratio>
                <texture>$INFO[{blur}]</texture>
                <visible>!String.IsEmpty({blur})</visible>
            </control>
            <control type="image"><texture colordiffuse="8C000000">plexux_white.png</texture></control>
        </control>
        <control type="group">
            <animation effect="fade" start="0" end="100" time="160" tween="sine" easing="out">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="in">WindowClose</animation>
            <control type="group">
                <left>300</left><top>{MENU_TOP}</top><width>400</width><height>600</height>
                <animation effect="slide" start="-40,0" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>
                <control type="image">
                    <aspectratio scalediffuse="false">scale</aspectratio>
                    <texture background="true" diffuse="plexux_mask_poster.png">$INFO[{M % 'poster'}]</texture>
                </control>
            </control>
            <control type="group">
                <left>{MENU_X}</left><top>{MENU_TOP}</top>
                <animation effect="slide" start="40,0" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>
                <control type="image">
                    <left>0</left><top>0</top><width>560</width><height>118</height>
                    <aspectratio align="left" aligny="bottom">keep</aspectratio>
                    <texture>$INFO[{logo}]</texture>
                    <visible>!String.IsEmpty({logo})</visible>
                </control>
                <control type="label">
                    <left>0</left><top>34</top><width>860</width><height>84</height><aligny>bottom</aligny>
                    <font>font_huge</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(title)]</label>
                    <visible>String.IsEmpty({logo})</visible>
                </control>
                <control type="label">
                    <left>2</left><top>134</top><width>860</width><height>40</height>
                    <font>font_main</font><textcolor>{FG70}</textcolor><label>$INFO[Window.Property(subtitle)]</label>
                </control>
{body}
            </control>
        </control>
    </controls>
</window>
'''


def option(focused):
    fg, glyph = ('FF14141C', 'FF14141C') if focused else (FG, FG70)
    pill = f'''
                        <control type="image">
                            <left>0</left><top>2</top><width>{MENU_W}</width><height>{MENU_ROW - 4}</height>
                            <texture border="12" colordiffuse="FFF2F2F2">plexux_round.png</texture>
                        </control>''' if focused else ''
    return f'''{pill}
                        <control type="label">
                            <left>22</left><top>0</top><width>44</width><height>{MENU_ROW}</height><align>center</align><aligny>center</aligny>
                            <font>{GLYPH}</font><textcolor>{glyph}</textcolor><label>$INFO[ListItem.Property(glyph)]</label>
                        </control>
                        <control type="label">
                            <left>88</left><top>0</top><width>{MENU_W - 110}</width><height>{MENU_ROW}</height><aligny>center</aligny>
                            <font>{'font_main_bold' if focused else 'font_main'}</font><textcolor>{fg}</textcolor><label>$INFO[ListItem.Label]</label>
                        </control>'''


MENU_XML = menu_page(100, f'''
                <control type="list" id="100">
                    <left>-22</left><top>200</top><width>{MENU_W}</width><height>{9 * MENU_ROW}</height>
                    <orientation>vertical</orientation><scrolltime tween="cubic" easing="out">160</scrolltime>
                    <itemlayout width="{MENU_W}" height="{MENU_ROW}">{option(False)}
                    </itemlayout>
                    <focusedlayout width="{MENU_W}" height="{MENU_ROW}">{option(True)}
                    </focusedlayout>
                </control>''')


VERSION_W, VERSION_ROW = 1060, 196     # three of them fit


def version(focused):
    '''One file of a title: picture and size large, then what is in it, the file's name last.'''
    fg, dim, faint = ('FF14141C', 'CC14141C', '9914141C') if focused else (FG, 'CCFFFFFF', '80FFFFFF')
    plate = f'''
                        <control type="image">
                            <left>0</left><top>4</top><width>{VERSION_W}</width><height>{VERSION_ROW - 12}</height>
                            <texture border="12" colordiffuse="{'FFF2F2F2' if focused else '1FFFFFFF'}">plexux_round.png</texture>
                        </control>'''

    def text(name, top, colour, font='font_tiny', left=28, width=VERSION_W - 56, align='left'):
        return f'''
                        <control type="label">
                            <left>{left}</left><top>{top}</top><width>{width}</width><height>32</height><aligny>center</aligny><align>{align}</align>
                            <font>{font}</font><textcolor>{colour}</textcolor><label>$INFO[{name}]</label>{'<scroll>true</scroll>' if focused and align == 'left' else ''}
                        </control>'''

    def icon(glyph, top):
        return f'''
                        <control type="label">
                            <left>28</left><top>{top}</top><width>32</width><height>32</height><aligny>center</aligny><align>center</align>
                            <font>font_tiny_iconic</font><textcolor>{faint}</textcolor><label>{glyph}</label>
                        </control>'''
    return (plate + text('ListItem.Label', 14, fg, 'font_main_bold', width=600)
            + text('ListItem.Property(size)', 14, fg, 'font_main_bold', VERSION_W - 328, 300, 'right')
            + text('ListItem.Property(meta)', 50, dim)
            + icon('&#xf028;', 80) + text('ListItem.Property(audio)', 80, dim, left=76, width=VERSION_W - 104)
            + icon('&#xf20a;', 111) + text('ListItem.Property(subtitles)', 111, dim, left=76, width=VERSION_W - 104)
            + text('ListItem.Property(file)', 143, faint))


VERSIONS_XML = menu_page(100, f'''
                <control type="list" id="100">
                    <left>-28</left><top>200</top><width>{VERSION_W}</width><height>{3 * VERSION_ROW}</height>
                    <orientation>vertical</orientation><scrolltime tween="cubic" easing="out">200</scrolltime>
                    <onup>noop</onup><ondown>noop</ondown>
                    <itemlayout width="{VERSION_W}" height="{VERSION_ROW}">{version(False)}
                    </itemlayout>
                    <focusedlayout width="{VERSION_W}" height="{VERSION_ROW}">{version(True)}
                    </focusedlayout>
                </control>''')


def star(n):
    x = (n - 1) * 112
    full, half = f'Integer.IsGreaterOrEqual(Window.Property(rating),{2 * n})', f'String.IsEqual(Window.Property(rating),{2 * n - 1})'
    return ''.join(f'''
                <control type="image">
                    <left>{x}</left><top>250</top><width>84</width><height>84</height><texture colordiffuse="{colour}">{texture}</texture>{visible}
                </control>''' for colour, texture, visible in (
        ('40FFFFFF', 'plexux_star.png', ''), (ACCENT, 'plexux_star.png', f'<visible>{full}</visible>'),
        (ACCENT, 'plexux_star_half.png', f'<visible>{half}</visible>')))


RATE_XML = menu_page(201, f'''
                <control type="button" id="201">
                    <left>-24</left><top>222</top><width>582</width><height>140</height>
                    <texturefocus border="12" colordiffuse="26FFFFFF">plexux_round.png</texturefocus><texturenofocus/>
                    <onleft>201</onleft><onright>201</onright><ondown>210</ondown><onup>noop</onup>
                </control>{"".join(star(n) for n in range(1, 6))}
                <control type="label">
                    <left>590</left><top>250</top><width>240</width><height>84</height><aligny>center</aligny>
                    <font>font_main_bold</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(rating_text)]</label>
                </control>
                <control type="button" id="210">
                    <left>-24</left><top>400</top><width>582</width><height>64</height>
                    <font>font_main</font><align>center</align><aligny>center</aligny>
                    <textcolor>{FG}</textcolor><focusedcolor>FF14141C</focusedcolor>
                    <texturenofocus border="12" colordiffuse="26FFFFFF">plexux_round.png</texturenofocus>
                    <texturefocus border="12" colordiffuse="FFF2F2F2">plexux_round.png</texturefocus>
                    <label>$INFO[Window.Property(remove_label)]</label>
                    <onup>201</onup><ondown>noop</ondown>
                </control>''')


CLOSING = 'String.IsEqual(Window.Property(closing),1)'


def with_closing_phase(xml):
    """Mirror each WindowClose animation as a Conditional one on the 'closing' property."""
    import re

    def mirror(m):
        attrs = m.group(1)
        cond = re.search(r'condition="([^"]*)"', attrs)
        new_cond = CLOSING + (' + ' + cond.group(1) if cond else '')
        new_attrs = re.sub(r'condition="[^"]*"', '', attrs).strip()
        # the original only runs for a plain close (never after the closing phase already played it)
        orig_cond = '!' + CLOSING + (' + ' + cond.group(1) if cond else '')
        orig = '<animation ' + new_attrs + ' condition="' + orig_cond + '">WindowClose</animation>'
        return (orig + '\n            <animation ' + new_attrs + ' reversible="false" condition="' + new_cond +
                '">Conditional</animation>')
    return re.sub(r'<animation ([^>]*)>WindowClose</animation>', mirror, xml)


if __name__ == '__main__':
    folder = os.path.join(os.path.dirname(__file__), 'resources', 'skins', 'default', '1080i')
    os.makedirs(folder, exist_ok=True)
    for name, xml in (('script-plexux-details.xml', with_closing_phase(XML)), ('script-plexux-menu.xml', MENU_XML), ('script-plexux-versions.xml', VERSIONS_XML), ('script-plexux-rate.xml', RATE_XML)):
        with open(os.path.join(folder, name), 'w', encoding='utf-8') as f:
            f.write(xml)
        print('wrote', name)
    import build_library
    import build_search
    build_library.build()
    build_search.build()
