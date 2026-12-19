# Script V1 — Gerçek Piyasa Backtest Sonuçları (HTF Sinyal + 1m Takip)

`script_v1` reposundaki 498 strateji, 100 filtre ve **4 sinyal timeframe'i** (`1d`, `4h`,
`1h`, `15m`) için Binance USD-M Perpetual Futures tam geçmiş verisiyle (517 aktif pariteden
90 günlük hacme göre ilk 50 likit parite; ~%87,7 hacim; snapshot 2026-12-18) üretilmiş
gerçek piyasa backtest sonuçlarıdır.

Sinyaller, filtreler ve çıkış/ters sinyaller kapanmış HTF mumlarında değerlendirilir;
girişten sonra işlem takibi (stop, trailing, çıkış yürütmesi) **1m mumları** üzerinden
yapılır. Bu dizindeki veri seti all-in-dashboard ana şemasıyla birebir aynı sütunları
kullanır (`source = "Script V1"`); site tablosu `../script-v1.html` sayfasındadır.
Koşullu seçki (`retAll > %0,7`, `150 < işlem < 50.000`, `holdH <= 320 saat`) ve her
strateji × timeframe için en iyi filtre listesi `../v1crypto-chosen.html` sayfasındadır.

## Dosyalar

| Dosya | Açıklama |
|---|---|
| `allinone_script_v1.parquet` | 201.192 satır; `allinone.json` iç anahtarları + `detail` |
| `allinone_script_v1.csv.gz` | Aynı veri; `allinone.csv` Türkçe sütun başlıkları, `;` ayraç, `,` ondalık, UTF-8 BOM |
| `allinone_script_v1.json.gz` | `allinone.json` yapısı: `generated`, `row_count`, `columns`, `rows` |
| `summary.json` | Meta veri, kapsam, veri denetimi, TF özetleri ve ilk 30 satır |
| `site/data_<tf>.json` | `script-v1.html` için timeframe bazlı kompakt değerlendirilmiş satırlar |

## Kapsam

- **Grid:** 498 strateji × 4 sinyal timeframe'i (`1d`, `4h`, `1h`, `15m`) × 101 varyant
  (`Filtresiz` + 100 filtre tek tek) = **201.192 satır**. `1m` sinyal timeframe'i değildir;
  giriş sonrası işlem takibi/stop/çıkış yürütme katmanıdır.
- **Değerlendirilen (99.788 satır):** 247 native OHLCV stratejisi top-50 likit aktif parite
  üzerinde dört timeframe'in tamamında (2.658 gün: 2019-09-08 … 2026-12-17), HTF sinyali +
  1m mum takibiyle.
- **Değerlendirilmeyen (101.404 satır, tüm metrikler `null`):** 251 dış-feature stratejisi
  × 4 TF × 101 varyant (`not_run:missing_external_features=...`; OHLCV verisinde funding,
  OI, on-chain, opsiyon, makro ve orderbook kolonları yok).
- **Yürütme:** 4,5 bp komisyon + 2,0 bp slippage / taraf. HTF kapanış sinyali → sonraki HTF
  açılışının ilk 1m mumu açılışı. Stop/trailing her 1m mumun high/low'undan stop-first ve
  1m açılış gap'ine duyarlı izlenir. HTF çıkış/ters sinyali sonraki 1m açılışında, time stop
  N. HTF barının kapanışında (son 1m close) uygulanır. `max_wins_per_day` 1m çıkış UTC gününe
  göre çalışır. Filtreler yalnızca girişi kapılar (`reverse_on_opposite` ham HTF sinyaliyle);
  12 dış-feature filtresi (`F089`–`F100`) ilgili tarafta fail-closed.

## Sütunlar (allinone.csv ile aynı)

`Kaynak;Strateji;Filtre;Timeframe;All Getiri %;2026 Getiri %;İşlem Sayısı;Toplam Taranan Gün Sayısı;Gün Başına Ort. İşlem;Karlı/Zararlı İşlem;Karlı İşlem Ort. Süre (saat);Ort İşlem Duruş Süresi (saat);Karlı Gün;Karsız Gün;Gün Oranı;Karlı Hafta;Karsız Hafta;Hafta Oranı;Karlı Ay;Karsız Ay;Ay Oranı`

- `All Getiri %`: işlem başına ortalama net getiri (havuzlanmış 50 sembol).
- `2026 Getiri %`: 2026'da giriş yapan işlemlerin ortalama net getiri yüzdesi.
- `Toplam Taranan Gün Sayısı`: 2.658 takvim günü; `Gün Başına Ort. İşlem = işlem / 2.658`.
- `Karlı Gün / Karsız Gün`, hafta ve ay sayıları: 1m çıkış UTC gününe göre havuzlanmış net
  P/L toplamının pozitif/negatif olduğu gün/hafta/ay sayıları.

> Bu veri seti ana `allinone.json` / `index.html` tablosuna gömülmemiştir (201.192 satır
> ana dashboard'un mevcut 21.181 satırının ~9,5 katıdır). `script-v1.html` sayfası
> değerlendirilmiş 99.788 satırı timeframe bazlı yükler; tam grid indirilebilir dosyalardadır.
> Araştırma/backtest çıktısıdır; yatırım tavsiyesi değildir.
