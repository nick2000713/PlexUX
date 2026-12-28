"""Generates resources/skins/default/1080i/script-plexux-library.xml (Plex library pages).

The window reuses Arctic Fuse 3 building blocks directly (script windows resolve skin includes):
its background (fanart + blur of the focused item, same cross-fades as the hubs) and its poster
layout (badges, watched/progress indicators, focus frame). Around them sits the Plex structure:
tabs, filter bar with dropdowns, grids with title/year, alphabet bar.
Run: python build_library.py   (build_xml.py runs it too)
"""
import os

import build_still as still

FG, FG70, FG50 = 'FFFFFFFF', 'B3FFFFFF', '80FFFFFF'
DARK = 'FF1A1A1A'
ACCENT = 'FFE5A00D'
GLYPH = 'font_mini_iconic'
X0 = 80                      # left text edge of the Arctic Fuse hub content
TABS_TOP, BAR_TOP, GRID_TOP = 18, 110, 190
POSTER_W, POSTER_H = 250, 375
# the same margin left and right of the posters; the alphabet stands centred in the right one
COLS = 6
CELL_W, CELL_H = POSTER_W + (1920 - 2 * X0 - COLS * POSTER_W) // (COLS - 1), 490
POSTER_X = (CELL_W - POSTER_W) // 2
ALPHABET_W = 52
ALPHABET_RIGHT = (X0 - ALPHABET_W) // 2
TILE_W, TILE_H, TILE_CELL_W, TILE_CELL_H = 400, 225, 420, 262
HEADER_SLIDE, GRID_SLIDE = -240, -180

NOT_INSTANT = '!String.IsEqual(Window.Property(instant),1)'
SCROLLED = 'String.IsEqual(Window.Property(scrolled),1)'
PAGE = 'String.IsEqual(Window.Property(page),{})'.format


# Every button with an automatic width needs align left: Kodi knows the width only after the first frame, and centred (the
# skin's default) means centred on the left edge until then. The names of the tabs jumped by half their width.
def tab_button(cid, prop):
    return f'''
                <control type="button" id="{cid}">
                    <width>auto</width><height>56</height><font>font_main</font>
                    <textoffsetx>26</textoffsetx><align>left</align><aligny>center</aligny>
                    <textcolor>$INFO[Window.Property(tabcolor{cid})]</textcolor><focusedcolor>{DARK}</focusedcolor>
                    <texturefocus border="12" colordiffuse="{FG}">plexux_round.png</texturefocus>
                    <texturenofocus border="24,0,24,0">$INFO[Window.Property(tabbg{cid})]</texturenofocus>
                    <label>$INFO[Window.Property({prop})]</label>
                </control>'''


NAV = {201: ('noop', '202'),
       202: ('201', '203'),
       203: ('202', '205')}


def dd_button(cid, prop):
    # the caret lives in the right border of the 9-slice texture; trailing spaces make room for it
    return f'''
                <control type="button" id="{cid}">
                    <width>auto</width><height>58</height><font>font_main</font>
                    <textoffsetx>22</textoffsetx><align>left</align><aligny>center</aligny>
                    <textcolor>{FG}</textcolor><focusedcolor>{DARK}</focusedcolor>
                    <texturefocus border="20,0,52,0">plexux_dd_focus.png</texturefocus>
                    <texturenofocus border="20,0,52,0">plexux_dd.png</texturenofocus>
                    <label>$INFO[Window.Property({prop})]      </label>
                    <visible>!String.IsEmpty(Window.Property({prop}))</visible>
                    {'<onleft>NotifyAll(plexux,lib_sidebar)</onleft>' if cid == 201 else f'<onleft condition="Control.IsVisible({NAV[cid][0]})">{NAV[cid][0]}</onleft>'}
                    <onright condition="Control.IsVisible({NAV[cid][1]})">{NAV[cid][1]}</onright>
                </control>'''


