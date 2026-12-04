# 咚咚拼音 · ¡Pum Pum Pinyin!

太鼓達人風格的節奏遊戲，讓西語學生練習容易搞混的聲母。
網址：https://wangchiapin.github.io/pum-pum-pinyin/

## 給 Claude

- 用白話繁體中文跟 Ben 說明。改之前先看畫面和程式、跟 Ben 確認做法；測試通過後問過才推（他說「推」才推）。
- **改 `src/game.html`，不要直接改 `index.html`**。`index.html` 是組裝出來的。

## 玩法

- 開始前要輸入暱稱（必填，最多 14 字）。
- 關卡是一次練兩個音：b/p、d/t、g/k、j/q、z/zh、c/ch、s/sh，或「自選」（從 b p d t g k j q x zh ch sh z c s 挑兩個）。先列的是紅鼓，後列的是藍鼓。
- 打中時會唸出那個聲母（錄音在 `src/audio/`）。靜音鈕只關音樂和音效。
- 難度：簡單、普通、困難（音符速度和多寡不同）。6 首歌（s1、s2、s3、n1、n3、f1）三個難度都能選。一局約 60 秒。
- 判定：太棒了 ±0.08 秒、不錯 ±0.17 秒。得分：太棒了 300、不錯 100，另加連擊數（最多算 50）×2。下方的過關條到 70% 算過關。
- 顯示可選拼音或注音；語言可選中文＋西文、中文＋英文、純中文；繁體或簡體。
- 電腦鍵盤：開始頁面會顯示這一組要按哪兩個鍵。拼音版 zh/ch/sh 按 h（自選同時挑到其中兩個時改按 z、c、s）；注音版照標準注音鍵盤。
- 角色是青龍、朱雀、白虎、玄武，每局換一組（圖在 `src/img/`）。

## 排行榜與紀錄

- Firebase 專案 **memorma-24dab**，匿名登入。
- 排行榜：`pumpum_boards/{slow|normal|fast}/entries/{匿名 uid}`，欄位 `name, score, level, song, updatedAt`。只分難度、不分歌和關卡，每台裝置每榜只留最高的一筆，顯示前 10 名。
- 規則正本在 game-kit 的 `firebase-rules/memorma-24dab.rules.txt`。改欄位時規則也要跟著改。
- 遊玩紀錄用 game-kit 的 `parts/plays.js`，遊戲代號 `pumpum`。
- 華語老師分享區的卡片代號是 `pumpum`（開關在分享區的統計頁）。

## 檔案

| 位置 | 內容 |
|---|---|
| `src/game.html` | 遊戲原始檔 |
| `src/build.py` | 組裝：把 game-kit 共用零件、聲母錄音、角色圖、拍點資料放進去，產生 `index.html` |
| `songs/` | 歌曲 mp3 和拍點資料 `beats.json` |
| `tools/make_songs.py` | 壓縮原始歌曲並分析拍點（程式開頭的說明還寫 9 首，現在遊戲用 6 首） |
| `og.jpg`、`apple-touch-icon.png` | 分享縮圖、主畫面圖示（青龍）。換圖時把網址後面的 `?v=` 數字加一 |
| `tests/` | Playwright 測試 |

## 組裝與測試

game-kit 要跟這個 repo 放在同一個資料夾（或在指令後面給路徑）。

```
python3 src/build.py ../game-kit
python3 tests/test_game.py
python3 tests/test_real_songs.py
```

- `test_game.py` 用假網址載入本機的 `index.html`，擋掉外部網路，排行榜用假的 Firebase。所以**真的 Firebase 規則不會被測到**。
- `tests/__pycache__` 有被 git 追蹤，跑完測試用 `git checkout -q tests/__pycache__` 還原。
