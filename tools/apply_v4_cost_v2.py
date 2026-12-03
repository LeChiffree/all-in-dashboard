import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

DASH = Path(r"C:\Users\GIGABAYT\Projects\all-in-dashboard")
V4_RES = Path(r"C:\Users\GIGABAYT\Projects\binance-v4-strategy-research\Singular-Backtest\results_oos_2025\singular_results.json")
SRC_DAYS = {"BigPlan": 1500, "Book Signal": 1492, "Indikator Akademi": 1500, "Paper ML": 345, "V4 Short": 655}
PERIODS = ("profitDays", "lossDays", "profitWeeks", "lossWeeks", "profitMonths", "lossMonths")
COLUMNS = [
    "Kaynak", "Strateji", "Filtre", "Timeframe", "All Getiri %", "2026 Getiri %",
    "İşlem Sayısı", "Toplam Taranan Gün Sayısı", "Gün Başına Ort. İşlem",
    "Karlı/Zararlı İşlem", "Karlı İşlem Ort. Süre (saat)", "Ort İşlem Duruş Süresi (saat)",
    "Karlı Gün", "Karsız Gün", "Gün Oranı", "Karlı Hafta", "Karsız Hafta", "Hafta Oranı",
    "Karlı Ay", "Karsız Ay", "Ay Oranı",
]
CSV_FIELDS = [
    ("Kaynak", "source"), ("Strateji", "strategy"), ("Filtre", "filter"), ("Timeframe", "timeframe"),
    ("All Getiri %", "retAll"), ("2026 Getiri %", "ret2026"), ("İşlem Sayısı", "trades"),
    ("Toplam Taranan Gün Sayısı", "scanDays"), ("Gün Başına Ort. İşlem", "tradesPerDay"),
    ("Karlı/Zararlı İşlem", "winRatio"), ("Karlı İşlem Ort. Süre (saat)", "winHoldH"),
    ("Ort İşlem Duruş Süresi (saat)", "holdH"), ("Karlı Gün", "profitDays"), ("Karsız Gün", "lossDays"),
    ("Gün Oranı", "dayRatio"), ("Karlı Hafta", "profitWeeks"), ("Karsız Hafta", "lossWeeks"),
    ("Hafta Oranı", "weekRatio"), ("Karlı Ay", "profitMonths"), ("Karsız Ay", "lossMonths"),
    ("Ay Oranı", "monthRatio"),
]


def ratio(p, l):
    if p is None or l is None:
        return None
    return round(float(p) / float(l), 4) if float(l) else None


def find_result(detail, by):
    for key, val in by.items():
        if f"pattern {key[0]}" in detail and key[1] in detail and f"stage{key[2]}" in detail:
            return val
    return None