def icon_button(cid, glyph, left, onleft, onright):
    # glyph as its own label (Font Awesome): a button's label doesn't render the icon font here
    return f'''
            <control type="button" id="{cid}">
                <left>{left}</left><top>0</top><width>70</width><height>58</height>
                <texturefocus border="12" colordiffuse="{FG}">plexux_round.png</texturefocus>
                <texturenofocus border="12" colordiffuse="2EFFFFFF">plexux_round.png</texturenofocus>
                <label></label>
                <onleft>{onleft}</onleft><onright>{onright}</onright><onup>100</onup><ondown condition="String.IsEmpty(Window.Property(first))">500</ondown><ondown condition="!String.IsEmpty(Window.Property(first))">505</ondown>
            </control>
            <control type="label">
                <left>{left}</left><top>0</top><width>70</width><height>58</height><align>center</align><aligny>center</aligny>
                <font>{GLYPH}</font><textcolor>{FG}</textcolor><label>{glyph}</label>
                <visible>!Control.HasFocus({cid})</visible>
            </control>
            <control type="label">
                <left>{left}</left><top>0</top><width>70</width><height>58</height><align>center</align><aligny>center</aligny>
                <font>{GLYPH}</font><textcolor>{DARK}</textcolor><label>{glyph}</label>
                <visible>Control.HasFocus({cid})</visible>
            </control>'''


def poster_layout(cid, focused):
    """Arctic Fuse's own poster (Layout_Poster: art, resolution badge, watched/progress, focus frame)
    plus Plex's title/year under it."""
    sel = f'Control.HasFocus({cid})' if focused else 'false'
    inner = f'''
                        <include content="Layout_Poster">
                            <param name="item_w">{POSTER_W}</param>
                            <param name="item_h">{POSTER_H}</param>
                            <param name="id">{cid}</param>
                            <param name="focusedlayout">{'true' if focused else 'false'}</param>
                            <param name="selected">{'true' if focused else 'false'}</param>
                        </include>'''
    if focused:
        # the same poster twice like Arctic Fuse's List_Core: plain while the list is not focused,
        # with the highlight frame while it is
        inner = f'''
                        <control type="group">
                            <animation effect="fade" start="100" end="0" condition="{sel}">Conditional</animation>
                            <include content="Layout_Poster">
                                <param name="item_w">{POSTER_W}</param><param name="item_h">{POSTER_H}</param>
                                <param name="id">{cid}</param><param name="focusedlayout">true</param>
                                <param name="selected">false</param>
                            </include>
                        </control>
                        <control type="group">
                            <animation effect="fade" start="100" end="0" condition="!{sel}">Conditional</animation>
                            <include content="Layout_Poster">
                                <param name="item_w">{POSTER_W}</param><param name="item_h">{POSTER_H}</param>
                                <param name="id">{cid}</param><param name="focusedlayout">true</param>
                                <param name="selected">true</param>
                            </include>
                        </control>'''
    tag = 'focusedlayout' if focused else 'itemlayout'
    return f'''
                <{tag} width="{CELL_W}" height="{CELL_H}">
                    <control type="group">
                        <left>{POSTER_X}</left><top>22</top><width>{POSTER_W}</width><height>{POSTER_H}</height>{inner}
                    </control>
                    <control type="label">
                        <left>8</left><top>{22 + POSTER_H + 16}</top><width>{CELL_W - 16}</width><height>38</height>
                        <align>center</align><font>font_mini</font><textcolor>{FG}</textcolor>
                        <label>$INFO[ListItem.Label]</label>
                    </control>
                    <control type="label">
                        <left>8</left><top>{22 + POSTER_H + 52}</top><width>{CELL_W - 16}</width><height>36</height>
                        <align>center</align><font>font_mini</font><textcolor>{FG70}</textcolor>
                        <label>$INFO[ListItem.Year]$INFO[ListItem.Property(sub)]</label>
                    </control>
                </{tag}>'''


def poster_panel(cid, content, onright):
    return f'''
            <control type="panel" id="{cid}">
                <left>{X0 - POSTER_X}</left><top>0</top><width>{COLS * CELL_W}</width><height>{1080 - GRID_TOP - GRID_SLIDE + 20}</height>
                <orientation>vertical</orientation>
                <scrolltime tween="quadratic">400</scrolltime>
                <preloaditems>2</preloaditems>
                <onup>{'200' if cid in (500, 505) else '100'}</onup>
                <onleft>NotifyAll(plexux,lib_sidebar)</onleft>
                <onright>{onright}</onright>
                <!-- an own click action stops Kodi's default one (Arctic Fuse's info dialog); the add-on opens
                     the Plex page on the Select action instead -->
                {'<onclick>ClearProperty(plexux_noop,home)</onclick>' if cid == 500 else ''}
                {poster_layout(cid, False)}
                {poster_layout(cid, True)}
                {content}
            </control>'''


