"""Generates resources/skins/default/1080i/script-plexux-search.xml (search in the own library).

Letters on the left, results on the right while typing: movies, shows, episodes, people. Background and posters are
Arctic Fuse's, like on the library pages. Run: python build_search.py   (build_xml.py runs it too)
"""
import os

import build_still as still

FG, FG70, FG50, DARK, ACCENT = 'FFFFFFFF', 'B3FFFFFF', '80FFFFFF', 'FF1A1A1A', 'FFE5A00D'
X0 = 80
KEY_W, KEY_H, KEY_GAP, KEY_COLS = 74, 64, 8, 6
PAD_W = KEY_COLS * (KEY_W + KEY_GAP) - KEY_GAP
KEYS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
KEY_ID = 1000                      # letter i = control 1000 + i
SPACE, DELETE, CLEAR, KEYBOARD = 1101, 1102, 1103, 1104
FIELD_TOP, KEYS_TOP = 110, 220
RESULTS_X = X0 + PAD_W + 70
RESULTS_W = 1920 - RESULTS_X
POSTER_W, POSTER_H, POSTER_CELL = 180, 270, 208
THUMB_W, THUMB_H, THUMB_CELL = 320, 180, 348
FACE, FACE_CELL = 170, 208
ROWS = ((501, 'h_movie', POSTER_H + 122), (502, 'h_tvshow', POSTER_H + 122), (503, 'h_episode', THUMB_H + 126),
        (504, 'h_person', FACE + 126))

# Results change with every letter. A copy of the ones on screen (lists 501 + GHOST ...) is shown in their place while
# the letters have the focus; new results are filled in behind it and the copy fades out. So a poster that stays does
# not blink, one that changes blends into the new one, and nothing has to wait for it.
GHOST = 200
BLEND = 90                         # ms: two or three frames, enough against flicker, too short to feel like waiting


def key(cid, label, left, top, width, up, down, left_id, right_id):
    def go(tag, target):
        return f'<{tag}>{target}</{tag}>'
    return f'''
                <control type="button" id="{cid}">
                    <left>{left}</left><top>{top}</top><width>{width}</width><height>{KEY_H}</height>
                    <font>font_main</font><align>center</align><aligny>center</aligny><textoffsetx>0</textoffsetx>
                    <textcolor>{FG}</textcolor><focusedcolor>{DARK}</focusedcolor>
                    <texturefocus border="12" colordiffuse="{ACCENT}">plexux_round.png</texturefocus>
                    <texturenofocus border="12" colordiffuse="1FFFFFFF">plexux_round.png</texturenofocus>
                    <label>{label}</label>
                    {go('onup', up)}{go('ondown', down)}{go('onleft', left_id)}{go('onright', right_id)}
                </control>'''


def keys():
    out, rows = [], (len(KEYS) + KEY_COLS - 1) // KEY_COLS
    for i, char in enumerate(KEYS):
        row, col = divmod(i, KEY_COLS)
        up = KEY_ID + i - KEY_COLS if row else 'noop'
        down = KEY_ID + i + KEY_COLS if row < rows - 1 else (SPACE if col < 2 else DELETE if col < 4 else CLEAR)
        left = KEY_ID + i - 1 if col else 'noop'
        right = KEY_ID + i + 1 if col < KEY_COLS - 1 else 'NotifyAll(plexux,search_results)'
        label = f'$NUMBER[{char}]' if char.isdigit() else char      # a bare number is the id of one of Kodi's texts
        out.append(key(KEY_ID + i, label, col * (KEY_W + KEY_GAP), row * (KEY_H + KEY_GAP), KEY_W, up, down, left, right))
    top, third = rows * (KEY_H + KEY_GAP), (PAD_W - 2 * KEY_GAP) // 3
    last = KEY_ID + (rows - 1) * KEY_COLS
    out.append(key(SPACE, '$INFO[Window.Property(l_space)]', 0, top, third, last, KEYBOARD, 'noop', DELETE))
    out.append(key(DELETE, '$INFO[Window.Property(l_delete)]', third + KEY_GAP, top, third, last + 2, KEYBOARD, SPACE, CLEAR))
    out.append(key(CLEAR, '$INFO[Window.Property(l_clear)]', 2 * (third + KEY_GAP), top, third, last + 4, KEYBOARD, DELETE,
                   'NotifyAll(plexux,search_results)'))
    out.append(key(KEYBOARD, '$INFO[Window.Property(l_keyboard)]', 0, top + KEY_H + KEY_GAP, PAD_W, SPACE, 'noop', 'noop',
                   'NotifyAll(plexux,search_results)'))
    return ''.join(out)


