#!/usr/bin/env python3
"""Apply the feasible Chosen migration, then rebuild AUTO_CHOSEN."""

from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def replace_if_needed(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    if old not in text:
        raise SystemExit(f"Expected text not found in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def main() -> None:
    replace_if_needed(ROOT / "index.html", 'const STORAGE_KEY = "allinone_chosen_v5";', 'const STORAGE_KEY = "allinone_chosen_v6";')
    replace_if_needed(ROOT / "picker.html", "STORAGE_KEY='allinone_chosen_v5'", "STORAGE_KEY='allinone_chosen_v6'")
    replace_if_needed(
        ROOT / "README.md",
        """- Seçim `allinone_chosen_v5` anahtarıyla `localStorage`'da saklanır. Yeni sürüm;
  düzeltilmiş All getiri ≥ %0,3, düzeltilmiş 2026 getiri > 0, kârlı işlem süresi ≤ 280 saat,
  hafta K/Z ≥ 1,5 ve gün K/Z ≥ 1 kurallarıyla kategori bağımsız tekilleştirilmiş listeyle başlar.""",
        """- Seçim `allinone_chosen_v6` anahtarıyla `localStorage`'da saklanır. Yeni sürüm;
  düzeltilmiş All getiri ≥ %0,3, düzeltilmiş 2026 getiri > 0, kârlı işlem süresi ≤ 280 saat,
  hafta K/Z ≥ 1,5 ve gün K/Z ≥ 1 kurallarıyla kategori bağımsız tekilleştirilmiş listeyle başlar.
  Paper ML için yalnızca ham All getiri > 0 aranır; diğer sınırlar uygulanmaz.""",
    )
    replace_if_needed(
        ROOT / "index.html",
        """    Number(row.retAllFixed), -(Number(row.tradesFixed) || 0), Number(row.ret2026Fixed),
    Number(row.weekRatioFixed), Number(row.dayRatioFixed), -Number(row.winHoldHFixed),""",
        """    Number(row.retAllFixed != null ? row.retAllFixed : row.retAll),
    -(Number(row.tradesFixed != null ? row.tradesFixed : row.trades) || 0),
    Number(row.ret2026Fixed != null ? row.ret2026Fixed : row.ret2026),
    Number(row.weekRatioFixed != null ? row.weekRatioFixed : row.weekRatio),
    Number(row.dayRatioFixed != null ? row.dayRatioFixed : row.dayRatio),
    -Number(row.winHoldHFixed != null ? row.winHoldHFixed : row.winHoldH),""",
    )
    subprocess.run([sys.executable, str(ROOT / "tools" / "auto_chosen.py")], check=True)


if __name__ == "__main__":
    main()
