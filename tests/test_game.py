# 咚咚拼音測試：python3 tests/test_game.py
import json, re, sys
from common import *
R = Runner(); check = R.check
PAIRS = [['b','p'],['d','t'],['g','k']]
LV = {'bp':['b','p'],'dt':['d','t'],'gk':['g','k'],'jq':['j','q'],'zzh':['z','zh'],'cch':['c','ch'],'sshx':['s','sh']}
REDS = ['b','d','g','j','z','c','s','x']
ZH = {'b':'ㄅ','p':'ㄆ','d':'ㄉ','t':'ㄊ','g':'ㄍ','k':'ㄎ','j':'ㄐ','q':'ㄑ','x':'ㄒ','zh':'ㄓ','ch':'ㄔ','sh':'ㄕ','z':'ㄗ','c':'ㄘ','s':'ㄙ'}
ZK = {'b':'Digit1','p':'KeyQ','d':'Digit2','t':'KeyW','g':'KeyE','k':'KeyD','j':'KeyR','q':'KeyF','x':'KeyV','zh':'Digit5','ch':'KeyT','sh':'KeyG','z':'KeyY','c':'KeyH','s':'KeyN'}
PYK = lambda c: 'h' if c in ('zh','ch','sh') else c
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
          eighth:n.some((x,i)=>i&&x.t-n[i-1].t<60/__pp.songOf(sp,0).bpm*.75)}) } return out }""", sp)
        check(all(x['ok'] and x['both']==2 and 55 < x['last'] < 60 for x in r), sp+' 音符合法、約 60 秒')
        check(all(x['head']=='bbbbpppp' for x in r), sp+' 開頭是 bbbb pppp')
        check(any(x['eighth'] for x in r) == (sp!='slow'), sp+' 半拍只在普通／快')
    lens = {sp: pg.evaluate("Array.from({length:300},()=>__pp.buildChart(['b','p'],'%s',8).length).reduce((a,b)=>a+b)/300"%sp) for sp in ('slow','normal','fast')}   # 半拍是隨機的，取平均才不會偶爾打平
    check(lens['slow'] < lens['normal'] < lens['fast'], '速度越快音符越多 %s'%lens)
    r3 = pg.evaluate("Array.from({length:100},()=>{const n=__pp.buildChart(['s','sh'],'normal'); return {head:n.slice(0,8).map(x=>x.c).join(','), ok:n.every(x=>['s','sh'].includes(x.c))}})")
    check(all(x['ok'] and x['head']=='s,s,s,s,sh,sh,sh,sh' for x in r3), 's/sh 關卡：只出 s、sh，開頭各一小節')

    print('== 關卡與難度（真的點按鈕）')
    check(all('關' not in x for x in pg.locator('#levelOpts .opt').all_inner_texts()) and txt(pg,'#lvName').strip()=='b / p', '讀音選項和左上角不顯示「第幾關」')
    check(pg.locator('#levelOpts .opt').count()==8 and pg.locator('#levelOpts [data-v=mix]').count()==0, '九宮格：7 組相似音＋自選，沒有混合')
    for lv in LV:
        for sp in ('slow','normal','fast'):
            pg.click(f'#levelOpts [data-v={lv}]'); pg.click(f'#diffOpts [data-v={sp}]'); pg.click('#startBtn'); pg.wait_for_timeout(150)
            L = pg.evaluate("__pp.G.letters"); drums = pg.eval_on_selector_all('.drum', 'e=>e.map(x=>x.dataset.c)')
            check(L==LV[lv] and drums==L and pg.evaluate("__pp.G.diff")==sp, f'{lv}/{sp} 鼓 {drums}')
            check(all(('red' if c in REDS else 'blue') in pg.get_attribute(f'.drum[data-c={c}]','class') for c in L), f'{lv}/{sp} 紅藍正確')
            pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    check(pg.evaluate("JSON.parse(localStorage['pumpum.prefs'])") == {'level':'sshx','diff':'fast','song':0,'sym':'py','custom':[]}, '記住關卡與難度')
    pg.reload(); pg.wait_for_timeout(500)
    check(pg.get_attribute('#levelOpts [data-v=sshx]','aria-pressed')=='true' and pg.get_attribute('#diffOpts [data-v=fast]','aria-pressed')=='true', '重開後還在')
    check(not errs, '沒有錯誤 %s'%errs)

    print('== 選歌：3 難度 × 3 首，打擊點貼著節奏')
    info = pg.evaluate("__pp.SONGS.map(s=>({id:s.id,bpm:s.bpm,n:s.mel.length,bad:s.mel.some(x=>!/^[0-9][0-9]?$/.test(x))}))")
    check(len(info)==6, '6 首歌，每個難度都能選')
    ids = [s['id'] for s in info]; check(len(set(ids))==6, '6 首都不同')
    check(all(s['n']==16 and not s['bad'] for s in info), '旋律每首 16 拍、格式正確')
    bp = [s['bpm'] for s in info]; check(len(set(bp))==6, '每首速度不同 %s'%bp)
    for d in ('slow','normal','fast'):
        for si in range(6):
            r = pg.evaluate("""([d,si]) => { const so=__pp.songOf(d,si), beat=60/so.bpm, res=[];
               for (let k=0;k<60;k++){ const n=__pp.buildChart(['b','p','d','t'],d,si);
                 res.push(n.every((x,i)=>{ const q=x.t/beat, r=Math.round(q*2)/2; if(Math.abs(q-r)>1e-6) return false;
                   if(r%1===0) return true; return d!=='slow' && so.mel[Math.floor(r)%16].length>1 })) }
               return res }""", [d, si])
            check(all(r), f'{d}{si+1} 每個音符都在拍上、半拍只在旋律有半拍音的地方')
    cnt = {d: pg.evaluate("d=>__pp.buildChart(['b','p'],d,0).length", d) for d in ('slow','normal','fast')}
    for d in ('slow','normal','fast'):
        for si in range(6):
            pg.click(f'#diffOpts [data-v={d}]'); pg.click(f'#songOpts [data-v="{si}"]'); pg.click('#startBtn'); pg.wait_for_timeout(120)
            bpm = pg.evaluate("__pp.G.song.bpm"); check(abs(60/pg.evaluate("__pp.G.beat")-bpm)<1e-6 and pg.evaluate("__pp.G.song.id")==info[si]['id'], f'{d}{si+1} 開始時用對的歌 {bpm} bpm')
            pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    check(pg.evaluate("JSON.parse(localStorage['pumpum.prefs']).song")==5, '記住選的歌')
    pg.click('#diffOpts [data-v=slow]'); names = pg.eval_on_selector_all('#songOpts .opt','e=>e.map(x=>x.textContent)')
    check(len(names)==6 and '廟會出發' in names[0] and '♩' not in ''.join(names), '換難度，6 首歌都還在 %s'%names)
    pg.evaluate("window.__beats=[]"); pg.click('#startBtn'); pg.wait_for_timeout(100)
    check(pg.evaluate("__pp.G.diff")=='slow', '簡單難度')
    pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    # 舊版存檔（只有 speed）要接得起來
    pg.evaluate("localStorage['pumpum.prefs']=JSON.stringify({level:'dt',speed:'fast',voice:false})"); pg.reload(); pg.wait_for_timeout(400)
    check(pg.get_attribute('#diffOpts [data-v=fast]','aria-pressed')=='true' and pg.get_attribute('#songOpts [data-v="0"]','aria-pressed')=='true', '舊存檔 speed → 難度')
    pg.evaluate("localStorage['pumpum.prefs']=JSON.stringify({level:'dt',diff:'zzz',song:6,voice:true})"); pg.reload(); pg.wait_for_timeout(400)
    check(pg.get_attribute('#diffOpts [data-v=normal]','aria-pressed')=='true' and pg.get_attribute('#songOpts [data-v="0"]','aria-pressed')=='true', '壞存檔回到預設')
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
    check(len(a)==1 and a[0]['d']['game']=='pumpum' and a[0]['d']['level']=='bp_normal1' and len(u)==1 and u[0]['d']['score']==g['s'], '遊玩紀錄開始與結束')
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

    print('== 唸出聲音：播你錄的音（敲下去立刻播）')
    SAY = {'b':'波','p':'坡','d':'搭','t':'他','g':'哥','k':'科'}
    SPY = """(()=>{window.__plays=[];window.__to=[];
      const st=AudioBufferSourceNode.prototype.start; AudioBufferSourceNode.prototype.start=function(){ if(this.buffer&&this.buffer.letter) window.__plays.push(this.buffer.letter); return st.apply(this,arguments) };
      const cn=AudioNode.prototype.connect; AudioNode.prototype.connect=function(t){ if(this.__voice) window.__to.push(t&&t.constructor&&t.constructor.name); return cn.apply(this,arguments) };})()"""
    def hit(pg, off=0, wrong=False):
        c = pg.evaluate("([o])=>{const n=__pp.G.notes.find(x=>!x.done); __pp.G.t0 = performance.now()/1000 - (n.t+o); return n.c}", [off])
        pg.keyboard.press(('p' if c=='b' else 'b') if wrong else c); return c
    b, pg, errs = fresh(p, extra_init=SPY)
    pg.click('#startBtn'); pg.wait_for_timeout(500)
    check(pg.evaluate("__pp.voiceReady()")==''.join(sorted(['b','p','d','t','g','k','j','q','x','zh','ch','sh','z','c','s'])), '十五個錄音都載入了')
    ok8 = True
    for i in range(8):                      # 前 8 顆有 b 也有 p：每次都要播剛敲的那個字母
        pg.evaluate("window.__plays=[]; window.__spoken=[]"); c = hit(pg)
        ok8 = ok8 and pg.evaluate("__plays")==[c] and pg.evaluate("__spoken")==[]
    check(ok8, '敲對播的是剛敲的字母（b、p 都測），沒有用語音合成')
    pg.evaluate("window.__plays=[]"); hit(pg, .12); check(len(pg.evaluate("__plays"))==1, '稍晚也播')
    pg.evaluate("window.__plays=[]"); hit(pg, 0, True); check(pg.evaluate("__plays")==[] and pg.evaluate("__spoken")==[], '敲錯不播')
    pg.evaluate("window.__plays=[]"); hit(pg, -.6); pg.keyboard.press('d'); check(pg.evaluate("__plays")==[], '沒敲中、不在這關的鍵不播')
    pg.evaluate("window.__plays=[]; window.__to=[]"); pg.click('#hgMute')
    c = hit(pg); check(pg.evaluate("__plays")==[c] and pg.evaluate("__to")==['AudioDestinationNode'], '靜音後還是播，且直接接喇叭、不經靜音的總音量 %s'%pg.evaluate("__to"))
    pg.click('#hgMute')
    pg.evaluate("window.__plays=[]"); c = hit(pg); pg.keyboard.press(c); check(pg.evaluate("__plays")[0]==c, '連續敲不出錯')
    pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    check(pg.query_selector('#voiceOpts') is None, '沒有「唸出聲音」開關')
    pg.evaluate("localStorage['pumpum.prefs']=JSON.stringify({level:'bp',voice:false})"); pg.reload(); pg.wait_for_timeout(400)
    start = pg.inner_text('#startScreen'); check('跟著節奏' not in start and '跑到圓圈' not in start and '⌨' in start, '說明拿掉、按鍵提示保留')
    pg.click('#startBtn'); pg.wait_for_timeout(400); pg.evaluate("window.__plays=[]"); c = hit(pg)
    check(pg.evaluate("__plays")==[c], '以前關掉聲音的存檔，現在照樣會唸')
    check(not errs, '沒有錯誤 %s'%errs); b.close()

    print('== 唸出聲音：錄音載入失敗時改用語音合成（備案）')
    SAY_RATE = {'slow':.45,'normal':.65,'fast':.85}
    for rate, val in SAY_RATE.items():
        b, pg, errs = fresh(p, settings={'v':1,'script':'trad','lang':'es','phon':'pinyin','rate':rate},
                            extra_init="BaseAudioContext.prototype.decodeAudioData=function(){return Promise.reject(new Error('x'))}")
        pg.click('#startBtn'); pg.wait_for_timeout(300); check(pg.evaluate("__pp.voiceReady()")=='', f'{rate} 錄音沒載入')
        pg.evaluate("window.__spoken=[]"); c = hit(pg); sp = pg.evaluate("__spoken")
        check(len(sp)==1 and sp[0]['text']==SAY[c] and sp[0]['lang']=='zh-TW' and sp[0]['rate']==val, f'{rate} 改唸「{SAY[c]}」速度 {val} %s'%sp)
        pg.evaluate("window.__spoken=[]"); hit(pg, 0, True); check(pg.evaluate("__spoken")==[], f'{rate} 敲錯不唸')
        check(not errs, '沒有錯誤 %s'%errs); b.close()
    for letter, w in SAY.items():
        b, pg, errs = fresh(p); pg.evaluate("window.__spoken=[]"); pg.evaluate("c=>__pp.say(c)", letter)
        sp = pg.evaluate("__spoken"); check(len(sp)==1 and sp[0]['text']==w, f'{letter} 備案唸「{w}」'); b.close()

    print('== 找不到中文語音的提示')
    for name, voices, hint, exp in (('只有粵語', "[{lang:'yue-HK',name:'Y'},{lang:'zh-HK',name:'H'}]", True, None),
                                    ('粵語＋台灣', "[{lang:'yue-HK',name:'Y'},{lang:'zh-TW',name:'TW'}]", False, 'TW'),
                                    ('普通話', "[{lang:'cmn-Hans-CN',name:'CMN'}]", False, 'CMN')):
        b2, pg2, errs2 = fresh(p, wait=2200, extra_init="(()=>{const v=%s;speechSynthesis.getVoices=()=>v;const sp=speechSynthesis.speak;speechSynthesis.speak=u=>{window.__voices=(window.__voices||[]);window.__voices.push(u.voice&&u.voice.name||null);return sp(u)}})()" % voices)
        check(pg2.is_visible('#hgVoiceHint')==hint, name+' 找不到中文語音提示＝%s'%hint)
        if exp:
            pg2.evaluate("__pp.say('b')"); check(pg2.evaluate("__voices")==[exp], name+' 備案選到 %s（不選粵語）'%exp)
        b2.close()

    print('== 暱稱（一定要填）')
    b, pg, errs = fresh(p, name=None)
    off = lambda: pg.evaluate("document.getElementById('startBtn').disabled")
    check(off() and '請先輸入暱稱' in txt(pg,'#nickHint'), '沒填暱稱不能開始')
    pg.fill('#nick','   '); check(off(), '只有空白也不能開始')
    pg.focus('#nick'); pg.keyboard.type('bpbp'); check(pg.input_value('#nick').endswith('bpbp') and pg.evaluate("__pp.state")=='menu', '打字時字母鍵不會被當成敲鼓')
    pg.fill('#nick','  小  明  '); check(not off() and txt(pg,'#nickHint')=='' and pg.evaluate("localStorage['pumpum.name']")=='小 明', '填了就能開始、整理空白後記住')
    pg.fill('#nick','一'*20); check(len(pg.input_value('#nick'))==14, '最多 14 個字')
    pg.fill('#nick','Ana'); pg.reload(); pg.wait_for_timeout(500); check(pg.input_value('#nick')=='Ana' and not off(), '重開還在')
    pg.fill('#nick',''); check(off(), '清掉又不能開始')
    check(not errs, '沒有錯誤 %s'%errs); b.close()

    print('== 排行榜（三個難度、不分歌）')
    b, pg, errs = fresh(p, name='Ana')
    pg.click('#lbBtn'); pg.wait_for_timeout(300)
    check(pg.is_visible('#lbScreen') and pg.locator('#lbTabs .opt').count()==3 and '還沒有成績' in txt(pg,'#lbList'), '開始頁面可以看，三個榜，空榜有提示')
    pg.click('#lbBack'); check(pg.is_visible('#startScreen'), '返回開始頁面')
    def play(d, si, hits):
        pg.click(f'#diffOpts [data-v={d}]'); pg.click(f'#songOpts [data-v="{si}"]'); pg.click('#startBtn')
        for _ in range(hits):
            pg.evaluate("(()=>{const n=__pp.G.notes.find(x=>!x.done); __pp.G.t0=performance.now()/1000-n.t; __pp.press(n.c)})()")
        s = pg.evaluate("__pp.G.score"); skip(pg); pg.wait_for_timeout(300); return s
    key = 'pumpum_boards/fast/entries/UID1'
    s1 = play('fast', 2, 5); row = pg.evaluate("k=>window.__db[k]", key)
    check(s1>0 and row=={'updatedAt':'SERVER_TS','name':'Ana','score':s1,'level':'bp','song':'s3'}, '結算上傳到困難榜 %s'%row)
    check('已上榜' in txt(pg,'#lbMsg'), '顯示已上榜')
    plays = [o for o in ops(pg) if o['p']=='plays' or o['p'].startswith('plays/')]
    check(any(o['d'].get('name')=='Ana' for o in plays), '遊玩紀錄帶暱稱 %s'%plays[:2])
    pg.click('#resBoardBtn'); pg.wait_for_timeout(300)
    check(pg.get_attribute('#lbTabs [data-v=fast]','aria-pressed')=='true' and 'Ana' in txt(pg,'#lbList') and f'{s1:,}' in txt(pg,'#lbList') and pg.locator('#lbList tr.me').count()==1, '結算畫面看榜：停在這局的難度、自己那列標出來')
    pg.click('#lbTabs [data-v=slow]'); pg.wait_for_timeout(300); check('還沒有成績' in txt(pg,'#lbList'), '別的難度是另一個榜')
    pg.click('#lbBack'); check(pg.is_visible('#resultScreen'), '返回結算畫面'); pg.click('#menuBtn')
    s2 = play('fast', 0, 2); check(s2<s1 and pg.evaluate("k=>window.__db[k].score", key)==s1 and f'{s1:,}' in txt(pg,'#lbMsg'), '分數較低不覆蓋，顯示最好成績'); pg.click('#menuBtn')
    s3 = play('fast', 1, 9); check(s3>s1 and pg.evaluate("k=>[window.__db[k].score,window.__db[k].song]", key)==[s3,'s2'], '換一首歌分數更高＝同一個榜更新'); pg.click('#menuBtn')
    for d in ('slow','normal'):
        s = play(d, 0, 3); check(pg.evaluate("k=>window.__db[k].score", f'pumpum_boards/{d}/entries/UID1')==s, d+' 榜寫入'); pg.click('#menuBtn')
    n = len([o for o in ops(pg) if o['p'].startswith('pumpum_boards')]); play('normal', 0, 0)
    check(len([o for o in ops(pg) if o['p'].startswith('pumpum_boards')])==n and txt(pg,'#lbMsg')=='', '0 分不上傳'); pg.click('#menuBtn')
    pg.evaluate("""()=>{for(let i=0;i<14;i++) window.__db['pumpum_boards/slow/entries/X'+i]={name:i?'玩家'+i:'<img src=x onerror=window.__x=1>',score:90000-i,level:i%2?'custom':'dt',song:'s1'}}""")
    pg.click('#diffOpts [data-v=slow]'); pg.click('#lbBtn'); pg.wait_for_timeout(300)
    check(pg.locator('#lbList tr').count()==10 and '<img' in txt(pg,'#lbList') and not pg.evaluate("window.__x||0") and '自選' in txt(pg,'#lbList') and 'd / t' in txt(pg,'#lbList'), '只列前 10 名、名字不會被當成網頁碼、顯示讀音組')
    check(not errs, '沒有錯誤 %s'%errs); b.close()
    b, pg, errs = fresh(p, name='Ana', extra_init="window.__uid='U9'")
    b.close()
    b = p.chromium.launch(args=['--no-sandbox']); pg = b.new_page(); pg.add_init_script(FAKE_SPEECH + ";localStorage.setItem('pumpum.name','Ana')")
    pg.route('**/*', lambda r: r.fulfill(path=INDEX, content_type='text/html; charset=utf-8') if r.request.url.startswith(HTML) else r.abort()); pg.goto(HTML); pg.wait_for_timeout(1200)
    pg.click('#lbBtn'); pg.wait_for_timeout(800); check('讀不到排行榜' in txt(pg,'#lbList'), '沒網路：排行榜顯示讀不到')
    pg.click('#lbBack'); pg.click('#startBtn'); pg.wait_for_function("__pp.state==='play'", timeout=15000)
    pg.evaluate("(()=>{const n=__pp.G.notes[0]; __pp.G.t0=performance.now()/1000-n.t; __pp.press(n.c)})()"); skip(pg); pg.wait_for_timeout(800)
    check('上傳失敗' in txt(pg,'#lbMsg') and pg.is_visible('#againBtn'), '沒網路：照樣能玩，提示上傳失敗')
    b.close()

    print('== 靜音')
    b, pg, errs = fresh(p)
    pg.click('#hgMute'); check(pg.evaluate("localStorage['hg.mute.pumpum']")=='1' and pg.inner_text('#hgMute')=='🔇', '靜音並記住')
    pg.reload(); pg.wait_for_timeout(400); check(pg.inner_text('#hgMute')=='🔇', '重開還是靜音')
    pg.click('#startBtn'); pg.wait_for_timeout(4000); check(pg.is_visible('#hgMute') and not errs, '遊戲中也有靜音鈕'); b.close()

    print('== 四聖獸與背景')
    NAMES = ['青龍', '朱雀', '白虎', '玄武']
    b, pg, errs = fresh(p)
    check(pg.evaluate("__pp.BEASTS.length")==4 and pg.evaluate("Object.values(__pp.IMG).every(o=>Object.values(o).length==4&&Object.values(o).every(i=>i.complete&&i.naturalWidth>0))"), '4 組 × (待機、左手、右手、背景) 16 張圖都載入')
    check(pg.evaluate("__pp.frameSide()")=='idle', '還沒開始＝待機'); b.close()
    for i, nm in enumerate(NAMES):
        b, pg, errs = fresh(p, extra_init="window.__forceBeast=%d" % i)
        pg.click('#startBtn'); pg.wait_for_timeout(300)
        check(pg.evaluate("__pp.G.beast")==i and pg.evaluate("__pp.beast")==i, f'{nm}：這局用第 {i+1} 組')
        pg.evaluate("__pp.G.t0 = performance.now()/1000 - 3"); pg.wait_for_timeout(150)
        check(pg.evaluate("__pp.frameSide()")=='idle', f'{nm}：沒敲鼓時待機')
        px = pg.evaluate("(()=>{const c=document.getElementById('stage'),x=c.getContext('2d'),d=x.getImageData(4,4,1,1).data;const m=x.getImageData(Math.floor(c.width/2),Math.floor(c.height/2),1,1).data;return [[d[0],d[1],d[2]],[m[0],m[1],m[2]]]})()")
        check(px[0] != [233,239,230], f'{nm}：背景有畫出來 {px[0]}')
        pg.keyboard.press(pg.evaluate("__pp.G.letters.find(c=>'bdg'.includes(c))")); check(pg.evaluate("__pp.frameSide()")=='left', f'{nm}：敲紅鼓（左）＝左手敲下')
        pg.keyboard.press(pg.evaluate("__pp.G.letters.find(c=>'ptk'.includes(c))")); check(pg.evaluate("__pp.frameSide()")=='right', f'{nm}：敲藍鼓（右）＝右手敲下')
        pg.wait_for_timeout(300); check(pg.evaluate("__pp.frameSide()")=='idle', f'{nm}：0.3 秒後回到待機')
        pg.keyboard.press(pg.evaluate("__pp.G.letters.find(c=>'bdg'.includes(c))")); pg.click('#pauseBtn')
        pg.wait_for_timeout(300); check(not errs, f'{nm}：沒有程式錯誤'); b.close()
    b, pg, errs = fresh(p)
    seen, prev, repeat = set(), pg.evaluate("__pp.beast"), 0
    for k in range(24):
        pg.click('#startBtn'); cur = pg.evaluate("__pp.G.beast"); seen.add(cur); repeat += (cur == prev); prev = cur
        pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    check(seen == {0,1,2,3}, f'隨機：24 局四組都出現過 {sorted(seen)}')
    check(repeat == 0, '隨機：不會連續兩局同一組')
    pg.click('#startBtn'); b0 = pg.evaluate("__pp.G.beast"); skip(pg)
    check(pg.evaluate("__pp.state")=='result' and pg.evaluate("__pp.G.beast")==b0 and pg.evaluate("__pp.frameSide()")=='idle', '結算畫面還是同一組、待機'); b.close()


    print('== 拼音／注音顯示')
    b, pg, errs = fresh(p)
    check(pg.evaluate("__pp.prefs.sym")=='py' and pg.inner_text('.drum >> nth=0')=='b', '預設拼音')
    check(pg.is_visible('#symOpts') and pg.locator('#symOpts .opt').count()==2, '設定有拼音／注音兩個選項')
    pg.click('#levelOpts [data-v=sshx]'); pg.click('#symOpts [data-v=zy]')
    shown = pg.eval_on_selector_all('.drum','e=>e.map(x=>x.dataset.c+":"+x.textContent)')
    check(len(shown)==2 and all(x.split(':')[1]==ZH[x.split(':')[0]] for x in shown), '鼓上改成注音 %s'%shown)
    check('ㄅ / ㄆ' in txt(pg,'#levelOpts [data-v=bp]') and 'ㄉ / ㄊ' in txt(pg,'#levelOpts [data-v=dt]') and 'ㄍ / ㄎ' in txt(pg,'#levelOpts [data-v=gk]') and 'ㄐ / ㄑ' in txt(pg,'#levelOpts [data-v=jq]') and 'ㄗ / ㄓ' in txt(pg,'#levelOpts [data-v=zzh]') and txt(pg,'#levelOpts [data-v=sshx]').startswith('ㄙ / ㄕ') and 'ㄒ' not in txt(pg,'#levelOpts [data-v=sshx]'), '關卡名稱改成注音')
    check('⌨' in txt(pg,'.note') and 'ㄙN' in txt(pg,'.note') and 'ㄕG' in txt(pg,'.note') and 'ㄒV' not in txt(pg,'.note') and '拼音跑' not in txt(pg,'.note'), '按鍵提示改成注音鍵位')
    check(pg.evaluate("JSON.parse(localStorage['pumpum.prefs']).sym")=='zy', '記住選注音')
    pg.reload(); pg.wait_for_timeout(500)
    check(pg.evaluate("__pp.prefs.sym")=='zy' and pg.inner_text('#symOpts [aria-pressed=true]').startswith('注音'), '重新整理後還是注音')
    for lv, pair in LV.items():
        pg.click(f'#levelOpts [data-v={lv}]'); pg.click('#startBtn'); pg.wait_for_timeout(200)
        for c in pair:
            pg.evaluate("([c])=>{const n=__pp.G.notes.find(x=>!x.done); n.c=c; __pp.G.t0=performance.now()/1000-n.t}", [c])
            before = pg.evaluate("__pp.G.perfect+__pp.G.good"); pg.keyboard.press(ZK[c])
            check(pg.evaluate("__pp.G.perfect+__pp.G.good")-before==1, f'{lv} 關：注音鍵 {ZK[c]} 敲 {ZH[c]} 命中')
        pg.evaluate("(()=>{const n=__pp.G.notes.find(x=>!x.done); __pp.G.t0=performance.now()/1000-n.t})()")
        s0 = pg.evaluate("__pp.G.perfect+__pp.G.good+__pp.G.miss"); pg.keyboard.press(PYK(pair[0]))
        check(pg.evaluate("__pp.G.perfect+__pp.G.good+__pp.G.miss")==s0, f'{lv} 關：注音版按拼音字母 {PYK(pair[0])} 沒作用')
        skip(pg); check(all(ZH[c] in txt(pg,'#letterTable') for c in pair), f'{lv} 關：結算字母列是注音')
        pg.click('#menuBtn')
    pg.click('#symOpts [data-v=py]'); pg.wait_for_timeout(100)
    check(set(pg.eval_on_selector_all('.drum','e=>e.map(x=>x.textContent)'))<=set(ZH) and '⌨' in txt(pg,'.note') and 'ㄙ' not in txt(pg,'.note'), '切回拼音：鼓與按鍵提示都換回來')
    # 拼音版電腦鍵盤：z/zh、c/ch、s/sh 的 h 鍵 ＝ 第二個音，其他音按自己的字母
    for lv, pair in LV.items():
        pg.click(f'#levelOpts [data-v={lv}]'); pg.click('#startBtn'); pg.wait_for_timeout(200)
        for c in pair:
            pg.evaluate("([c])=>{const n=__pp.G.notes.find(x=>!x.done); n.c=c; __pp.G.t0=performance.now()/1000-n.t}", [c])
            before = pg.evaluate("__pp.G.perfect+__pp.G.good"); pg.keyboard.press(PYK(c))
            check(pg.evaluate("__pp.G.perfect+__pp.G.good")-before==1, f'{lv} 關：拼音鍵 {PYK(c)} 敲 {c} 命中')
        skip(pg); pg.click('#menuBtn')
    check(not errs, '沒有程式錯誤 %s'%errs); b.close()


    print('== 九宮格與自選（真的點按鈕、真的按鍵盤）')
    b, pg, errs = open_page(p, width=1100, height=950)
    cols = pg.eval_on_selector_all('#levelOpts .opt', 'e=>new Set(e.map(x=>Math.round(x.getBoundingClientRect().x))).size')
    check(cols == 3 and not pg.is_visible('#customBox'), '讀音選項是 3 欄；沒選自選時不出現挑音面板')
    pg.click('#levelOpts [data-v=custom]')
    check(pg.is_visible('#customBox') and pg.locator('#pickOpts .opt').count() == 15 and pg.is_disabled('#startBtn') and pg.locator('.drum').count() == 0, '自選：15 個音，還沒挑不能開始')
    pg.click('#pickOpts [data-v=sh]'); check(pg.is_disabled('#startBtn'), '只挑一個還不能開始')
    pg.click('#pickOpts [data-v=b]')
    d = pg.eval_on_selector_all('.drum', 'e=>e.map(x=>x.dataset.c+":"+x.classList[1])')
    check(d == ['sh:red', 'b:blue'] and not pg.is_disabled('#startBtn'), f'先挑的是紅鼓、後挑的是藍鼓 {d}')
    k = txt(pg, '#pickKeys'); check('sh（紅鼓）按 h' in k and 'b（藍鼓）按 b' in k and '本來' not in k and 'tecla h' in k, f'一個 zh/ch/sh：說明按 h {k}')
    pg.click('#pickOpts [data-v=b]'); check(pg.is_disabled('#startBtn'), '再點一次取消')
    pg.click('#pickOpts [data-v=zh]')
    k = txt(pg, '#pickKeys'); check('sh（紅鼓）按 s' in k and 'zh（藍鼓）按 z' in k and '本來都按 h' in k and 'sh = s' in txt(pg, '.note >> nth=0'), f'兩個都按 h 的音：改按 s、z，有說明 {k}')
    pg.click('#pickOpts [data-v=x]')
    check(pg.evaluate("__pp.prefs.custom") == ['x'], '挑滿後點第三個＝重新挑')
    for pair, keys in [(['sh','zh'], ['s','z']), (['ch','zh'], ['c','z']), (['b','d'], ['b','d']), (['x','ch'], ['x','h'])]:
        for c in pg.evaluate("__pp.prefs.custom"): pg.click(f'#pickOpts [data-v={c}]')
        for c in pair: pg.click(f'#pickOpts [data-v={c}]')
        pg.click('#startBtn'); pg.wait_for_timeout(200)
        got = pg.evaluate("[__pp.G.level, __pp.G.letters, [...new Set(__pp.G.notes.map(n=>n.c))].sort()]")
        check(got == ['custom', pair, sorted(pair)], f'自選 {pair}：只出這兩個音')
        for c, key in zip(pair, keys):
            pg.evaluate("([c])=>{const n=__pp.G.notes.find(x=>!x.done); n.c=c; __pp.G.t0=performance.now()/1000-n.t}", [c])
            before = pg.evaluate("__pp.G.perfect+__pp.G.good"); pg.keyboard.press(key)
            check(pg.evaluate("__pp.G.perfect+__pp.G.good") - before == 1, f'自選 {pair}：鍵盤 {key} 敲 {c} 命中')
        skip(pg); check(all(c in txt(pg, '#letterTable') for c in pair) and txt(pg, '#lvName').strip() == ' / '.join(pair), f'自選 {pair}：結算和左上角正確')
        pg.click('#menuBtn')
    pg.reload(); pg.wait_for_timeout(500)
    check(pg.evaluate("[__pp.prefs.level, __pp.prefs.custom]") == ['custom', ['x','ch']] and not pg.is_disabled('#startBtn'), '重新整理後記得上次的自選')
    pg.click('#symOpts [data-v=zy]')
    k = txt(pg, '#pickKeys'); check('ㄒ（紅鼓）按 V' in k and 'ㄔ（藍鼓）按 T' in k, f'注音版自選說明注音鍵位 {k}')
    pg.click('#startBtn'); pg.wait_for_timeout(200)
    pg.evaluate("(()=>{const n=__pp.G.notes.find(x=>!x.done); n.c='x'; __pp.G.t0=performance.now()/1000-n.t})()")
    before = pg.evaluate("__pp.G.perfect+__pp.G.good"); pg.keyboard.press('v')
    check(pg.evaluate("__pp.G.perfect+__pp.G.good") - before == 1, '注音版自選：V 敲 ㄒ 命中')
    skip(pg); pg.click('#menuBtn'); pg.click('#symOpts [data-v=py]'); pg.click('#levelOpts [data-v=bp]')
    check(not pg.is_visible('#customBox') and pg.eval_on_selector_all('.drum', 'e=>e.map(x=>x.dataset.c)') == ['b','p'], '換回一般組合，面板收起')
    check(not errs, '沒有程式錯誤 %s' % errs); b.close()

    print('== 節奏對齊小節、聲音延遲補償、角色前面的鼓')
    b, pg, errs = fresh(p)
    r = pg.evaluate("""() => { const out = []; for (const d of ['slow','normal','fast']) for (let si = 0; si < 6; si++) { const beat = 60 / __pp.songOf(d, si).bpm;
      for (let k = 0; k < 40; k++) { const n = __pp.buildChart(['b','p'], d, si); let last = -9, bad = 0, groups = 0, onGrid = true;
        n.forEach(x => { const u = x.t / beat; if (Math.abs(u * 2 - Math.round(u * 2)) > 1e-6) onGrid = false;
          if (x.t - last > beat * 1.5) { groups++; if (Math.abs(u / 4 - Math.round(u / 4)) > 1e-6) bad++; } last = x.t; });
        out.push({ bad, groups, onGrid, head: n.slice(0, 8).map(x => x.c).join('') }); } } return out; }""")
    check(all(x['bad'] == 0 for x in r), f'每一組音符都從小節第 1 拍開始（6 首歌 × 40 次，共 {sum(x["groups"] for x in r)} 組）')
    check(all(x['onGrid'] for x in r) and all(x['head'] == 'bbbbpppp' for x in r), '音符都在拍子（或半拍）上，開頭還是 bbbb pppp')
    b.close()
    for lat in (0, .12, .3):
        b, pg, errs = open_page(p, wait=400, extra_init="window.__lat=%s;Object.defineProperty(AudioContext.prototype,'outputLatency',{get(){return window.__lat}});window.__st=[];const _s=OscillatorNode.prototype.start;OscillatorNode.prototype.start=function(w){window.__st.push({p:performance.now()/1000,a:this.context.currentTime,w:w});return _s.apply(this,arguments)}" % lat)
        pg.click('#startBtn'); pg.wait_for_timeout(5200)
        ph = pg.evaluate("""() => { const G = __pp.G, beat = G.beat; return __st.filter(x => x.p > G.t0 - .1).map(x => { const au = x.p + (x.w - x.a) + (window.__lat || 0) + (AudioContext.prototype.hasOwnProperty('baseLatency') ? 0 : 0); const u = ((au - G.t0) / beat) % 1; return Math.min(u, 1 - u) * beat; }) }""")
        ok = [x for x in ph if x < .03 or abs(x - .0) < .03]
        check(len(ph) > 3, f'延遲 {lat}s：有排到音樂（{len(ph)} 個聲音）')
        check(sum(1 for x in ph if x < .03) >= len(ph) * .5, f'延遲 {lat}s：聽到的重拍落在拍子上（誤差 < 30ms）{[round(x,3) for x in ph[:6]]}')
        b.close()
    b, pg, errs = fresh(p, width=390, height=844, wait=500)
    pg.click('#startBtn'); pg.wait_for_timeout(500)
    from PIL import Image; import io
    im = Image.open(io.BytesIO(pg.screenshot())).convert('RGB'); W_, H_ = im.size
    reds = sum(1 for y in range(300, 415) if (lambda c: c[0] > 150 and c[1] < 90 and c[2] < 90)(im.getpixel((W_ // 2 - 60, y))))
    check(reds > 8, f'角色前面有一面紅色的鼓（鼓身紅色像素 {reds}）')
    check(not errs, '沒有程式錯誤 %s' % errs); b.close()


    print('== 歌曲進度條、過關條標示、20 連擊煙火')
    b, pg, errs = fresh(p)
    w = lambda: float(pg.evaluate("document.getElementById('songFill').style.width").rstrip('%'))
    check(w() == 0 and pg.is_visible('#songBar') and pg.is_visible('#gaugeTag') and '過關' in txt(pg, '#gaugeTag'), '選單：有歌曲進度條（空的）、過關條上有「過關」標示')
    pg.click('#startBtn'); pg.wait_for_timeout(300)
    check(w() == 0, '倒數時歌曲進度是 0')
    pg.evaluate("__pp.G.t0 = performance.now()/1000 - __pp.G.end / 2"); pg.wait_for_timeout(150)
    check(45 <= w() <= 56, '過一半時間，歌曲進度約一半 %s' % w())
    check(float(pg.evaluate("document.getElementById('gaugeFill').style.width").rstrip('%')) < 10, '過關條（魂條）跟歌曲進度分開：沒敲到就不會跟著長')
    pg.evaluate("__pp.G.t0 = performance.now()/1000 - __pp.G.end + .05"); pg.wait_for_timeout(300)
    check(__import__('math').isclose(w(), 100, abs_tol=.5), '歌曲播完＝進度條滿格（結束時）%s' % w())
    pg.click('#againBtn'); pg.wait_for_timeout(200); check(w() == 0, '再玩一次：歌曲進度歸零')
    def hit_with_combo(c0):
        return pg.evaluate("""c0 => { const G = __pp.G, n = G.notes.find(x => !x.done); G.t0 = performance.now()/1000 - n.t; G.combo = c0; G.fx = [];
          __pp.press(n.c); return { combo: G.combo, booms: G.fx.filter(f => f.type === 'boom').map(f => f.color) }; }""", c0)
    r10 = hit_with_combo(9); check(r10['combo'] == 10 and r10['booms'] == [], '10 連擊：不再放煙火')
    r19 = hit_with_combo(19); check(r19['combo'] == 20 and len(r19['booms']) == 5 and len(set(r19['booms'])) == 5, '20 連擊：放 5 朵不同顏色的煙火 %s' % r19['booms'])
    r39 = hit_with_combo(39); check(r39['combo'] == 40 and len(r39['booms']) == 5, '40 連擊：再放一次')
    r5 = hit_with_combo(4); check(r5['booms'] == [], '5 連擊：沒有煙火')
    pg.evaluate("(()=>{const G=__pp.G; G.combo=19; G.fx=[]; const n=G.notes.find(x=>!x.done); G.t0=performance.now()/1000-n.t; __pp.press(n.c)})()"); pg.wait_for_timeout(500)
    from PIL import Image; import io
    im = Image.open(io.BytesIO(pg.screenshot())).convert('RGB'); cols = set()
    for x in range(0, im.size[0], 3):
        for y in range(90, 400, 3):
            r_, g_, b_ = im.getpixel((x, y))
            if r_ > 235 and 60 < g_ < 110 and b_ < 90: cols.add('red')
            if r_ > 235 and g_ > 190 and b_ < 110: cols.add('yellow')
            if g_ > 210 and r_ < 150 and 140 < b_ < 190: cols.add('green')
            if b_ > 235 and r_ < 140 and g_ > 170: cols.add('blue')
    check(len(cols) >= 3, f'20 連擊時畫面上真的出現多種顏色的煙火 {sorted(cols)}')
    check(not errs, '沒有程式錯誤 %s' % errs); b.close()

    print('== 版面')
    for w,h in ((320,568),(360,620),(390,750),(768,1000),(1280,720),(844,390)):
        b, pg, errs = fresh(p, width=w, height=h, wait=400)
        check(pg.evaluate("document.documentElement.scrollHeight<=innerHeight && document.documentElement.scrollWidth<=innerWidth"), f'{w}x{h} 整頁不捲動')
        pg.locator('#startBtn').scroll_into_view_if_needed(); pg.click('#levelOpts [data-v=sshx]'); pg.click('#startBtn'); pg.wait_for_timeout(200)
        boxes = [pg.locator('.drum').nth(i).bounding_box() for i in range(pg.locator('.drum').count())]
        inside = all(x['x']>=0 and x['y']>=0 and x['x']+x['width']<=w+1 and x['y']+x['height']<=h+1 for x in boxes)
        apart = all(a['x']+a['width']<=c['x']+1 or c['x']+c['width']<=a['x']+1 or a['y']+a['height']<=c['y']+1 or c['y']+c['height']<=a['y']+1 for i,a in enumerate(boxes) for c in boxes[i+1:])
        check(len(boxes)==2 and inside and apart, f'{w}x{h} 兩面鼓都在畫面內、不重疊 {round(boxes[0]["width"])}px')
        pg.screenshot(path=f'/tmp/v_{w}x{h}.png'); b.close()
    print('== 成績頁：按鈕同寬、電腦版放大')
    for w,h,z in ((320,568,1),(390,750,1),(844,390,1),(1280,720,1),(900,764,1),(900,765,1.22),(1494,785,1.22),(1366,768,1.22),(1440,899,1.22),(1500,900,1.45),(1920,960,1.45),(2560,1300,1.45),(768,1000,1)):
        b, pg, errs = fresh(p, width=w, height=h, wait=400)
        pg.click('#startBtn'); pg.evaluate("(()=>{const n=__pp.G.notes[0];__pp.G.t0=performance.now()/1000-n.t;__pp.press(n.c)})()"); skip(pg)
        pg.wait_for_function("__pp.state==='result'"); pg.wait_for_timeout(500)
        bx = [pg.locator('#'+i).bounding_box() for i in ('againBtn','resBoardBtn','shareBtn','menuBtn')]
        ws = [round(x['width']) for x in bx]
        check(max(ws)-min(ws)<=1 and abs(ws[0]-min(320*z, w-32))<=2, f'{w}x{h} 四顆按鈕同寬 {ws}（放大 {z}）')
        one = pg.evaluate("[...document.querySelectorAll('#resultScreen button')].map(e=>e.scrollWidth<=e.clientWidth+1)")
        check(all(one), f'{w}x{h} 按鈕文字沒有超出')
        sc = pg.evaluate("(()=>{const s=document.getElementById('resultScreen');return [s.scrollHeight,s.clientHeight,s.scrollWidth,s.clientWidth]})()")
        check(sc[2]<=sc[3]+1, f'{w}x{h} 沒有左右捲動 {sc}')
        if w>=900 and h>=720: check(sc[0]<=sc[1]+1, f'{w}x{h} 電腦版不用上下捲動 {sc}')
        pg.locator('#menuBtn').scroll_into_view_if_needed(); pg.click('#menuBtn'); check(pg.evaluate("__pp.state")=='menu' and not errs, f'{w}x{h} 按得到主選單 {errs}')
        pg.screenshot(path=f'/tmp/r_{w}x{h}.png'); b.close()
print('失敗', R.fails); sys.exit(1 if R.fails else 0)
