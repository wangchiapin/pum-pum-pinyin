#!/usr/bin/env python3
# 把 game-kit 的共用零件貼進 src/game.html，產生 index.html。用法：python3 src/build.py [game-kit 路徑]
import os, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kit = sys.argv[1] if len(sys.argv) > 1 else os.path.join(root, '..', 'game-kit')
read = lambda p: open(p, encoding='utf-8').read()
part = lambda n: read(os.path.join(kit, 'parts', n))
html = read(os.path.join(root, 'src', 'game.html'))
plays = part('plays.js').replace("'REPLACE_GAME_ID'", "'pumpum'")
mute = part('mute.js').replace('__GAME__', 'pumpum').replace('__POS__', 'left:10px;bottom:10px').replace('__MOUNT__', '#muteAnchor')
import base64, json
voice = {c: base64.b64encode(open(os.path.join(root, 'src', 'audio', c + '.wav'), 'rb').read()).decode() for c in 'b p d t g k j q x zh ch sh z c s'.split()}
imgs = {k: {n: base64.b64encode(open(os.path.join(root, 'src', 'img', k + '_' + n + '.webp'), 'rb').read()).decode() for n in ('idle', 'left', 'right', 'bg')} for k in ('dragon', 'bird', 'tiger', 'turtle')}
songs_json = open(os.path.join(root, 'songs', 'beats.json'), encoding='utf-8').read()
for key, val in (('SONGBEATS', None), ('SETTINGS', part('settings.js')), ('SHARE', part('share.js')), ('VOICEHINT', part('voicehint.js')), ('VOICEDATA', None), ('IMGDATA', None), ('MUTE', mute), ('PLAYS', plays)):
    mark = '/*@@%s@@*/' % key
    assert mark in html, mark
    html = html.replace(mark, ('window.SONG_BEATS = ' + songs_json + ';') if key == 'SONGBEATS' else ('window.VOICE_B64 = ' + json.dumps(voice) + ';') if key == 'VOICEDATA' else ('window.IMG_B64 = ' + json.dumps(imgs) + ';') if key == 'IMGDATA' else val.rstrip())
open(os.path.join(root, 'index.html'), 'w', encoding='utf-8').write(html)
print('index.html', len(html))
