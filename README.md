# AI Satellite Image Change Monitoring System 🛰️

## 專案簡介 (Project Overview)

這是一個結合 **GeoAI (Geospatial AI)** 與 **Computer Vision** 的自動化變遷監測系統。
系統透過 Python 腳本自動獲取 Sentinel-2 衛星影像，利用 **NDVI (Normalized Difference Vegetation Index)** 差分演算法偵測地表植被變動，並結合 **YOLOv8** 物件偵測技術，識別變動區域內的物件（如建築物、車輛或土地整地痕跡）。

整個流程設計為可被 **n8n** 自動化工作流觸發，並將結果儲存於 **PostGIS** 資料庫，實現無人值守的國土監測。

## 技術堆疊 (Tech Stack)

-   **影像獲取**: Google Earth Engine (GEE) Python API
-   **影像處理**: OpenCV, NumPy (Image Alignment, NDVI Calculation)
-   **物件偵測**: YOLOv8 (Ultralytics)
-   **資料庫**: PostGIS (PostgreSQL Extension)
-   **自動化**: n8n (Workflow Automation)

## 專案結構 (Structure)

```
satellite/
├── src/
│   ├── gee_client.py       # Google Earth Engine 影像下載與雲層過濾
│   ├── image_processor.py  # OpenCV 影像對位與 NDVI 變異分析
│   ├── object_detector.py  # YOLOv8 推論引擎
│   └── db_manager.py       # PostGIS 資料庫連線管理
├── main.py                 # 主程式入口 (CLI)
├── requirements.txt        # Python 相依套件
└── README.md               # 專案文件
```

## 安裝與設定 (Setup)

### 1. 環境安裝
建議使用 Python 3.9+ 環境：
```bash
pip install -r requirements.txt
```

### 2. GEE 認證
本專案依賴 Google Earth Engine，初次使用需進行認證：
```bash
earthengine authenticate
```
*註：需擁有 Google Cloud Project 並啟用 Earth Engine API。*

### 3. 資料庫設定 (PostGIS)
若無 PostGIS 環境，程式會以 Mock 模式運行 (僅印出 SQL)。若要連接真實資料庫，請設定環境變數：
```bash
export DB_HOST=localhost
export DB_NAME=satellite_db
export DB_USER=postgres
export DB_PASS=password
```

## 使用說明 (Usage)

執行 `main.py` 進行單次監測任務：

```bash
python main.py --lat 25.033 --lon 121.565 --date 2023-10-01
```

參數說明：
-   `--lat`, `--lon`: 監測中心點座標 (Latitude, Longitude)
-   `--date`: 目標偵測日期 (系統會自動搜尋前後無雲影像)
-   `--prev-date`: (選填) 前一期影像日期，預設為目標日期前 30 天

## n8n 自動化整合指南

本專案設計為 n8n 的 **Execute Command** 節點所使用。建議流程如下：

1.  **Schedule Trigger**: 設定每月 1 號執行。
2.  **Execute Command**: 執行上述 Python 指令。
    -   Command: `python /path/to/satellite/main.py --lat 25.xx --lon 121.xx --date $(new Date().toISOString().split('T')[0])`
3.  **JSON Parse**: 解析 Python 輸出的 JSON 結果。
    -   範例輸出：`{"changed": true, "change_percent": 12.5, "locations": [...]}`
4.  **If Node**: 判斷 `changed` 是否為 `true` 且 `change_percent > 10`。
5.  **AI Agent (Optional)**: 將變動資訊丟給 LLM (如 Gemma/GPT) 產生人類可讀報告。
    -   Prompt: "座標 (25.xx, 121.xx) 偵測到 12.5% 的地貌變動，包含疑似車輛與整地，請評估風險。"
6.  **Telegram/LINE Notify**: 發送警報與前後對比圖。

## 核心演算法說明

1.  **影像對位 (Image Alignment)**: 使用 OpenCV ORB 特徵點匹配，計算 Homography Matrix，將兩期影像精準疊合，消除衛星拍攝角度造成的位移誤差。
2.  **NDVI 變遷偵測**:
    -   NDVI = (NIR - Red) / (NIR + Red)
    -   當 NDVI 數值顯著下降 ( > Threshold)，判定為植被消失。
3.  **YOLO 識別**: 針對 NDVI 變異區域進行 Crop (裁切)，輸入 YOLO 模型判斷是否為建築物或車輛，排除單純季節性落葉的誤判。
