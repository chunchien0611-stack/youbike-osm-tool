# YouBike 2.0 營運庫存收集與分析工具包（OSM 期末專題）

- 線上網頁工具：`https://chunchien0611-stack.github.io/youbike-osm-tool/`
- GitHub Repo：`https://github.com/chunchien0611-stack/youbike-osm-tool`

## 檔案說明
- `index.html`：純前端網頁工具。開啟網址即可直連本 Repo 載入 `data/*.csv`，自訂日期與時段篩選、自動算 KPI（缺車率／滿站率／有效服務比／疑似調度次數）、畫折線圖下載 PNG、匯出 Excel 不亂碼 CSV。
- `config.json`：共用設定檔（起訖日期、每日時段、站點清單），組員直接在 GitHub 網頁點編輯即可生效。
- `collect.py`：Python 自動爬蟲（零外部套件相依）。
- `export.py`：命令列篩選與 KPI 匯出工具。
- `.github/workflows/collect.yml`：GitHub Actions 每 5 分鐘雲端自動抓取排程。
