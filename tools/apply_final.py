#!/usr/bin/env python3
"""All-in Dashboard tek-veri guncelleyici.

- BigPlan pro_bundle.json'daki 563+ durumu yeniden hesaplar.
- Indikator Akademi agg/{0..599}.bin x 31 filtreyi yeniden hesaplar.
- Book Signal satirlarinda varsa *Fixed degerlerini tek veriye terfi ettirir.
- Tum *Fixed / *Strict / fixNote alanlarini siler; tek "All Getiri" ve
  "2026 Getiri" birakir.
- allinone.json / allinone.csv / Allinone.xlsx / index.html dosyalarini yazar.

Kullanim:
    python tools/apply_final.py
    python tools/apply_final.py --check
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import struct
from pathlib import Path

import numpy as np
import pandas as pd

DASH = Path(__file__).resolve().parents[1]
PROJECTS = DASH.parent
BP_BUNDLE = Path(os.environ.get("BP_BUNDLE", r"D:\BigPlan\out\pro_bundle.json"))
BP_DATA = Path(os.environ.get("BP_DATA", r"D:\BigPlan\out\pro_data.json"))
BOOK_DATA = Path(os.environ.get(
    "BOOK_DATA",
    PROJECTS / "book-signal-review" / "backtest" / "filter_layer" / "dashboard_data.json",
))
IA_DASH = PROJECTS / "indikator-akademi" / "tools" / "dash" / "data"
IA_SCEN = IA_DASH / "scenarios.json"
IA_META = IA_DASH / "meta.json"
IA_AGG = IA_DASH / "agg"

ND, NH, NB, F = 1500, 168, 9, 31
SCAN_DAYS = 1500  # BigPlan / Indikator grid (2022-08-01 .. 2026-09-08)
SCAN_BY_SOURCE = {
    "BigPlan": 1500,
    "Book Signal": 1492,
    "Indikator Akademi": 1500,
    "Paper ML": 345,
    "V4 Short": 655,
}
HDR = 14
DAY0 = dt.date(2022, 8, 1)
D26 = (dt.date(2026, 1, 1) - DAY0).days
SOURCE_ORDER = ["BigPlan", "Book Signal", "Paper ML", "Indikator Akademi", "V4 Short", "V1Crypto Chosen"]
METRIC_KEYS = [
    "retAll", "ret2026", "trades", "scanDays", "winRatio", "winHoldH", "holdH",
    "profitDays", "lossDays", "profitWeeks", "lossWeeks", "profitMonths", "lossMonths",
]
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


def fbytes(n_sym: int) -> int:
    raw = HDR * 8 + ND * 12 + NH * 12 + NB * 12 + n_sym * 16
    return (raw + 7) // 8 * 8


def parse_block(buf: bytes, off: int, n_sym: int) -> dict:
    keys = ["n", "wins", "sumR", "sumR2", "grossW", "grossL", "barsSum", "best", "worst",
            "winBars", "longN", "longSumR", "shortN", "shortSumR"]
    d = {}
    v = np.frombuffer(buf, dtype="<f8", count=HDR, offset=off)
    for k, x in zip(keys, v):
        d[k] = float(x)
    off += HDR * 8

    def take(dtype, n):
        nonlocal off
        a = np.frombuffer(buf, dtype=dtype, count=n, offset=off)
        off += n * np.dtype(dtype).itemsize
        return a

    d["dPos"] = take("<f4", ND)
    d["dNeg"] = take("<f4", ND)
    d["dCnt"] = take("<u4", ND)
    d["hPos"] = take("<f4", NH)
    d["hNeg"] = take("<f4", NH)
    d["hCnt"] = take("<u4", NH)
    d["uPos"] = take("<f4", NB)
    d["uNeg"] = take("<f4", NB)
    d["uCnt"] = take("<u4", NB)
    return d


def periods_from_daily(p, ng, cnt) -> tuple[int, int, int, int, int, int]:
    p = np.asarray(p, dtype=float)
    ng = np.asarray(ng, dtype=float)
    cnt = np.asarray(cnt, dtype=float)
    active = cnt > 0
    net = p - ng
    prof_d = int(((net > 0) & active).sum())
    loss_d = int(((net < 0) & active).sum())
    weeks: dict[str, float] = {}
    months: dict[tuple[int, int], float] = {}
    for i in np.nonzero(active)[0]:
        day = DAY0 + dt.timedelta(days=int(i))
        wk = (day - dt.timedelta(days=day.weekday())).isoformat()
        weeks[wk] = weeks.get(wk, 0.0) + float(net[i])
        mo = (day.year, day.month)
        months[mo] = months.get(mo, 0.0) + float(net[i])
    prof_w = sum(1 for x in weeks.values() if x > 0)
    loss_w = sum(1 for x in weeks.values() if x < 0)
    prof_m = sum(1 for x in months.values() if x > 0)
    loss_m = sum(1 for x in months.values() if x < 0)
    return prof_d, loss_d, prof_w, loss_w, prof_m, loss_m


def ratio(profit, loss):
    return round(float(profit) / float(loss), 4) if (profit is not None and loss) else None


def add_ratios(row: dict) -> None:
    row["dayRatio"] = ratio(row.get("profitDays"), row.get("lossDays"))
    row["weekRatio"] = ratio(row.get("profitWeeks"), row.get("lossWeeks"))
    row["monthRatio"] = ratio(row.get("profitMonths"), row.get("lossMonths"))


def ia_metrics(d: dict) -> dict:
    n = float(d["n"])
    wins = float(d["wins"])
    if n <= 0:
        return {k: None for k in METRIC_KEYS} | {"trades": 0}
    p = d["dPos"].astype(float)
    ng = d["dNeg"].astype(float)
    c = d["dCnt"].astype(float)
    n26 = float(c[D26:].sum())
    ret26 = float((p[D26:].sum() - ng[D26:].sum()) / n26 * 100) if n26 > 0 else 0.0
    pd_, ld, pw, lw, pm, lm = periods_from_daily(p, ng, c)
    losses = n - wins
    return {
        "retAll": round(float(d["sumR"] / n * 100), 4),
        "ret2026": round(ret26, 4),
        "trades": int(n),
        "scanDays": SCAN_DAYS,
        "winRatio": round(wins / losses, 4) if losses > 0 else None,
        "winHoldH": round(float(d["winBars"] / wins / 60.0), 2) if wins > 0 else None,
        "holdH": round(float(d["barsSum"] / n / 60.0), 2) if n > 0 else None,
        "profitDays": pd_, "lossDays": ld,
        "profitWeeks": pw, "lossWeeks": lw,
        "profitMonths": pm, "lossMonths": lm,
    }


def bp_metrics(st: dict) -> dict:
    agg = st.get("agg") or {}
    n = int(agg.get("n") or 0)
    p = agg.get("dayPosC") or []
    ng = agg.get("dayNegC") or []
    cnt = [1 if (a or b) else 0 for a, b in zip(p, ng)]
    pd_, ld, pw, lw, pm, lm = periods_from_daily(p, ng, cnt)
    w = int(agg.get("w") or 0)
    losses = max(0, n - w)
    return {
        "retAll": round(float(st.get("totAvg") or 0) * 100, 4),
        "ret2026": round(float(st.get("y26Avg") or 0) * 100, 4),
        "trades": n,
        "scanDays": SCAN_DAYS,
        "winRatio": round(w / losses, 4) if losses > 0 else None,
        "winHoldH": round(float(agg.get("durWin") or 0) / w, 2) if w > 0 else None,
        "holdH": (round(float(agg["durSum"]) / n, 2)
                  if n > 0 and agg.get("durSum") is not None else None),
        "profitDays": pd_, "lossDays": ld,
        "profitWeeks": pw, "lossWeeks": lw,
        "profitMonths": pm, "lossMonths": lm,
    }


def trade_rate(row: dict) -> float | None:
    """Gün başına ortalama işlem: işlem / toplam taranan gün (yoksa aktif gün)."""
    trades = row.get("trades")
    scan = row.get("scanDays")
    profit = row.get("profitDays")
    loss = row.get("lossDays")
    if trades is None:
        return None
    days = float(scan) if scan not in (None, 0, 0.0) else None
    if days is None and profit is not None and loss is not None:
        days = float(profit) + float(loss)
    if not days or days <= 0:
        return None
    return round(float(trades) / days, 6)


def make_row(source: str, strategy: str, filt: str, timeframe: str, detail: str, metrics: dict) -> dict:
    row = {
        "source": source, "strategy": strategy, "filter": filt, "timeframe": timeframe,
        "detail": detail,
    }
    row.update(metrics)
    add_ratios(row)
    row["tradesPerDay"] = trade_rate(row)
    return row


def promote_book_fixed(rows: list[dict]) -> None:
    """Book Signal'de *Fixed alanlari tek gercek veriye terfi ettir."""
    keys = METRIC_KEYS
    for row in rows:
        if row.get("source") != "Book Signal":
            continue
        for key in keys:
            fixed = row.get(key + "Fixed")
            if fixed is not None:
                row[key] = fixed
        add_ratios(row)


