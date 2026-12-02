# 咚咚拼音測試：python3 tests/test_game.py
import json, re, sys
from common import *
R = Runner(); check = R.check
PAIRS = [['b','p'],['d','t'],['g','k']]
BOT = """(mode) => new Promise(res => {
  const P = window.__pp, seen = new Set();
  (function step(){
    if (P.state !== 'play') return res(true);
    const t = P.now();
    for (const n of P.G.notes) if (!n.done && !seen.has(n) && t >= n.t - .005 + (mode==='late'?.12:0)) {
      seen.add(n);
      const c = mode === 'wrong' ? P.G.letters.find(x => x !== n.c) : n.c;
      P.press(c);
    }
    P.G.t0 -= 0.0; requestAnimationFrame(step);
  })();
})"""

def fresh(p, **kw):
    b, pg, errs = open_page(p, **kw)
    return b, pg, errs
def txt(pg, s): return pg.inner_text(s)
def skip(pg):                      # 直接跳到結算
    pg.evaluate("__pp.G.t0 -= 100"); pg.wait_for_timeout(300)
def ops(pg): return pg.evaluate("window.__ops||[]")

with sync_playwright() as p:
    print('== 出題')
    b, pg, errs = fresh(p)
    for sp in ('slow','normal','fast'):
        r = pg.evaluate("""sp => { const out=[]; for(let i=0;i<200;i++){ const n=__pp.buildChart(['b','p'],sp);
          out.push({len:n.length, last:n[n.length-1].t, ok:n.every((x,i)=>['b','p'].includes(x.c)&&(!i||x.t-n[i-1].t>.25)),
          head:n.slice(0,8).map(x=>x.c).join(''), both:new Set(n.map(x=>x.c)).size,
          eighth:n.some((x,i)=>i&&x.t-n[i-1].t<60/__pp.SPEEDS[sp].bpm*.75)}) } return out }""", sp)
        check(all(x['ok'] and x['both']==2 and 55 < x['last'] < 60 for x in r), sp+' 音符合法、約 60 秒')
        check(all(x['head']=='bbbbpppp' for x in r), sp+' 開頭是 bbbb pppp')
        check(any(x['eighth'] for x in r) == (sp!='slow'), sp+' 半拍只在普通／快')
    lens = {sp: pg.evaluate("__pp.buildChart(['b','p'],'%s').length"%sp) for sp in ('slow','normal','fast')}
    check(lens['slow'] < lens['normal'] < lens['fast'], '速度越快音符越多 %s'%lens)

    print('== 關卡與速度（真的點按鈕）')
    for i, lv in enumerate(['bp','dt','gk','mix']):
        for sp in ('slow','normal','fast'):
            pg.click(f'#levelOpts [data-v={lv}]'); pg.click(f'#speedOpts [data-v={sp}]'); pg.click('#startBtn'); pg.wait_for_timeout(150)
            L = pg.evaluate("__pp.G.letters"); drums = pg.eval_on_selector_all('.drum', 'e=>e.map(x=>x.dataset.c)')
            exp = 4 if lv=='mix' else 2
            check(len(L)==exp and sorted(drums)==sorted(L) and (lv=='mix' or L==PAIRS[i]) and pg.evaluate("__pp.G.speed")==sp, f'{lv}/{sp} 鼓 {drums}')
            check(all(('red' if c in 'bdg' else 'blue') in pg.get_attribute(f'.drum[data-c={c}]','class') for c in L), f'{lv}/{sp} 紅藍正確')
            if lv=='mix': check(drums[0] in 'bdg' and drums[2] in 'bdg' and drums[1] in 'ptk' and drums[3] in 'ptk', '手機左紅右藍')
            pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    check(pg.evaluate("JSON.parse(localStorage['pumpum.prefs'])") == {'level':'mix','speed':'fast','voice':True}, '記住關卡與速度')
    pg.reload(); pg.wait_for_timeout(500)
    check(pg.get_attribute('#levelOpts [data-v=mix]','aria-pressed')=='true' and pg.get_attribute('#speedOpts [data-v=fast]','aria-pressed')=='true', '重開後還在')
    check(not errs, '沒有錯誤 %s'%errs); b.close()

    print('== 敲鼓判定')
    b, pg, errs = fresh(p)
    pg.click('#startBtn')
    def one(offset, wrong=False, how='key'):
        c = pg.evaluate("([o])=>{const n=__pp.G.notes.find(x=>!x.done); __pp.G.t0 = performance.now()/1000 - (n.t+o); return n.c}", [offset])
        k = ('p' if c=='b' else 'b') if wrong else c
        before = pg.evaluate("[__pp.G.perfect,__pp.G.good,__pp.G.miss]")
        if how=='key': pg.keyboard.press(k)
        else: pg.dispatch_event(f'.drum[data-c={k}]','pointerdown')
        a = pg.evaluate("[__pp.G.perfect,__pp.G.good,__pp.G.miss]")
        return [y-x for x,y in zip(before,a)]
    check(one(0)==[1,0,0], '準時（鍵盤）＝太棒了')
    check(one(0,how='tap')==[1,0,0], '準時（點鼓）＝太棒了')
    check(one(.12)==[0,1,0], '稍晚＝不錯')
    check(one(-.12)==[0,1,0], '稍早＝不錯')
    check(one(0,True)==[0,0,1] and pg.evaluate("__pp.G.combo")==0, '敲錯鼓＝失誤、連擊歸零')
    check(one(-.6)==[0,0,0], '太早敲不算')
    m = pg.evaluate("__pp.G.miss"); pg.evaluate("(()=>{const n=__pp.G.notes.find(x=>!x.done); __pp.G.t0=performance.now()/1000-(n.t+.3)})()"); pg.wait_for_timeout(100)
    check(pg.evaluate("__pp.G.miss")==m+1, '沒敲到＝失誤')
    s = pg.evaluate("__pp.G.score"); pg.keyboard.press('d'); check(pg.evaluate("__pp.G.score")==s, '不在這關的鍵沒作用')
    check(int(txt(pg,'#scoreBox').replace(',',''))==s and s>0, '分數顯示')

    print('== 唸出聲音')
    SAY = {'b':'波','p':'坡','d':'搭','t':'他','g':'哥','k':'科'}
    for c, w in SAY.items():
        pg.evaluate("window.__spoken=[]"); pg.evaluate("c=>{__pp.say(c)}", c)
        sp = pg.evaluate("__spoken"); check(len(sp)==1 and sp[0]['text']==w and sp[0]['lang']=='zh-TW', f'{c} 唸「{w}」')
    pg.click('#pauseBtn'); pg.click('#pauseMenuBtn'); pg.click('#levelOpts [data-v=bp]'); pg.click('#startBtn')
    for rate, val in (('slow',.45),('normal',.65),('fast',.85)):
        pg.evaluate("r=>{const s=JSON.parse(localStorage['hanziGames.settings']);s.rate=r;localStorage['hanziGames.settings']=JSON.stringify(s)}", rate)
    ok8 = True
    for i in range(8):                     # 前 8 顆有 b 也有 p：每次都要唸剛敲的那個字母
        c = pg.evaluate("__pp.G.notes.find(x=>!x.done).c"); pg.evaluate("window.__spoken=[]"); one(0); sp = pg.evaluate("__spoken")
        ok8 = ok8 and len(sp)==1 and sp[0]['text']==SAY[c]
    check(ok8, '敲對（準時）唸的是剛敲的字母（b、p 都測）')
    pg.evaluate("window.__spoken=[]"); one(.12); sp = pg.evaluate("__spoken")
    check(len(sp)==1, '敲對（稍晚）也會唸')
    pg.evaluate("window.__spoken=[]"); one(0, True); check(pg.evaluate("__spoken")==[], '敲錯不唸')
    pg.evaluate("window.__spoken=[]"); one(-.6); pg.keyboard.press('d'); check(pg.evaluate("__spoken")==[], '沒敲中不唸')
    pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    check(pg.get_attribute('#voiceOpts [data-v=true]','aria-pressed')=='true', '唸出聲音預設開')
    pg.click('#voiceOpts [data-v=false]'); check(pg.evaluate("JSON.parse(localStorage['pumpum.prefs']).voice")==False, '關閉並記住')
    pg.click('#startBtn'); pg.evaluate("window.__spoken=[]"); one(0); check(pg.evaluate("__spoken")==[], '關閉後不唸')
    pg.click('#pauseBtn'); pg.click('#pauseMenuBtn'); pg.reload(); pg.wait_for_timeout(400)
    check(pg.get_attribute('#voiceOpts [data-v=false]','aria-pressed')=='true', '重開還是關')
    pg.click('#voiceOpts [data-v=true]'); pg.click('#startBtn'); pg.evaluate("window.__spoken=[]"); one(0); check(len(pg.evaluate("__spoken"))==1, '再打開又會唸')
    pg.click('#hgMute'); pg.evaluate("window.__spoken=[]"); one(0); check(len(pg.evaluate("__spoken"))==1, '靜音鈕不影響唸出聲音')
    pg.click('#hgMute')
    for rate, val in (('slow',.45),('normal',.65),('fast',.85)):
        pg.evaluate("r=>{const s=JSON.parse(localStorage['hanziGames.settings']);s.rate=r;localStorage['hanziGames.settings']=JSON.stringify(s)}", rate)
        pg.reload(); pg.wait_for_timeout(300); pg.click('#startBtn'); pg.evaluate("window.__spoken=[]"); one(0)
        check(pg.evaluate("__spoken[0].rate")==val, f'語速 {rate}＝{val}')
    pg.reload(); pg.wait_for_timeout(300); pg.click('#startBtn')
    for name, voices, hint, exp in (('只有粵語', "[{lang:'yue-HK',name:'Y'},{lang:'zh-HK',name:'H'}]", True, None),
                                    ('粵語＋台灣', "[{lang:'yue-HK',name:'Y'},{lang:'zh-TW',name:'TW'}]", False, 'TW'),
                                    ('普通話', "[{lang:'cmn-Hans-CN',name:'CMN'}]", False, 'CMN')):
        b2, pg2, errs2 = fresh(p, wait=2200, extra_init="(()=>{const v=%s;speechSynthesis.getVoices=()=>v;const sp=speechSynthesis.speak;speechSynthesis.speak=u=>{window.__voices=(window.__voices||[]);window.__voices.push(u.voice&&u.voice.name||null);return sp(u)}})()" % voices)
        check(pg2.is_visible('#hgVoiceHint')==hint, name+' 找不到中文語音提示＝%s'%hint)
        if exp:
            pg2.evaluate("__pp.say('b')"); check(pg2.evaluate("__voices")==[exp], name+' 選到 %s（不選粵語）'%exp)
        b2.close()
    print('== 暫停')
    pg.keyboard.press('Escape'); t = pg.evaluate("__pp.now()"); pg.wait_for_timeout(600)
    check(pg.evaluate("__pp.state")=='paused' and abs(pg.evaluate("__pp.now()")-t)<.01 and pg.is_visible('#pauseScreen'), 'Esc 暫停、時間停住')
    m = pg.evaluate("__pp.G.perfect"); pg.keyboard.press('b'); check(pg.evaluate("__pp.G.perfect")==m, '暫停中敲鼓不算')
    pg.click('#resumeBtn'); check(pg.evaluate("__pp.state")=='play' and pg.evaluate("__pp.now()") < t, '繼續會倒退一點準備')
    pg.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true}); document.dispatchEvent(new Event('visibilitychange'))")
    check(pg.evaluate("__pp.state")=='paused', '切到背景自動暫停')
    pg.click('#restartBtn'); check(pg.evaluate("__pp.state")=='play' and pg.evaluate("__pp.G.score")==0, '重新開始歸零')
    check(not errs, '沒有錯誤 %s'%errs); b.close()

    print('== 整局：全對（真的跑 60 秒）、遊玩紀錄、分享')
    b, pg, errs = fresh(p, wait=3000, extra_init="window.__shared=[];Object.defineProperty(navigator,'share',{configurable:true,value:async d=>{window.__shared.push(d)}})")
    pg.click('#startBtn'); pg.wait_for_timeout(300); pg.evaluate(BOT,'ok'); pg.wait_for_timeout(500)
    g = pg.evaluate("({p:__pp.G.perfect,g:__pp.G.good,m:__pp.G.miss,n:__pp.G.notes.length,c:__pp.G.maxCombo,s:__pp.G.score,pass:__pp.G.passed})")
    check(g['m']==0 and g['p']+g['g']==g['n'] and g['c']==g['n'] and g['pass'], '全對過關 %s'%g)
    check('過關' in txt(pg,'#resTitle') and '¡Superado!' in txt(pg,'#resTitle'), '結算標題')
    check(pg.eval_on_selector_all('#letterTable td[data-c]','e=>e.map(x=>x.textContent)')==['100%','100%'], '各字母打中率')
    a=[o for o in ops(pg) if o['k']=='add']; u=[o for o in ops(pg) if o['k']=='update']
    check(len(a)==1 and a[0]['d']['game']=='pumpum' and a[0]['d']['level']=='bp_normal' and len(u)==1 and u[0]['d']['score']==g['s'], '遊玩紀錄開始與結束')
    pg.click('#shareBtn'); pg.wait_for_timeout(200); d=pg.evaluate("__shared")
    check(len(d)==1 and str(g['s']) in d[0]['text'] and d[0]['url'].endswith('pum-pum-pinyin/?ref=share') and d[0]['text'].startswith('¡Hice'), '分享內容 %s'%d)
    pg.click('#againBtn'); check(pg.evaluate("__pp.state")=='play', '再玩一次')
    print('== 全錯、0 分')
    skip(pg)
    check(pg.evaluate("__pp.state")=='result' and not pg.evaluate("__pp.G.passed") and not pg.is_visible('#shareBtn'), '沒過關、0 分不顯示分享')
    pg.click('#menuBtn'); check(pg.is_visible('#startScreen') and not pg.is_visible('#pauseBtn'), '回主選單')
    check(not errs, '沒有錯誤 %s'%errs); b.close()

    print('== 分享：不支援時複製、取消')
    for name, init, exp in (('複製', "Object.defineProperty(navigator,'share',{configurable:true,value:undefined});Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async s=>{window.__clip=s}}})", True),
                            ('取消', "Object.defineProperty(navigator,'share',{configurable:true,value:async()=>{throw new DOMException('x','AbortError')}})", False)):
        b, pg, errs = fresh(p, extra_init=init); pg.click('#startBtn')
        pg.evaluate("(()=>{const n=__pp.G.notes[0];__pp.G.t0=performance.now()/1000-n.t;__pp.press(n.c)})()"); skip(pg); pg.click('#shareBtn'); pg.wait_for_timeout(200)
        m = txt(pg,'#shareMsg').strip()
        check((('已複製' in m) and '?ref=share' in pg.evaluate("__clip")) if exp else m=='', name+' '+m)
        check(not errs,'沒有錯誤'); b.close()

    print('== 語言與字形（真的點按鈕）')
    b, pg, errs = fresh(p)
    for sc in ('trad','simp'):
        for lang in ('es','en','zh'):
            pg.click(f'#scriptOpts [data-v={sc}]'); pg.click(f'#langOpts [data-v={lang}]')
            s = txt(pg,'#startScreen').split('©')[0]
            ui = s.replace('中文＋Español','').replace('中文＋English','')
            check(('开始' if sc=='simp' else '開始') in s, f'{sc}/{lang} 字形')
            check(('Empezar' in ui)==(lang=='es') and ('Start' in ui)==(lang=='en') and (lang!='zh' or not re.search('[A-Za-z]{3,}', ui)), f'{sc}/{lang} 語言')
            st = pg.evaluate("JSON.parse(localStorage['hanziGames.settings'])")
            check(st['script']==sc and st['lang']==lang and st['phon']=='pinyin', f'{sc}/{lang} 寫回共用設定')
            pg.click('#startBtn'); skip(pg); r = txt(pg,'#resultScreen')
            check(('再加油' in r) and (('Almost' in r)==(lang=='en')) and (('Casi' in r)==(lang=='es')), f'{sc}/{lang} 結算文字')
            pg.click('#menuBtn')
    check(not errs, '沒有錯誤 %s'%errs); b.close()

    print('== 靜音')
    b, pg, errs = fresh(p)
    pg.click('#hgMute'); check(pg.evaluate("localStorage['hg.mute.pumpum']")=='1' and pg.inner_text('#hgMute')=='🔇', '靜音並記住')
    pg.reload(); pg.wait_for_timeout(400); check(pg.inner_text('#hgMute')=='🔇', '重開還是靜音')
    pg.click('#startBtn'); pg.wait_for_timeout(4000); check(pg.is_visible('#hgMute') and not errs, '遊戲中也有靜音鈕'); b.close()

    print('== 版面')
    for w,h in ((320,568),(360,620),(390,750),(768,1000),(1280,720),(844,390)):
        b, pg, errs = fresh(p, width=w, height=h, wait=400)
        check(pg.evaluate("document.documentElement.scrollHeight<=innerHeight && document.documentElement.scrollWidth<=innerWidth"), f'{w}x{h} 整頁不捲動')
        pg.locator('#startBtn').scroll_into_view_if_needed(); pg.click('#levelOpts [data-v=mix]'); pg.click('#startBtn'); pg.wait_for_timeout(200)
        boxes = [pg.locator('.drum').nth(i).bounding_box() for i in range(4)]
        inside = all(x['x']>=0 and x['y']>=0 and x['x']+x['width']<=w+1 and x['y']+x['height']<=h+1 for x in boxes)
        apart = all(a['x']+a['width']<=c['x']+1 or c['x']+c['width']<=a['x']+1 or a['y']+a['height']<=c['y']+1 or c['y']+c['height']<=a['y']+1 for i,a in enumerate(boxes) for c in boxes[i+1:])
        check(inside and apart, f'{w}x{h} 四面鼓都在畫面內、不重疊 {round(boxes[0]["width"])}px')
        pg.screenshot(path=f'/tmp/v_{w}x{h}.png'); b.close()
print('失敗', R.fails); sys.exit(1 if R.fails else 0)
