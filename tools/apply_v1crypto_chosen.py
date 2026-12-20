#!/usr/bin/env python3
"""Merge the 358 V1Crypto Chosen rows into the Allinone dashboard as a source.

The rows are the per strategy x timeframe best-filter selection produced by
tools/build_v1crypto_chosen.py. Full dashboard metrics are taken from the
published Script V1 per-timeframe payloads (script_v1/site/data_<tf>.json).

Updates:
  - allinone.json / allinone.csv / Allinone.xlsx
  - index.html embedded ROWS/META, source filters and badge styling
  - picker.html allowedSources and loading placeholder
  - menu.html loading placeholder

The script is idempotent: existing "V1Crypto Chosen" rows are replaced.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

import apply_final as af  # noqa: E402

SOURCE = "V1Crypto Chosen"
TFS = ["1d", "4h", "1h", "15m"]
CHOSEN = ROOT / "script_v1" / "site" / "v1crypto_chosen.json"
SITE = ROOT / "script_v1" / "site"
INDEX = ROOT / "index.html"
PICKER = ROOT / "picker.html"
MENU = ROOT / "menu.html"
DATA_JSON = ROOT / "allinone.json"

SOURCES = list(af.SOURCE_ORDER)
if SOURCE not in SOURCES:
    SOURCES.append(SOURCE)

METRIC_FIELDS = [
    "retAll", "ret2026", "trades", "scanDays", "tradesPerDay", "winRatio",
    "winHoldH", "holdH", "profitDays", "lossDays", "dayRatio",
    "profitWeeks", "lossWeeks", "weekRatio", "profitMonths", "lossMonths", "monthRatio",
]


def load_site_rows() -> dict[tuple[str, str, str], dict]:
    out: dict[tuple[str, str, str], dict] = {}
    for tf in TFS:
        payload = json.loads((SITE / f"data_{tf}.json").read_text(encoding="utf-8"))
        cols = payload["columns"]
        for raw in payload["rows"]:
            row = dict(zip(cols, raw))
            out[(tf, row["strategy"], row["filter"])] = row
    return out


def build_v1crypto_rows() -> list[dict]:
    chosen = json.loads(CHOSEN.read_text(encoding="utf-8"))
    site_rows = load_site_rows()
    rows: list[dict] = []
    for item in chosen["rows"]:
        key = (item["timeframe"], item["strategy"], item["filter"])
        hot = site_rows.get(key)
        if hot is None:
            raise SystemExit(f"V1Crypto Chosen satırı Script V1 verisinde bulunamadı: {key}")
        # Seçim özetiyle tam metrik satırının tutarlılığını doğrula.
        for field in ("retAll", "ret2026", "trades", "holdH", "winRatio"):
            if item.get(field) is not None and hot.get(field) is not None:
                if abs(float(item[field]) - float(hot[field])) > 1e-6:
                    raise SystemExit(
                        f"V1Crypto Chosen / Script V1 uyuşmazlığı ({field}): {key} "
                        f"{item[field]} != {hot[field]}"
                    )
        filter_id = item.get("filter_id") or ""
        rank = item.get("rank")
        eligible = item.get("eligible_filters")
        detail = f"script_v1 · V1Crypto Chosen #{rank}"
        if filter_id:
            detail += f" · {filter_id}"
        if eligible is not None:
            detail += f" · {eligible} uygun filtre"
        row = {
            "source": SOURCE,
            "strategy": item["strategy"],
            "filter": item["filter"],
            "timeframe": item["timeframe"],
            "detail": detail,
        }
        for field in METRIC_FIELDS:
            row[field] = hot.get(field)
        rows.append(row)
    if len({(r["strategy"], r["filter"], r["timeframe"]) for r in rows}) != len(rows):
        raise SystemExit("V1Crypto Chosen içinde yinelenen satır anahtarı var")
    return rows


def merge_rows(v1crypto_rows: list[dict]) -> list[dict]:
    payload = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    existing = [r for r in payload["rows"] if r.get("source") != SOURCE]
    by_source: dict[str, list[dict]] = {s: [] for s in SOURCES}
    others: list[dict] = []
    for row in existing + v1crypto_rows:
        source = row.get("source", "")
        if source in by_source:
            by_source[source].append(row)
        else:
            others.append(row)
    return [row for source in SOURCES for row in by_source[source]] + others


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        if new in text:
            return text
        raise SystemExit(f"Beklenen {label} metni bulunamadı")
    return text.replace(old, new, 1)


def patch_index(rows: list[dict], generated_display: str) -> None:
    html = INDEX.read_text(encoding="utf-8")

    # ROWS gömülü verisi
    start = html.index("const ROWS = ") + len("const ROWS = ")
    end = html.index("\nconst META", start)
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    html = html[:start] + payload + ";" + html[end:]

    # META
    mstart = html.index("const META = ") + len("const META = ")
    mend = html.index(";", mstart)
    meta = {
        "generated": generated_display,
        "row_count": len(rows),
        "sources": SOURCES,
    }
    html = html[:mstart] + json.dumps(meta, ensure_ascii=False) + html[mend:]

    # Kaynak sırası + kaynak sınıfı + rozet rengi
    source_order = "const sourceOrder = " + json.dumps(SOURCES, ensure_ascii=False) + ";"
    html = re.sub(r"const sourceOrder = \[.*?\];", lambda _m: source_order, html, count=1)
    if '"V1Crypto Chosen": "v1crypto"' not in html:
        html = replace_once(
            html,
            '  "V4 Short": "v4",\n};',
            '  "V4 Short": "v4",\n  "V1Crypto Chosen": "v1crypto",\n};',
            "sourceClass",
        )
    if ".src.v1crypto" not in html:
        html = replace_once(
            html,
            "  .src.v4 { background: rgba(34,211,238,.10); color: #67e8f9; border-color: rgba(34,211,238,.25); }\n",
            "  .src.v4 { background: rgba(34,211,238,.10); color: #67e8f9; border-color: rgba(34,211,238,.25); }\n"
            "  .src.v1crypto { background: rgba(251,191,36,.10); color: #fcd34d; border-color: rgba(251,191,36,.25); }\n",
            "v1crypto CSS",
        )

    # Hero altındaki kaynak listesi
    html = re.sub(
        r"(<p class=\"sub\">\s*\n\s*)([^<\n]*?)\s+—\s*\n",
        lambda m: m.group(1) + m.group(2) + (" · V1Crypto Chosen" if "V1Crypto Chosen" not in m.group(2) else "") + " —\n",
        html,
        count=1,
    )

    INDEX.write_text(html, encoding="utf-8")


def patch_picker(total: int) -> None:
    text = PICKER.read_text(encoding="utf-8")
    text = text.replace(
        "const allowedSources=['BigPlan','Book Signal','Indikator Akademi','Paper ML','V4 Short'];",
        "const allowedSources=['BigPlan','Book Signal','Indikator Akademi','Paper ML','V4 Short','V1Crypto Chosen'];",
    )
    text = re.sub(
        r"(<div class=\"loading\">)[\d.]+( sonuç yükleniyor…</div>)",
        rf"\g<1>{total:,}\g<2>".replace(",", "."),
        text,
        count=1,
    )
    PICKER.write_text(text, encoding="utf-8")


def patch_menu(total: int) -> None:
    text = MENU.read_text(encoding="utf-8")
    text = re.sub(
        r"(<div class=\"loading\"></div>)[\d.]+( satır yükleniyor…</div>)",
        rf"\g<1>{total:,}\g<2>".replace(",", "."),
        text,
        count=1,
    )
    MENU.write_text(text, encoding="utf-8")


def main() -> None:
    v1crypto_rows = build_v1crypto_rows()
    rows = merge_rows(v1crypto_rows)

    # apply_final.write_tables: allinone.json / allinone.csv / Allinone.xlsx
    columns = [label for label, _ in af.CSV_FIELDS]
    af.write_tables(rows, columns)
    payload = json.loads(DATA_JSON.read_text(encoding="utf-8"))
    generated_dt = dt.datetime.fromisoformat(payload["generated"])
    generated_display = generated_dt.strftime("%d.%m.%Y %H:%M")

    patch_index(rows, generated_display)
    patch_picker(len(rows))
    patch_menu(len(rows))

    print(f"V1Crypto Chosen eklendi: {len(v1crypto_rows)} satır; toplam {len(rows):,} satır".replace(",", "."))
    print(f"kaynaklar: {', '.join(SOURCES)}")


if __name__ == "__main__":
    main()
