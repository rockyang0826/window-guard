# 窗口守門人：給 Claude Code 的工作規則

美沙冬（MMT）給藥窗口的教學小遊戲，給藥學系實習生課後玩。
目前的進度、已做完的功能和待辦清單在 `HANDOFF.md`，開始工作前先讀那份。

## 檔案
- `index.html`：遊戲本體。HTML、CSS、JavaScript、嵌入的音效全在這一個檔案裡，**維持單檔**，不要拆成多個檔案，也不要加建置流程。
- `tools/smoke_test.py`：自動試玩測試。每次改完都要跑。`python tools/smoke_test.py lazy` 是偷懶玩家（不核對、亂選），確認稽核單和「隔天早上」會出現，動到判分時跑。
- `tools/patience_test.py 晚(0-2) [idle]`：模擬慢手新手連續做兩位，確認不會被氣走；加 `idle` 確認放著不管仍會氣走。動到 `PAT`、`TGT` 時三晚都要跑（每晚約 2–3 分鐘，可同時跑）。
- `tools/load_test.py`：載入測試，`speed`（三種網速）、`slow`（圖還沒到就給藥）、`cut`（下載中斷）、`noavif`（舊瀏覽器）。動到圖片、載入順序時四種都要跑。
- `HANDOFF.md`：移交清單（現況、程式地圖、待辦、待確認事項）。
- `tools/make_sfx.py`：重新產生四個預製音效（等一下、抓到了、欸、鐘聲），前三個會疊上台灣中文人聲。改完要寫回遊戲：`python tools/make_sfx.py --embed`（需 numpy、edge-tts、ffmpeg；試聽檔在 `tools/build/`，不要提交）。**動音效前先讀 `HANDOFF.md` 的「聲音設計方向」**。
- `tools/make_manga.py`：**舊動畫版的立繪工具，已停用、留作備份**（不要再跑 `--embed`，遊戲裡已沒有它的區塊；要還原舊版用 git 標記「動畫版-最後版」）（日式賽璐璐風，2 倍解析度 320×384）。用本機 ComfyUI（StabilityMatrix，waiIllustrious SDXL＋BiRefNet 去背＋ControlNet Union SDXL）
  以舊肖像當起點重畫、臉部放大重畫、去背後解色溢並加深色描邊；同時產生線索表情小圖（想睡、酒醉、含藥鼓頰，只做 `need()` 列出會用到的）、身體層和共用手臂姿勢。
  先開 ComfyUI，`python tools/make_manga.py 角色…`（`--missing` 只補沒有的、`--arms` 補手臂、`--embed` 寫回 `index.html`）。個別角色的提示詞修正在 `FIX`、隨機種子在 `SEED`。
  結果在 `tools/manga/`（立繪、表情、身體層、臉部座標）與 `tools/manga_arms/`，要保留；重新嵌入不必再跑模型。
  新角色先加在 `LOOK`，再跑 `tools/make_portraits.py`（舊的像素版，`make_manga` 用它當底稿與臉部座標），然後跑 `make_manga`。冒用者（`fake`）和本人（`yating`）必須一眼分得出來。
- `tools/art/`、`tools/embed_art.py`、`tools/avif.py`：**目前遊戲用的美術**（12/25 起漫畫版是唯一的正式版）：窗口背景、道具、漫畫格（`cells/`）、立繪（`ports/`）、眼睛特寫（`eyes/`），由 Banana 3 的整張圖經 `tools/art/sheets.py` 切成。生成程式和成品都要保留；`py -3.10 tools/embed_art.py` 壓成 AVIF 並依晚數分段寫回 `index.html`（不必再跑模型；**改了病例的晚數或人選也要重跑**）。服裝與年齡設定在 `tools/art/outfits.py`（外層一律素色長袖）。細節在 `HANDOFF.md`。
- `tools/make_portraits.py`、`tools/portraits/`：舊的像素風立繪與其工具，現在當 `make_manga.py` 的底稿，要保留。
- `tools/make_body.py`、`tools/make_arms.py`、`tools/bodies/`、`tools/arms/`：舊的 1 倍身體層與手臂（已由 `make_manga.py` 取代，留作參考）；`tools/make_hands.py` 是共用工具函式。
  檢查用 `tools/watch_frames.py --overview`、`tools/watch_compare.py`。
- `tools/voice/`：TTS 抓下來的人聲原始檔（檔名帶語音與語氣參數），重跑不必連網，要保留。
- `.nojekyll`：讓 GitHub Pages 直接提供檔案，不要刪。
- 線上版：https://rockyang0826.github.io/window-guard/ （推送到 main 後約 1–2 分鐘生效）

