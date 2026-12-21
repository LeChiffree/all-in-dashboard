# All-in Dashboard

[50 Chosen varyantının 1m karşılaştırması](chosen-1m.html) menülü uygulamadan da açılabilir.

Birden fazla trade backtest reposunun **tek final veri** setini tek tabloda birleştiren dashboard.

> Bu sürümde `Düzeltilmiş` / `(Düz.)` / `Fixed` sütunları ve singular (S) sütunları yoktur.
> Her satır tek bir nihai sonuç taşır: **All Getiri** ve **2026 Getiri**. Eski/yeni değer karşılaştırması yapılmaz.

## Açma

- `index.html` dosyasını çift tıklayarak açabilirsin.
- veya `start.cmd` dosyasını çalıştır: yerel sunucuyu başlatır ve tarayıcıyı açar.
- Yerel adres: `http://127.0.0.1:8765/`

## Dosyalar

| Dosya | Açıklama |
|---|---|
| `index.html` | Tek sayfa dashboard. `Allinone` ve `Chosen` sekmeleri; tek final metrik seti. |
| `menu.html` | Kaynak → strateji → timeframe akışlı filtre seçici. |
| `picker.html` | Timeframe → kategori → strateji → filtre akışlı Chosen seçim uygulaması. |
| `chosen.json` | Kullanıcının 20.12.2026 tarihli curated Chosen listesi (133 seçim; 21 V1Crypto Chosen satırı dahil). |
| `chosen-1m.html` | 50 Chosen varyantının 1m karşılaştırması (tarihsel doğrulama sayfası). |
| `Allinone.xlsx` | Tek sheet: `Allinone`. Tüm satırlar ve metrikler. |
| `allinone.csv` | `;` ayraçlı, virgül ondalıklı, UTF-8 BOM. |
| `allinone.json` | Ham birleşik veri. |
| `script-v1.html` | Script V1 gerçek piyasa backtest tablosu (timeframe sekmeleri, arama, min. işlem, sıralama, sayfalama, filtreli CSV). |
| `yeni-nesil.html` | **Yeni Nesil** backtest tablosu: 5 ana kaynağın (BigPlan, Book Signal, Paper ML, İndikator Akademi, V4 Short) 21.181 satırı, "filtre NOK olunca sonraki 1m açılıştan çıkış" kuralıyla yerel veri havuzunda yeniden koşulmuş sonuçlar. **All Getiri %** sütunu her satır için Allinone ve Yeni Nesil değerlerini birlikte gösterir. Ek **Chosen Karşılaştırma** sekmesi, Allinone Chosen'daki 133 yöntemin eski ve Yeni Nesil sonuçlarını yan yana verir. |
| `chosen-karsilastirma.json` | Chosen v13'teki 133 yöntemin eski (Allinone) ve Yeni Nesil getirileri, fark ve durum (daha iyi / kötü / eşit). 21 V1Crypto Chosen satırı script_v1 motoruyla ayrıca yeniden koşuldu. |
| `yeni-nesil.json` / `yeni-nesil.csv` | Yeni Nesil ham veri ve `;` ayraçlı CSV (`retAllAllinone` / `Allinone All Getiri %` dahil). |
| `tools/apply_yeni_nesil_allinone_retall.py` | Her Yeni Nesil satırına eşleşen Allinone `retAll` değerini `retAllAllinone` olarak ekler; tabloda iki All Getiri değerini birlikte gösterir. |
| `v1crypto-chosen.html` | V1Crypto Chosen: `retAll > %0,7`, `150 < işlem < 50.000`, `holdH <= 320 saat` koşullarını sağlayan havuzdan her strateji × timeframe için en iyi filtre seçilmiş 358 kombinasyonluk tekil liste. Aynı 358 satır ana `Allinone` tablosuna **V1Crypto Chosen** kaynağı olarak da eklenir. |
| `script_v1/` | Script V1 tam veri seti (201.192 satır; HTF sinyali + 1m işlem takibi; parquet/csv.gz/json.gz), `site/` altında sayfa için timeframe bazlı kompakt JSON, `v1crypto_chosen.json` ve `summary.json`. |
| `tools/build_v1crypto_chosen.py` | V1Crypto Chosen JSON'unu `script_v1/allinone_script_v1.parquet` üzerinden üretir (strateji × timeframe başına en iyi filtre). |
| `tools/apply_v1crypto_chosen.py` | V1Crypto Chosen 358 satırını tam Script V1 metrikleriyle `allinone.json` / `allinone.csv` / `Allinone.xlsx` ve `index.html` içine **V1Crypto Chosen** kaynağı olarak ekler; picker ve menüyü günceller. |
| `start.cmd` | Yerel HTTP sunucusunu başlatır. |
| `tools/apply_final.py` | BigPlan `pro_data.json`, Indikator `agg/*.bin` ve Book Signal `dashboard_data.json` verilerini tek final veriye yazar; Fixed/Singular alanlarını temizler. |
| `tools/auto_chosen.py` | Kural tabanlı Chosen seçimini `AUTO_CHOSEN` bloğuna yazar. |
| `tools/apply_chosen_release.py` | `chosen.json` curated listesini dashboard ve picker'a uygular. |