def build_bigplan_rows(old_rows: list[dict]) -> list[dict]:
    src = BP_DATA if BP_DATA.exists() else BP_BUNDLE
    bundle = json.loads(src.read_text(encoding="utf-8"))
    old_by_key = {}
    for row in old_rows:
        if row.get("source") == "BigPlan":
            key = str(row.get("detail", "")).split(" → ")[-1]
            old_by_key[key] = row
    out = []
    for st in bundle.get("states", []):
        key = st["key"]
        old = old_by_key.get(key)
        metrics = bp_metrics(st)
        if old:
            row = dict(old)
            row.update(metrics)
        else:
            row = make_row("BigPlan", st.get("title") or st.get("id", ""), st.get("ad") or "Filtresiz (Temel)",
                           st.get("tf", ""), f"bigplan-backtest-lab/out/pro_data.json → {key}", metrics)
        add_ratios(row)
        row["tradesPerDay"] = trade_rate(row)
        out.append(row)
    return out


def book_metrics(b: dict) -> dict:
    """Book Signal filter_layer result -> Allinone metric set."""
    n = int(b.get("n") or 0)
    if n <= 0:
        return {k: None for k in METRIC_KEYS} | {"trades": 0}
    wins = int(b.get("wins") or 0)
    losses = int(b.get("losses") if b.get("losses") is not None else n - wins)
    if losses > 0:
        win_ratio = round(wins / losses, 4)
    elif wins:
        win_ratio = round(float(wins), 4)
    else:
        win_ratio = None
    return {
        "retAll": round(float(b.get("avg_net") or 0) * 100, 4),
        "ret2026": None if b.get("ret_2026") is None else round(float(b["ret_2026"]) * 100, 4),
        "trades": n,
        "scanDays": int(b.get("scanned_days") or 1492),
        "winRatio": win_ratio,
        "winHoldH": None if b.get("win_hold_h") is None else round(float(b["win_hold_h"]), 2),
        "holdH": None if b.get("avg_hold_h") is None else round(float(b["avg_hold_h"]), 2),
        "profitDays": int(b.get("profitDays") or 0),
        "lossDays": int(b.get("lossDays") or 0),
        "profitWeeks": int(b.get("profitWeeks") or 0),
        "lossWeeks": int(b.get("lossWeeks") or 0),
        "profitMonths": int(b.get("profitMonths") or 0),
        "lossMonths": int(b.get("lossMonths") or 0),
        # Cost audit fields (not rendered as table columns, kept in allinone.json).
        "feeBps": round(float(b.get("fee_bps") or 0.0), 3),
        "slipBps": round(float(b.get("slip_bps") or 0.0), 3),
        "fundingBps": round(float(b.get("funding_bps") or 0.0), 3),
        "costBps": round(float(b.get("cost_bps") or 0.0), 3),
    }


