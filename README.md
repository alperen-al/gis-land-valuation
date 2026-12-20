# A GIS and ML-Based Land Parcel Valuation System for Decision Support

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25446524.svg)](https://doi.org/10.5281/zenodo.25446524)

**Course:** CME434 Geographic Information Systems, Karabük University
**Supervisor:** Dr. Öğr. Üyesi Sohaib K. M. Abujayyab
**Group members:**

| Name | Student number | Role / contribution (each member writes their own) |
|---|---|---|
| Alperen Korkut | 2210213055 | Manual collection of one third of the listings, checking of the full dataset, completion and testing of the web GIS, GEE study-area figure, repository |
| Muhittin Cantürk | 2210213001 | Manual collection of part of the land listings, independent end-to-end testing of the hosted web GIS and bug reporting |
| Serra Özturhan | 2210213039 | Manual collection of one third of the listings, first version of the code and app structure, Google Earth Engine feature extraction scripts, OpenStreetMap download and offline feature stack, dataset QC, and local app testing. |

**Hosted system:** https://parselpusula-manisa.streamlit.app
**Zenodo:** https://doi.org/10.5281/zenodo.25446524 (all versions, resolves to the latest) · **Latest release:** [v1.1](https://github.com/alperen-al/gis-land-valuation/releases/tag/v1.1)

> Results are guidance only and are not an official appraisal by a licensed valuation expert.

## Summary
Study area: **Yunusemre, Manisa (Türkiye)**. **305** "Satılık Arsa" listings were collected **manually on 18–19 December 2026** by the three group members, about one third each (ad dates 26 Nov – 19 Dec 2026),
and combined with **15 remote-sensing / GIS features** (Sentinel-2 NDVI/NDBI/MNDWI, VIIRS night lights, SRTM elevation/slope,
ESA WorldCover built-up share, JRC GHSL built-up change, 7 OpenStreetMap distances) plus ad details (m², imar, tapu, kimden).
Random Forest, XGBoost and LightGBM were tuned and compared with nested **spatial block cross-validation**; the best model
(XGBoost on log unit price) is explained with SHAP and used for a **30 m land value / price index map** and a **Streamlit web GIS**.

![Study area: Sentinel-2 RGB, image date 2026-10-05](results/sentinel2_study_area.png)
*Study area: Sentinel-2 L2A true colour image of 2026-10-05 (Google Earth Engine, `gee/00_study_area_sentinel2.js`) with the 305 listings.*

| Model (nested spatial block CV, 5 folds) | R² (TL/m²) | RMSE (TL/m²) | MedAE (TL/m²) | R² (log) | RMSE (log) |
|---|---|---|---|---|---|
| Baseline (median) | -0.057 | 10 636 | 1 849 | -0.079 | 1.328 |
| Random Forest | 0.164 | 9 456 | 687 | 0.684 | 0.719 |
| **XGBoost (selected)** | **0.166** | **9 443** | **663** | **0.702** | **0.698** |
| LightGBM | 0.209 | 9 199 | 714 | 0.684 | 0.718 |

* Model selection criterion: RMSE of log unit price (the target). Hyper-parameters of every model were tuned with 20 random settings
  on spatial blocks (`results/tuning_results_*.csv`, `results/tuning_summary.csv`).
* Spatial blocks: KMeans (k = 10) on the projected listing coordinates (x, y, EPSG:32635); 5 outer folds hold out whole blocks,
  3 inner folds tune the hyper-parameters.
* R² in TL/m² is low because a few extreme listings (up to 144 000 TL/m²) dominate squared errors (one fold has RMSE 20 039 TL/m²,
  the others 2 496–5 654); in log space the model explains 70 % of the variance and the typical (median) error is about 660 TL/m².
* Global Moran's I of log unit price = **0.331** (z = 12.35, p = 0.001; KNN k = 8, 999 permutations; unit price: I = 0.177, p = 0.001):
  clear positive spatial autocorrelation. LISA (p < 0.05): 46 High-High, 43 Low-Low, 12 High-Low, 10 Low-High, 194 not significant
  (`results/lisa_map.png`).
* Most important features (mean |SHAP|): parcel area, distance to public transport, night lights, imar = Tarla / Konut, distance to hospital and city centre.

### Figures
| LISA cluster map | SHAP (XGBoost) | Price index map (median = 100) |
|---|---|---|
| ![LISA](results/lisa_map.png) | ![SHAP](results/shap_bar.png) | ![Price index](results/price_index_map.png) |

The full workflow with outputs (data quality checks, features, Moran's I, model comparison, SHAP, value map and a standalone
prediction) is shown in [`notebooks/01_pipeline.ipynb`](notebooks/01_pipeline.ipynb).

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

## Development history
The first version of the code (backend, training scripts, app skeleton, GEE and OSM scripts) was written by Serra Özturhan and
uploaded to this repository in one batch by Alperen Korkut when the repository was created; later commits complete and test the
system. Every member's role is given in the table above and in the report.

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
notebooks/              pipeline notebook with outputs (01_pipeline.ipynb)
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
Listings were collected **manually** by the three group members (the work was divided equally) from publicly visible real-estate listings (no scraping or bots), following the terms of use of the sites,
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
