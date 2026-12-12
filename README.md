# surgical-video-editor

用本機 NVIDIA 顯卡（NVENC/CUDA）把長時間的腹腔鏡手術錄影剪成教學精華版的小工具。
整套流程在本機執行，影片不會上傳到任何地方。

> 本 repo 只放程式和時間碼範例，**不含任何影片、畫面或病人資料**。
> `.gitignore` 已排除 mp4、jpg、病例設定檔等，請勿手動加入。

## 需求

- Windows + NVIDIA 顯卡（已在 GTX 1050 Max-Q、驅動 581.57 測試）
- FFmpeg 8.x（需含 `h264_nvenc`）、Python 3.10+
- `pip install numpy pillow`
- 中文標題字型：`C:/Windows/Fonts/msjh.ttc`（微軟正黑體）

## 流程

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

每行一段：`影片編號|開始秒|結束秒|標題`，標題可留空。

```
1|460|530|膽囊管與膽囊動脈：夾閉、切斷
2|165|260|Glisson 鞘蒂：Hem-o-lok 夾閉、切斷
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

- `highlights_20min.segments.txt`：20 分鐘精華（含 ICG、Glisson 鞘分離、脈管處理）
- `clip_and_cut.events.txt` → `clip_and_cut_10min.segments.txt`：10 分鐘「夾閉→剪斷」版，
  22 個事件，刪除停滯畫面後 9:52

在 GTX 1050 Max-Q 上，2 小時 53 分的原始影片：擷取縮圖約 11 分鐘，20 分鐘版編碼約 3 分鐘，10 分鐘版約 2 分鐘。
