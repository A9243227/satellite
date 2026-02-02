# 🛰️ 衛星影像變遷監測系統 - 操作說明書 (Operation Manual)

本手冊提供從環境建置、系統設定到實際操作的完整指南。

---

## 1. 系統需求 (Prerequisites)

在開始之前，請確保您的系統具備以下環境：

-   **作業系統**: macOS / Linux / Windows (WSL2 推薦)
-   **Python**: 版本 3.9 或以上
-   **Google Cloud 帳號**: 用於存取 Google Earth Engine (GEE)
-   **PostgreSQL + PostGIS**: (選填) 用於儲存空間資料
-   **n8n**: (選填) 用於自動化排程

---

## 2. 環境建置 (Installation)

### 步驟 1: 下載專案
將專案下載至本地目錄：
```bash
git clone https://github.com/your-username/satellite-monitor.git
cd satellite-monitor
```

### 步驟 2: 建立虛擬環境 (Virtual Environment)
建議使用虛擬環境以隔離套件依賴：
```bash
# 建立虛擬環境
python3 -m venv venv

# 啟動虛擬環境 (macOS/Linux)
source venv/bin/activate

# 啟動虛擬環境 (Windows)
venv\Scripts\activate
```

### 步驟 3: 安裝相依套件
```bash
pip install -r requirements.txt
```

---

## 3. 系統設定 (Configuration)

### Google Earth Engine (GEE) 認證
本系統核心依賴 GEE 獲取影像，必須先完成授權：

1.  執行認證指令：
    ```bash
    earthengine authenticate
    ```
2.  瀏覽器將自動開啟，請登入您的 Google 帳號並授權。
3.  複製授權碼貼回終端機完成綁定。

*注意：若您尚未開通 GEE 服務，請先至 [earthengine.google.com](https://earthengine.google.com/) 註冊。*

### 資料庫連線 (Database)
若您有本地或遠端的 PostGIS 資料庫，請設定環境變數。
您可以建立一個 `.env` 檔案或是直接在終端機匯出：

**Linux/macOS:**
```bash
export DB_HOST=localhost
export DB_NAME=satellite_db
export DB_USER=postgres
export DB_PASS=your_password
```

**Windows PowerShell:**
```powershell
$env:DB_HOST="localhost"
$env:DB_NAME="satellite_db"
# ...以此類推
```

*若未設定，系統將自動進入 **Mock Mode**，僅顯示 SQL 語法而不實際寫入資料庫。*

---

## 4. 操作指南 (Operation)

### 執行單次監測
使用 `main.py` 執行一次完整的監測流程。

**基本指令：**
```bash
python main.py --lat 25.033 --lon 121.565 --date 2023-10-01
```

**參數詳解：**
-   `--lat`: 目標地點緯度 (Decimal Degrees)。
-   `--lon`: 目標地點經度 (Decimal Degrees)。
-   `--date`: 本期影像的基準日期 (YYYY-MM-DD)。系統會在此日期前後 15 天內搜尋雲量最少的影像。
-   `--prev-date`: (選填) 前一期影像日期。若未指定，預設為本期日期的 **30 天前**。

### 輸出結果解讀
程式執行後會回傳一段 JSON 格式的結果，範例如下：

```json
{
  "changed": true,             // 是否偵測到顯著變動
  "change_percent": 12.5,      // 變動區域佔比 (%)
  "locations": [               // 偵測到的變動熱點與物件
    {
      "lat": 25.033,
      "lon": 121.565,
      "type": "Vehicle",       // YOLO 識別結果
      "confidence": 0.85
    }
  ],
  "image_path_before": "temp_images/t0.tif",
  "image_path_after": "temp_images/t1.tif"
}
```

---

## 5. 自動化整合 (n8n Integration)

若要實現「每月自動監測」，請參考以下 n8n 節點設定：

### 節點 1: Schedule Trigger
-   **Interval**: Months
-   **Value**: 1 (每月 1 號執行)

### 節點 2: Execute Command
-   **Command**:
    ```bash
    /path/to/venv/bin/python /path/to/project/main.py --lat 24.123 --lon 120.456 --date $(date +%Y-%m-%d)
    ```
    *(注意：請使用虛擬環境內的 python 執行檔路徑，確保套件正確載入)*

### 節點 3: If Node
-   **Condition**: Boolean
-   **Value 1**: `{{JSON.parse($json.stdout).changed}}`
-   **Value 2**: `true`

### 節點 4: Telegram / Line Notify
-   當條件成立 (True) 時，發送訊息：
    > ⚠️ **變動警報**
    > 地點: 台中市某處
    > 變動比例: `{{JSON.parse($json.stdout).change_percent}}`%
    > 疑似物件: `{{JSON.parse($json.stdout).locations[0].type}}`

---

## 6. 常見問題排除 (Troubleshooting)

**Q1: 出現 `ee.EEException: Not authorized` 錯誤？**
-   請重新執行 `earthengine authenticate`。
-   確認您的 Google Cloud Project 已啟用 Earth Engine API。

**Q2: 找不到影像 (`Could not find suitable images`)？**
-   可能是該時段雲量過高。嘗試調整 `main.py` 中的 `cloud_cover` 參數，或擴大 `window` 日期範圍。
-   Sentinel-2 重訪週期約 5 天，若日期區間太短可能無影像。

**Q3: YOLO 偵測不到物件？**
-   預設使用 `yolov8n.pt` (COCO 資料集)，對空拍視角的車輛/建築辨識能力有限。
-   建議自行標註衛星影像資料集並訓練 Custom Model，將模型路徑傳入 `src/object_detector.py`。

---

## 7. 開發者資訊
專案維護者: Ｍartin Hsiao
版本: v1.0.0