## Özellikler

- **Menülü uygulama (`menu.html`):** kaynak → strateji → timeframe adımlarıyla ilgili filtreleri listeler ve All getiriye göre sıralar.
- **Chosen Picker (`picker.html`):** timeframe → kategori → strateji adımlarıyla filtrelerin temel metriklerini karşılaştırır; seçimi ana dashboard ile aynı kalıcı Chosen listesine yazar.
- **V1Crypto Chosen (`v1crypto-chosen.html`):** Script V1 sonuçlarında `All Getiri > %0,7`, `150 < işlem < 50.000`, `ort. süre <= 320 saat` koşullarını sağlayan havuzdan her strateji × timeframe için seçilen en iyi filtreyi gösterir (358 tekil kombinasyon). Aynı 358 satır ana dashboardda **V1Crypto Chosen** kaynağı olarak da yer alır (filtre çubuğundan seçilip Chosen listesine eklenebilir); ana dashboard üst sekmelerindeki **V1Crypto Chosen** bağlantısı ayrı sayfayı açar.
- **Allinone sekmesi:** tüm strateji × filtre × timeframe satırları (6 kaynak).
- **Chosen sekmesi:** satır başındaki `+` ile seçilen stratejiler; seçimler tarayıcıda `localStorage` ile saklanır.
  İlk açılışta `chosen.json` içindeki 133 seçim yüklenir; `Auto seç` kural tabanlı listeyi yeniden uygular.

> 07.12.2026 A-dedupe: aynı algoritma + aynı timeframe kümelerinde Indikator Akademi sürümleri korundu; BigPlan kopyaları çıkarıldı. Paper ML ve V4 Short'a dokunulmadı.
> 20.12.2026: V1Crypto Chosen kaynağından 21 seçim eklendi (toplam 133).
- **CSV indir:** Chosen listesini CSV olarak indirir.
- **Sıralama:** sütun başlığına tıkla; tekrar tıkla yönü çevir.
- **Gün başına ortalama işlem:** her kombinasyon için `İşlem Sayısı / Toplam Taranan Gün Sayısı`.
- **Min/max filtre:** başlığın altındaki filtre satırında metin araması ve sayısal sütunlar için min/max aralığı.

## Kapsam

Toplam **21.539 satır**, **6 kaynak**:

| Kaynak | Satır |
|---|---:|
| BigPlan | 564 |
| Book Signal | 1.738 |
| Paper ML | 219 |
| Indikator Akademi | 18.600 |
| V4 Short | 60 |
| V1Crypto Chosen | 358 |

Indikator Akademi tarafında 600 senaryo × 31 filtre = 18.600 satırın tamamı yer alır
(negatif olanlar dahil). BigPlan tarafında 564 pro durumunun tamamı yer alır.
V1Crypto Chosen kaynağı, Script V1 sonuçlarından koşullu seçkiyle belirlenen 358
strateji × timeframe × en iyi filtre satırıdır; `detail` alanı sıralamayı ve uygun filtre
sayısını taşır.

## Sütunlar

