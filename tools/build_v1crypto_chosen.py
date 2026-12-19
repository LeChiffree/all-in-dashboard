#!/usr/bin/env python3
"""Build the compact JSON payload for v1crypto-chosen.html.

Pool conditions (evaluated rows only):
  * retAll > 0.7
  * 150 < trades < 50000
  * holdH <= 320 hours

For each strategy x timeframe pair, keep the best filter variant in the pool
(highest retAll; ties broken by trades, winRatio, lower holdH, lower filter id).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "script_v1" / "allinone_script_v1.parquet"
OUT = ROOT / "script_v1" / "site" / "v1crypto_chosen.json"
TF_ORDER = {"1d": 0, "4h": 1, "1h": 2, "15m": 3}


def _clean(v):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except Exception:
        pass
    if hasattr(v, "item"):
        return v.item()
    return v


def main() -> None:
    df = pd.read_parquet(DATA)
    ev = df[~df["detail"].str.contains("not_run:", regex=False)].copy()
    ev["strategy_id"] = ev["strategy"].str.split(" — ", n=1).str[0]
    ev["filter_id"] = ev["filter"].str.extract(r"^(F\d+|Filtresiz)", expand=False)
    pool = ev[
        (ev["trades"] > 150)
        & (ev["trades"] < 50000)
        & (ev["retAll"] > 0.7)
        & (ev["holdH"] <= 320)
    ].copy()
    if pool["filter_id"].isna().any():
        raise SystemExit("unexpected filter id format")

    pool["eligible_filters"] = pool.groupby(["strategy_id", "timeframe"])["filter"].transform("size")
    max_ret = pool.groupby(["strategy_id", "timeframe"])["retAll"].transform("max")
    tied = (
        pool[pool["retAll"] == max_ret]
        .groupby(["strategy_id", "timeframe"])["filter_id"]
        .agg(lambda s: sorted(set(s)))
    )
    tie_map = {k: v for k, v in tied.items() if len(v) > 1}

    # Highest retAll; ties: more trades, higher winRatio, lower holdH, lower filter id.
    pool = pool.sort_values(
        ["strategy_id", "timeframe", "retAll", "trades", "winRatio", "holdH", "filter_id"],
        ascending=[True, True, False, False, False, True, True],
    )
    best = pool.groupby(["strategy_id", "timeframe"], as_index=False).first()
    best["tf_order"] = best["timeframe"].map(TF_ORDER)
    best = best.sort_values(
        ["retAll", "trades", "strategy_id", "timeframe"],
        ascending=[False, False, True, True],
    ).reset_index(drop=True)

    rows = []
    for i, rec in best.iterrows():
        ties = tie_map.get((rec["strategy_id"], rec["timeframe"]))
        rows.append(
            {
                "rank": i + 1,
                "strategy_id": rec["strategy_id"],
                "strategy": rec["strategy"],
                "timeframe": rec["timeframe"],
                "filter_id": rec["filter_id"],
                "filter": rec["filter"],
                "retAll": float(rec["retAll"]),
                "ret2026": None if pd.isna(rec["ret2026"]) else float(rec["ret2026"]),
                "trades": int(rec["trades"]),
                "holdH": float(rec["holdH"]),
                "winRatio": None if pd.isna(rec["winRatio"]) else float(rec["winRatio"]),
                "eligible_filters": int(rec["eligible_filters"]),
                "tied_filters": ties if ties else None,
            }
        )

    by_tf = {tf: int((best["timeframe"] == tf).sum()) for tf in TF_ORDER}
    payload = {
        "title": "V1Crypto Chosen",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "Script V1",
        "conditions": {
            "retAll_gt": 0.7,
            "trades_gt": 150,
            "trades_lt": 50000,
            "holdH_lte": 320,
            "execution": "HTF signals + 1m trade tracking",
        },
        "selection": "Per strategy x timeframe: highest retAll in pool; ties by trades, winRatio, lower holdH, lower filter id",
        "summary": {
            "combinations": len(rows),
            "unique_strategies": int(best["strategy_id"].nunique()),
            "pool_eligible_rows": int(len(pool)),
            "pairs_with_multiple_filters": int((best["eligible_filters"] > 1).sum()),
            "tied_pairs": int(len(tie_map)),
            "by_timeframe": by_tf,
        },
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT} combinations={len(rows)} strategies={payload['summary']['unique_strategies']} by_tf={by_tf}")


if __name__ == "__main__":
    main()
