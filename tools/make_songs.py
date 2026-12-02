#!/usr/bin/env python3
"""把 9 首原始 mp3 壓小放進 songs/，並分析每首「真正的拍子位置」寫進 songs/beats.json。
用法：python3 tools/make_songs.py <原始mp3資料夾，檔名 s1.mp3 … f3.mp3>
想調某首的速度，改下面 SEED（每分鐘幾拍），重跑一次就好。"""
import os, sys, json, subprocess, wave
import numpy as np
from scipy.signal import butter, sosfilt, find_peaks

SEED = {'s1': 75, 's2': 76, 's3': 72, 'n1': 90, 'n2': 100, 'n3': 75, 'f1': 110, 'f2': 120, 'f3': 130}   # 每首大約每分鐘幾拍（用來找拍子的起點）
if os.environ.get('SEEDS'): SEED.update(json.loads(os.environ['SEEDS']))   # 試別的速度：SEEDS='{"n1":108}' python3 tools/make_songs.py 資料夾 n1
ONLY = sys.argv[2:] or list(SEED)
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = sys.argv[1]; out = os.path.join(root, 'songs'); tmp = '/tmp/songs_wav'; os.makedirs(out, exist_ok=True); os.makedirs(tmp, exist_ok=True)

def envelope(a, sr, hop=128, win=1024):
    fr = np.lib.stride_tricks.sliding_window_view(a, win)[::hop] * np.hanning(win)
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1)) * 30)
    e = np.r_[0, np.maximum(0, np.diff(S, axis=0)).sum(1)]
    return (e - e.mean()) / e.std(), sr / hop

def low_env(a, sr, hop=128, win=1024):
    x = sosfilt(butter(4, [40, 220], 'band', fs=sr, output='sos'), a)
    e = np.sqrt((np.lib.stride_tricks.sliding_window_view(x, win)[::hop] ** 2).mean(1)); e = np.log1p(e * 50)
    d = np.r_[0, np.maximum(0, np.diff(e))]; return (d - d.mean()) / (d.std() + 1e-9)

def at(env, fps, t, w=1):
    i = int(round(t * fps)); return env[max(0, i - w):i + w + 1].max() if 0 <= i < len(env) else 0

def sharp_onsets(a, sr):
    """精準起音（約 1～2 毫秒準）：5 毫秒包絡的上升量，取尖峰。回傳 (時間, 強度)，全頻與低頻鼓合在一起"""
    ts, ws = [], []
    for lo_, hi_, wt in ((30, 9000, 1.0), (40, 160, 1.3)):
        x = sosfilt(butter(4, [lo_, hi_], 'band', fs=sr, output='sos'), a); e = np.abs(x); k = int(sr * .004); e = np.convolve(e, np.ones(k) / k, 'same')
        d = np.r_[0, np.diff(e)]; kk = int(sr * .002); d = np.convolve(d, np.ones(kk) / kk, 'same')
        pk, _ = find_peaks(d, height=np.percentile(d, 98.5), distance=int(sr * .04)); ts += list(pk / sr); ws += list(wt * d[pk] / d[pk].max())
    o = np.argsort(ts); return np.array(ts)[o], np.array(ws)[o]

def kernel_score(ts, ws, beats, sigma=.012):
    j = np.clip(np.searchsorted(beats, ts), 1, len(beats) - 1); dist = np.minimum(abs(ts - beats[j - 1]), abs(ts - beats[j]))
    return float(np.sum(ws * np.exp(-dist ** 2 / (2 * sigma ** 2))))

def fit_grid(ts, ws, bpm, dur):
    """固定速度的拍子格：在 bpm 附近 ±1.5% 找最準的速度，相位用 1 毫秒解析度找。起音落在拍子上的總強度最大＝最準"""
    best = (-1, bpm, 0)
    for b in np.arange(bpm * .985, bpm * 1.015, .02):
        L = 60 / b
        for ph in np.arange(0, L, .004):
            sc = kernel_score(ts, ws, np.arange(ph, dur + L, L))
            if sc > best[0]: best = (sc, b, ph)
    sc, b, ph = best; L = 60 / b
    for ph2 in np.arange(ph - .006, ph + .006, .001):               # 再精修相位到 1 毫秒
        s2 = kernel_score(ts, ws, np.arange(ph2, dur + L, L))
        if s2 > sc: sc, ph = s2, ph2
    return b, ph

