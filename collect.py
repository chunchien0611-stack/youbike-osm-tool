#!/usr/bin/env python3
import argparse
import csv
import json
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API_URL = "https://tcgbusfs.blob.core.windows.net/dotapp/youbike/v2/youbike_immediate.json"
TAIPEI_TZ = timezone(timedelta(hours=8))
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
DATA_DIR = BASE_DIR / "data"

CSV_HEADERS = [
    "fetched_at",
    "mday",
    "info_time",
    "sno",
    "sna",
    "sarea",
    "quantity",
    "available_rent_bikes",
    "available_return_bikes",
    "act",
    "occupancy_rate",
    "is_stockout",
    "is_saturation",
    "latitude",
    "longitude",
]


def load_config() -> dict:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def in_time_window(now_hm: str, start_hm: str, end_hm: str) -> bool:
    if start_hm <= end_hm:
        return start_hm <= now_hm <= end_hm
    return now_hm >= start_hm or now_hm <= end_hm


def should_run_now(cfg: dict, now: datetime) -> tuple[bool, str]:
    today = now.strftime("%Y-%m-%d")
    if today < cfg["start_date"] or today > cfg["end_date"]:
        return False, f"今日 {today} 不在設定區間 [{cfg['start_date']} ~ {cfg['end_date']}]"
    if cfg.get("weekdays_only", False) and now.weekday() >= 5:
        return False, f"今日 {today} 為假日且設定 weekdays_only=true"
    now_hm = now.strftime("%H:%M")
    if not in_time_window(now_hm, cfg["daily_start_time"], cfg["daily_end_time"]):
        return False, f"目前 {now_hm} 不在時段 [{cfg['daily_start_time']} ~ {cfg['daily_end_time']}]"
    return True, "OK"


def fetch_youbike_data(retries: int = 3) -> list[dict]:
    req = urllib.request.Request(API_URL, headers={"User-Agent": "YouBike-OSM-Research/1.0"})
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"抓取 API 失敗（重試 {retries} 次）：{last_err}")


def match_station(st: dict, ids: set[str], keywords: list[str]) -> bool:
    if not ids and not keywords:
        return True
    if str(st.get("sno", "")) in ids:
        return True
    name = st.get("sna", "")
    return any(kw in name for kw in keywords)


def search_stations(keyword: str) -> None:
    stations = fetch_youbike_data()
    matches = [s for s in stations if keyword in s.get("sna", "") or keyword in s.get("sarea", "")]
    print(f"找到 {len(matches)} 個包含「{keyword}」的站點：\n")
    print(f"{'sno':<12} {'sarea':<6} {'柱數':>4}  {'站名'}")
    print("-" * 60)
    for s in matches:
        qty = int(s.get("Quantity") or s.get("quantity") or s.get("total") or (int(s.get("available_rent_bikes", 0) or 0) + int(s.get("available_return_bikes", 0) or 0)))
        print(f"{s['sno']:<12} {s.get('sarea', ''):<6} {qty:>4}  {s['sna']}")


def collect(force: bool = False) -> None:
    cfg = load_config()
    now = datetime.now(TAIPEI_TZ)

    if not force:
        ok, reason = should_run_now(cfg, now)
        if not ok:
            print(f"[SKIP] {reason}")
            return

    stations = fetch_youbike_data()
    ids = {str(x) for x in cfg.get("station_ids", [])}
    keywords = [k for k in cfg.get("station_keywords", []) if k.strip()]
    selected = [s for s in stations if match_station(s, ids, keywords)]

    if not selected:
        print("[WARN] 沒有符合 config.json 條件的站點，未寫入檔案。", file=sys.stderr)
        return

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = DATA_DIR / f"{now.strftime('%Y-%m-%d')}.csv"
    file_exists = csv_path.exists() and csv_path.stat().st_size > 0
    fetched_at = now.strftime("%Y-%m-%d %H:%M:%S")

    rows = []
    for s in selected:
        rent = int(s.get("available_rent_bikes", 0) or 0)
        ret = int(s.get("available_return_bikes", 0) or 0)
        qty = int(s.get("Quantity") or s.get("quantity") or s.get("total") or (rent + ret))
        occ = round(rent / qty, 4) if qty > 0 else ""
        rows.append([
            fetched_at,
            s.get("mday", ""),
            s.get("infoTime", ""),
            s.get("sno", ""),
            s.get("sna", ""),
            s.get("sarea", ""),
            qty,
            rent,
            ret,
            s.get("act", ""),
            occ,
            1 if rent == 0 else 0,
            1 if ret == 0 else 0,
            s.get("latitude", ""),
            s.get("longitude", ""),
        ])

    if not file_exists:
        with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_HEADERS)
            writer.writerows(rows)
    else:
        with csv_path.open("a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerows(rows)

    print(f"[OK] {fetched_at} 寫入 {len(rows)} 筆至 {csv_path.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="YouBike 2.0 站點車況排程爬蟲")
    parser.add_argument("--force", action="store_true", help="忽略 config.json 的日期時間限制，強制抓一次")
    parser.add_argument("--search", type=str, help="依關鍵字查詢精確站號 (sno)，例如 --search 政大")
    args = parser.parse_args()

    if args.search:
        search_stations(args.search)
    else:
        collect(force=args.force)
