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
for key, val in (('SETTINGS', part('settings.js')), ('SHARE', part('share.js')), ('VOICEHINT', part('voicehint.js')), ('MUTE', mute), ('PLAYS', plays)):
    mark = '/*@@%s@@*/' % key
    assert mark in html, mark
    html = html.replace(mark, val.rstrip())
open(os.path.join(root, 'index.html'), 'w', encoding='utf-8').write(html)
print('index.html', len(html))
