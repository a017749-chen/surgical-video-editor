# surgical-video-editor

用本機 NVIDIA 顯卡（NVENC/CUDA）把長時間的腹腔鏡手術錄影剪成教學精華版的小工具。
整套流程在本機執行，影片不會上傳到任何地方。

> 本 repo 只放程式和時間碼範例，**不含任何影片、畫面或病人資料**。
> `.gitignore` 已排除 mp4、jpg、病例設定檔等，請勿手動加入。

## 需求

- Windows + NVIDIA 顯卡（已在 GTX 1050 Max-Q 驅動 581.57、RTX 3060 Laptop 驅動 610.62 測試；主要指令皆支援 `--cpu` fallback）
- FFmpeg 8.x / 9.x（需含 `h264_nvenc`）、Python 3.10+
- `pip install -r requirements.txt`（`numpy`、`pillow`）
- 中文標題字型：`C:/Windows/Fonts/msjh.ttc`（微軟正黑體，可用 `SVEDIT_FONT` 覆寫）
- 環境自檢：`python -m svedit.doctor`（檢查套件、FFmpeg、字型與 NVENC/CUDA 實測）

## 10 分鐘精華版（術者風格，預設剪法）

完整頻道風格規範見 [docs/CHANNEL_STYLE.md](docs/CHANNEL_STYLE.md) 與 [AGENTS.md](AGENTS.md)（依據頻道 `@changgungmemorialhospitalk672` 整理）。

### 剪片原則（整理自術者 2022–2024 年的 32 支成品、10 份 PowerDirector 專案）

1. **不加東西**：一條影片軌 + 原始聲音；沒有字幕、轉場、淡入淡出、配樂，直接切換。
   （只有研討會版本才加標題頁和片尾。）
2. **嚴格照手術順序**：10 份專案沒有任何一段倒回前面的時間。
3. **原速與單段倍速**：預設全部 1 倍速；較長的重建手術可另外輸出 1.5–1.8 倍速版（`render --speed 1.5`）；切除中若含完整縫合／修補（由入針至剪線連續保留），僅將縫合段落設 `1.5x`（`must`/`keep` 第 6 欄或 `segments.txt` 第 5 欄填 `1.5`），其餘維持 `1.0x`。
4. **片段長度看內容**：切肝步驟用短片段（中位數 9–10 秒）；吻合、縫合保留長段
   （膽管空腸吻合中位數 33 秒、胃空腸吻合 19 秒），讓縫合過程連貫。
5. **片名講的技巧與血管／目標懸吊整段保留**：例如右前 Glisson 入路（鞘蒂剝離連續 6.8 分鐘不剪），或以 right-angle 繞 vessel loop／棉帶將血管、肝靜脈、膽管或目標器官（如胰臟）吊起懸吊之完整過程（`keep`、`1.0x` 原速；例行性 Pringle 套帶不需整段保留，僅剪頭尾即可），其他步驟 4–10 秒。
6. **長度看用途**：整台精華 4–12 分鐘；單一入路技巧 2–5 分鐘；單一技巧短片 18–100 秒。
7. **開頭與結尾**：常以 ICG 腫瘤定位或第一個剝離動作開始，不拍放 trocar；
   結尾停在最後一個有意義的步驟（切面、ICG、吻合完成），不留包布、取標本、鏡頭在體外的畫面。
8. **檔名**：英文寫手術 + 技巧，不放病人資料。輸出維持 1080p（術者過去匯出是 720p）。

以 S9 精華版（`s9.pds`）為例：50 段、每段 2–39 秒（中位數約 9 秒）、10:38，切肝後段取樣比前段密約一倍，結尾停在 ICG 看切除斷面。

| 步驟 | 指令 | 做什麼 |
|---|---|---|
| 0 | 比對本機 `CHANNEL_INVENTORY.md` | 剪輯前確認頻道與待上傳清單是否已有相同或相似術式（清單只存本機、不進 git）；原始病例資料夾只讀，成片放本機輸出根目錄 |
| 1 | `python -m svedit.keyframe_prep work/ v1.mp4 v2.mp4` | 只解關鍵影格（>100 倍速）：預設每 5 秒縮圖（細抓血管可改 `--step 2`）+ 每秒灰階動作量 |
| 2 | `python -m svedit.contact_sheets work/ --step 5 --every 3` | 縮圖總覽、ICG 候選、`stats.csv`（若步驟 1 用 `--step 2`，這裡也配 `--step 2`） |
| 3 | `python -m svedit.pds_clips 術者專案.pds`（有的話） | 讀出術者自己選的片段，可直接當必選片段 |
| 4 | 人工寫 `plan.txt` | 取樣區間、必選片段（`must` / `keep`）、大血管夾閉+切斷雙段（`vessel`）、略過區間（`skip`） |
| 5 | `python -m svedit.highlight_pick work/ plan.txt segments.txt --preset major-liver` | 依頻道 5 種原型（`technique` / `minor-liver` / `major-liver` / `anastomosis` / `short`，或 `--target 630`）挑片段；同時寫 `chapters.txt` |
| 6 | `python -m svedit.review_sheets clips segments.txt qa.jpg --videos v1.mp4 v2.mp4` | 每段起/中/尾縮圖；另可用 `review_sheets vessels plan.txt vqa.jpg` 專查血管夾閉+切斷 |
| 7 | `python -m svedit.render segments.txt out.mp4 --videos v1.mp4 v2.mp4` | 標題欄留空 = 不加字幕；重建倍速版加 `--speed 1.5` |
| 8 | `python -m svedit.green_check out.mp4` + `python -m svedit.review_sheets every out.mp4 out10.jpg` | 包布逐秒檢查 + 成品每 10 秒縮圖總檢 |