def build_book_rows(old_rows: list[dict]) -> list[dict]:
    """Update existing Book Signal rows from the filter-layer backtest payload.

    Existing strategy/filter/timeframe keys are preserved; no new rows are
    added here.  This keeps the published catalog and Chosen keys stable while
    every disclosed metric is refreshed from the latest backtest.
    """
    if not BOOK_DATA.exists():
        print(f"Book Signal kaynağı yok: {BOOK_DATA}")
        return [dict(r) for r in old_rows if r.get("source") == "Book Signal"]
    payload = json.loads(BOOK_DATA.read_text(encoding="utf-8"))
    by_key = {}
    for b in payload.get("results", []):
        by_key[(str(b.get("sid")), str(b.get("filter_id")))] = b
    out = []
    updated = missing = 0
    for row in old_rows:
        if row.get("source") != "Book Signal":
            continue
        parts = [p.strip() for p in str(row.get("detail", "")).split("·")]
        key = (parts[-2], parts[-1]) if len(parts) >= 2 else (None, None)
        b = by_key.get(key)
        if not b:
            missing += 1
            out.append(dict(row))
            continue
        new = dict(row)
        new.update(book_metrics(b))
        add_ratios(new)
        new["tradesPerDay"] = trade_rate(new)
        out.append(new)
        updated += 1
    print(f"Book Signal: {updated:,} güncellendi, {missing:,} eşleşmedi")
    return out


