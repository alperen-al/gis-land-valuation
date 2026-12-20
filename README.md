# A GIS and ML-Based Land Parcel Valuation System for Decision Support

---

## 🚧 PROJE DURUMU — GEÇİCİ BÖLÜM (teslimden önce silinecek)

*Son güncelleme: 20.12.2026 · Teslim tarihi: **20.12.2026***

**Kısaca:** Analiz, model, harita ve web uygulaması **tamamlandı ve test edildi** (9 sayfanın hepsi ve tüm butonlar otomatik
testten geçti). Şartnamenin istediği tüm veri dosyaları ve Sentinel-2 şekli hazır. **Kalan işler GitHub, commit geçmişi, Streamlit
Cloud'da yayına alma, Zenodo DOI ve rapor**; bunları grup üyelerinin kendi hesaplarıyla yapması gerekiyor (aşağıdaki liste).

### 👤 Kişi 1 — Serra Özturhan: ilk geliştirme
- Proje yapısını ve kodun ilk sürümünü yazdı: `app.py`, `core.py`, `config.py`, `train_models.py`, `build_backend.py`,
  `init_models.py`, `make_value_map.py`
- Google Earth Engine betikleri (`gee/01`, `gee/02`): 8 uzaktan algılama özelliği + 30 m GeoTIFF dışa aktarımı
- OSM indirme betiği ve OSM katmanları (`data/raw/osm_layers.gpkg`), çevrimdışı özellik yığını `data/features_stack.tif`
- `data/listings.csv`, `data/regression_dataset_public.csv`, Moran's I + LISA, RF/XGBoost/LightGBM + mekânsal CV + SHAP
- 30 m değer ve fiyat indeksi haritaları, Streamlit uygulamasının 9 sayfalık ilk sürümü, `data_dictionary.md`, README taslağı