要查某些時間點的畫面：`python -m svedit.review_sheets at check.jpg 1:465 1:20:22 2:170 --videos v1.mp4 v2.mp4`（`影片:秒` 或 `影片:分:秒`）。

要以每 1–2 秒密集展開某段時間窗（精準抓大血管上夾與剪斷的秒數）：
`python -m svedit.review_sheets window zoom.jpg 2:160:270 --step 2 --videos v1.mp4 v2.mp4`

要專查 `plan.txt` 裡所有血管段有沒有兼顧「夾閉＋切斷」（單段血管 `must` 還會往後多抓 `+10/+20/+30s` 供確認）：
`python -m svedit.review_sheets vessels plan.txt vessels_qa.jpg --videos v1.mp4 v2.mp4`

### plan.txt 格式

```
span|1|1200|5600|1.2                           # 取樣區間：影片|開始秒|結束秒|密度權重（準備期 0.3、切肝 2）
span|2|3000|4200|2|30                          # 第 6 欄 = 這個區間的片段長度（秒），吻合/縫合用 20–35；省略 = 短片段
must|1|1220|1240|Pringle 套帶[|倍速]            # 必選片段（例行 Pringle 僅剪頭尾，不用 keep）；第 6 欄可選填倍速，有標籤會變 YouTube 章節
keep|1|1706|2126|Glisson 鞘蒂剝離              # 同 must，用在片名關鍵技巧、血管或目標繞帶懸吊、完整縫合：整段不剪
keep|1|3438|3763|CHD 修補縫合（1.5x）|1.5      # 第 6 欄填倍速，僅將完整縫合加速 1.5x（其餘 1.0x）
vessel|2|167|180|245|258|Glisson 鞘蒂夾閉、切斷  # 大血管雙段跳切：夾閉起|夾閉迄|切斷起|切斷迄|標籤（跳過中間換器械空檔，共用一個章節）
skip|2|2055|2085                               # 不取（紗布、起霧、鏡頭、體外）
```

- 長片段只會沿著可用的秒數延伸，不會跨進包布、太暗或 `skip` 的區間。
- **大血管（porta hepatis / Glisson / 肝靜脈）建議用 `vessel` 雙段跳切**：上夾關鍵動作約 8–15 秒 → 直接切到剪斷／stapler 離斷約 8–15 秒（若兩段間隔 ≤ 2 秒會自動合併為連續一段）；中間換器械空檔會被遮罩，不會被補位誤挑。
- 若 `must` 標籤含血管、肝門、Glisson、肝靜脈、夾閉、切斷等關鍵字卻只寫成單一段，`highlight_pick` 會在 stderr 提醒確認是否漏掉切斷畫面（`keep` 整段保留不觸發此提醒）。

必選片段的來源（優先順序）：病例資料夾內術者自己的 `.pds` → 以前「夾閉→剪斷」版的事件時間 → 縮圖上看到的 ICG / Pringle / 切割縫合器。

### 經驗

- 動作量補位常挑到**紗布**和鏡頭進出（每台約 2–5 段），一定要看步驟 6 的縮圖再補 `skip`；但遇重大主動出血初期的 Surgicel／紗布壓迫止血不可盲目 `skip`，且須補上止血後重新切開實質的接續段。
- 變更個別片段的倍速設定後，重跑 `render` 前要刪掉對應或全部 `<輸出檔>.parts/` 暫存，並用 `ffprobe` 確認音畫長度一致。
- ICG 螢光的綠色面積也大，`green_check` 會把 ICG 畫面標成疑似包布，要逐一對照 ICG 片段確認。
- 手術結尾拍到手術室內時綠色可能只有 ~20%，包布規則抓不到，最後一段要手動略過。
- GTX 1050 Max-Q：3 小時病例步驟 1 約 1.5 分鐘，10 分鐘成品編碼約 3–5 分鐘。

### AI 解說動畫＋手術實景交錯教學片

若要將 AI 創作的解說動畫與真實手術錄影剪在一起，請依 [docs/CHANNEL_STYLE.md](docs/CHANNEL_STYLE.md) §四之一辦理：