def tile_layout(cid, focused):
    # Arctic Fuse's highlight frame sits behind the artwork and shows around it, like on its posters
    frame = f'''
                        <control type="image">
                            <left>-6</left><top>-6</top><width>{TILE_W + 12}</width><height>{TILE_H + 12}</height>
                            <include>Texture_Box_Highlight_V</include>
                            <visible>Control.HasFocus({cid})</visible>
                        </control>''' if focused else ''
    zoom = f'''<animation effect="zoom" start="100" end="104" center="auto" time="250" tween="sine" easing="out" condition="Control.HasFocus({cid})">Conditional</animation>''' if focused else ''
    tag = 'focusedlayout' if focused else 'itemlayout'
    return f'''
                <{tag} width="{TILE_CELL_W}" height="{TILE_CELL_H}">
                    <control type="group">
                        <left>10</left><top>18</top><width>{TILE_W}</width><height>{TILE_H}</height>
                        {zoom}{frame}
                        <control type="image">
                            <width>{TILE_W}</width><height>{TILE_H}</height>
                            <texture colordiffuse="FF101014" diffuse="diffuse/landscape_w410_h231.png">plexux_white.png</texture>
                        </control>
                        <control type="image">
                            <width>{TILE_W}</width><height>{TILE_H}</height><aspectratio scalediffuse="false">scale</aspectratio>
                            <texture background="true" diffuse="diffuse/landscape_w410_h231.png">$INFO[ListItem.Art(fanart)]</texture>
                        </control>
                        <control type="image">
                            <width>{TILE_W}</width><height>{TILE_H}</height>
                            <texture colordiffuse="$INFO[ListItem.Property(tint)]" diffuse="diffuse/landscape_w410_h231.png">plexux_tile_grad.png</texture>
                        </control>
                        <control type="label">
                            <left>26</left><top>{TILE_H - 104}</top><width>{TILE_W - 52}</width><height>56</height>
                            <font>font_main_bold</font><textcolor>{FG}</textcolor><shadowcolor>80000000</shadowcolor>
                            <label>$INFO[ListItem.Label]</label>
                        </control>
                        <control type="label">
                            <left>26</left><top>{TILE_H - 54}</top><width>{TILE_W - 52}</width><height>34</height>
                            <font>font_tiny</font><textcolor>{FG70}</textcolor><shadowcolor>80000000</shadowcolor>
                            <label>$INFO[ListItem.Property(sub)]</label>
                        </control>
                    </control>
                </{tag}>'''


def letters():
    return f'''
        <control type="list" id="600">
            <right>{ALPHABET_RIGHT}</right><top>{GRID_TOP + 22}</top><width>{ALPHABET_W}</width><height>{27 * 29}</height>
            <orientation>vertical</orientation><scrolltime>0</scrolltime>
            <visible>String.IsEqual(Window.Property(letters),1)</visible>
            <animation effect="fade" start="0" end="100" time="300">Visible</animation>
            <onleft>SetFocus($INFO[Window.Property(gridid)])</onleft><onright>noop</onright>
            <itemlayout width="52" height="29">
                <control type="label">
                    <width>52</width><height>29</height><align>center</align><aligny>center</aligny>
                    <font>font_tiny</font><textcolor>{FG50}</textcolor><label>$INFO[ListItem.Label]</label>
                    <visible>!String.IsEqual(ListItem.Label,Window.Property(letter))</visible>
                </control>
                <control type="label">
                    <width>52</width><height>29</height><align>center</align><aligny>center</aligny>
                    <font>font_tiny_bold</font><textcolor>{ACCENT}</textcolor><label>$INFO[ListItem.Label]</label>
                    <visible>String.IsEqual(ListItem.Label,Window.Property(letter))</visible>
                </control>
            </itemlayout>
            <focusedlayout width="52" height="29">
                <control type="image">
                    <left>9</left><top>-3</top><width>34</width><height>34</height>
                    <texture colordiffuse="{FG}">plexux_circle.png</texture>
                    <visible>Control.HasFocus(600)</visible>
                </control>
                <control type="label">
                    <width>52</width><height>29</height><align>center</align><aligny>center</aligny>
                    <font>font_tiny_bold</font><textcolor>{DARK}</textcolor><label>$INFO[ListItem.Label]</label>
                    <visible>Control.HasFocus(600)</visible>
                </control>
                <control type="label">
                    <width>52</width><height>29</height><align>center</align><aligny>center</aligny>
                    <font>font_tiny</font><textcolor>{FG50}</textcolor><label>$INFO[ListItem.Label]</label>
                    <visible>!Control.HasFocus(600) + !String.IsEqual(ListItem.Label,Window.Property(letter))</visible>
                </control>
                <control type="label">
                    <width>52</width><height>29</height><align>center</align><aligny>center</aligny>
                    <font>font_tiny_bold</font><textcolor>{ACCENT}</textcolor><label>$INFO[ListItem.Label]</label>
                    <visible>!Control.HasFocus(600) + String.IsEqual(ListItem.Label,Window.Property(letter))</visible>
                </control>
            </focusedlayout>
        </control>'''