| Sütun | Tanım |
|---|---|
| Kaynak | Verinin geldiği repo. |
| Strateji | Strateji / senaryo adı. |
| Filtre | Uygulanan filtre veya kümülatif filtre aşaması. |
| Timeframe | `5m`, `15m`, `1h`, `4h`, `1d`, `1w`. |
| All Getiri % | Toplam net getiri / işlem sayısı; yani işlem başına ortalama net getiri (tüm dönem). |
| 2026 Getiri % | 2026'da giriş yapan işlemlerde işlem başına ortalama net getiri. |
| İşlem Sayısı | Toplam işlem sayısı. |
| Toplam Taranan Gün Sayısı | Backtestin taradığı takvim günü; gün başına işlem paydası. |
| Gün Başına Ort. İşlem | İşlem sayısı / toplam taranan gün sayısı. |
| Karlı/Zararlı İşlem | Kazançlı işlem sayısı / zararlı işlem sayısı. |
| Karlı İşlem Ort. Süre (saat) | Karlı işlemlerin ortalama elde tutma süresi. |
| Ort. İşlem Duruş Süresi (saat) | Tüm işlemlerin ortalama elde tutma süresi. |
| Karlı Gün / Karsız Gün | Günlük net P/L pozitif / negatif gün sayısı. |
| Gün Oranı | Karlı Gün / Karsız Gün. |
| Karlı Hafta / Karsız Hafta | Haftalık toplam net P/L pozitif / negatif hafta sayısı. |
| Hafta Oranı | Karlı Hafta / Karsız Hafta. |
| Karlı Ay / Karsız Ay | Aylık toplam net P/L pozitif / negatif ay sayısı. |
| Ay Oranı | Karlı Ay / Karsız Ay. |

## Veri yenileme

BigPlan ve Indikator normal (singular olmayan) backtestleri yeniden üretildikten sonra:

```powershell
# Indikator: assets/bt + tools/dash/data/agg
cd C:\Users\GIGABAYT\Projects\indikator-akademi
$env:IA_BT_DATA='D:\1mDataBinance'
$env:IA_BT_SRC='D:\1mDataBinance'
node tools/bt/run.mjs --workers=10 --records
python tools/dash/merge_agg.py

# BigPlan: pro_data.json + pro_bundle.json
cd C:\Users\GIGABAYT\Projects\bigplan-backtest-lab
node tools/extract_pro.mjs --strict
python tools/build_pro_bundle.py

# Book Signal: 1m işlem defterini 4,5 bp/side komisyon + 2 bp/side slippage
# + gerçek funding ile yeniden fiyatla ve dashboard payload'ını üret
cd C:\Users\GIGABAYT\Projects\book-signal-review\backtest\filter_layer
python reprice_filters.py

# Allinone tek final veri (BigPlan + Indikator + Book Signal)
cd C:\Users\GIGABAYT\Projects\all-in-dashboard
python tools/apply_final.py

# V4 Short maliyet-v2 OOS (1m TP/SL, 4.5bp komisyon, 2bp slippage, funding)
cd C:\Users\GIGABAYT\Projects\binance-v4-strategy-research
python src/backtest_v4_cost_v2.py --out output/cost_v2
python Singular-Backtest/run_singular.py --trades output/cost_v2/trades.parquet --since 2025-01-01 --out Singular-Backtest/results_oos_2025

cd C:\Users\GIGABAYT\Projects\all-in-dashboard
python tools/apply_v4_cost_v2.py

# V1Crypto Chosen (358 satır) -> Allinone kaynağı + index/picker/menu
python tools/apply_v1crypto_chosen.py
```

`apply_final.py` çalıştıktan sonra `allinone.json`, `allinone.csv`, `Allinone.xlsx` ve
`index.html` içindeki `ROWS` bloğu tek final veriyle yazılır; `*Fixed`, `*Strict` ve
`fixNote` alanları silinir. Curated `AUTO_CHOSEN` listesi korunur.

## Kaynak notları

- **BigPlan:** `pro_data.json` içindeki 564 durumun tamamı kullanılır. Short getirisi
  `(giriş - çıkış) / giriş` lineer formülüyle hesaplanmıştır; seviye stopları sinyal
  barından, ATR stopları giriş öncesi tamamlanmış bardan alınır.
- **Indikator Akademi:** 600 senaryo × 31 filtre yeniden koşulmuştur. Short getirisi
  lineer formülle hesaplanır; filtre maskesi bir önceki bar (`feat(i-1)`) üzerinden
  uygulanır; pivot cache lag'e göre ayrılmıştır.
- **Book Signal:** 1m yürütme, doğru short P&L; sinyal timeframe'inde sinyal,
  giriş sonrası 1m TP/SL takibi. Komisyon 4,5 bp/side (9 bp tur), slippage
  2 bp/side (4 bp tur), gerçekleşen 8 saatlik funding. İşlem defterinde
  komisyon, slippage ve funding ayrı kalemlerdir; All Getiri toplam net /
  işlem sayısıdır. Kaynak: `book-signal-review/backtest/filter_layer/dashboard_data.json`.
