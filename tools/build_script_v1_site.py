#!/usr/bin/env python3
"""Build compact per-timeframe JSON payloads for script-v1.html from the
published Script V1 parquet (evaluated rows only; not_run rows stay in the
full downloadable dataset)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "script_v1" / "allinone_script_v1.parquet"
OUT = ROOT / "script_v1" / "site"
TFS = ["1d", "4h", "1h", "15m"]
# compact column order consumed by script-v1.html
FIELDS = [
    "retAll", "ret2026", "trades", "scanDays", "tradesPerDay", "winRatio",
    "winHoldH", "holdH", "profitDays", "lossDays", "dayRatio",
    "profitWeeks", "lossWeeks", "weekRatio", "profitMonths", "lossMonths", "monthRatio",
]


def clean(v):
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return None if (np.isnan(f) or np.isinf(f)) else f
    try:
        if pd.isna(v):
            return None
    except Exception:
        pass
    return v


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in OUT.glob("data_*.json"):
        if stale.stem.replace("data_", "") not in TFS:
            stale.unlink()
    df = pd.read_parquet(DATA)
    ev = df[~df["detail"].str.contains("not_run:", regex=False)].copy()
    manifest = {"timeframes": {}, "total_evaluated_rows": int(len(ev)), "fields": FIELDS}
    for tf in TFS:
        sub = ev[ev["timeframe"] == tf]
        rows = []
        for rec in sub.itertuples(index=False):
            rows.append([
                rec.strategy, rec.filter, tf,
                *[clean(getattr(rec, f)) for f in FIELDS],
            ])
        payload = {
            "timeframe": tf,
            "count": len(rows),
            "columns": ["strategy", "filter", "timeframe", *FIELDS],
            "rows": rows,
        }
        path = OUT / f"data_{tf}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        manifest["timeframes"][tf] = {"count": len(rows), "bytes": path.stat().st_size}
        print(f"{tf}: {len(rows):,} rows, {path.stat().st_size/1e6:.2f} MB")
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"total evaluated: {len(ev):,}; manifest written")


if __name__ == "__main__":
    main()