def dropdown():
    row = 60
    return f'''
        <control type="group" id="710">
            <left>{X0 - 10}</left><top>{BAR_TOP + 68}</top><width>520</width><height>700</height>
            <visible>!String.IsEmpty(Window.Property(dd))</visible>
            <animation effect="fade" start="0" end="100" time="160">Visible</animation>
            <animation effect="slide" start="0,-12" end="0,0" time="160" tween="sine" easing="out">Visible</animation>
            <animation effect="fade" start="100" end="0" time="120">Hidden</animation>
            <control type="image" id="711">
                <left>0</left><top>0</top><width>520</width><height>400</height>
                <texture border="16" colordiffuse="F5222228">plexux_round.png</texture>
            </control>
            <control type="list" id="700">
                <left>10</left><top>10</top><width>500</width><height>380</height>
                <orientation>vertical</orientation><scrolltime tween="quadratic">200</scrolltime>
                <onleft>noop</onleft><onright>noop</onright>
                <itemlayout width="500" height="{row}">
                    <control type="label">
                        <left>22</left><width>400</width><height>{row}</height><aligny>center</aligny>
                        <font>font_mini</font><textcolor>{FG}</textcolor><label>$INFO[ListItem.Label]</label>
                        <visible>!ListItem.Property(active)</visible>
                    </control>
                    <control type="label">
                        <left>22</left><width>400</width><height>{row}</height><aligny>center</aligny>
                        <font>font_mini_bold</font><textcolor>{ACCENT}</textcolor><label>$INFO[ListItem.Label]</label>
                        <visible>ListItem.Property(active)</visible>
                    </control>
                    <control type="label">
                        <right>22</right><width>200</width><height>{row}</height><aligny>center</aligny><align>right</align>
                        <font>font_mini</font><textcolor>{FG70}</textcolor><label>$INFO[ListItem.Label2]</label>
                    </control>
                </itemlayout>
                <focusedlayout width="500" height="{row}">
                    <control type="image">
                        <width>500</width><height>{row}</height>
                        <texture border="12" colordiffuse="{FG}">plexux_round.png</texture>
                    </control>
                    <control type="label">
                        <left>22</left><width>400</width><height>{row}</height><aligny>center</aligny>
                        <font>font_mini_bold</font><textcolor>{DARK}</textcolor><label>$INFO[ListItem.Label]</label>
                    </control>
                    <control type="label">
                        <right>22</right><width>200</width><height>{row}</height><aligny>center</aligny><align>right</align>
                        <font>font_mini</font><textcolor>{DARK}</textcolor><label>$INFO[ListItem.Label2]</label>
                    </control>
                </focusedlayout>
            </control>
        </control>'''


