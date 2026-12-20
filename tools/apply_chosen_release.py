#!/usr/bin/env python3
"""Publish the curated Chosen list from chosen.json into the static apps."""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
PICKER = ROOT / "picker.html"
README = ROOT / "README.md"
CHOSEN = ROOT / "chosen.json"
VERSION = "v13"


def row_key(row: dict) -> str:
    return "||".join(str(row.get(k, "")) for k in ("source", "strategy", "filter", "timeframe"))


def csv_key(row: dict) -> str:
    return "||".join(row[k] for k in ("Kaynak", "Strateji", "Filtre", "Timeframe"))


def load_rows(html: str) -> list[dict]:
    start = html.index("const ROWS = ") + len("const ROWS = ")
    end = html.index("\nconst META", start)
    return json.loads(html[start:end].rstrip().rstrip(";"))


def import_csv(path: Path, valid_keys: set[str]) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        records = list(csv.DictReader(handle, delimiter=";"))
    keys = [csv_key(row) for row in records]
    if len(keys) != len(set(keys)):
        raise SystemExit("CSV contains duplicate row keys")
    missing = [key for key in keys if key not in valid_keys]
    if missing:
        raise SystemExit(f"CSV contains {len(missing)} keys not found in dashboard data")
    payload = {
        "version": VERSION,
        "generated": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "source": path.name,
        "count": len(keys),
        "bySource": dict(sorted(Counter(row["Kaynak"] for row in records).items())),
        "keys": keys,
    }
    CHOSEN.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        if new in text:
            return text
        raise SystemExit(f"Expected {label} text not found")
    return text.replace(old, new, 1)


def main() -> None:
    index = INDEX.read_text(encoding="utf-8")
    rows = load_rows(index)
    valid_keys = {row_key(row) for row in rows}
    payload = import_csv(Path(sys.argv[1]), valid_keys) if len(sys.argv) > 1 else json.loads(CHOSEN.read_text(encoding="utf-8"))
    keys = payload["keys"]
    invalid = [key for key in keys if key not in valid_keys]
    if invalid:
        raise SystemExit(f"chosen.json contains {len(invalid)} invalid keys")

    version = payload.get("version", VERSION)
    meta = {
        "generated": payload["generated"],
        "rule": payload.get("rule", "chosen.json curated listesi"),
        "count": len(keys),
        "bySource": payload["bySource"],
        "groupBy": payload.get("groupBy", ["source", "strategy"]),
        "curated": True,
    }
    block = (
        "\n// >>> AUTO_CHOSEN (chosen.json tarafindan uretilir; elle duzenlemeyin)\n"
        f"const AUTO_CHOSEN = {json.dumps(keys, ensure_ascii=False, separators=(',', ':'))};\n"
        f"const AUTO_CHOSEN_META = {json.dumps(meta, ensure_ascii=False, separators=(',', ':'))};\n"
        "// <<< AUTO_CHOSEN\n"
    )
    index, count = re.subn(r"\n// >>> AUTO_CHOSEN.*?// <<< AUTO_CHOSEN\n", block, index, count=1, flags=re.S)
    if count != 1:
        raise SystemExit("AUTO_CHOSEN block not found")
    index = re.sub(r'allinone_chosen_v\d+', f'allinone_chosen_{version}', index)
    index = index.replace("  dedupeChosenAcrossSources();\n", "")
    INDEX.write_text(index, encoding="utf-8")

    picker = PICKER.read_text(encoding="utf-8")
    picker = re.sub(r"allinone_chosen_v\d+", f"allinone_chosen_{version}", picker)
    marker = "const allowedSources=['BigPlan','Book Signal','Indikator Akademi','Paper ML','V4 Short','V1Crypto Chosen'];"
    defaults = marker + "\nconst DEFAULT_CHOSEN=" + json.dumps(keys, ensure_ascii=False, separators=(",", ":")) + ";"
    picker = re.sub(re.escape(marker) + r"(?:\nconst DEFAULT_CHOSEN=.*?;)?", lambda _: defaults, picker, count=1)
    picker, count = re.subn(
        r"function (?:seedFeasibleChosen|seedDefaultChosen)\(\)\{.*?\n\}",
        "function seedDefaultChosen(){\n  const valid=new Set(rows.map(key));chosen=new Set(DEFAULT_CHOSEN.filter(k=>valid.has(k)));saveChosen();\n}",
        picker,
        count=1,
        flags=re.S,
    )
    if count != 1:
        raise SystemExit("Picker seed function not found")
    picker = picker.replace("if(!hasStoredChosen)seedFeasibleChosen();else dedupeChosenAcrossSources();", "if(!hasStoredChosen)seedDefaultChosen();")
    picker = picker.replace("if(!hasStoredChosen)seedDefaultChosen();else dedupeChosenAcrossSources();", "if(!hasStoredChosen)seedDefaultChosen();")
    PICKER.write_text(picker, encoding="utf-8")

    readme = README.read_text(encoding="utf-8")
    readme = re.sub(r"allinone_chosen_v\d+", f"allinone_chosen_{version}", readme)
    readme = re.sub(
        r"- Seçim `allinone_chosen_v\d+` anahtarıyla.*?`chosen.json` dosyasında tutulur\.",
        f"- Seçim `allinone_chosen_{version}` anahtarıyla `localStorage`'da saklanır. Başlangıç listesi `chosen.json` dosyasında tutulur ({len(keys)} seçim).",
        readme,
        count=1,
        flags=re.S,
    )
    README.write_text(readme, encoding="utf-8")
    print(f"Chosen release {version}: {len(keys)} rows; {payload['bySource']}")


if __name__ == "__main__":
    main()
