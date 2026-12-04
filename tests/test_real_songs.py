"""真的歌（mp3）的測試：開本機網站讓遊戲載入 songs/，檢查打擊點都在分析出來的拍子上、播完會結算、瀏覽器解碼的歌時間沒有偏移。用法：python3 tests/test_real_songs.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, subprocess, time, os
from common import *
srv = subprocess.Popen(['python3','-m','http.server','8765'], cwd=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
common.HTML='http://localhost:8765/index.html'
orig=common.route
common.route=lambda r: r.continue_() if r.request.url.startswith('http://localhost:8765') else orig(r)
R=Runner(); check=R.check
with sync_playwright() as p:
    b,pg,errs=open_page(p,wait=1500)
    pg.wait_for_function("Object.keys(__pp.songBuf).length>=1",timeout=15000)
    check(True,'選單背景載入了預設歌 %s'%pg.evaluate("Object.keys(__pp.songBuf)"))
    for d in ('slow','normal','fast'):
        for si in range(6):
            pg.click(f'#diffOpts [data-v={d}]'); pg.click(f'#songOpts [data-v="{si}"]'); pg.click('#startBtn')
            pg.wait_for_function("__pp.state==='play'",timeout=15000); pg.wait_for_timeout(100)
            r=pg.evaluate("""()=>{const G=__pp.G, sid=G.song.id, B=__pp.SONG_BEATS[sid]; const n=G.notes;
              const onBeat=n.every(x=>{ if(B.taps) return B.taps.some(t=>Math.abs(t-x.t)<1e-3); const i=B.beats.findIndex(t=>Math.abs(t-x.t)<1e-3); if(i>=0) return true; const j=B.beats.findIndex((t,k)=>k<B.beats.length-1&&Math.abs((t+B.beats[k+1])/2-x.t)<1e-3); return j>=0 && B.half[j]==='1' });
              return {real:!!G.real, sid, end:G.end, dur:B.dur, last:n[n.length-1].t, first:n[0].t, n:n.length, onBeat, srcs:0, bpm:G.real&&Math.round(60/G.beat)}}""")
            check(r['real'] and r['onBeat'] and r['last']<r['end']-1.5 and r['first']>=0, f"{d}{si+1} {r['sid']} 真歌：{r['n']} 個音符都在拍子上，首 {r['first']:.2f}s 末 {r['last']:.1f}s / 全長 {r['end']:.1f}s，{r['bpm']}bpm")
            pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    b2,pg2,e2=open_page(p,wait=1500)
    pg2.wait_for_function("Object.keys(__pp.songBuf).length>=1",timeout=15000)
    pg2.click('#startBtn'); pg2.wait_for_function("__pp.state==='play'",timeout=5000)
    r=pg2.evaluate("({s:__pp.ac.state,a:__pp.G.sync.a})"); check(r['s']=='running' and r['a']>=.3 and not e2, f'剛開網頁第一局：聲音啟動後才開局 {r}')
    b2.close()
    # 輪播：一次看到 3 首，左右鍵可以捲動
    pg.click('#diffOpts [data-v=normal]'); pg.click('#songOpts [data-v="0"]'); pg.evaluate("document.getElementById('songOpts').scrollLeft=0"); pg.wait_for_timeout(300)
    vis=lambda: pg.evaluate("()=>{const b=document.getElementById('songOpts').getBoundingClientRect();return [...document.querySelectorAll('#songOpts .opt')].filter(e=>{const r=e.getBoundingClientRect();return r.left>=b.left-2&&r.right<=b.right+2}).map(e=>+e.dataset.v)}")
    v0=vis(); check(len(v0)==3, '輪播一次看到 3 首 %s'%v0)
    for _ in range(1): pg.click("#songR"); pg.wait_for_timeout(450)
    v1=vis(); check(v1[0]>v0[0], '按右鍵看到後面的歌 %s'%v1)
    pg.click('#songOpts [data-v="%d"]'%v1[-1]); pg.wait_for_timeout(250)
    check(pg.get_attribute('#songOpts [data-v="%d"]'%v1[-1],'aria-pressed')=='true' and vis()[0]==v1[0], '選歌後輪播不跳回去 %s'%vis())
    for _ in range(8):
        if pg.evaluate("document.getElementById('songL').disabled"): break
        pg.click('#songL'); pg.wait_for_timeout(450)
    check(pg.evaluate("document.getElementById('songL').disabled"), '捲到最左，左鍵停用')
    # 各難度打擊點數量
    for sid,i in (('s1',0),('s2',1)):
        c=[pg.evaluate("([d,i])=>{const id=__pp.SONGS[i].id;return __pp.buildChart(['b','p'],d,i,{...__pp.SONG_BEATS[id]}).length}",[d,i]) for d in ('slow','normal','fast')]
        print('  打擊點數',sid,c); check(c[0]<c[1]<=c[2],f'{sid} 難度越高音符越多 {c}')
    # 倒數：不再放悶音樂，整首歌只排一次、在倒數結束時開始
    pg.evaluate("""()=>{window.__src=[];const s=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(w,o,d){if(this.buffer&&this.buffer.duration>20)window.__src.push({w:w-this.context.currentTime,o,d});return s.apply(this,arguments)};const f=BaseAudioContext.prototype.createBiquadFilter;window.__lp=0;BaseAudioContext.prototype.createBiquadFilter=function(){const n=f.call(this);window.__lp++;return n}}""")
    ids=['s1','s2','s3','n1','n3','f1']
    for sid in ids:
        pg.click('#songOpts [data-v="%d"]'%ids.index(sid)); pg.evaluate("window.__src=[];window.__lp=0"); pg.click('#startBtn'); pg.wait_for_function("__pp.state==='play'",timeout=15000); pg.wait_for_timeout(200)
        r=pg.evaluate("({s:__src,lp:__lp})")
        check(len(r['s'])==1 and r['lp']==0 and 2.7<r['s'][0]['w']<=3.25 and r['s'][0]['o']==0, f"{sid} 倒數沒有悶音樂，歌在倒數後從頭播 {r['s']}")
        pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    first=pg.evaluate("({s1:__pp.SONG_BEATS.s1.taps[0],s2:__pp.SONG_BEATS.s2.taps[0]})")
    check(abs(first['s1']-.50)<1e-6 and abs(first['s2']-1.998)<1e-6, f'廟會出發、紅燈籠打擊點提早 0.22 秒 {first}')
    # 對時：音樂中途卡住 0.8 秒，畫面時間要跟著音樂，不能越差越多
    gap="()=>{const s=__pp.G.sync; return (performance.now()/1000-s.p)-(__pp.ac.currentTime-s.a)-s.fix}"
    pos="()=>__pp.now()-(__pp.ac.currentTime-__pp.G.sync.a-3.2)"
    pg.click('#startBtn'); pg.wait_for_function("__pp.state==='play'"); pg.wait_for_timeout(4000)
    p0=pg.evaluate(pos)
    pg.evaluate("__pp.ac.suspend()"); pg.wait_for_timeout(30)
    pg.evaluate("new Promise(r=>setTimeout(r,800))"); pg.wait_for_timeout(500)
    p1=pg.evaluate(pos); g=pg.evaluate(gap)
    check(pg.evaluate("__pp.ac.state")=='running' and abs(g)<=.05 and abs(p1-p0)<=.07, f'聲音暫停後自動恢復，畫面和音樂的差距 {p0:.3f} → {p1:.3f} 秒')
    pg.evaluate("()=>{const e=performance.now()+10; __pp.G.sync.p-=.5}"); pg.wait_for_timeout(200)
    check(abs(pg.evaluate(gap))<=.05 and abs(pg.evaluate("__pp.G.sync.fix"))>=.45, '音樂落後 0.5 秒 → 遊戲時間拉回來')
    pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    pg.click('#startBtn'); pg.wait_for_function("__pp.state==='play'"); pg.evaluate("__pp.G.t0=performance.now()/1000-.2"); pg.wait_for_timeout(150)
    check(pg.evaluate("__pp.G.say&&__pp.G.say.k")=='sayStart', '歌開始：人物說「一起跟著唸吧！」')
    pg.click('#pauseBtn'); pg.click('#pauseMenuBtn')
    # 整局跑完：歌播完進度滿格
    pg.click('#diffOpts [data-v=fast]'); pg.click('#songOpts [data-v="1"]'); pg.click('#startBtn'); pg.wait_for_function("__pp.state==='play'")
    pg.evaluate("__pp.G.t0 = performance.now()/1000 - (__pp.G.end-1)"); pg.wait_for_timeout(1800)
    check(pg.evaluate("__pp.state")=='result', '歌播完 → 結算')
    check(not errs,'沒有錯誤 %s'%errs)
    # 暫停／繼續會重新播歌
    pg.click('#againBtn'); pg.wait_for_function("__pp.state==='play'"); pg.wait_for_timeout(3600)
    pg.click('#pauseBtn'); pg.wait_for_timeout(100); pg.click('#resumeBtn'); pg.wait_for_timeout(200)
    check(pg.evaluate("__pp.state")=='play','暫停後繼續')
    # 瀏覽器解碼的歌 vs ffmpeg 解碼：確認第一拍沒有被偏移
    smp=pg.evaluate("()=>Array.from(__pp.songBuf['f1'].getChannelData(0).slice(0,44100*6))") if 'f1' in pg.evaluate("Object.keys(__pp.songBuf)") else None
    if smp:
        import numpy as np, subprocess, wave
        subprocess.run(['ffmpeg','-y','-v','error','-i',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','songs','f1.mp3'),'-ac','1','-ar','44100','-t','6','/tmp/f1_44.wav'],check=True)
        w=wave.open('/tmp/f1_44.wav'); ref=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')/32768.
        x=np.array(smp); n=min(len(x),len(ref)); c=np.correlate(x[:n],ref[:n],'full'); lag=np.argmax(c)-(n-1)
        check(abs(lag)<=2, f'瀏覽器解碼和 ffmpeg 解碼的歌時間一致（差 {lag} 個取樣，約 {lag/44.1:.1f} 毫秒）')
    b.close()
srv.terminate()
print('失敗',R.fails); sys.exit(1 if R.fails else 0)
