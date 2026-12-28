"""Shared by the page builders: the artwork stands still while a page opens over another one.

A page that opens over the same picture draws none of its own (window property still=1): the layer below - hub, library or
search - fades out what lies on its picture, the new page fades in its content. Drawing the picture a second time on top,
layer by layer, showed a dark flash: half a black layer under half a picture is a darker picture.

    plexux_page   the hub under a page (skin/patches.py patch_hub_change has the same animations)
    plexux_over   the library or search page under a detail page
"""
STILL = 'String.IsEqual(Window.Property(still),1)'
NOT_INSTANT = '!String.IsEqual(Window.Property(instant),1)'


# in when the page is filled (window property ready), not when its window opens: no empty moment between two pages
ENTER = ('<animation effect="fade" start="100" end="0" time="200" tween="sine" easing="inout" '
         'condition="String.IsEmpty(Window.Property(ready))">Conditional</animation>')


def away(prop):
    """Animations of everything that lies on the picture: out while `prop` is set, quickly in again with `prop`_back."""
    home = '!String.IsEmpty(Window(Home).Property(%s))'
    return f'''<animation effect="fade" start="100" end="0" time="200" tween="sine" easing="inout" reversible="false" condition="{home % prop}">Conditional</animation>
            <animation effect="fade" start="0" end="100" time="80" tween="sine" easing="out" reversible="false" condition="{home % (prop + '_back')}">Conditional</animation>'''


def backdrop(shade):
    """Arctic Fuse's background of a full-screen page and the shade over it. The plain base only comes once the picture
    covers the page below, and leaves before it."""
    return f'''<control type="image">
            <width>1920</width><height>1080</height><texture colordiffuse="main_bg_100">plexux_white.png</texture>
            <visible>!{STILL}</visible>
            <animation effect="fade" start="0" end="100" time="60" delay="600" condition="{NOT_INSTANT}">WindowOpen</animation>
            <animation effect="fade" start="0" end="100" time="60" delay="500">Visible</animation>
            <animation effect="fade" start="100" end="0" time="1" condition="{NOT_INSTANT}">WindowClose</animation>
        </control>
        <control type="group">
            <visible>!{STILL}</visible>
            {ENTER}
            <animation effect="fade" start="0" end="100" time="250" tween="sine" easing="inout">Visible</animation>
            <animation effect="fade" start="100" end="0" time="180" tween="sine" easing="inout" condition="{NOT_INSTANT}">WindowClose</animation>
            <include>Background</include>
        </control>
        <control type="group">
            {away('plexux_over')}
            {ENTER}
            <animation effect="fade" start="100" end="0" time="180" tween="sine" easing="inout" condition="{NOT_INSTANT}">WindowClose</animation>
            <control type="image">
                <width>1920</width><height>1080</height><texture colordiffuse="{shade}">plexux_white.png</texture>
            </control>
        </control>'''