def build_indikator_rows(old_rows: list[dict]) -> list[dict]:
    scen = json.loads(IA_SCEN.read_text(encoding="utf-8"))
    meta = json.loads(IA_META.read_text(encoding="utf-8"))
    n_sym = len(scen["symbols"])
    fb = fbytes(n_sym)
    old_by_detail = {}
    for row in old_rows:
        if row.get("source") == "Indikator Akademi":
            old_by_detail[str(row.get("detail", ""))] = row
    out = []
    for si, s in enumerate(meta["scenarios"]):
        path = IA_AGG / f"{si}.bin"
        buf = path.read_bytes()
        for fid in range(F):
            d = parse_block(buf, fid * fb, n_sym)
            metrics = ia_metrics(d)
            detail = f"indikator-akademi/tools/dash/data/agg/{si}.bin → filter {fid}"
            row = old_by_detail.get(detail)
            filt = scen["filters"][fid]["label"]
            # Bozuk/taşmış sayaç bloklarında eski geçerli satırı koru.
            if metrics.get("trades", 0) and metrics["trades"] > 1_000_000_000:
                if row:
                    out.append(dict(row))
                    continue
                metrics = {k: None for k in METRIC_KEYS} | {"trades": 0}
            if row:
                row = dict(row)
                row.update(metrics)
            else:
                row = make_row("Indikator Akademi", s.get("title") or s.get("name") or "",
                               filt, s.get("tf") or "", detail, metrics)
            add_ratios(row)
            row["tradesPerDay"] = trade_rate(row)
            out.append(row)
    return out


def order_rows(rows: list[dict]) -> list[dict]:
    by_source = {s: [] for s in SOURCE_ORDER}
    other = []
    for row in rows:
        by_source.setdefault(row.get("source", ""), []).append(row)
    out = []
    for source in SOURCE_ORDER:
        out.extend(by_source.get(source, []))
    for source, items in by_source.items():
        if source not in SOURCE_ORDER:
            out.extend(items)
    return out


def write_tables(rows: list[dict], columns: list[str]) -> None:
    payload = {
        "generated": dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "row_count": len(rows),
        "columns": columns,
        "rows": rows,
    }
    (DASH / "allinone.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    frame = pd.DataFrame(
        [{label: row.get(field) for label, field in CSV_FIELDS} for row in rows],
        columns=[label for label, _ in CSV_FIELDS],
    )
    for label, field in CSV_FIELDS:
        if field in {"retAll", "ret2026", "tradesPerDay", "winRatio", "winHoldH", "holdH",
                     "profitDays", "lossDays", "profitWeeks", "lossWeeks",
                     "profitMonths", "lossMonths", "dayRatio", "weekRatio", "monthRatio"}:
            frame[label] = pd.to_numeric(frame[label], errors="coerce")
    for label, field in CSV_FIELDS:
        if field in {"trades", "scanDays", "profitDays", "lossDays", "profitWeeks", "lossWeeks",
                     "profitMonths", "lossMonths"}:
            frame[label] = pd.to_numeric(frame[label], errors="coerce")
            frame[label] = frame[label].where(frame[label].between(-9.22e18, 9.22e18))
            frame[label] = frame[label].astype("Int64")
    frame.to_csv(DASH / "allinone.csv", sep=";", index=False, encoding="utf-8-sig", decimal=",")
    with pd.ExcelWriter(DASH / "Allinone.xlsx", engine="openpyxl") as writer:
        frame.to_excel(writer, sheet_name="Allinone", index=False)
    print(f"yazıldı: allinone.json / allinone.csv / Allinone.xlsx ({len(rows):,} satır)")


