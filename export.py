#!/usr/bin/env python3
import argparse
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def parse_dt(s: str) -> datetime:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            continue
    raise ValueError(f"無法解析時間格式：{s}（請用 YYYY-MM-DD 或 YYYY-MM-DD HH:MM）")


def in_window(hm: str, win: str | None) -> bool:
    if not win:
        return True
    start_hm, end_hm = [x.strip() for x in win.split("-")]
    if start_hm <= end_hm:
        return start_hm <= hm <= end_hm
    return hm >= start_hm or hm <= end_hm


def main() -> None:
    parser = argparse.ArgumentParser(description="依日期、時段、站點篩選已蒐集的 YouBike 資料並算 KPI")
    parser.add_argument("--start", required=True, help="起始日期時間，例如 '2026-12-01' 或 '2026-12-01 07:30'")
    parser.add_argument("--end", required=True, help="結束日期時間，例如 '2026-12-07 23:59'")
    parser.add_argument("--window", default=None, help="每日固定時段（選填），例如 '07:30-09:30'")
    parser.add_argument("--day-type", choices=["all", "weekday", "weekend"], default="all", help="平日/假日篩選")
    parser.add_argument("--keyword", default=None, help="站名關鍵字篩選（選填），例如 '政大'")
    parser.add_argument("--out", default="filtered_youbike.csv", help="輸出檔名")
    args = parser.parse_args()

    start_dt = parse_dt(args.start)
    end_dt = parse_dt(args.end)
    if len(args.end.strip()) == 10:
        end_dt = end_dt.replace(hour=23, minute=59, second=59)

    files = sorted(DATA_DIR.glob("*.csv"))
    if not files:
        print("找不到 data/*.csv，請先執行 collect.py 或 git pull。")
        return

    filtered_rows = []
    headers = None
    stats = defaultdict(lambda: {"n": 0, "stockout": 0, "saturation": 0, "name": ""})

    for fp in files:
        with fp.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames
            for row in reader:
                dt = parse_dt(row["fetched_at"])
                if not (start_dt <= dt <= end_dt):
                    continue
                if args.day_type == "weekday" and dt.weekday() >= 5:
                    continue
                if args.day_type == "weekend" and dt.weekday() < 5:
                    continue
                if not in_window(dt.strftime("%H:%M"), args.window):
                    continue
                if args.keyword and args.keyword not in row["sna"]:
                    continue

                filtered_rows.append(row)
                st = stats[row["sno"]]
                st["name"] = row["sna"]
                st["n"] += 1
                st["stockout"] += int(row["is_stockout"])
                st["saturation"] += int(row["is_saturation"])

    out_path = BASE_DIR / args.out
    with out_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(filtered_rows)

    print(f"已匯出 {len(filtered_rows)} 筆資料至 {out_path.name}\n")
    print(f"{'站號':<10} {'筆數':>5} {'缺車率':>8} {'滿站率':>8} {'有效服務率':>10}  站名")
    print("-" * 78)
    for sno, st in sorted(stats.items(), key=lambda x: x[1]["stockout"] / max(x[1]["n"], 1), reverse=True):
        n = st["n"]
        so_rate = st["stockout"] / n * 100
        sa_rate = st["saturation"] / n * 100
        eff_rate = (1 - (st["stockout"] + st["saturation"]) / n) * 100
        print(f"{sno:<10} {n:>5} {so_rate:>7.1f}% {sa_rate:>7.1f}% {eff_rate:>9.1f}%  {st['name']}")


if __name__ == "__main__":
    main()