XML = f'''<?xml version="1.0" encoding="UTF-8"?>
<!-- generated by build_library.py - do not edit by hand -->
<window>
    <defaultcontrol>99</defaultcontrol>
    <onload>SetProperty(plexux_library_open,1,home)</onload>
    <onunload>ClearProperty(plexux_library_open,home)</onunload>
    <controls>
        <!-- ============ background: see build_still.py ============ -->
        {still.backdrop('59000000')}

        <!-- everything that lies on it -->
        <control type="group">
        {still.away('plexux_over')}
        <!-- clock like the detail pages -->
        <control type="label">
            <right>70</right><top>40</top><width>200</width><height>40</height><align>right</align>
            <font>font_main</font><textcolor>{FG70}</textcolor><label>$INFO[System.Time]</label>
        </control>

        <!-- ============ header: tabs (or the title of a pushed page) + filter bar ============ -->
        <control type="group">
            <animation effect="slide" end="0,{HEADER_SLIDE}" time="350" tween="cubic" easing="inout" condition="{SCROLLED}">Conditional</animation>
            <animation effect="fade" start="100" end="0" time="250" condition="{SCROLLED}">Conditional</animation>

            <!-- holds the focus until the page is there, see set_tab_style in library.py -->
            <control type="button" id="99">
                <width>1</width><height>1</height><texturefocus></texturefocus><texturenofocus></texturenofocus><label></label>
            </control>
            <!-- the same tabs as on the hub below, at the same place: they stay while the page closes -->
            <control type="grouplist" id="100">
                <animation effect="fade" start="100" end="0" time="1" reversible="false" condition="String.IsEqual(Window.Property(tabsoff),1)">Conditional</animation>
                <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fadehead),1)">Conditional</animation>
                <left>{X0 - 26}</left><top>{TABS_TOP}</top><width>1400</width><height>56</height>
                <orientation>horizontal</orientation><itemgap>6</itemgap>
                <visible>String.IsEmpty(Window.Property(header))</visible>
                <onleft>NotifyAll(plexux,lib_sidebar)</onleft>
                <onup>noop</onup>
                <ondown condition="{PAGE('grid')}">200</ondown>
                <ondown condition="{PAGE('collections')}">510</ondown>
                <ondown condition="{PAGE('categories')}">520</ondown>
                {tab_button(101, 't_rec')}
                {tab_button(102, 't_lib')}
                {tab_button(103, 't_col')}
                {tab_button(104, 't_cat')}
            </control>
            <control type="label">
                <left>{X0}</left><top>{TABS_TOP - 6}</top><width>1400</width><height>72</height><aligny>center</aligny>
                <font>font_title_main</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(header)]</label>
                <animation effect="fade" start="100" end="0" time="150" condition="{NOT_INSTANT}">WindowClose</animation>
                <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fadehead),1)">Conditional</animation>
                <visible>!String.IsEmpty(Window.Property(header))</visible>
            </control>

            <!-- filter bar (library grids) -->
            <control type="group">
                <top>{BAR_TOP}</top>
                {still.ENTER}
                <animation effect="fade" start="100" end="0" time="150" condition="{NOT_INSTANT}">WindowClose</animation>
                <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fade),1)">Conditional</animation>
                <visible>{PAGE('grid')}</visible>
                <animation effect="fade" start="0" end="100" time="200">Visible</animation>
                <control type="grouplist" id="200">
                    <left>{X0 - 10}</left><top>0</top><width>1400</width><height>58</height>
                    <orientation>horizontal</orientation><itemgap>14</itemgap>
                    <onup>100</onup><ondown condition="String.IsEmpty(Window.Property(first))">500</ondown><ondown condition="!String.IsEmpty(Window.Property(first))">505</ondown><onright>205</onright>
                    <onleft>NotifyAll(plexux,lib_sidebar)</onleft>
                    {dd_button(201, 'f_filter')}
                    {dd_button(202, 'f_type')}
                    <control type="label" id="207">
                        <width>auto</width><height>58</height><aligny>center</aligny>
                        <font>font_main</font><textcolor>{FG}</textcolor><label>$INFO[Window.Property(l_by)]</label>
                        <visible>!String.IsEmpty(Window.Property(f_type))</visible>
                    </control>
                    {dd_button(203, 'f_sort')}
                    <control type="label" id="208">
                        <width>auto</width><height>58</height><aligny>center</aligny>
                        <font>font_main</font><textcolor>{FG}</textcolor>
                        <label>   $INFO[Container(500).NumItems] $INFO[Window.Property(noun)]</label>
                        <visible>Integer.IsGreater(Container(500).NumItems,0)</visible>
                    </control>
                </control>
                <control type="group">
                    <left>{1920 - X0 - 160}</left>
                    {icon_button(205, '$INFO[Window.Property(g_play)]', 0, 200, 206)}
                    {icon_button(206, '$INFO[Window.Property(g_shuffle)]', 90, 205, 'noop')}
                </control>
            </control>

            <!-- count line on the collections page -->
            <control type="label">
                <animation effect="fade" start="100" end="0" time="150" condition="{NOT_INSTANT}">WindowClose</animation>
                <animation effect="fade" start="100" end="0" time="110" condition="String.IsEqual(Window.Property(fade),1)">Conditional</animation>
                <left>{X0}</left><top>{BAR_TOP}</top><width>1000</width><height>58</height><aligny>center</aligny>
                <font>font_main</font><textcolor>{FG}</textcolor>
                <label>$INFO[Container(510).NumItems] $INFO[Window.Property(t_col)]</label>
                <visible>{PAGE('collections')} + Integer.IsGreater(Container(510).NumItems,0)</visible>
            </control>
        </control>

        <!-- ============ content ============ -->
        <control type="group">
            <top>{GRID_TOP}</top>
            <animation effect="fade" start="100" end="0" time="110" tween="sine" easing="inout" condition="String.IsEqual(Window.Property(fade),1)">Conditional</animation>
            <animation effect="slide" end="0,{GRID_SLIDE}" time="350" tween="cubic" easing="inout" condition="{SCROLLED}">Conditional</animation>
            {still.ENTER}
            <animation effect="fade" start="100" end="0" time="150" condition="{NOT_INSTANT}">WindowClose</animation>

            <!-- library grid: Kodi's own library listing, filtered/sorted like Plex -->
            <control type="group">
                <visible>{PAGE('grid')}</visible>
                <animation effect="fade" start="0" end="100" time="250" tween="sine" easing="out">Visible</animation>
                <!-- 505: the titles this listing began with the last time, until Kodi has read it -->
                <control type="group">
                    <visible>String.IsEqual(Window.Property(first),1)</visible>
                    {poster_panel(505, '', 'noop')}
                </control>
                <control type="group">
                <animation effect="fade" start="100" end="0" time="0" condition="String.IsEqual(Window.Property(first),1)">Conditional</animation>
                {poster_panel(500, '<content sortby="$INFO[Window.Property(sortby)]" sortorder="$INFO[Window.Property(sortorder)]" target="videos">$INFO[Window.Property(path)]</content>', '600')}
                </control>
            </control>

            <!-- collections -->
            <control type="group">
                <visible>{PAGE('collections')}</visible>
                <animation effect="fade" start="0" end="100" time="250" tween="sine" easing="out">Visible</animation>
                {poster_panel(510, '', '600')}
            </control>

            <!-- categories: artwork tiles tinted in the colours of their artwork -->
            <control type="group">
                <visible>{PAGE('categories')}</visible>
                <animation effect="fade" start="0" end="100" time="250" tween="sine" easing="out">Visible</animation>
                <control type="panel" id="520">
                    <left>{(1920 - 4 * TILE_CELL_W) // 2}</left><top>10</top><width>{4 * TILE_CELL_W}</width><height>{1080 - GRID_TOP - GRID_SLIDE}</height>
                    <orientation>vertical</orientation>
                    <scrolltime tween="quadratic">400</scrolltime>
                    <onup>100</onup><onleft>NotifyAll(plexux,lib_sidebar)</onleft><onright>noop</onright>
                    {tile_layout(520, False)}
                    {tile_layout(520, True)}
                </control>
            </control>

            <!-- empty / loading -->
            <control type="label">
                <left>{X0}</left><top>80</top><width>1500</width><height>60</height>
                <font>font_main</font><textcolor>{FG70}</textcolor><label>$INFO[Window.Property(empty)]</label>
                <visible>!String.IsEmpty(Window.Property(empty))</visible>
            </control>
        </control>
        <control type="image">
            <left>936</left><top>560</top><width>48</width><height>48</height>
            <texture colordiffuse="CCFFFFFF">plexux_spinner.png</texture>
            <visible>String.IsEqual(Window.Property(loading),1) + String.IsEmpty(Window.Property(first))</visible>
            <animation effect="fade" start="0" end="100" time="300" delay="400">Visible</animation>
            <animation effect="rotate" start="0" end="-360" center="auto" time="1100" loop="true" condition="true">Conditional</animation>
        </control>

        <!-- alphabet bar (title sort only) -->
        <control type="group">
            {still.ENTER}
            <animation effect="fade" start="100" end="0" time="110" condition="String.IsEqual(Window.Property(fade),1)">Conditional</animation>
            <animation effect="fade" start="100" end="0" time="150" condition="{NOT_INSTANT}">WindowClose</animation>
            {letters()}
        </control>

        {dropdown()}
        </control>
    </controls>
</window>
'''


def build():
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'skins', 'default', '1080i')
    with open(os.path.join(folder, 'script-plexux-library.xml'), 'w', encoding='utf-8') as f:
        f.write(XML)
    print('wrote script-plexux-library.xml')


if __name__ == '__main__':
    build()
