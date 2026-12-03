#!/usr/bin/env python3
"""Update Paper ML dashboard rows from the 106-symbol OOS backtest.

Source:
  paper-ml-bsh/Expanded-Backtest/results/oos_2025-12_seen106/singular_results.json

The script updates only Paper ML rows in allinone.json, then regenerates
allinone.csv, Allinone.xlsx and the embedded ROWS/META block in index.html.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

DASH = Path(__file__).resolve().parents[1]
ALLINONE = DASH / "allinone.json"
PAPER = Path(
    r"C:\Users\GIGABAYT\Projects\paper-ml-bsh\Expanded-Backtest"
    r"\results\oos_2025-12_seen106\singular_results.json"
)
PERIOD_FIELDS = ("profitDays", "lossDays", "profitWeeks", "lossWeeks",
                 "profitMonths", "lossMonths")
CSV_FIELDS = [
    ("Kaynak", "source"),
    ("Strateji", "strategy"),
    ("Filtre", "filter"),
    ("Timeframe", "timeframe"),
    ("All Getiri %", "retAll"),
    ("2026 Getiri %", "ret2026"),
    ("İşlem Sayısı", "trades"),
    ("Toplam Taranan Gün Sayısı", "scanDays"),
    ("Gün Başına Ort. İşlem", "tradesPerDay"),
    ("Karlı/Zararlı İşlem", "winRatio"),
    ("Karlı İşlem Ort. Süre (saat)", "winHoldH"),
    ("Ort İşlem Duruş Süresi (saat)", "holdH"),
    ("Karlı Gün", "profitDays"),
    ("Karsız Gün", "lossDays"),
    ("Gün Oranı", "dayRatio"),
    ("Karlı Hafta", "profitWeeks"),
    ("Karsız Hafta", "lossWeeks"),
    ("Hafta Oranı", "weekRatio"),
    ("Karlı Ay", "profitMonths"),
    ("Karsız Ay", "lossMonths"),
    ("Ay Oranı", "monthRatio"),
]
NUMERIC_FIELDS = {
    "retAll", "ret2026", "tradesPerDay", "scanDays", "holdH",
    "winRatio", "winHoldH", "profitDays", "lossDays",
    "profitWeeks", "lossWeeks", "profitMonths", "lossMonths",
    "dayRatio", "weekRatio", "monthRatio",
}
INTEGER_FIELDS = {
    "trades", "scanDays", "profitDays", "lossDays", "profitWeeks",
    "lossWeeks", "profitMonths", "lossMonths",
}


def ratio(profit, loss):
    if profit is None or loss is None:
        return None
    return round(float(profit) / float(loss), 4) if loss else None


def update_paper(rows: list[dict], payload: dict) -> int:
    by_key = {(int(s["sid"]), str(s["tf"])): s for s in payload["scenarios"]}
    changed = 0
    for row in rows:
        if row.get("source") != "Paper ML":
            continue
        match = re.search(r"scenario (\d+)", str(row.get("detail", "")))
        if not match:
            continue
        scenario = by_key.get((int(match.group(1)), str(row["timeframe"])))
        if scenario is None:
            continue
        row["strategy"] = str(scenario["strategy"])
        filter_name = str(scenario["filter"])
        threshold = scenario.get("threshold")
        row["filter"] = (filter_name if threshold is None
                         else f"{filter_name} (t={float(threshold):g})")
        row["retAll"] = round(float(scenario["n_avg_ret"]), 6)
        row["ret2026"] = round(float(scenario["n_avg_ret2026"]), 6)
        row["trades"] = int(scenario["n_trades"])
        row["winRatio"] = round(float(scenario["n_winRatio"]), 4)
        row["winHoldH"] = round(float(scenario["n_winHoldH"]), 2)
        row["holdH"] = round(float(scenario["n_avgHoldH"]), 2)
        row["scanDays"] = int(scenario.get("n_scanDays") or 345)
        row["tradesPerDay"] = round(float(row["trades"]) / 345.0, 6)
        for field in PERIOD_FIELDS:
            row[field] = int(scenario[f"n_{field}"])
        row["dayRatio"] = ratio(row.get("profitDays"), row.get("lossDays"))
        row["weekRatio"] = ratio(row.get("profitWeeks"), row.get("lossWeeks"))
        row["monthRatio"] = ratio(row.get("profitMonths"), row.get("lossMonths"))
        row["sample"] = "OOS-106"
        row["oosStart"] = "2025-12-08"
        changed += 1
    return changed


def write_tables(rows: list[dict]) -> None:
    frame = pd.DataFrame(
        [{label: row.get(field) for label, field in CSV_FIELDS}
         for row in rows],
        columns=[label for label, _ in CSV_FIELDS],
    )
    for label, field in CSV_FIELDS:
        if field in NUMERIC_FIELDS:
            frame[label] = pd.to_numeric(frame[label], errors="coerce")
            if field in INTEGER_FIELDS:
                frame[label] = frame[label].astype("Int64")
    frame.to_csv(DASH / "allinone.csv", sep=";", index=False,
                 encoding="utf-8-sig", decimal=",")
    with pd.ExcelWriter(DASH / "Allinone.xlsx", engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="Allinone", index=False)


def patch_html(rows: list[dict]) -> None:
    path = DASH / "index.html"
    html = path.read_text(encoding="utf-8")
    start = html.find("const ROWS = ")
    end = html.find("\nconst META", start)
    if start < 0 or end < 0:
        raise RuntimeError("ROWS/META block not found in index.html")
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    html = html[:start] + "const ROWS = " + payload + ";" + html[end:]
    meta_start = html.find("const META = ")
    meta_end = html.find(";", meta_start)
    meta = {
        "generated": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "row_count": len(rows),
        "sources": sorted({row["source"] for row in rows}),
    }
    html = (html[:meta_start] + "const META = "
            + json.dumps(meta, ensure_ascii=False) + ";"
            + html[meta_end + 1:])
    path.write_text(html, encoding="utf-8")


def main() -> None:
    payload = json.loads(ALLINONE.read_text(encoding="utf-8"))
    rows = payload["rows"]
    paper = json.loads(PAPER.read_text(encoding="utf-8"))
    changed = update_paper(rows, paper)
    print(f"Paper ML rows updated: {changed}")
    payload["generated"] = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    payload["row_count"] = len(rows)
    payload["columns"] = [label for label, _ in CSV_FIELDS]
    ALLINONE.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    write_tables(rows)
    patch_html(rows)
    print("allinone.json / allinone.csv / Allinone.xlsx / index.html written")


if __name__ == "__main__":
    main()