- **Paper ML:** Yalnızca modelin `symbol_map` içindeki **106 eğitim coin** ile
  2025-12-08 → 2026-11-17 OOS koşusu; 219 satır. 526 coinin 420 unseen kısmı
  bu backteste dahil edilmez.
- **V4 Short:** Mevcut OOS sonuçları korunur.
- Singular sonuçları bu sürümde kullanılmaz; (S) sütunları yoktur.

## Yeni Nesil — Filtre Çıkışlı Backtest

`yeni-nesil.html` sayfası, 5 ana kaynağın (BigPlan 564, Book Signal 1.738, Paper ML 219,
Indikator Akademi 18.600, V4 Short 60; toplam 21.181 satır) aynı anahtarlarla **Yeni Nesil**
kuralına göre yeniden koşulmuş sonuçlarını içerir:

- **Giriş:** strateji A OK **ve** filtre B OK (kapanmış HTF mumunda).
- **Çıkış:** strateji A'nın kendi çıkış/stop/ters sinyal koşulu **veya** filtre B NOK olduğunda
  ilk sonraki **1m açılış** fiyatından. 1m'de strateji aranmaz; 1m yalnızca giriş/stop/çıkış
  yürütmesi ve işlem takibi için kullanılır.
- Veri: bu PC'deki 517 sembollük Binance USD-M Futures parquet havuzu; ortak evren
  top-50 likit aktif parite; funding gerçek Binance funding geçmişi.
- Üretici: `../Projects/yeni-nesil-backtest` (`README.md` ve `scripts/build_dashboard.py`).

## Script V1 — Gerçek Piyasa Backtesti (Ayrı Veri Seti)

`script_v1/` dizini, `script_v1` reposundaki **498 strateji × 101 varyant (Filtresiz + 100 filtre) × 4 sinyal timeframe'i = 201.192 satır** gerçek Binance USD-M Futures backtest sonucunu bu depodaki `allinone` sütun şemasıyla içerir. Sinyaller `1d/4h/1h/15m` kapanmış HTF mumlarında üretilir; girişten sonra işlem takibi/stop/çıkış yürütmesi **1m mumlarıyla** yapılır (1m bağımsız timeframe değildir). Tablo **`script-v1.html`** sayfasında görüntülenir (ana sayfadaki **Script V1** sekmesi/menü bağlantısı). Sayfa, değerlendirilmiş 99.788 satırı timeframe bazlı `script_v1/site/data_<tf>.json` dosyalarından yükler; tam grid indirilebilir dosyalarda durur:

| Dosya | Açıklama |
|---|---|
| `script_v1/allinone_script_v1.parquet` | 201.192 satır (iç anahtarlar + `detail`) |
| `script_v1/allinone_script_v1.csv.gz` | `allinone.csv` ile aynı 21 Türkçe sütun (`;` ayraç, `,` ondalık) |
| `script_v1/allinone_script_v1.json.gz` | `allinone.json` yapısı (`rows`, `columns`, `row_count`) |
| `script_v1/summary.json` | Kapsam, veri denetimi, TF özetleri, ilk 30 satır |
| `script_v1/README.md` | Kapsam ve sütun açıklaması |

- 99.788 satır değerlendirildi (247 native strateji `1d/4h/1h/15m`; 517 aktif pariteden 90 günlük hacme göre ilk 50 likit parite, toplam hacmin ~%87,7'si; 2019-09-08 … 2026-12-17; 2.658 gün; 4,5 bp komisyon + 2,0 bp slippage / taraf; HTF sinyali + 1m stop/trailing/exit takibi).
- 101.404 satır `not_run` ve metrikleri boş: 251 dış-feature stratejisi × 4 TF × 101 varyant.
- Tam 201.192 satırlık grid boyutu nedeniyle ana `allinone.json` / `index.html` tablosuna gömülmedi; aynı şema ve all-in-dashboard araçlarıyla doğrudan okunabilir. Seçki listesindeki 358 V1Crypto Chosen satırı ise ana dashboarda ayrı bir kaynak olarak eklenmiştir.

## Uyarı

Getiri sütunları **toplam portföy getirisi değil**, işlem başına ortalama net getiridir.
Farklı repolar farklı evren, dönem, komisyon, slippage ve kaldıraç kullanır.
Bu tablo keşif/tarama amaçlıdır; yatırım tavsiyesi değildir.