### 👤 Kişi 2 — Alperen Korkut: veri kontrolü, eksiklerin tamamlanması, test
- Şartname PDF'ini adım adım projeyle karşılaştırdı, eksik listesini çıkardı
- **Veri:** `value_points.csv` kontrol edildi (305 ilan, birim fiyatlar doğru); kodlama hatası düzeltildi (57 hücrede "ğ/ı" → "?"
  olmuştu); Türkçe sayı biçimi dönüştürüldü; `value_points.geojson/.gpkg/.shp` ve `regression_dataset.csv` üretildi
  (herkese açık sürüm `data/`, URL/İlan No'lu tam sürüm `../data_private/`)
- **GEE:** `cme434-gis` Google Cloud projesi açıldı (ücretsiz, akademik); asset gerektirmeyen `gee/00_study_area_sentinel2.js`
  yazıldı ve çalıştırıldı → `results/sentinel2_study_area.png` (**görüntü tarihi 2026-10-05**, şekil üzerinde yazılı)
- **Model:** tüm analiz baştan çalıştırılıp tekrar üretilebilirliği doğrulandı; 3 modelin hepsi için hiper-parametre tabloları
  (`results/tuning_summary.csv`); Moran testine sabit seed; paket sürümleri `requirements*.txt` içinde sabitlendi
- **Uygulama düzeltmeleri / eklemeleri:**
  - Senaryo sayfasına **imar/emsal değişikliği senaryosu** (yarıçap içinde ör. Tarla → Konut) ve seçili noktada önce/sonra değer
  - Yükleme: Türk Excel CSV desteği (`;`, `38,70`, `2.500.000`), **özellik verisi şablonu** ve aralık kontrolü
  - Yeniden eğitim sonrası **önce/sonra doğruluk + medyan değer + güncellenmiş indeks haritası** aynı sayfada
  - İndir: GeoJSON ve model sürüm dosyası; Hakkında: ayar tablosu, SHAP beeswarm, Sentinel-2 şekli
  - Kullanımdan kalkan Streamlit parametresi düzeltildi
- Grup bilgileri (`config.py`, README), `LICENSE` (MIT), `.zenodo.json`, `CITATION.cff`, `data_dictionary.md` güncellemesi

### 📋 Şartnameye göre durum

| Adım (puan) | Durum | Not |
|---|---|---|
| 1. Çalışma alanı + ilanlar (10) | ✅ | 305 ilan; Sentinel-2 RGB şekli tarihli (2026-10-05). Raporda **toplama tarihleri** yazılmalı |
| 2. Koordinat + ilan detayları (10) | ✅ | value_points CSV/GeoJSON/SHP; tüm ilan alanları + `unit_tl_m2` |
| 3. Özellikler (10) | ✅ | 15 GIS/uzaktan algılama + ilan özellikleri; kaynak/tarih/çözünürlük `data_dictionary.md`'de. Emsal/Gabari çoğunlukla boş → raporda açıklanacak |
| 4. Mekânsal veri seti (10) | ✅ | value_points.gpkg/.shp, regression_dataset.csv, data dictionary, Moran's I + LISA |
| 5. Modeller (15) | ✅ | 3 model, 3'ü için ayar, iç içe mekânsal blok CV (R², RMSE TL/m²), SHAP, karşılaştırma tablosu |
| 6. Değer haritası (5) | ✅ | 30 m ızgara GeoTIFF + PNG |
| 7. Web uygulaması (20) | ✅ | Tüm maddeler var ve test edildi; isimler + danışman + uyarı her sayfada |
| 8. GitHub + Zenodo + host (20) | ❌ | Aşağıdaki 1–4. adımlar |
| Rapor | ❌ | Aşağıdaki 5. adım |

### ✅ Kalan işler (sırayla)
1. [ ] **Git + GitHub:** public depo aç; **her üye en az bir commit'i kendi GitHub hesabından atsın** (şartname "her üyenin
   katkısını gösteren commit geçmişi" istiyor). `../data_private/` ve ham `value_points.csv` **asla** eklenmeyecek
2. [ ] **Streamlit Community Cloud:** share.streamlit.io → depoyu seç → `app.py` → Deploy → linki README'nin başına ve rapora yaz
3. [ ] **Zenodo:** zenodo.org'a GitHub ile giriş → depoyu aç → GitHub'da release oluştur (ör. `v1.0`) → DOI'yi al
4. [ ] DOI rozetindeki `XXXXXXX` ve README'deki `YOUR-APP` linkini gerçek değerlerle değiştir, commit'le
5. [ ] **Rapor:** kapak (isimler, numaralar, danışman), veri, ön işleme, özellikler, model, harita, uygulama, bulgular,
   GitHub/DOI/URL; özel ek: URL + İlan No listesi (`../data_private/value_points.csv`)
6. [ ] **Bu geçici bölümü README'den sil** ve son commit'i at

> ⚠️ `../data_private/` klasörü ve ham `value_points.csv` dosyası URL ve İlan No içerir: **asla GitHub'a yüklemeyin**
> (şartname kuralı). Bunlar sadece raporun özel ekine girer.

---

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.XXXXXXX.svg)](https://doi.org/10.5281/zenodo.XXXXXXX)

**Course:** CME434 Geographic Information Systems, Karabük University
**Supervisor:** Dr. Öğr. Üyesi Sohaib K. M. Abujayyab
**Group members:**

| Name | Student number | Role / contribution (each member writes their own) |
|---|---|---|
| Alperen Korkut | 2210213055 | Listing data collection and checking, completion and testing of the web GIS, GEE study-area figure, repository |
| Muhittin Cantürk | 2210213001 | — |
| Serra Özturhan | 2210213039 | — |

**Hosted system:** https://YOUR-APP.streamlit.app  <!-- replace with the public URL -->

> Results are guidance only and are not an official appraisal by a licensed valuation expert.

## Summary
Study area: **Yunusemre, Manisa (Türkiye)**. **305** "Satılık Arsa" listings were collected **manually on 18–19 December 2026** (ad dates 26 Nov – 19 Dec 2026)
and combined with **15 remote-sensing / GIS features** (Sentinel-2 NDVI/NDBI/MNDWI, VIIRS night lights, SRTM elevation/slope,
ESA WorldCover built-up share, JRC GHSL built-up change, 7 OpenStreetMap distances) plus ad details (m², imar, tapu, kimden).
Random Forest, XGBoost and LightGBM were tuned and compared with nested **spatial block cross-validation**; the best model
(LightGBM on log unit price) is explained with SHAP and used for a **30 m land value / price index map** and a **Streamlit web GIS**.

![Study area: Sentinel-2 RGB, image date 2026-10-05](results/sentinel2_study_area.png)
*Study area: Sentinel-2 L2A true colour image of 2026-10-05 (Google Earth Engine, `gee/00_study_area_sentinel2.js`) with the 305 listings.*

| Model (nested spatial block CV, 5 folds) | R² (TL/m²) | RMSE (TL/m²) | MedAE (TL/m²) | R² (log) | RMSE (log) |
|---|---|---|---|---|---|
| Baseline (median) | -0.054 | 10 619 | 1 740 | -0.029 | 1.297 |
| Random Forest | 0.131 | 9 641 | 612 | 0.678 | 0.726 |
| XGBoost | 0.149 | 9 543 | 767 | 0.684 | 0.719 |
| **LightGBM (selected)** | **0.144** | **9 567** | **670** | **0.692** | **0.710** |

* Model selection criterion: RMSE of log unit price (the target). Hyper-parameters of every model were tuned with 20 random settings
  on spatial blocks (`results/tuning_results_*.csv`, `results/tuning_summary.csv`).
* R² in TL/m² is low because a few extreme listings (up to 144 000 TL/m²) dominate squared errors; in log space the model explains
  69 % of the variance and the typical (median) error is about 600–770 TL/m².
* Global Moran's I of log unit price = **0.074** (z = 2.88, p = 0.004; KNN k = 8, 999 permutations): weak but significant positive spatial
  autocorrelation. LISA: 17 High-High, 10 Low-Low, 10 High-Low, 6 Low-High clusters (`results/lisa_map.png`).
* Most important features (mean |SHAP|): parcel area, distance to public transport, imar = Tarla, distance to city centre, night lights.

## Web GIS (decision support system)
Eleven pages (app name: **ParselPusula**), each showing the project title, group members, supervisor and the "guidance only" disclaimer:

| Page | What it does |
|---|---|
| 🏠 Ana sayfa | Project summary, quick-start buttons to every module, listing map by value class |
| 🗺️ Harita ve tahmin | Click anywhere (or select a listing) → predicted TL/m², price index, 80 % range, listing details, value by zoning |
| ⚖️ Adil fiyat kontrolü | Enter/select location, m², imar, asking price → **underpriced / fair / overpriced** (±15 %, adjustable) |
| 🔎 İlan arama | Budget, area (m²) and imar filters → best-value listings ranked on the map |
| 🧭 Filtre ve görselleştirme | Filter listings and predictions by imar and value class, charts |
| 🧪 Senaryo | Add a metro/bus stop, park, school, hospital or main road, or **change zoning (imar / emsal proxy)** in a radius → change map (%) |
| 📊 Fiyat indeksi haritası | 30 m price index map (study-area median = 100) with legend |
| ⬆️ Veri yükle ve modeli güncelle | CSV/GeoJSON upload with templates, column/coordinate/range validation, retraining, accuracy **before/after**, model version & date, updated map |
| ⬇️ İndir | Valuation table (CSV, GeoJSON), value and index maps (GeoTIFF), model versions |
| ℹ️ Hakkında | Method, model comparison, tuning, Moran/LISA, SHAP, Sentinel-2 figure |
| 💻 Kodlar | Read-only source code browser: likely questions A–Z with answers that open the code at the right lines, page-by-page code, all files |

**Standalone backend:** the model, data and all processing (upload, retraining, prediction, map generation) run in this Python app.
All feature layers are stored locally (`data/features_stack.tif`, 15 bands, 30 m, EPSG:32635), so features are computed locally for any
location. No Google Earth Engine, Google Maps or other external API is called at run time; the OpenStreetMap basemap is optional
(sidebar switch) and the app works without it.

## Repository layout
```
app.py                  Streamlit web GIS (decision support system)
ui.py, code_viewer.py   look & feel (splash, header, styles) and the read-only code browser tab
core.py, config.py      standalone backend (features, model, grid prediction, upload validation, retraining) and project identity
build_backend.py        builds data/features_stack.tif (15 bands, 30 m) from the GEE export + OSM layers
train_models.py         Moran's I / LISA, nested spatial block CV, tuning, SHAP (python train_models.py moran | cv rf|xgb|lgbm | final)
init_models.py          registers model v1 and scores listings (out-of-fold)
make_value_map.py       30 m land value and price index maps (results/)
gee/                    Google Earth Engine scripts: 00 study-area Sentinel-2 figure (self-contained), 01 view, 02 feature extraction + GeoTIFF export
scripts/osm_download.py OSM download (run once with internet access)
data/                   features_stack.tif; value_points.gpkg / .shp / .geojson / .csv (listing points, public attributes);
                        regression_dataset.csv (required format; `id` instead of İlan No), regression_dataset_public.csv and
                        listings.csv (same rows, used by the scripts / app); raw/osm_layers.gpkg
data_dictionary.md      name, unit and source of every column
models/                 versioned models (model_v*.joblib, versions.json)
results/                model comparison, tuning, CV folds, Moran/LISA, SHAP plots, value map GeoTIFFs, Sentinel-2 figure
notebooks/              pipeline notebook
```

## Run locally
```bash
python -m venv .venv && .venv\Scripts\activate        # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run app.py                                     # opens http://localhost:8501
```
Reproduce the analysis (Python 3.12, pinned versions): `pip install -r requirements-training.txt`, then
`python train_models.py moran`, `python train_models.py cv rf`, `python train_models.py cv xgb`, `python train_models.py cv lgbm`,
`python train_models.py final`, `python init_models.py`, `python make_value_map.py` (about 2 minutes in total).
`data/raw/features_30m.tif` (GEE export, used only by `build_backend.py`) is not stored because of its size: re-create it with
`gee/02_extract_features.js`.

## Deploy (Streamlit Community Cloud)
1. Push this repository to a public GitHub repository.
2. On https://share.streamlit.io → **Create app** → select the repository, branch `main`, main file `app.py`, Python 3.12 → **Deploy**.
3. Put the resulting `https://….streamlit.app` URL at the top of this README and in the report.

## Data policy
Listings were collected **manually** from publicly visible real-estate listings (no scraping or bots), following the terms of use of the sites,
without seller names or phone numbers. Following the course rules, the **raw listing data, listing URLs and İlan No are not published here**
(they are kept in the private report appendix). Only the variables needed by the model are published: coordinates, price, m², zoning (imar),
ad date and the derived features. See `data_dictionary.md`.
The full files required by the assignment that contain İlan No / URL (`value_points.csv`, `regression_dataset.csv`, `value_points.gpkg`,
`value_points.shp` with `ilan_no` and `url`) are kept outside this repository and delivered in the private report appendix; the
repository contains the same files without these two columns.

## Data sources
Sentinel-2 SR Harmonized (Copernicus/ESA), VIIRS DNB monthly (NOAA), SRTM (NASA/USGS), ESA WorldCover v200, JRC GHSL (GHS_BUILT_S),
OpenStreetMap contributors (ODbL), all processed with Google Earth Engine / osmnx before the offline stack was built.
Source, date and resolution of every feature: `data_dictionary.md`.

## Citation and license
Please cite the Zenodo record (DOI badge above; metadata in `.zenodo.json` and `CITATION.cff`). Authors: Alperen Korkut,
Muhittin Cantürk, Serra Özturhan. Supervisor: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab. Code: MIT License (`LICENSE`).