def poster(cid, focused):
    def layout(selected, focusedlayout):
        return f'''
                            <include content="Layout_Poster">
                                <param name="item_w">{POSTER_W}</param><param name="item_h">{POSTER_H}</param>
                                <param name="id">{cid}</param><param name="focusedlayout">{focusedlayout}</param>
                                <param name="selected">{selected}</param>
                            </include>'''
    if not focused:
        return layout('false', 'false')
    has = f'Control.HasFocus({cid})'
    return f'''
                        <control type="group"><visible>!{has}</visible>{layout('false', 'true')}</control>
                        <control type="group"><visible>{has}</visible>{layout('true', 'true')}</control>'''


def picture(cid, focused, width, height, art, diffuse, frame):
    border = f'''
                        <control type="image">
                            <left>-6</left><top>-6</top><width>{width + 12}</width><height>{height + 12}</height>
                            {frame}
                            <visible>Control.HasFocus({cid})</visible>
                        </control>''' if focused else ''
    return f'''{border}
                        <control type="image">
                            <width>{width}</width><height>{height}</height>
                            <texture colordiffuse="FF26262B" diffuse="{diffuse}">plexux_white.png</texture>
                        </control>
                        <control type="image">
                            <width>{width}</width><height>{height}</height><aspectratio scalediffuse="false">scale</aspectratio>
                            <texture background="true" diffuse="{diffuse}">$INFO[ListItem.Art({art})]</texture>
                        </control>'''


def row(cid, prop, height, ghost=False):
    """`ghost`: the same row once more with the previous results, see GHOST."""
    real, cid = cid, cid + GHOST if ghost else cid
    if real == 503:
        cell, w, h = THUMB_CELL, THUMB_W, THUMB_H
        body = lambda f: picture(cid, f, w, h, 'thumb', 'diffuse/landscape_w410_h231.png', '<include>Texture_Box_Highlight_V</include>')
    elif real == 504:
        cell, w, h = FACE_CELL, FACE, FACE
        body = lambda f: picture(cid, f, w, h, 'thumb', 'plexux_circle_mask.png',
                                 f'<texture colordiffuse="{ACCENT}">plexux_circle.png</texture>')
    else:
        cell, w, h = POSTER_CELL, POSTER_W, POSTER_H
        body = lambda f: poster(cid, f)

    def item(focused):
        tag = 'focusedlayout' if focused else 'itemlayout'
        align = '<align>center</align>' if real == 504 else ''
        scroll = f'<scroll>Control.HasFocus({cid})</scroll>' if focused else ''
        return f'''
                    <{tag} width="{cell}" height="{height - 48}">
                        <control type="group"><left>8</left><top>10</top><width>{w}</width><height>{h}</height>{body(focused)}
                        </control>
                        <control type="label">
                            <left>8</left><top>{h + 20}</top><width>{w}</width><height>30</height>{align}{scroll}
                            <font>font_tiny</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Label]</label>
                        </control>
                        <control type="label">
                            <left>8</left><top>{h + 48}</top><width>{w}</width><height>28</height>{align}
                            <font>font_tiny</font><textcolor>{FG50}</textcolor><label>$INFO[ListItem.Property(sub)]</label>
                        </control>
                    </{tag}>'''
    ids = [r[0] for r in ROWS]
    up, down = [i for i in ids if i < cid][::-1], [i for i in ids if i > cid]

    def chain(tag, targets):
        # the next row that has results
        out, before = '', ''
        for t in targets:
            out += f'<{tag} condition="{before}Integer.IsGreater(Container({t}).NumItems,0)">{t}</{tag}>'
            before += f'Integer.IsEqual(Container({t}).NumItems,0) + '
        return out + f'<{tag} condition="{before}true">noop</{tag}>'
    if ghost:
        return f'''
            <control type="group">
                <width>{RESULTS_W}</width><height>{height}</height>
                <visible>Integer.IsGreater(Container({cid}).NumItems,0)</visible>
                <control type="label">
                    <left>8</left><top>0</top><width>1000</width><height>40</height><aligny>center</aligny>
                    <font>font_main_bold</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property({prop})]</label>
                </control>
                <control type="list" id="{cid}">
                    <left>0</left><top>42</top><width>{RESULTS_W}</width><height>{height - 48}</height>
                    <orientation>horizontal</orientation>
                    {item(False)}{item(False).replace('itemlayout', 'focusedlayout')}
                </control>
            </control>'''
    return f'''
            <control type="group" id="{cid + 100}">
                <width>{RESULTS_W}</width><height>{height}</height>
                <visible>Integer.IsGreater(Container({cid}).NumItems,0)</visible>
                <animation effect="fade" start="0" end="100" time="{BLEND}">Visible</animation>
                <control type="label">
                    <left>8</left><top>0</top><width>1000</width><height>40</height><aligny>center</aligny>
                    <font>font_main_bold</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property({prop})]</label>
                </control>
                <control type="fixedlist" id="{cid}">
                    <left>0</left><top>42</top><width>{RESULTS_W}</width><height>{height - 48}</height>
                    <orientation>horizontal</orientation><scrolltime tween="quadratic">250</scrolltime><preloaditems>3</preloaditems>
                    <focusposition>0</focusposition><movement>{(RESULTS_W - 40) // cell - 1}</movement>
                    <onleft>NotifyAll(plexux,search_keys)</onleft><onright>noop</onright>
                    {chain('onup', up)}{chain('ondown', down)}
                    {item(False)}{item(True)}
                </control>
            </control>'''


