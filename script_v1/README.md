# Script V1 — Gerçek Piyasa Backtest Sonuçları

`script_v1` reposundaki 498 strateji, 100 filtre ve 5 zaman dilimi için Binance USD-M
Perpetual Futures tam geçmiş verisiyle (`binance_futures_full/parquet`, 517 aktif USDT
paritesi, snapshot 2026-12-18) üretilmiş gerçek piyasa backtest sonuçlarıdır.

Bu dizindeki veri seti **all-in-dashboard ana şemasıyla birebir aynı sütunları** kullanır
(`source = "Script V1"`); kaynak kod ve ayrıntılı yöntem `script_v1` reposundadır
(`docs/REAL_BACKTEST.md`, `scripts/backtest/`).

## Dosyalar

| Dosya | Açıklama |
|---|---|
| `allinone_script_v1.parquet` | 251.490 satır; `allinone.json` iç anahtarları + `detail` |
| `allinone_script_v1.csv.gz` | Aynı veri; `allinone.csv` Türkçe sütun başlıkları, `;` ayraç, `,` ondalık, UTF-8 BOM |
| `allinone_script_v1.json.gz` | `allinone.json` yapısı: `generated`, `row_count`, `columns`, `rows` |
| `summary.json` | Meta veri, kapsam, veri denetimi, TF özetleri ve ilk 30 satır |

## Kapsam

- **Grid:** 498 strateji × 5 zaman dilimi (`1d`, `4h`, `1h`, `15m`, `1m`) × 101 varyant
  (`Filtresiz` + 100 filtre tek tek) = **251.490 satır**.
- **Değerlendirilen:** 247 native OHLCV stratejisi `1d/4h/1h/15m` dilimlerinin tamamında
  (517 aktif pariteden 90 günlük hacme göre ilk 50 likit parite, ~%87,7 hacim; 2.658 gün:
  2019-09-08 … 2026-12-17) + katalogunda `1m` olan 4 native strateji (`MS26`, `MS29`,
  `MS35`, `MS36`) `1m` diliminde = **100.192 satır**.
- **Değerlendirilmeyen (`not_run`, tüm metrikler `null`):**
  - 251 dış-feature stratejisi × 5 TF × 101 varyant = 126.755 satır (OHLCV verisinde
    funding/OI/on-chain/opsiyon/makro/orderbook kolonları yok; `detail` alanında eksik
    feature listesi kayıtlı).
  - 243 native stratejinin kapsam dışı `1m` satırları = 24.543 satır (1m veri kümesi
    727,8 milyon satır; `not_run:1m_scope=recommended_catalog_only`).
- **Maliyet/yürütme:** 4,5 bp komisyon + 2,0 bp slippage / taraf; kapanmış bar sinyali,
  sonraki bar açılışı dolumu; stop-first; trailing ATR/% stop; zaman stopu; tek pozisyon;
  `max_wins_per_day`; filtreler yalnızca girişi kapılar (`reverse_on_opposite` ham sinyalle
  çalışır). Dış feature gerektiren 12 filtre (`F089`–`F100`) ilgili tarafta fail-closed'dır.

## Sütunlar (allinone.csv ile aynı)

`Kaynak;Strateji;Filtre;Timeframe;All Getiri %;2026 Getiri %;İşlem Sayısı;Toplam Taranan Gün Sayısı;Gün Başına Ort. İşlem;Karlı/Zararlı İşlem;Karlı İşlem Ort. Süre (saat);Ort İşlem Duruş Süresi (saat);Karlı Gün;Karsız Gün;Gün Oranı;Karlı Hafta;Karsız Hafta;Hafta Oranı;Karlı Ay;Karsız Ay;Ay Oranı`

- `All Getiri %`: işlem başına ortalama net getiri (havuzlanmış tüm işlemler).
- `2026 Getiri %`: 2026'da giriş yapan işlemlerin ortalama net getiri yüzdesi.
- `Toplam Taranan Gün Sayısı`: 2.658 takvim günü; `Gün Başına Ort. İşlem = işlem / 2.658`.
- `Karlı Gün / Karsız Gün`, hafta ve ay sayıları: çıkış UTC gününe göre havuzlanmış net
  P/L toplamının pozitif/negatif olduğu gün/hafta/ay sayıları.
- Değerlendirilmiş ama işlem üretmemiş satır: `trades=0`, `scanDays=2658`,
  `tradesPerDay=0.0`, diğer metrikler boş.
- Değerlendirilmemiş (`not_run`) satır: tüm metrikler boş; `detail` alanında neden yazılı.

## Kullanım

```python
import pandas as pd

df = pd.read_parquet("script_v1/allinone_script_v1.parquet")
eval_df = df[~df["detail"].str.contains("not_run:", regex=False)]
# örn. S70 — EMA 11 + VWAP taban satırı (1h)
print(eval_df[(eval_df["strategy"].str.startswith("S70 ")) &
              (eval_df["timeframe"] == "1h") &
              (eval_df["filter"] == "Filtresiz")].T)
```

> Bu veri seti ana `allinone.json` / `index.html` tablosuna gömülmemiştir (251.490 satır
> ana dashboard'un mevcut 21.181 satırının ~12 katıdır ve GitHub/index.html boyut sınırını
> aşar). Ana dashboard'a dahil etmek isteyen araçlar aynı sütun şemasıyla doğrudan bu
> dosyaları okuyabilir. Araştırma/backtest çıktısıdır; yatırım tavsiyesi değildir.