def drift_fix(ts, ws, beats):
    """每約 12 秒一段，各自微調相位（±35 毫秒內），再用直線連起來：速度若有慢慢變化也跟得上"""
    seg = 12.0; centers, offs = [], []
    for c in np.arange(seg / 2, beats[-1], seg):
        m = (ts > c - seg / 2) & (ts < c + seg / 2)
        if m.sum() < 8: continue
        best = max((kernel_score(ts[m], ws[m], beats + o), o) for o in np.arange(-.035, .0351, .002)); centers.append(c); offs.append(best[1])
    if not offs: return beats, [0]
    return beats + np.interp(beats, centers, offs), offs

data = {}
for sid in ONLY:
    mp3 = os.path.join(out, sid + '.mp3')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', os.path.join(src, sid + '.mp3'), '-ac', '1', '-ar', '44100', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11',
                    '-codec:a', 'libmp3lame', '-b:a', '80k', mp3], check=True)
    wav = os.path.join(tmp, sid + '.wav')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', mp3, '-ac', '1', '-ar', '22050', wav], check=True)
    w = wave.open(wav); a = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(float) / 32768; sr = w.getframerate(); dur = len(a) / sr
    env, fps = envelope(a, sr); lo = low_env(a, sr); ts, ws = sharp_onsets(a, sr)
    bpm0, ph0 = fit_grid(ts, ws, SEED[sid], dur); L0 = 60 / bpm0
    bt = np.arange(ph0, dur - .05, L0); bt, offs = drift_fix(ts, ws, bt)
    bt = bt[bt > 0.05]
    d0 = np.median(np.diff(bt))
    while bt[0] - d0 > 0.3: bt = np.r_[bt[0] - d0, bt]
    d = np.diff(bt); bpm = 60 / np.median(d)
    fx = lambda e_, t_, w_=1: at(e_, fps, t_ + .03, w_)         # 包絡的格子是視窗開頭，實際起音大約晚 30 毫秒
    # 小節第一拍：哪一個「每 4 拍」的位置低音鼓最強
    ph4 = int(np.argmax([sum(fx(lo, t) for t in bt[p::4]) for p in range(4)]))
    # 每個拍子之間的「半拍」有沒有聲音：中點的起音夠強才算
    strong = np.median([fx(env, t) for t in bt])
    half = [1 if fx(env, (bt[i] + bt[i + 1]) / 2, 2) > max(.6, strong * .55) else 0 for i in range(len(bt) - 1)] + [0]
    # 每拍本身有沒有聲音（太弱＝這拍是空的，譜面就不放音符）
    hit = [1 if fx(env, t, 2) > .35 else 0 for t in bt]
    first = next(i for i in range(len(bt)) if i % 4 == ph4 and bt[i] >= .3)
    chart_end = dur - 2.0
    data[sid] = {'bpm': round(bpm, 1), 'dur': round(dur, 2), 'first': first, 'end': round(chart_end, 2), 'beats': [round(float(t), 3) for t in bt], 'half': ''.join(map(str, half)), 'hit': ''.join(map(str, hit))}
    print(sid, 'bpm', round(bpm, 1), '抖動 std', round(float(d.std()), 3), '分段微調ms', int(min(offs) * 1000), int(max(offs) * 1000), '落在拍上的起音比例', round(float(np.mean(np.minimum(abs(ts - bt[np.clip(np.searchsorted(bt, ts), 1, len(bt) - 1)]), abs(ts - bt[np.clip(np.searchsorted(bt, ts), 1, len(bt) - 1) - 1])) < .04)), 2), '拍數', len(bt), '第一拍', round(float(bt[first]), 2), '半拍比例', round(np.mean(half), 2), '空拍比例', round(1 - np.mean(hit), 2), 'size', os.path.getsize(mp3) // 1024, 'KB', flush=True)
path = os.path.join(out, 'beats.json'); old = json.load(open(path)) if os.path.exists(path) else {}; old.update(data)
json.dump(old, open(path, 'w'), separators=(',', ':'))
