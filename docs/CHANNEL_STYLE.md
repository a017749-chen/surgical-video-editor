# 頻道剪輯標準規範（基隆長庚一般外科）

整理自頻道 **基隆長庚一般外科 Chang Gung Memorial Hospital Keelung**（`https://www.youtube.com/@changgungmemorialhospitalk672`，2020–2024 年共 43 支手術影片 + 4 支達文西裝機 Shorts，無播放清單分頁）之實際成品，作為後續所有 AI 與工具剪片的標準規範。

---

## 一、視覺與後製鐵則（2021–2024 標準）

1. **極簡無後製**：
   - 無片頭卡、無醫院 Logo／浮水印、無片尾卡、無字幕／CC、無箭頭標記、無倍速角標、無配樂。
   - 僅保留單一影片軌 ＋ 原始環境音，段與段之間直接硬切（不加轉場／淡入淡出）。
   - 僅研討會發表版本例外加入標題頁與片尾。
2. **嚴格照手術時間順序**：零倒敘、不跨段回跳。
3. **直入術野、乾淨收尾**：
   - `0:00` 直接進入腹腔或核心解剖／ICG 定位畫面（不拍放 trocar）。
   - 結尾停在最後一個有意義的術中步驟（切除斷面止血、ICG 斷面／標本確認、吻合完成），**絕不留包布、取標本或鏡頭在體外的畫面**。
4. **原速為主**：
   - 預設全部 `1x` 原速。
   - 較長的重建手術可另外輸出 `1.5–1.8x` 倍速版（`python -m svedit.render ... --speed 1.5`）。

---

## 二、5 種影片原型與 `--preset` 對照

使用 `python -m svedit.highlight_pick work/ plan.txt segments.txt --preset <名稱>`：

| `--preset` | 目標片長 | 預設補位段長 | 適用術式 | 頻道實際範例 |
|---|---|---|---|---|
| `technique` | `300s`（3–7 分） | `10s` | 單一入路技巧／血管控制 | S58 extrahepatic Glissonean approach (`4:35`)、Laennec's capsule & MHV (`6:47`) |
| `minor-liver` | `360s`（4–7 分） | `10s` | 部分／小範圍肝切除 | S7 partial (`3:58`)、S4 teardrop (`5:46`)、S3 (`7:01`)、LLS (`7:00`) |
| `major-liver` | `570s`（6.5–12 分） | `10s` | 大範圍／複雜／解剖性肝切除 | Spiegel lobe (`9:44`)、S9 HCC (`10:39`)、S4b+S5 (`12:10`) |
| `anastomosis` | `540s`（8–10.5 分） | `25s`（長段） | 繞道／消化道與膽道重建 | Gastrojejunostomy (`8:04`)、DJ bypass (`8:52`)、HJ (`10:18`)、Robotic Whipple Recon (`8:46`) |
| `short` | `180s`（2–4 分） | `10s` | 小型手術／精簡短片 | Gallstone ileus (`1:58`)、CAPD (`2:33`)、Microwave ablation (`4:07`) |

- 顯式傳入 `--target` 或 `--avg` 時，會覆寫 preset 預設值；不傳 `--preset` 則維持預設 `target=630, avg=12`。
- **兩階段大手術（如 Robotic / Laparoscopic Whipple）須拆成兩支獨立影片**：
  - `... (Resection)`（約 9 分鐘）
  - `... (Reconstruction)`（約 9 分鐘，`--preset anastomosis`）

---

## 三、片段節奏與大血管處理規則

1. **片名主打核心技巧整段不剪（`keep`）**：
   - 例如右前 Glisson 鞘蒂剝離或 Laennec's capsule 入路，使用 `keep|vid|start|end|label` 連續保留（數分鐘亦可）。
2. **肝門（porta hepatis / Glisson）與肝靜脈（hepatic vein）用 `vessel` 雙段跳切**：
   - 使用 `vessel|vid|clip_a|clip_b|cut_a|cut_b|label`：上夾關鍵動作約 **8–15 秒** → 直接跳切到剪斷／stapler 離斷約 **8–15 秒**，省掉中間換器械空檔並共用同一章節（間隔 `≤ 2` 秒時自動合併）。
   - **Hem-o-lok 在實景影片中呈白色**，不可依賴顏色偵測；必須透過 `review_sheets window`（`--step 2`）與 `review_sheets vessels` 人工或由 AI 逐列確認「夾閉＋切斷」皆齊全。
3. **吻合／縫合維持長段連貫**：
   - 用 `--preset anastomosis` 或在 `span` 第 6 欄填入 `20`–`35`（`cliplen`），讓縫合過程連貫不斷裂。

---

## 四、錄影硬體畫面與隱私（PHI）檢查

頻道影片常見三種硬體原生畫面（除極早期 2020 年首播外不額外疊加圖形）：
- **Stryker 腹腔鏡（16:9）**：右下 `stryker` 浮水印、右上白光／RGB 圖示；ICG 螢光模式為左側 3 格小畫面 ＋ 右側綠螢光主畫面。
- **da Vinci 達文西（4:3 / 5:4 左右黑邊）**：畫面下方有原廠 4 臂器械狀態列。
- **舊式錄影盒（2019–2020）**：左側黑邊有 `ID:`、`Name:`、日期、`CVP:` 欄。**在將縮圖送給雲端 AI 判讀前，務必確認左側欄或檔名未含病人姓名、病歷號或可識別資訊**；有疑慮時先遮罩裁切再抽縮圖。

---

## 五、YouTube 發布與命名規範（2022–2024 標準）

- **標題**：簡潔英文 `[Modality] [Segment/Procedure] [Approach/Tool]`（例如 `Laparoscopic S5/8 extrahepatic Glissonean approach`、`Laparoscopic S9 HCC excision under ICG scope`），注意拼字與空格（如 `Glissonean`、`segmentectomy`、`including S4b`），**標題與檔名絕不放病人資料**。
- **說明欄**：留白，或 **1 句精簡英文**說明解剖重點／技術特色；不強制附加字幕或章節。
- **平台設定與畫質**：一致設為**年齡限制（Age-restricted）**、**關閉留言（Comments disabled）**；成品維持 **1080p** 輸出（早期部分醫院錄影輸出為 720p，現代來源有 1080p 時維持 1080p）。