1. **先確認版型與終點**：預設採「交錯步進式」（每段動畫步驟後立即接對應手術實景），兩邊皆停在約定的教學終點（例如僅剪到 CVS 確認、不帶入上夾與剪斷）。原始解說檔與手術檔皆只讀。
2. **正規化解說動畫（`vid 1`）**：於 `_work/<案例代號>/` 轉為 `1920x1080`、`30/1 fps`、`yuv420p`、每 1 秒 keyframe（`-g 30 -keyint_min 30 -sc_threshold 0`）並補靜音 `aac 48000 Hz stereo`（`svedit.render` 要求每個輸入皆有音軌），改版直接沿用。
3. **直接手寫 `segments.txt` 與 `chapters.txt`**：**不要用 `highlight_pick`**（會把 `vid 1` 全數排到 `vid 2` 前面）；`segments.txt` **不可含 `#` 註解行**（`review_sheets clips` 遇註解會報錯）；改版前先備份 `segments_v1.txt`、`chapters_v1.txt`。
4. **嚴格里程碑對齊**：動畫維持 `1.0x` 原速、雙軌各自嚴格順時序。開頭勿連續堆太多動畫；實景完成當前步驟再進下一段動畫；同步交織的條件可合併動畫後一次接完；所有剝離電燒須在「停一下／確認」動畫前做完，確認段只留靜止完成視野與必要 ICG，停在未納入器械進場之前。
5. **重算與驗收**：修改 `segments.txt` 後先刪除 `<輸出檔名不含.mp4>.parts/`（不是 `.mp4.parts/`）再 `render`；以 `review_sheets clips`（render 前）、`ffprobe`（核對總長與 `segments.txt` 加總一致、影音差 `< 0.5s`）、`green_check`、`review_sheets every --step 10`，加上片尾 1 fps `review_sheets window` 逐格確認。

## 20 分鐘版 / 「夾閉→剪斷」版（舊流程）


| 步驟 | 指令 | 做什麼 |
|---|---|---|
| 1 | `python -m svedit.extract_frames work/ v1.mp4 v2.mp4 --step 5` | 每 5 秒擷取一張縮圖（GPU 解碼） |
| 2 | `python -m svedit.contact_sheets work/ --every 4` | 產生帶時間碼的縮圖總覽，並列出 ICG 螢光候選時間點 |
| 3 | 人工看縮圖 | 寫出事件時間窗 `events.txt` |
| 4 | `python -m svedit.motion_trim events.txt segments.txt --target 600 --videos v1.mp4 v2.mp4` | 逐秒算畫面變化量，刪掉停滯畫面，壓到目標長度 |
| 5 | `python -m svedit.render segments.txt out.mp4 --videos v1.mp4 v2.mp4` | NVENC 剪接、加中文標題、合併 |
| 6 | `python -m svedit.green_check out.mp4` | 逐秒檢查成品有沒有綠色包布畫面 |

要只看某一段的細節，可加 `--range 1:1590:2040 --every 1 --grid 10x9`（影片1 的 26:30–34:00，每 5 秒一張）。

### 時間碼檔格式

每行一段：`影片編號|開始秒|結束秒|標題[|倍速]`，標題與倍速皆可留空（省略倍速時沿用 `--speed` 預設 `1.0`）。

```
1|460|530|膽囊管與膽囊動脈：夾閉、切斷
2|165|260|Glisson 鞘蒂：Hem-o-lok 夾閉、切斷
1|3438|3763||1.5
```

### 可中斷、可續跑

`render` 會把每段先輸出到 `<輸出檔>.parts/`，已完成的段落重跑時直接跳過。
中途斷電、當機或用量用完，重跑同一個指令即可接續；要重做某段，刪掉該段的 mp4 再跑。

## 判讀注意

- **綠色 ≠ 腫瘤**：鏡頭拿出體外時拍到的綠色包布綠色比例很高（`green` > 30%）。
  ICG 螢光是飽和亮綠、面積小（`neon` 0.2–25%），且畫面左側有黑白小視窗。
- **停滯畫面的刪法**：`motion_trim` 每個事件各自刪掉最靜止的那部分（同一個百分位），
  所以動作細微的事件（例如膽囊管）會被變短而不是整段消失；每段至少保留 5 秒，避免跳動。
- 事件是「夾閉」還是「夾閉、切斷」、是血管還是膽管，是依縮圖人工判斷，發布前請由術者確認。

## 範例

`examples/lap-s58-glissonean/`：腹腔鏡 S5+S8 肝切除（肝外 Glisson 鞘入路）

- `highlight_10min.plan.txt` → `highlight_10min.segments.txt`、`highlight_10min.chapters.txt`：
  10 分鐘術者風格精華（17 個必選片段 + 26 個動作量補位，共 43 段、10:44）

- `highlights_20min.segments.txt`：20 分鐘精華（含 ICG、Glisson 鞘分離、脈管處理）
- `clip_and_cut.events.txt` → `clip_and_cut_10min.segments.txt`：10 分鐘「夾閉→剪斷」版，
  22 個事件，刪除停滯畫面後 9:52

在 GTX 1050 Max-Q 上，2 小時 53 分的原始影片：擷取縮圖約 11 分鐘，20 分鐘版編碼約 3 分鐘，10 分鐘版約 2 分鐘。