def main():
    res = json.loads(V4_RES.read_text(encoding="utf-8"))
    by = {(int(r["pattern_id"]), str(r["variant"]), int(str(r["filter_id"]))): r for r in res["rows"]}
    payload = json.loads((DASH / "allinone.json").read_text(encoding="utf-8"))
    rows = payload["rows"]

    changed = 0
    for row in rows:
        source = row.get("source")
        if source == "V4 Short":
            src = find_result(str(row.get("detail", "")), by)
            if src is None:
                raise SystemExit(f"V4 result missing: {row.get('detail')}")
            row["retAll"] = round(float(src["n_retAll"]), 6)
            row["ret2026"] = round(float(src["n_ret2026"]), 6)
            row["trades"] = int(src["n_trades"])
            row["winRatio"] = None if src.get("n_winRatio") is None else round(float(src["n_winRatio"]), 4)
            row["winHoldH"] = None if src.get("n_winHoldH") is None else round(float(src["n_winHoldH"]), 2)
            row["holdH"] = None if src.get("n_holdH") is None else round(float(src["n_holdH"]), 2)
            for field in PERIODS:
                row[field] = None if src.get("n_" + field) is None else int(src["n_" + field])
            row["dayRatio"] = ratio(row.get("profitDays"), row.get("lossDays"))
            row["weekRatio"] = ratio(row.get("profitWeeks"), row.get("lossWeeks"))
            row["monthRatio"] = ratio(row.get("profitMonths"), row.get("lossMonths"))
            row["sample"] = "OOS"
            row["oosStart"] = "2025-01-01"
            changed += 1
        row["scanDays"] = SRC_DAYS.get(source, row.get("scanDays"))
        trades = row.get("trades")
        days = row.get("scanDays")
        row["tradesPerDay"] = round(float(trades) / float(days), 6) if trades is not None and days else None

    payload["generated"] = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    payload["row_count"] = len(rows)
    payload["columns"] = COLUMNS
    (DASH / "allinone.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    frame = pd.DataFrame([{label: row.get(field) for label, field in CSV_FIELDS} for row in rows], columns=[x[0] for x in CSV_FIELDS])
    for label, field in CSV_FIELDS:
        if field in {"retAll", "ret2026", "tradesPerDay", "scanDays", "winRatio", "winHoldH", "holdH",
                     "profitDays", "lossDays", "profitWeeks", "lossWeeks", "profitMonths", "lossMonths",
                     "dayRatio", "weekRatio", "monthRatio"}:
            frame[label] = pd.to_numeric(frame[label], errors="coerce")
        if field in {"trades", "scanDays", "profitDays", "lossDays", "profitWeeks", "lossWeeks", "profitMonths", "lossMonths"}:
            frame[label] = frame[label].astype("Int64")
    frame.to_csv(DASH / "allinone.csv", sep=";", index=False, encoding="utf-8-sig", decimal=",")
    with pd.ExcelWriter(DASH / "Allinone.xlsx", engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="Allinone", index=False)
    print(f"data written: {changed} V4 rows, {len(rows)} total")

    # index.html: columns, filters, render, CSV, colspan
    p = DASH / "index.html"
    lines = p.read_text(encoding="utf-8").splitlines()

    def insert_after(needle, new_line, count=1):
        hit = [i for i, l in enumerate(lines) if needle in l]
        if len(hit) != count:
            raise SystemExit(f"index needle {needle!r}: {len(hit)} hits")
        for i in reversed(hit):
            lines.insert(i + 1, new_line)

    insert_after('data-k="trades" class="num"', '          <th data-k="scanDays" class="num">Toplam Taranan Gün Sayısı<span class="arrow"></span></th>')
    insert_after('data-tf="tradesMin"', '          <th><div class="range"><input data-tf="scanDaysMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="scanDaysMax" placeholder="max" inputmode="numeric"></div></th>')
    insert_after('data-k="winHoldH" class="num"', '          <th data-k="holdH" class="num">Ort İşlem Duruş Süresi (saat)<span class="arrow"></span></th>')
    insert_after('data-tf="winHoldHMin"', '          <th><div class="range"><input data-tf="holdHMin" placeholder="min" inputmode="decimal"><span>–</span><input data-tf="holdHMax" placeholder="max" inputmode="decimal"></div></th>')
    insert_after('fmtIntCell(row.trades)', '        \'<td class="num">\' + fmtIntCell(row.scanDays) + "</td>" +')
    insert_after('fmtHours(row.winHoldH)', '        \'<td class="num">\' + fmtHours(row.holdH) + "</td>" +')
    insert_after('tradesPerDay: "Gün Başına Ort. İşlem",', '    scanDays: "Toplam Taranan Gün Sayısı",')
    insert_after('winRatio: "Karlı/Zararlı İşlem", winHoldH: "Karlı İşlem Ort. Süre",', '    holdH: "Ort İşlem Duruş Süresi",')
    html = "\n".join(lines) + "\n"

    html = html.replace('trades: ["tradesMin", "tradesMax"],', 'trades: ["tradesMin", "tradesMax"],\n    scanDays: ["scanDaysMin", "scanDaysMax"],')
    html = html.replace('winHoldH: ["winHoldHMin", "winHoldHMax"],', 'winHoldH: ["winHoldHMin", "winHoldHMax"],\n    holdH: ["holdHMin", "holdHMax"],')
    html = html.replace('"İşlem Sayısı", "Gün Başına İşlem",', '"İşlem Sayısı", "Toplam Taranan Gün Sayısı", "Gün Başına İşlem",')
    html = html.replace('"Karlı/Zararlı İşlem", "Karlı İşlem Ort. Süre (saat)",', '"Karlı/Zararlı İşlem", "Karlı İşlem Ort. Süre (saat)", "Ort İşlem Duruş Süresi (saat)",')
    html = html.replace('row.trades, csvNum(row.tradesPerDay),', 'row.trades, row.scanDays, csvNum(row.tradesPerDay),')
    html = html.replace('csvNum(row.winRatio), csvNum(row.winHoldH),', 'csvNum(row.winRatio), csvNum(row.winHoldH), csvNum(row.holdH),')
    html = html.replace('colspan="20"', 'colspan="22"')
    if 'data-k="scanDays"' not in html or 'data-k="holdH"' not in html or 'colspan="22"' not in html:
        raise SystemExit("index header patch failed")

    start = html.index("const ROWS = ") + len("const ROWS = ")
    end = html.index("\nconst META", start)
    html = html[:start] + json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + ";" + html[end:]
    mstart = html.index("const META = ") + len("const META = ")
    mend = html.index(";", mstart)
    meta = json.loads(html[mstart:mend])
    meta["generated"] = datetime.now().strftime("%d.%m.%Y %H:%M")
    meta["row_count"] = len(rows)
    html = html[:mstart] + json.dumps(meta, ensure_ascii=False) + html[mend:]
    p.write_text(html, encoding="utf-8")
    print("index.html written")


if __name__ == "__main__":
    main()