XML = f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- generated by build_search.py - do not edit by hand -->
<window>
    <defaultcontrol>{KEY_ID}</defaultcontrol>
    <onload>SetProperty(plexux_library_open,1,home)</onload>
    <onunload>ClearProperty(plexux_library_open,home)</onunload>
    <controls>
        {still.backdrop('99000000')}
        <control type="group">
        {still.away('plexux_over')}
        <control type="label">
            <right>{X0}</right><top>40</top><width>200</width><height>40</height><align>right</align>
            <font>font_main</font><textcolor>{FG70}</textcolor><label>$INFO[System.Time]</label>
        </control>

        <control type="group">
            {still.ENTER}
            <animation effect="slide" start="-30,0" end="0,0" time="300" tween="cubic" easing="out">WindowOpen</animation>
            <animation effect="fade" start="100" end="0" time="150">WindowClose</animation>
            <!-- what has been typed -->
            <control type="group">
                <left>{X0}</left><top>{FIELD_TOP}</top>
                <control type="image">
                    <width>{PAD_W}</width><height>78</height>
                    <texture border="12" colordiffuse="33000000">plexux_round.png</texture>
                </control>
                <control type="image">
                    <left>22</left><top>21</top><width>36</width><height>36</height>
                    <texture colordiffuse="{FG70}">special://skin/extras/icons/search.png</texture>
                </control>
                <control type="label">
                    <left>76</left><width>{PAD_W - 96}</width><height>78</height><aligny>center</aligny>
                    <font>font_main</font><textcolor>{FG50}</textcolor><label>$INFO[Window.Property(l_hint)]</label>
                    <visible>String.IsEmpty(Window.Property(term))</visible>
                </control>
                <control type="label">
                    <left>76</left><width>{PAD_W - 96}</width><height>78</height><aligny>center</aligny>
                    <font>font_main_bold</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(term)][COLOR {ACCENT}]|[/COLOR]</label>
                    <visible>!String.IsEmpty(Window.Property(term))</visible>
                </control>
            </control>
            <control type="group">
                <left>{X0}</left><top>{KEYS_TOP}</top>{keys()}
            </control>
        </control>

        <!-- results -->
        <control type="group">
            <left>{RESULTS_X}</left><top>{FIELD_TOP - 6}</top>
            {still.ENTER}
            <animation effect="fade" start="100" end="0" time="150">WindowClose</animation>
            <control type="grouplist" id="500">
                <width>{RESULTS_W}</width><height>{1080 - FIELD_TOP + 6}</height>
                <orientation>vertical</orientation><itemgap>14</itemgap><scrolltime tween="cubic" easing="out">300</scrolltime>
                <usecontrolcoords>true</usecontrolcoords>
                <animation effect="fade" start="100" end="0" time="0" condition="!String.IsEmpty(Window.Property(ghost))">Conditional</animation>
                {''.join(row(*r) for r in ROWS)}
                <control type="group"><height>60</height></control>
            </control>
            <control type="grouplist" id="700">
                <width>{RESULTS_W}</width><height>{1080 - FIELD_TOP + 6}</height>
                <orientation>vertical</orientation><itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>
                <visible>!String.IsEmpty(Window.Property(ghost))</visible>
                <animation effect="fade" start="100" end="0" time="{BLEND}">Hidden</animation>
                {''.join(row(*r, ghost=True) for r in ROWS)}
            </control>
            <control type="label">
                <left>8</left><top>4</top><width>1000</width><height>60</height><aligny>center</aligny>
                <font>font_main</font><textcolor>{FG70}</textcolor><label>$INFO[Window.Property(empty)]</label>
                <visible>!String.IsEmpty(Window.Property(empty))</visible>
                <animation effect="fade" start="0" end="100" time="200" tween="sine" easing="out">Visible</animation>
            </control>
        </control>
        </control>
    </controls>
</window>
'''


def build():
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'skins', 'default', '1080i')
    with open(os.path.join(folder, 'script-plexux-search.xml'), 'w', encoding='utf-8') as f:
        f.write(XML)
    print('wrote script-plexux-search.xml')


if __name__ == '__main__':
    build()