## 一定要遵守
1. **iOS 16 Safari 必須能跑**（院內有學員用 iOS 16）。
   - 主程式包在 `(function(){ ... })();` 裡。**不要改回用大括號 `{ ... }` 包**：iOS 16 對「區塊內的函式」作用域處理有錯，會出現「Can't find variable: $」，整個遊戲打不開。
   - 不要用 iOS 16.4 以前不支援的語法，例如正規表示式的後行斷言 `(?<=` `(?<!`、OffscreenCanvas、structuredClone、`Array.prototype.at`、CSS 巢狀寫法。
   - 檔案最前面的「啟動診斷」小程式只能用舊式語法（var、function），它是用來在舊手機上顯示錯誤的。
2. **手機必須一個畫面放得下**：iPhone 13 直立、橫放、iPhone SE、SE2、12 mini、大尺寸的頁面高度都要等於畫面高度（測試會檢查）。學生多用手機玩，改版面先看手機直立。
3. **電腦版必須一個畫面放得下**：1366×768 與 1920×1080 不需捲動（測試會檢查）。版面寬度由 `fitDesk()` 依視窗高度計算。
4. **所有病人、姓名、證件、病歷都是虛構的**。新增病例也一樣，不可用真實個資。證號完整顯示、不遮罩，一律由 `idOf()` 產生（檢查碼故意算不過）；新增男性角色要加進 `MALE`。
5. 規則中的天數與流程是**教學示例**；玩家扮演的是**藥師**（各院給藥人員不同，本院是護理師）。
6. 規則便條（RULES）**只寫標準流程**，不列出各種違規情況，讓學員從錯誤中學。
7. **第 2、3 晚不當場判斷對錯**：點欄位只中性並排兩邊的值，蓋章、說法、劑量、觀察吞服的對錯都到下班稽核才揭曉（`quiet()`）。新增功能也要遵守。
8. 每位病人的流程：核對（給藥前全部核對完；不給藥時發現一個問題就可以停，但照片與本人、請病人說出姓名每位都要，再加上有問題的那一欄；每位病人最多一個問題）→ 蓋章（只有「給藥」「不給藥」兩個章；不給藥：選理由 → 選說法，後續動作〔通報醫師、請護理師評估、找個管師、請病人聯繫原院所〕在說法裡考；給藥：給藥機確認劑量 → 觀察吞服，由藥師一步一步下指令）。
   觀察吞服第 1 晚一次只給下一步；第 2、3 晚指令一起列出、不提示下一步，只能往後，跳過的算漏做。細節在 `HANDOFF.md`。
   觀察吞服的目的是**防止藥被帶出窗口**：計分以藥物流出為主（有破綻沒處理好就放行＝這位病人分數收回），抓到後要當場處理並通報（異常事件通報＋藥癮團隊）。
   杯子不收回（病人自己丟）；沒蓋好的飲料給藥前請他收起來；張口只在有疑慮時做、不要求抬舌頭。動到觀察吞服或計分時跑 `python tools/smoke_test.py scenario`。

## 文字與設計
- 介面文字：台灣繁體中文、台灣慣用詞；時間 24 小時制；院內日期用民國年（例：115/12/01）。
- 配色「冒險食堂」：主色 #C8553D、輔色 #F2D0A4、強調色 #588B8B、底色 #FFFDF8、文字 #2D2A26。輔色和底色只當色塊，不當文字顏色。
- 聲音和配色一樣要同一個世界：背景音樂是溫暖的咖啡廳鋼琴，所以音效用同一台鋼琴、同一個調，
  靠 `duckMus` 讓音樂退開來製造打斷感，**不要加銅管刺擊、噪音爆裂那類戲劇音效**。
- 程式註解用中文。
- 字型：DotGothic16（像素風標題）、Noto Sans TC（內文）。

## 開發與測試
- 測試前準備（只要一次）：`pip install playwright`，再 `python -m playwright install chromium`
- 改完執行：`python tools/smoke_test.py`，看到「全部通過」才推送。截圖在 `tools/shots/`（不要提交這個資料夾）。
- 網址後面加 `#debug` 會開放 `window.__wg()`（目前病人的答案、破綻、觀察步驟、說法順序、給藥機劑量等）、`window.__setc(欄位, 值)`（改目前病人的資料，例如強制出現某種破綻：`__setc('anom','own')`）、
  `__start(晚)`（跳到第幾晚，0 起算，略過教學）和 `__only(姓名…)`（這一晚只留這幾位病人，例如 `__only('陳志豪')`）。
- 推送：直接推到 `main`，提交訊息用中文寫清楚改了什麼。
