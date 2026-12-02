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
        for si in range(3):
            pg.click(f'#diffOpts [data-v={d}]'); pg.click(f'#songOpts [data-v="{si}"]'); pg.click('#startBtn')
            pg.wait_for_function("__pp.state==='play'",timeout=15000); pg.wait_for_timeout(100)
            r=pg.evaluate("""()=>{const G=__pp.G, sid=G.song.id, B=__pp.SONG_BEATS[sid]; const n=G.notes;
              const onBeat=n.every(x=>{ if(B.taps) return B.taps.some(t=>Math.abs(t-x.t)<1e-3); const i=B.beats.findIndex(t=>Math.abs(t-x.t)<1e-3); if(i>=0) return true; const j=B.beats.findIndex((t,k)=>k<B.beats.length-1&&Math.abs((t+B.beats[k+1])/2-x.t)<1e-3); return j>=0 && B.half[j]==='1' });
              return {real:!!G.real, sid, end:G.end, dur:B.dur, last:n[n.length-1].t, first:n[0].t, n:n.length, onBeat, srcs:0, bpm:G.real&&Math.round(60/G.beat)}}""")
            check(r['real'] and r['onBeat'] and r['last']<r['end']-1.5 and r['first']>=0, f"{d}{si+1} {r['sid']} 真歌：{r['n']} 個音符都在拍子上，首 {r['first']:.2f}s 末 {r['last']:.1f}s / 全長 {r['end']:.1f}s，{r['bpm']}bpm")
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
    smp=pg.evaluate("()=>Array.from(__pp.songBuf['f2'].getChannelData(0).slice(0,44100*6))") if 'f2' in pg.evaluate("Object.keys(__pp.songBuf)") else None
    if smp:
        import numpy as np, subprocess, wave
        subprocess.run(['ffmpeg','-y','-v','error','-i',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','songs','f2.mp3'),'-ac','1','-ar','44100','-t','6','/tmp/f2_44.wav'],check=True)
        w=wave.open('/tmp/f2_44.wav'); ref=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')/32768.
        x=np.array(smp); n=min(len(x),len(ref)); c=np.correlate(x[:n],ref[:n],'full'); lag=np.argmax(c)-(n-1)
        check(abs(lag)<=2, f'瀏覽器解碼和 ffmpeg 解碼的歌時間一致（差 {lag} 個取樣，約 {lag/44.1:.1f} 毫秒）')
    b.close()
srv.terminate()
print('失敗',R.fails); sys.exit(1 if R.fails else 0)
