# Headless check of the detail-page data (no window). Run inside Kodi:
#   kodi-send --action="RunScript(special://home/addons/script.plexux.helper/tests/selftest.py)"
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import xbmc
from resources.lib import details as d, plex
from resources.lib.actions import jsonrpc

out = []
m = jsonrpc('VideoLibrary.GetMovieDetails', movieid=1092, properties=d.MOVIE_PROPS)['moviedetails']
out.append(['movie', m['title'], d.join(str(m.get('year')), d.fmt_duration(m.get('runtime')), m.get('mpaa')),
            d.ratings_text(m), d.remaining(m.get('resume')), d.stream_badges(m.get('streamdetails')),
            plex.plex_id(m['file']), len(m.get('cast') or []), bool(m.get('trailer'))])
e = jsonrpc('VideoLibrary.GetEpisodes', tvshowid=61, season=3, properties=d.EP_PROPS,
            sort={'method': 'episode', 'order': 'ascending'})['episodes'][-1]
out.append(['episode', e['showtitle'], e['title'], d.fmt_date(e['firstaired']), d.fmt_duration(e['runtime']),
            d.ratings_text(e), d.remaining(e['resume']), d.stream_badges(e['streamdetails']), plex.plex_id(e['file'])])
s = jsonrpc('VideoLibrary.GetTVShowDetails', tvshowid=61, properties=d.SHOW_PROPS)['tvshowdetails']
rk = plex.plex_id(s['file'])
out.append(['show', s['title'], s.get('mpaa'), s.get('season'), rk, plex.metadata(rk).get('UltraBlurColors')])
out.append(['seasons', [x['season'] for x in jsonrpc('VideoLibrary.GetSeasons', tvshowid=61, properties=['season'])['seasons']]])
for line in out:
    xbmc.log('[plexux-selftest] ' + json.dumps(line, ensure_ascii=False), xbmc.LOGINFO)
