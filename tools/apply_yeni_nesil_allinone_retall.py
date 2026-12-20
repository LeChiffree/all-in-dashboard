#!/usr/bin/env python3
"""Add Allinone's All Getiri to every Yeni Nesil row and show both in its table.

For each Yeni Nesil row, the matching Allinone row is found by
(source, strategy, filter, timeframe) and its `retAll` is stored as
`retAllAllinone`. The Yeni Nesil table shows both values in the existing
"All Getiri %" column as "Allinone / Yeni Nesil".

Updates:
  - yeni-nesil.json (`retAllAllinone` on every row)
  - yeni-nesil.csv (extra "Allinone All Getiri %" column)
  - yeni-nesil.html (embedded ROWS + dual All Getiri cell + CSV export)
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLINONE = ROOT / "allinone.json"
YN_JSON = ROOT / "yeni-nesil.json"
YN_CSV = ROOT / "yeni-nesil.csv"
YN_HTML = ROOT / "yeni-nesil.html"


def row_key(r: dict) -> tuple[str, str, str, str]:
    return (
        str(r.get("source", "")),
        str(r.get("strategy", "")),
        str(r.get("filter", "")),
        str(r.get("timeframe", "")),
    )


def add_field_after(row: dict, after: str, field: str, value) -> dict:
    out = {}
    inserted = False
    for k, v in row.items():
        if k == field:
            continue
        out[k] = v
        if k == after:
            out[field] = value
            inserted = True
    if not inserted:
        out[field] = value
    return out


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        if new in text:
            return text
        raise SystemExit(f"Beklenen {label} metni bulunamadı")
    return text.replace(old, new, 1)


def format_csv_number(v) -> str:
    if v is None or v == "":
        return ""
    try:
        num = float(v)
    except (TypeError, ValueError):
        return str(v)
    text = f"{num:.4f}".rstrip("0").rstrip(".")
    if text in ("-0", ""):
        text = "0"
    return text.replace(".", ",")


def main() -> None:
    allinone = json.loads(ALLINONE.read_text(encoding="utf-8"))
    allinone_map = {row_key(r): r.get("retAll") for r in allinone["rows"]}

    yn = json.loads(YN_JSON.read_text(encoding="utf-8"))
    missing = []
    rows = []
    for r in yn["rows"]:
        key = row_key(r)
        if key not in allinone_map:
            missing.append(key)
            base = None
        else:
            base = allinone_map[key]
        rows.append(add_field_after(r, "retAll", "retAllAllinone", base))
    if missing:
        raise SystemExit(f"Allinone eşleşmeyen Yeni Nesil satırı: {len(missing)} örnek={missing[:3]}")
    yn["rows"] = rows
    YN_JSON.write_text(json.dumps(yn, ensure_ascii=False, indent=1), encoding="utf-8")

    # CSV: "All Getiri %" hemen ardına "Allinone All Getiri %" sütunu
    with YN_CSV.open(encoding="utf-8-sig", newline="") as fh:
        csv_rows = list(csv.DictReader(fh, delimiter=";"))
    if len(csv_rows) != len(rows):
        raise SystemExit(f"CSV / JSON satır sayısı farklı: {len(csv_rows)} != {len(rows)}")
    by_key = {row_key(r): r for r in rows}
    old_fields = ["Kaynak", "Strateji", "Filtre", "Timeframe", "All Getiri %", "2026 Getiri %",
                  "İşlem Sayısı", "Toplam Taranan Gün Sayısı", "Gün Başına Ort. İşlem",
                  "Karlı/Zararlı İşlem", "Karlı İşlem Ort. Süre (saat)", "Ort İşlem Duruş Süresi (saat)",
                  "Karlı Gün", "Karsız Gün", "Gün Oranı", "Karlı Hafta", "Karsız Hafta", "Hafta Oranı",
                  "Karlı Ay", "Karsız Ay", "Ay Oranı"]
    new_fields = old_fields[:5] + ["Allinone All Getiri %"] + old_fields[5:]
    with YN_CSV.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=new_fields, delimiter=";", lineterminator="\n")
        writer.writeheader()
        for r in csv_rows:
            key = (r["Kaynak"], r["Strateji"], r["Filtre"], r["Timeframe"])
            yn_row = by_key.get(key)
            if yn_row is None:
                raise SystemExit(f"CSV satırı JSON'da bulunamadı: {key}")
            out = {f: r.get(f, "") for f in old_fields}
            # Eski sütun sırasını koruyarak yeni sütunu ekle
            ordered = {}
            for f in new_fields:
                if f == "Allinone All Getiri %":
                    ordered[f] = format_csv_number(yn_row.get("retAllAllinone"))
                else:
                    ordered[f] = out.get(f, "")
            writer.writerow(ordered)

    # HTML: gömülü ROWS + çift All Getiri hücresi + stiller + CSV sütunu
    html = YN_HTML.read_text(encoding="utf-8")
    start = html.index("const ROWS = ") + len("const ROWS = ")
    end = html.index("\nconst META", start)
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    html = html[:start] + payload + ";" + html[end:]

    if ".dual-ret" not in html:
        html = replace_once(
            html,
            "  .pos{color:var(--pos)}.neg{color:var(--neg)}.dim{color:#71717a}\n",
            "  .pos{color:var(--pos)}.neg{color:var(--neg)}.dim{color:#71717a}\n"
            "  .th-sub{font-size:9.5px;font-weight:500;color:var(--muted);margin-left:4px;letter-spacing:0}\n"
            "  .dual-ret .ret-line{display:flex;justify-content:flex-end;align-items:baseline;gap:5px;line-height:1.3}\n"
            "  .dual-ret .ret-tag{font-family:Inter,ui-sans-serif,system-ui,-apple-system,\"Segoe UI\",Roboto,Arial,sans-serif;font-size:9px;font-weight:600;text-transform:uppercase;letter-spacing:.03em;color:var(--muted)}\n",
            "dual-ret CSS",
        )
    html = replace_once(
        html,
        '<th data-k="retAll" class="num">All Getiri %<span class="arrow"></span></th>',
        '<th data-k="retAll" class="num" title="Hücrede Allinone / Yeni Nesil değerleri; sıralama ve min/max filtresi Yeni Nesil All Getiri\'ye göre">All Getiri %<span class="th-sub">Allinone / Yeni Nesil</span><span class="arrow"></span></th>',
        "All Getiri header",
    )
    old_cell = "<td class=\"num\">${fmtPct(r.retAll)}</td>"
    new_cell = "<td class=\"num dual-ret\"><div class=\"ret-line\"><span class=\"ret-tag\">Allinone</span>${fmtPct(r.retAllAllinone)}</div><div class=\"ret-line\"><span class=\"ret-tag\">Yeni Nesil</span>${fmtPct(r.retAll)}</div></td>"
    html = replace_once(html, old_cell, new_cell, "All Getiri cell")
    html = replace_once(
        html,
        'const cols = ["source","strategy","filter","timeframe","retAll","ret2026"',
        'const cols = ["source","strategy","filter","timeframe","retAll","retAllAllinone","ret2026"',
        "CSV export cols",
    )
    YN_HTML.write_text(html, encoding="utf-8")

    print(f"Yeni Nesil güncellendi: {len(rows):,} satıra retAllAllinone eklendi".replace(",", "."))
    print("index: yeni-nesil.json / yeni-nesil.csv / yeni-nesil.html")


if __name__ == "__main__":
    main()