def patch_html(rows: list[dict], columns: list[str]) -> None:
    path = DASH / "index.html"
    html = path.read_text(encoding="utf-8")

    # 1) ROWS blogu
    start = html.index("const ROWS = ") + len("const ROWS = ")
    end = html.index("\nconst META", start)
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    html = html[:start] + payload + ";" + html[end:]

    # 2) META
    mstart = html.index("const META = ") + len("const META = ")
    mend = html.index(";", mstart)
    meta = {
        "generated": dt.datetime.now().strftime("%d.%m.%Y %H:%M"),
        "row_count": len(rows),
        "sources": SOURCE_ORDER,
    }
    html = html[:mstart] + json.dumps(meta, ensure_ascii=False) + html[mend:]

    # 3) Duzeltilmis deger kutusu ve singular script'i
    html = re.sub(r'\s*<label class="fix-toggle".*?</label>', "", html, flags=re.S)
    html = re.sub(r'\s*<script src="singular/summary\.js"></script>', "", html, flags=re.S)

    # 4) Tablo basligi ve filtre satiri
    thead = """      <thead>
        <tr>
          <th class="pick"><button id="selectAll" class="add-btn select-all" type="button" title="Görünen tüm satırları Chosen listesine ekle">+</button></th>
          <th data-k="source">Kaynak<span class="arrow"></span></th>
          <th data-k="strategy">Strateji<span class="arrow"></span></th>
          <th data-k="filter">Filtre<span class="arrow"></span></th>
          <th data-k="timeframe">Timeframe<span class="arrow"></span></th>
          <th data-k="retAll" class="num">All Getiri %<span class="arrow"></span></th>
          <th data-k="ret2026" class="num">2026 Getiri %<span class="arrow"></span></th>
          <th data-k="trades" class="num">İşlem Sayısı<span class="arrow"></span></th>
          <th data-k="scanDays" class="num" title="Backtestin taradığı toplam gün sayısı">Toplam Taranan Gün Sayısı<span class="arrow"></span></th>
          <th data-k="tradesPerDay" class="num" title="İşlem sayısı / toplam taranan gün">Gün Başına Ort. İşlem<span class="arrow"></span></th>
          <th data-k="winRatio" class="num">Karlı/Zararlı İşlem<span class="arrow"></span></th>
          <th data-k="winHoldH" class="num">Karlı İşlem Ort. Süre (saat)<span class="arrow"></span></th>
          <th data-k="holdH" class="num">Ort İşlem Duruş Süresi (saat)<span class="arrow"></span></th>
          <th data-k="profitDays" class="num">Karlı Gün<span class="arrow"></span></th>
          <th data-k="lossDays" class="num">Karsız Gün<span class="arrow"></span></th>
          <th data-k="dayRatio" class="num">Gün Oranı<span class="arrow"></span></th>
          <th data-k="profitWeeks" class="num">Karlı Hafta<span class="arrow"></span></th>
          <th data-k="lossWeeks" class="num">Karsız Hafta<span class="arrow"></span></th>
          <th data-k="weekRatio" class="num">Hafta Oranı<span class="arrow"></span></th>
          <th data-k="profitMonths" class="num">Karlı Ay<span class="arrow"></span></th>
          <th data-k="lossMonths" class="num">Karsız Ay<span class="arrow"></span></th>
          <th data-k="monthRatio" class="num">Ay Oranı<span class="arrow"></span></th>
        </tr>
        <tr class="filters">
          <th></th>
          <th><input data-tf="source" placeholder="kaynak ara" autocomplete="off"></th>
          <th><input data-tf="strategy" placeholder="strateji ara" autocomplete="off"></th>
          <th><input data-tf="filter" placeholder="filtre ara" autocomplete="off"></th>
          <th><input data-tf="timeframe" placeholder="tf" autocomplete="off"></th>
          <th><div class="range"><input data-tf="retAllMin" placeholder="min" inputmode="decimal"><span>–</span><input data-tf="retAllMax" placeholder="max" inputmode="decimal"></div></th>
          <th><div class="range"><input data-tf="ret2026Min" placeholder="min" inputmode="decimal"><span>–</span><input data-tf="ret2026Max" placeholder="max" inputmode="decimal"></div></th>
          <th><div class="range"><input data-tf="tradesMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="tradesMax" placeholder="max" inputmode="numeric"></div></th>
          <th><div class="range"><input data-tf="scanDaysMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="scanDaysMax" placeholder="max" inputmode="numeric"></div></th>
          <th><div class="range"><input data-tf="tradesPerDayMin" placeholder="min" inputmode="decimal"><span>–</span><input data-tf="tradesPerDayMax" placeholder="max" inputmode="decimal"></div></th>
          <th><div class="range"><input data-tf="winRatioMin" placeholder="min" inputmode="decimal"><span>–</span><input data-tf="winRatioMax" placeholder="max" inputmode="decimal"></div></th>
          <th><div class="range"><input data-tf="winHoldHMin" placeholder="min" inputmode="decimal"><span>–</span><input data-tf="winHoldHMax" placeholder="max" inputmode="decimal"></div></th>
          <th><div class="range"><input data-tf="holdHMin" placeholder="min" inputmode="decimal"><span>–</span><input data-tf="holdHMax" placeholder="max" inputmode="decimal"></div></th>
          <th><div class="range"><input data-tf="profitDaysMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="profitDaysMax" placeholder="max" inputmode="numeric"></div></th>
          <th><div class="range"><input data-tf="lossDaysMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="lossDaysMax" placeholder="max" inputmode="numeric"></div></th>
          <th></th>
          <th><div class="range"><input data-tf="profitWeeksMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="profitWeeksMax" placeholder="max" inputmode="numeric"></div></th>
          <th><div class="range"><input data-tf="lossWeeksMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="lossWeeksMax" placeholder="max" inputmode="numeric"></div></th>
          <th></th>
          <th><div class="range"><input data-tf="profitMonthsMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="profitMonthsMax" placeholder="max" inputmode="numeric"></div></th>
          <th><div class="range"><input data-tf="lossMonthsMin" placeholder="min" inputmode="numeric"><span>–</span><input data-tf="lossMonthsMax" placeholder="max" inputmode="numeric"></div></th>
          <th></th>
        </tr>
      </thead>"""
    html = re.sub(r"      <thead>.*?      </thead>", thead, html, count=1, flags=re.S)

    # 5) FIXED_ROWS blogunu kaldir
    html = re.sub(r"const FIX_KEYS = \[.*?let DATA = ROWS;", "let DATA = ROWS;", html, count=1, flags=re.S)

    # 6) Singular blogunu kaldir; oranlari yeniden hesapla
    ratio_block = """for (const row of ROWS) {
  row.dayRatio = periodRatio(row.profitDays, row.lossDays);
  row.weekRatio = periodRatio(row.profitWeeks, row.lossWeeks);
  row.monthRatio = periodRatio(row.profitMonths, row.lossMonths);
}

"""
    html = re.sub(r"// Singular.*?(?=const rowByKey)", ratio_block, html, count=1, flags=re.S)

    # 7) renderTable
    render = r"""function renderTable() {
  const rows = filteredRows();
  const pageSize = state.pageSize || rows.length || 1;
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  if (state.page > pages) state.page = pages;
  const start = (state.page - 1) * pageSize;
  const pageRows = rows.slice(start, start + pageSize);

  const tbody = $("tbody");
  if (!pageRows.length) {
    tbody.innerHTML = '<tr><td colspan="22" class="empty">Bu filtrelerle satır bulunamadı.</td></tr>';
  } else {
    tbody.innerHTML = pageRows.map((row) => {
      const key = rowKey(row);
      const isChosen = chosen.has(key);
      const srcClass = "src " + (sourceClass[row.source] || "other");
      return '<tr class="' + (isChosen ? "chosen-row" : "") + '">' +
        '<td class="pick"><button type="button" class="add-btn' + (isChosen ? " chosen" : "") +
        '" data-key="' + esc(key) + '" title="' + (isChosen ? "Chosen listesinden çıkar" : "Chosen listesine ekle") +
        '">' + (isChosen ? "✓" : "+") + "</button></td>" +
        '<td><span class="' + srcClass + '">' + esc(row.source) + "</span></td>" +
        '<td><div class="stname">' + esc(row.strategy) + "</div></td>" +
        '<td><div class="fname">' + esc(row.filter) + "</div></td>" +
        '<td><span class="tf">' + esc(row.timeframe) + "</span></td>" +
        '<td class="num">' + fmtPct(row.retAll) + "</td>" +
        '<td class="num">' + fmtPct(row.ret2026) + "</td>" +
        '<td class="num">' + fmtIntCell(row.trades) + "</td>" +
        '<td class="num">' + fmtIntCell(row.scanDays) + "</td>" +
        '<td class="num">' + fmtDecimal(row.tradesPerDay) + "</td>" +
        '<td class="num">' + fmtRatio(row.winRatio) + "</td>" +
        '<td class="num">' + fmtHours(row.winHoldH) + "</td>" +
        '<td class="num">' + fmtHours(row.holdH) + "</td>" +
        '<td class="num">' + fmtIntCell(row.profitDays) + "</td>" +
        '<td class="num">' + fmtIntCell(row.lossDays) + "</td>" +
        '<td class="num">' + fmtRatio(row.dayRatio) + "</td>" +
        '<td class="num">' + fmtIntCell(row.profitWeeks) + "</td>" +
        '<td class="num">' + fmtIntCell(row.lossWeeks) + "</td>" +
        '<td class="num">' + fmtRatio(row.weekRatio) + "</td>" +
        '<td class="num">' + fmtIntCell(row.profitMonths) + "</td>" +
        '<td class="num">' + fmtIntCell(row.lossMonths) + "</td>" +
        '<td class="num">' + fmtRatio(row.monthRatio) + "</td>" +
        "</tr>";
    }).join("");
    tbody.querySelectorAll(".add-btn").forEach((button) => {
      button.addEventListener("click", () => toggleChosen(button.dataset.key));
    });
  }

  if (state.view === "chosen") {
    $("count").textContent = fmtInt(rows.length) + " seçili satır gösteriliyor (toplam " + fmtInt(chosen.size) + " seçili)";
  } else {
    $("count").textContent = fmtInt(rows.length) + " satır gösteriliyor (toplam " + fmtInt(DATA.length) + ")";
  }
  $("pageInfo").textContent = "Sayfa " + state.page + " / " + pages;
  $("prev").disabled = state.page <= 1;
  $("next").disabled = state.page >= pages;

  const labels = {
    source: "Kaynak", strategy: "Strateji", filter: "Filtre", timeframe: "Timeframe",
    retAll: "All Getiri", ret2026: "2026 Getiri", trades: "İşlem",
    scanDays: "Toplam Taranan Gün Sayısı",
    tradesPerDay: "Gün Başına Ort. İşlem",
    winRatio: "Karlı/Zararlı İşlem", winHoldH: "Karlı İşlem Ort. Süre",
    holdH: "Ort İşlem Duruş Süresi (saat)",
    profitDays: "Karlı Gün", lossDays: "Karsız Gün",
    profitWeeks: "Karlı Hafta", lossWeeks: "Karsız Hafta",
    profitMonths: "Karlı Ay", lossMonths: "Karsız Ay",
  };
  $("sortInfo").textContent = "Sıralama: " + (labels[state.sortKey] || state.sortKey) +
    (state.sortDir < 0 ? " ↓" : " ↑");

  const visibleKeys = rows.map(rowKey);
  const allVisibleSelected = visibleKeys.length > 0 && visibleKeys.every((key) => chosen.has(key));
  const selectAll = $("selectAll");
  selectAll.textContent = state.view === "chosen" ? "−" : (allVisibleSelected ? "✓" : "+");
  selectAll.title = state.view === "chosen"
    ? "Görünen seçili satırları Chosen listesinden çıkar"
    : (allVisibleSelected ? "Görünen tüm satırları Chosen listesinden çıkar" : "Görünen tüm satırları Chosen listesine ekle");

  document.querySelectorAll("thead tr:first-child th").forEach((th) => {
    const arrow = th.querySelector(".arrow");
    if (!arrow) return;
    arrow.textContent = th.dataset.k === state.sortKey ? (state.sortDir < 0 ? "↓" : "↑") : "";
  });
}

"""
    html = re.sub(r"function renderTable\(\) \{.*?(?=function resetPageAndRender\(\))", render, html, count=1, flags=re.S)

    # 8) CSV indirme
    csv_fn = r"""function downloadChosenCsv() {
  const rows = [...chosen].map((key) => rowByKey.get(key)).filter(Boolean).sort(cmp);
  if (!rows.length) return;
  const headers = ["Kaynak", "Strateji", "Filtre", "Timeframe",
    "All Getiri %", "2026 Getiri %", "İşlem Sayısı", "Toplam Taranan Gün Sayısı", "Gün Başına Ort. İşlem",
    "Karlı/Zararlı İşlem", "Karlı İşlem Ort. Süre (saat)", "Ort İşlem Duruş Süresi (saat)",
    "Karlı Gün", "Karsız Gün", "Gün Oranı",
    "Karlı Hafta", "Karsız Hafta", "Hafta Oranı",
    "Karlı Ay", "Karsız Ay", "Ay Oranı"];
  const lines = [headers.map(csvEscape).join(";")];
  rows.forEach((row) => {
    lines.push([
      row.source, row.strategy, row.filter, row.timeframe,
      csvNum(row.retAll), csvNum(row.ret2026), row.trades, row.scanDays, csvNum(row.tradesPerDay),
      csvNum(row.winRatio), csvNum(row.winHoldH), csvNum(row.holdH),
      row.profitDays, row.lossDays, csvNum(row.dayRatio),
      row.profitWeeks, row.lossWeeks, csvNum(row.weekRatio),
      row.profitMonths, row.lossMonths, csvNum(row.monthRatio),
    ].map(csvEscape).join(";"));
  });
  const blob = new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "allinone_chosen_" + new Date().toISOString().slice(0, 10) + ".csv";
  anchor.style.display = "none";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

"""
    html = re.sub(r"function downloadChosenCsv\(\) \{.*?(?=function bind\(\))", lambda _m: csv_fn, html, count=1, flags=re.S)

    # 9) state.fixed ve listener
    html = html.replace("  fixed: false,\n", "")
    html = re.sub(r'\s*\$\(\"fixMode\"\)\.addEventListener\("change".*?\n  \}\);', "", html, count=1, flags=re.S)

    # 10) CSS temizligi: Singular/Fixed kolon ve mod kurallarini kaldir.
    html = re.sub(r"\n  /\* Singular.*?@media", "\n  @media", html, count=1, flags=re.S)

    # 11) Metin icinde kalan singular (S) aciklamasini kaldir.
    html = re.sub(r'\s*<b>\(S\):</b>[^\n]*\n[^\n]*', "", html, count=1)

    # 12) Duzeltilmis/Singular ifadesi gecen eski JS yorumlarini kaldir.
    html = re.sub(r"(?im)^[ \t]*//.*(?:d[uü]zeltilmi[sş]|singular).*\r?\n", "", html)

    # 13) Duplicate dedupe fonksiyonlarini tek ve ham alanli surumle degistir.
    html = re.sub(r"\nfunction dedupeChosenAcrossSources\(\) \{.*?\n\}\n", "\n", html, count=0, flags=re.S)
    raw_dedupe = """function dedupeChosenAcrossSources() {
  const best = new Map();
  const score = (row) => [
    Number(row.retAll),
    -(Number(row.trades) || 0),
    Number(row.ret2026),
    Number(row.weekRatio),
    Number(row.dayRatio),
    -Number(row.winHoldH),
  ];
  const better = (a, b) => {
    const x = score(a), y = score(b);
    for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] > y[i];
    return false;
  };
  for (const key of chosen) {
    const row = rowByKey.get(key);
    if (!row) continue;
    const group = row.strategy + "||" + row.timeframe;
    const old = best.get(group);
    if (!old || better(row, old)) best.set(group, row);
  }
  const normalized = new Set([...best.values()].map(rowKey));
  if (normalized.size !== chosen.size) {
    chosen = normalized;
    saveChosen();
  }
}

"""
    html = html.replace("function esc(value) {", raw_dedupe + "function esc(value) {", 1)

    path.write_text(html, encoding="utf-8")
    print("yazıldı: index.html (tek veri; Fixed/Singular kolonları kaldırıldı)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    data = json.loads((DASH / "allinone.json").read_text(encoding="utf-8"))
    old_rows = data["rows"]
    promote_book_fixed(old_rows)

    bigplan_rows = build_bigplan_rows(old_rows)
    indikator_rows = build_indikator_rows(old_rows)
    book_rows = build_book_rows(old_rows)
    keep = [r for r in old_rows
            if r.get("source") not in {"BigPlan", "Indikator Akademi", "Book Signal"}]
    rows = order_rows(keep + bigplan_rows + indikator_rows + book_rows)

    # Tum yardimci alanlari temizle
    singular_keys = {
        "sRetAll", "sRet2026", "sTrades", "sWinRatio", "sWinHoldH",
        "sProfitDays", "sLossDays", "sProfitWeeks", "sLossWeeks",
        "sProfitMonths", "sLossMonths", "has_singular",
    }
    for row in rows:
        for key in list(row.keys()):
            if key.endswith("Fixed") or key.endswith("Strict") or key == "fixNote" or key in singular_keys:
                row.pop(key, None)
        if row.get("scanDays") is None:
            row["scanDays"] = SCAN_BY_SOURCE.get(row.get("source"))
        add_ratios(row)
        row["tradesPerDay"] = trade_rate(row)

    columns = [label for label, _ in CSV_FIELDS]
    print(f"BigPlan {len(bigplan_rows):,} | Indikator {len(indikator_rows):,} | toplam {len(rows):,}")
    for source in SOURCE_ORDER:
        print(f"  {source:<20} {sum(1 for r in rows if r.get('source') == source):>6,}".replace(",", "."))

    if args.check:
        return
    write_tables(rows, columns)
    patch_html(rows, columns)


if __name__ == "__main__":
    main()
